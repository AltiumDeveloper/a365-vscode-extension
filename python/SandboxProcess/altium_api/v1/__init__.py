from ._generated import models
from ._generated.models import (
    DesignSchematicModel as DesignSchematicModel,
    DesignBooleanHeuristic as DesignBooleanHeuristic,
    DesignStringHeuristic as DesignStringHeuristic,
    BooleanHeuristic as BooleanHeuristic,
    StringHeuristic as StringHeuristic,
    DesignComponentParameter as DesignComponentParameter,
    DesignComponent as DesignComponent,
    DesignConfiguration as DesignConfiguration,
    DesignCustomCheckConfigurationItem as DesignCustomCheckConfigurationItem,
    DesignDifferentialPair as DesignDifferentialPair,
    DesignSchematicNetParameter as DesignSchematicNetParameter,
    DesignSchematicNet as DesignSchematicNet,
    DesignPinParameter as DesignPinParameter,
    DesignSchematicPin as DesignSchematicPin,
    DesignData as DesignData,
    DesignNetRuleAttribute as DesignNetRuleAttribute,
    DesignNetRule as DesignNetRule,
    DesignSchematicDocument as DesignSchematicDocument,
    DesignVariant as DesignVariant,
    DesignVariation as DesignVariation,
)
from ._data_client import load_design_data
from ._graph import DesignGraph, graph_for
from .checks import ValidationResult

__version__ = "1"

__all__ = [
    *models.__all__,
    "DesignGraph",
    "ValidationResult",
    "graph_for",
    "load_design_data",
    "models",
]


def __getattr__(name: str):
    if name in models.__all__:
        return getattr(models, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
