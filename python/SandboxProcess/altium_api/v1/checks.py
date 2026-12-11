# Adapt v1 design objects into the runner's existing violation-report format:
#     result.add_violation("reason", component)
#     result.to_result()  -> {"violations": "<JSON string>"}
#
# RelatedObject keeps only the identifiers and variant details needed
# to locate an object, not its full graph. Group entries by document and reason.
# Serialize report records shallowly so reporting
# never deep-copies the private project graph. Concrete v1 type checks reject
# objects from other SDK versions instead of silently mixing their contracts.

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields

from ._generated.models import (
    DesignComponent as Component,
    DesignSchematicNet as Net,
    DesignSchematicPin as Pin,
    DesignVariant as Variant,
)

DesignObject = Component | Net | Pin | Variant


@dataclass
class RelatedObject:
    uniqueId: str | None
    name: str | None
    designator: str | None
    type: str
    documentId: str | None
    variantId: str | None = None
    variantName: str | None = None

    @staticmethod
    def from_typeable(obj: DesignObject) -> RelatedObject:
        if isinstance(obj, Variant):
            return RelatedObject(
                uniqueId=obj.variant_id,
                name=obj.variant_name,
                designator=obj.variant_name,
                type="Variant",
                documentId="",
                variantId=obj.variant_id,
                variantName=obj.variant_name,
            )

        if isinstance(obj, Component):
            unique_id = obj.design_component_id
            name = designator = obj.designator
            type_name = "Component"
        elif isinstance(obj, Net):
            unique_id = obj.net_id
            name = designator = obj.name
            type_name = "Net"
        elif isinstance(obj, Pin):
            unique_id = obj.pin_id
            name, designator = obj.name or "", obj.full_name or ""
            type_name = "Pin"
        else:
            raise TypeError(f"Unsupported design object type: {type(obj).__name__}")

        located = next(iter(obj.pins), None) if isinstance(obj, Net) else obj
        document = located.document if located else None
        owner = obj if isinstance(obj, Component) else None
        if isinstance(obj, Pin) and obj._graph is not None:
            owner = obj._graph._component_for(obj)
        variant = owner._graph._variant_for(owner) if owner is not None and owner._graph is not None else None

        return RelatedObject(
            uniqueId=unique_id,
            name=name,
            designator=designator,
            type=type_name,
            documentId=document.document_id if document else "",
            variantId=variant.variant_id if variant else None,
            variantName=variant.variant_name if variant else None,
        )


@dataclass
class Violation:
    documentId: str | None
    description: str
    errorText: str
    relatedObjects: list[RelatedObject]


@dataclass
class ViolationEntry:
    description: str
    errorText: str
    relatedObject: RelatedObject

    @staticmethod
    def create(violation_reason: str, relatedObject: RelatedObject) -> ViolationEntry:
        return ViolationEntry(violation_reason, violation_reason, relatedObject)


def _serialize_result(value: object) -> object:
    if isinstance(value, (RelatedObject, Violation)):
        return {member.name: getattr(value, member.name) for member in fields(value)}
    raise TypeError(f"Cannot serialize violation value of type {type(value).__name__}")


@dataclass
class ValidationResult:
    violations_dict: dict[str | None, list[ViolationEntry]] = field(
        default_factory=dict
    )

    def add_violation(self, violation_reason: str, obj: DesignObject) -> None:
        related = RelatedObject.from_typeable(obj)
        self.violations_dict.setdefault(related.documentId, []).append(
            ViolationEntry.create(violation_reason, related)
        )

    def to_result(self) -> dict[str, str]:
        violations = []
        for doc_id, entries in self.violations_dict.items():
            grouped: dict[str, list[RelatedObject]] = {}
            for entry in entries:
                grouped.setdefault(entry.errorText, []).append(entry.relatedObject)
            for error_text, related_objects in grouped.items():
                violations.append(
                    Violation(doc_id, error_text, error_text, related_objects)
                )
        return {
            "violations": json.dumps(
                violations,
                default=_serialize_result,
            )
        }
