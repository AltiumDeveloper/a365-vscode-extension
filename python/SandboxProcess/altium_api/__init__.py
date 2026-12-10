from importlib import import_module as _import_module

__all__ = [
    "Parameter",
    "Pin",
    "NetItem",
    "Component",
    "Net",
    "NetDiffPair",
    "NetRule",
    "NetRuleAttribute",
    "Variant",
    "ProjectData",
    "ComponentClassification",
    "ValidationResult",
    "utils",
    "load_project_data",
    "get_project_parameters",
]


def __getattr__(name: str):
    if name == "utils":
        value = _import_module(".utils", __name__)
    elif name in ("ComponentClassification", "ComponetClassifaction"):
        value = _import_module(".utils", __name__).ComponentClassification
    elif name == "ValidationResult":
        value = _import_module(".checks", __name__).ValidationResult
    elif name in __all__:
        value = getattr(_import_module(".design_data", __name__), name)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__) | {"ComponetClassifaction"})
