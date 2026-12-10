# Private implementation shared by versioned SDKs, not a public script API.
# Keep this package independent of legacy modules and version-specific models,
# enums, generated clients and sentinels. A future version can reuse it without
# importing v1; model-dependent adapters belong inside their own namespace.
#
# Shared behavior changes can affect every supported version, so preserve their
# contracts or keep breaking behavior in the new version. Leave initialization
# import-free so using one helper does not eagerly load unrelated dependencies.