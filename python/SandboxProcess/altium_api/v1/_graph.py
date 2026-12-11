# Make the nested GraphQL response navigable without additional API calls:
#     Project -> SchematicModel -> Components -> Pins
#                               -> Nets -> Pins
# A physical pin can appear as separate component-side and net-side objects.
# Match their pin_id values to establish connectivity; never infer links from
# names. Missing IDs or matches across multiple nets leave component pins without
# a net link.
#
# Store pin-to-component, pin-to-net and component-to-nets indexes by Python
# object identity. This preserves distinct objects and deduplicates connected
# nets without merging them by name. Net-side pins use the explicit component key
# or a unique owner in the selected schematic model.
# Attach this per-project index privately to all nested models. Navigation uses
# it, but serialization retains the original response tree without back-links.

from ._model_base import BaseModel
from ._generated.models import (
    DesignComponent as Component,
    DesignSchematicNet as Net,
    DesignSchematicPin as Pin,
    DesignData as ProjectData,
)


class DesignGraph:
    def __init__(self, data: ProjectData) -> None:
        self.data = data
        self.pin_components: dict[int, Component] = {}
        self.pin_nets: dict[int, Net] = {}
        self.component_nets: dict[int, list[Net]] = {}
        model = data.schematic_model
        schematic_components = (model.components or ()) if model else ()
        schematic_nets = (model.nets or ()) if model else ()
        schematic_component_ids = {id(component) for component in schematic_components}
        self.component_variants = {id(variation.component): variant for variant in data.variants or ()
                       for variation in variant.variations if variation.component is not None}
        components = []
        indexes = {}
        for target, items, key in (
            ("DesignSchematicDocument", data.schematics, lambda item: item.document_id),
            ("DesignSchematicNet", schematic_nets, lambda item: item.net_id),
            ("DesignComponent", schematic_components, self._component_key),
        ):
            index = {}
            for item in items or ():
                identity = key(item)
                if identity:
                    index[identity] = None if identity in index else item
            indexes[target] = (index, key)
        for node in self._owned(data, set()):
            node._graph = self
            if isinstance(node, Component):
                components.append(node)
            document = getattr(node, 'document', None)
            if document is not None:
                catalog_document = indexes['DesignSchematicDocument'][0].get(document.document_id)
                if catalog_document is not None:
                    object.__setattr__(node, 'document', catalog_document)
            for field, reference in tuple(node._link_keys.items()):
                target, many = node._link_types[field]
                index, key = indexes[target]
                resolved = tuple(match for item in reference if (match := index.get(key(item))) is not None) if many else index.get(key(reference))
                object.__setattr__(node, field, resolved)
        owners_by_pin_id: dict[str, list[tuple[Pin, Component]]] = {}
        nets_by_pin_id: dict[str, list[Net]] = {}

        for net in schematic_nets:
            for pin in net.pins or ():
                self.pin_nets[id(pin)] = net
                if pin.pin_id:
                    candidates = nets_by_pin_id.setdefault(pin.pin_id, [])
                    if all(candidate is not net for candidate in candidates):
                        candidates.append(net)

        for component in components:
            connected: list[Net] = []
            seen_nets: set[int] = set()
            for pin in component.pins or ():
                self.pin_components[id(pin)] = component
                owner_key = pin._link_keys.get('component')
                if owner_key is not None and owner_key.design_component_id and self._component_key(owner_key) == self._component_key(component):
                    object.__setattr__(pin, 'component', component)
                candidates = (
                    nets_by_pin_id.get(pin.pin_id, []) if pin.pin_id else []
                )
                net = pin.net
                if net is None and 'net' not in pin._link_keys and len(candidates) == 1:
                    net = candidates[0]
                if net is not None:
                    self.pin_nets[id(pin)] = net
                    if id(net) not in seen_nets:
                        seen_nets.add(id(net))
                        connected.append(net)
                if (
                    id(component) in schematic_component_ids
                    and pin.pin_id
                ):
                    owners_by_pin_id.setdefault(pin.pin_id, []).append(
                        (pin, component)
                    )
            self.component_nets[id(component)] = connected

        for net in schematic_nets:
            for pin in net.pins or ():
                owners = (
                    owners_by_pin_id.get(pin.pin_id, []) if pin.pin_id else []
                )
                if pin.component is not None:
                    self.pin_components[id(pin)] = pin.component
                elif 'component' not in pin._link_keys and len(owners) == 1:
                    self.pin_components[id(pin)] = owners[0][1]

    def _pins_for(self, component: Component) -> tuple[Pin, ...]:
        return component.pins or ()

    def _nets_for(self, component: Component) -> tuple[Net, ...]:
        return tuple(self.component_nets.get(id(component), ()))

    def _variant_for(self, component: Component):
        return self.component_variants.get(id(component))

    def _component_for(self, pin: Pin) -> Component | None:
        return self.pin_components.get(id(pin))

    def _net_for(self, pin: Pin) -> Net | None:
        return self.pin_nets.get(id(pin))

    @staticmethod
    def _component_key(item):
        return (item.design_component_id, item.hierarchy_path) if item.design_component_id else None

    def _owned(self, value: object, seen: set[int]):
        if isinstance(value, BaseModel):
            if id(value) in seen:
                return
            seen.add(id(value))
            yield value
            for name in type(value).model_fields:
                if name not in value._link_keys:
                    yield from self._owned(getattr(value, name), seen)
        elif isinstance(value, tuple):
            for item in value:
                yield from self._owned(item, seen)


def graph_for(model: BaseModel) -> DesignGraph:
    graph = model._graph
    if graph is None:
        raise ValueError(
            "Model is not attached to a DesignGraph. Load design data or construct "
            "DesignGraph(project) before navigating relationships."
        )
    return graph
