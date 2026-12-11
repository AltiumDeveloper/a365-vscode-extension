# Turn runner inputs into a loaded, navigable v1 project. An upload ID takes
# precedence over a project ID; generated client calls and response envelopes
# stay here because they depend on this version's query contract.
#
# Shared helpers resolve identifiers and check generation status. Despite the
# progress message saying "Polling", loading checks status once: callers retry
# later if generation is unfinished. Completed responses must contain data.
# Resolve relationship fields on the parsed DesignData instance without copying it.

from altium import ExecutionContext
from .._common.data_client import (
    get_id_parameter,
    get_project_grid as get_project_grid,
    try_get_upload_grid as _try_get_upload_grid,
)
from ._generated.models import DesignData
from ._generated import Client
from ._generated.base_model import UNSET


def load_design_data(
    context: ExecutionContext, input_parameters: dict, *, variant_name: str | None = None, variant_id: str | None = None
) -> DesignData:
    print("Preparing query")
    client = Client(context.gql_client)
    upload_id = _try_get_upload_grid(input_parameters)
    primary_id = upload_id or get_project_grid(input_parameters, context.workspace_id)
    variant = {key: value for key, value in (("variant_name", variant_name), ("variant_id", variant_id)) if value is not None}

    if upload_id:
        response = client.get_upload_data(upload_id, **variant)
        lookup = response.design.design_data
        design_data = lookup.by_upload_id
    else:
        response = client.get_design_data(
            primary_id,
            revision_id=get_id_parameter(input_parameters, "project_revision_id", "projectRevisionId", "ProjectRevisionId") or UNSET,
            **variant,
        )
        lookup = response.design.design_data
        design_data = lookup.by_design_id
    if design_data is None:
        if lookup.is_generating:
            raise RuntimeError(f"Design data generation is not completed yet for design: '{primary_id}'. Please try again later.")
        raise RuntimeError("The gateway returned no design data.")

    print("Returning data")
    from ._graph import DesignGraph

    graph = DesignGraph(design_data)
    matches = [item for item in design_data.variants or () if (variant_id is not None and item.variant_id == variant_id)
               or (variant_name is not None and item.variant_name == variant_name)]
    if len(matches) == 1 and design_data.schematic_model is not None:
        graph.component_variants.update((id(component), matches[0]) for component in design_data.schematic_model.components)
    return design_data
