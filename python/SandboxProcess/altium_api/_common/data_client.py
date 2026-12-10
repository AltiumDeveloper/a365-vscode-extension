# Model-independent input and generation-status rules reused by SDK loaders.
# Expand a project GUID into a workspace GRID, leaving an existing GRID unchanged.
#
# Status checking preserves the runner's progress messages and distinguishes
# failed generation from unfinished generation. It does not poll or retry.
# Endpoint selection and response-model handling stay in versioned loaders;
# callers decide when to retry.
# COMPLETED permits the loader to continue, but the loader must still check that
# its version-specific response actually contains design data.

from typing import Optional


def get_id_parameter(parameters: dict, sdk_key: str, legacy_key: str, runner_key: str) -> Optional[str]:
    return parameters.get(sdk_key, parameters.get(legacy_key) or parameters.get(runner_key))


def get_project_grid(input_parameters: dict, workspace_id: Optional[str] = None) -> str:
    design_id = get_id_parameter(input_parameters, "design_id", "designId", "DesignId") or get_id_parameter(
        input_parameters, "project_id", "projectId", "ProjectId"
    )
    if not design_id:
        raise ValueError("Missing required parameter: design_id")
    if not design_id.startswith("grid:workspace"):
        if not workspace_id:
            raise ValueError(
                "workspace_id is required when design_id is not in grid format"
            )
        return f"grid:workspace:{workspace_id}:design:project/{design_id}"
    return design_id


def try_get_upload_grid(input_parameters: dict) -> Optional[str]:
    return get_id_parameter(input_parameters, "upload_id", "uploadId", "UploadId")


def ensure_generation_completed(
    status: str, message: Optional[str], primary_id: str
) -> None:
    print("Polling data...")
    print(f"Current status: {status}")
    if status == "FAILED":
        message = message or "Unknown error"
        print(f"Failed with error: '{message}'")
        raise RuntimeError(f"Design data generation failed: {message}")
    if status in ("SKIPPED", "GONE"):
        raise RuntimeError("Design Data for the specified revision is not and likely will not be available.")
    if status != "COMPLETED":
        raise RuntimeError(
            "Design data generation status is not completed yet for design: "
            f"'{primary_id}'. Please try again later."
        )
