# Base class used by the generated v1 models instead of Ariadne's default base.
# Parsed fields are frozen, but a private graph reference can be attached after
# parsing to support navigation without changing the GraphQL data fields.
#
# _graph is excluded from serialization and the public JSON schema, avoiding
# circular output through component/pin/net relationships. Constructing a model
# directly leaves it unindexed; the project loader establishes those links.

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, ClassVar

from pydantic import BaseModel as PydanticBaseModel, ConfigDict, PrivateAttr, TypeAdapter, field_serializer, model_validator

if TYPE_CHECKING:
    from altium_api.v1._graph import DesignGraph


class BaseModel(PydanticBaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    _graph: DesignGraph | None = PrivateAttr(default=None)
    _link_types: ClassVar[dict[str, tuple[str, bool]]] = {}
    _link_keys: dict = PrivateAttr(default_factory=dict)

    @model_validator(mode="wrap")
    @classmethod
    def _read_links(cls, data, handler):
        if not cls._link_types or not isinstance(data, dict):
            return handler(data)
        values = data.copy()
        keys = {}
        for field, (target, many) in cls._link_types.items():
            alias = cls.model_fields[field].alias
            key = alias if alias in values else field
            raw = values.get(key)
            if raw is None:
                continue
            key_type = getattr(sys.modules[cls.__module__], f"Sdk{target}Key")
            keys[field] = TypeAdapter(tuple[key_type, ...]).validate_python(raw, from_attributes=True) if many else key_type.model_validate(raw, from_attributes=True)
            values[key] = () if many else None
        model = handler(values)
        model._link_keys = keys
        return model

    @field_serializer('document', 'variant', 'net', 'component', 'parent_documents', 'positive_net', 'negative_net', mode='wrap', check_fields=False)
    def _serialize_link(self, value, handler, info):
        reference = self._link_keys.get(info.field_name)
        if reference is None:
            return handler(value)
        if isinstance(reference, tuple):
            return tuple(item.model_dump(mode=info.mode, by_alias=info.by_alias) for item in reference)
        return reference.model_dump(mode=info.mode, by_alias=info.by_alias)
