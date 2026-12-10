from altium import ExecutionContext
from .._common.data_client import ensure_generation_completed
from .data_models import ProjectData, Parameter
from gql import gql, transport
from graphql import GraphQLError, GraphQLObjectType, GraphQLSchema, build_client_schema, get_introspection_query, get_named_type
from typing import List, Optional


_SHARED_FRAGMENTS = """
fragment LocationFields on DesignDataLocation_Preview {
  x
  y
}

fragment RectangleFields on DesignDataRectangle_Preview {
  bottom
  left
  right
  top
}

fragment PinCoreFields on DesignDataPin_Preview {
  documentId
  name
  fullName
  number
  uniqueId
  variantId
  variantName
  functions
  electricalType
  description
  propagationDelay
  parameters {
    name
    value
  }
}

fragment NetParameterFields on DesignDataNetParameter_Preview {
  name
  value
}

fragment ComponentParameterFields on DesignDataComponentParameter_Preview {
  name
  value
}

fragment PartParameterFields on DesignDataPartParameter_Preview {
  name
  value
}
"""

_FLAT_PREVIEW_FIELDS = """
          nets {
            name
            calculatedNetName
            color
            netClasses
            diffPair {
              positiveNet
              negativeNet
            }
            rules {
              name
              attributes {
                name
                value
              }
            }
            location {
              ...LocationFields
            }
            boundingRectangle {
              ...RectangleFields
            }
            netItems {
              documentId
              kind
              portName
              uniqueId
              variantId
              variantName
              location {
                ...LocationFields
              }
              boundingRectangle {
                ...RectangleFields
              }
            }
            lines {
              documentId
              uniqueId
              boundingRectangle {
                ...RectangleFields
              }
              location {
                ...LocationFields
              }
            }
            parameters {
              ...NetParameterFields
            }
            pins {
              ...PinCoreFields
              boundingRectangle {
                ...RectangleFields
              }
              location {
                ...LocationFields
              }
            }
          }
          components {
            documentId
            logicalDesignator
            physicalDesignator
            designComponentId
            libraryComponentId
            variantId
            variantName
            comment
            description
            componentType
            boundingRectangle {
              ...RectangleFields
            }
            location {
              ...LocationFields
            }
            parameters {
              ...ComponentParameterFields
            }
            parts {
              documentId
              itemGuid
              logicalDesignator
              physicalDesignator
              revisionGuid
              designPartId
              variantId
              variantName
              variationKind
              vaultGuid
              boundingRectangle {
                ...RectangleFields
              }
              location {
                ...LocationFields
              }
              parameters {
                ...PartParameterFields
              }
              pins {
                ...PinCoreFields
              }
            }
          }
          variants {
            name
            variantGuid
            variations {
              alternatePart
              componentDesignator
              componentUniqueId
              kind
            }
          }
"""

_SHARED_LATEST_GENERATION_FIELDS = """
        status
        message
        revisionId
  designData_Preview {
""" + _FLAT_PREVIEW_FIELDS + """
  }
        designId
        message
        revisionId
        status
"""


def get_project_grid(input_parameters: dict, workspace_id: Optional[str] = None) -> str:
    """Constructs the project grid identifier for GraphQL queries.

    If the provided projectId is already in the expected grid format, it is returned as-is.
    Otherwise, it is transformed into the full grid format using the workspace ID.

    Args:
        input_parameters: A dict containing either a 'projectId' or 'ProjectId' key
            with the project GUID to query.
        workspace_id: The workspace ID to use if transformation is needed.

    Returns:
        A string representing the project grid identifier for GraphQL queries.

    Raises:
        ValueError: If neither 'projectId' nor 'ProjectId' is present in input_parameters.
        ValueError: If workspace_id is missing when the projectId requires grid format transformation.
    """

    project_id = input_parameters.get("projectId") or input_parameters.get("ProjectId")

    if not project_id:
        raise ValueError("Missing required parameter: projectId")

    if not project_id.startswith("grid:workspace"):
        if not workspace_id:
            raise ValueError("workspace_id is required when projectId is not in grid format")
        return f"grid:workspace:{workspace_id}:design:project/{project_id}"

    return project_id


def build_status_query() -> str:
    """Builds a GraphQL query string to retrieve the latest design generation data.

    Constructs a query that fetches the full design data for a given project,
    including documents, components, nets, variants, and configuration.
    Uses GraphQL variables for parameterization.

    Returns:
        A GraphQL query string targeting the latestGeneration endpoint.
    """

    return _SHARED_FRAGMENTS + """
query ($designId: ID!, $revisionId: String) {
  design {
    latestGeneration {
      byDesignId(
        designId: $designId
        revisionId: $revisionId
      ) {
""" + _SHARED_LATEST_GENERATION_FIELDS + """
      }
    }
  }
}
    """


def _try_get_upload_grid(input_parameters: dict) -> Optional[str]:
    """Returns the upload grid, if provided in the input parameters.

    Args:
        input_parameters: A dict containing a parameter with upload ID to use.

    Returns:
        A string representing the upload grid for GraphQL queries, or None.
    """

    return input_parameters.get("uploadId") or input_parameters.get("UploadId")


def _build_upload_status_query() -> str:
    """Builds a GraphQL query string to retrieve the latest design generation data.

    Constructs a query that fetches the full design data for a given project,
    including documents, components, nets, variants, and configuration.
    Uses GraphQL variables for parameterization.

    Returns:
        A GraphQL query string targeting the latestGeneration endpoint.
    """

    return _SHARED_FRAGMENTS + """
query ($uploadId: String!) {
  design {
    latestGeneration {
      byUploadId(
        uploadId: $uploadId
      ) {
""" + _SHARED_LATEST_GENERATION_FIELDS + """
      }
    }
  }
}
    """


_SCHEMATIC_PIN_FIELDS = """documentId name fullName number uniqueId variantId variantName functions
    electricalType description propagationDelay parameters { name value }"""


def _preview_lookup_query(upload: bool, variables: str, fields: str) -> str:
  suffix = 'UploadId' if upload else 'DesignId'
  arguments = 'uploadId: $uploadId' if upload else 'designId: $designId, revisionId: $revisionId'
  return f'''query ({variables}) {{ design {{ designData {{
    isGenerating: isGeneratingBy{suffix}({arguments})
    by{suffix}({arguments}) {{ {fields} }}
  }} }} }}'''


def _flat_preview_query(upload: bool) -> str:
  variables = '$uploadId: String!' if upload else '$designId: ID!, $revisionId: String'
  fields = _FLAT_PREVIEW_FIELDS + 'configuration { customChecks { name customCheckId errorReportLevel } }'
  return _SHARED_FRAGMENTS + _preview_lookup_query(upload, variables, fields)


def _schematic_query(upload: bool, filtered: bool, *, preview_lookup: bool = False) -> str:
    variables = "$uploadId: String!" if upload else "$designId: ID!, $revisionId: String"
    generation = "byUploadId(uploadId: $uploadId)" if upload else "byDesignId(designId: $designId, revisionId: $revisionId)"
    where = ""
    if filtered:
        variables += ", $variantName: String, $variantGuid: String"
        selectors = '{variantName: $variantName, variantGuid: $variantGuid}'
        where = f'(where: {selectors})' if preview_lookup else f'(where: {{variant: {selectors}}})'
    fields = f"""
        variants {{ name variantGuid }} configuration {{ customChecks {{ name customCheckId errorReportLevel }} }}
        schematicModel{where} {{
          components {{ designator designComponentId documentId libraryComponentId comment description
            componentType variantId variantName parameters {{ name value }} pins {{ {_SCHEMATIC_PIN_FIELDS} }} }}
          nets {{ uniqueId name calculatedNetName color netClasses parameters {{ name value }}
            diffPair {{ positiveNet negativeNet }} rules {{ name attributes {{ name value }} }}
            netItems {{ documentId kind portName uniqueId variantId variantName }}
            lines {{ documentId uniqueId }} pins {{ {_SCHEMATIC_PIN_FIELDS} }} }}
        }}
    """
    if preview_lookup:
      return _preview_lookup_query(upload, variables, fields)
    return f"""query ({variables}) {{ design {{ latestGeneration {{ {generation} {{
      status message revisionId designId designData_Preview {{ {fields} }}
    }} }} }} }}"""


def _schema_contract(client) -> str:
    schema = getattr(client, "schema", None)
    if not isinstance(schema, GraphQLSchema):
      return 'placement_direct'
    queries = schema.get_type('DesignQueries')
    if queries and 'designData' in queries.fields:
      lookup = get_named_type(queries.fields['designData'].type)
      if 'byDesignId' in lookup.fields:
        payload = get_named_type(lookup.fields['byDesignId'].type)
        schematic = payload.fields.get('schematicModel')
        if schematic and {'variantName', 'variantId'} <= schematic.args.keys():
          return 'placement_direct'
        if payload.name == 'DesignData_Preview':
          if 'schematicModel' in payload.fields:
            return 'preview_lookup'
          if {'components', 'nets'} <= payload.fields.keys():
            return 'preview_flat'
      pin = schema.get_type('DesignSchematicPin')
      if pin and 'pinId' in pin.fields:
        return 'placement'
      return 'canonical' if pin and 'designPinId' in pin.fields else 'canonical_previous'
    design = schema.get_type('DesignData_Preview')
    return 'schematic' if design and 'schematicModel' in design.fields else 'legacy'


def _legacy_component_id_selection(client) -> str:
    schema = getattr(client, 'schema', None)
    if isinstance(schema, GraphQLSchema):
        component = schema.get_type('DesignComponent')
        if not isinstance(component, GraphQLObjectType) or 'libraryComponentRevisionId' not in component.fields:
            return 'libraryComponentId'
    return 'libraryComponentId: libraryComponentRevisionId'


def _canonical_query(upload: bool, filtered: bool, contract: str, *, component_id_selection: str) -> str:
    variables = '$uploadId: String!' if upload else '$designId: ID!, $revisionId: String'
    previous = contract == 'canonical_previous'
    suffix = 'UploadId' if upload else 'DesignId'
    arguments = 'uploadId: $uploadId' if upload else 'designId: $designId, revisionId: $revisionId'
    where = ''
    if filtered:
        variables += ', $variantName: String, $variantGuid: String'
        variant_field = 'variantGuid' if previous else 'variantId'
        if contract == 'placement_direct':
          where = '(variantName: $variantName, variantId: $variantGuid)'
        else:
          where = f'(where: {{variant: {{variantName: $variantName, {variant_field}: $variantGuid}}}})'
    net_id, pin_id, item_id, line_id = (
      ('uniqueId',) * 4 if previous else ('uniqueId: netId', 'uniqueId: designPinId', 'uniqueId: netItemId', 'uniqueId: lineId')
    )
    component_fields = 'componentType variant { variantId variantName }'
    net_details = f'color netItems {{ document {{ documentId }} kind portName {item_id} }} lines {{ document {{ documentId }} {line_id} }}'
    if contract in ('placement', 'placement_direct'):
        pin_id = 'uniqueId: pinId'
        component_fields = 'componentType: type'
        net_details = ''
    return f'''query ({variables}) {{ design {{ designData {{
      isGenerating: isGeneratingBy{suffix}({arguments})
      by{suffix}({arguments}) {{
        variants {{ name: variantName variantGuid: variantId }}
        configuration {{ customChecks {{ name customCheckId errorReportLevel }} }}
        schematicModel{where} {{
          components {{ designator designComponentId document {{ documentId }} {component_id_selection}
            comment description {component_fields}
            parameters {{ name value }} pins {{ ...LegacyPin }} }}
          nets {{ {net_id} name calculatedNetName: name {net_details} netClasses parameters {{ name value }}
            diffPair {{ positiveNet {{ name }} negativeNet {{ name }} }} rules {{ name attributes {{ name value }} }}
            pins {{ ...LegacyPin }} }}
        }}
      }}
    }} }} }}
    fragment LegacyPin on DesignSchematicPin {{ document {{ documentId }} net {{ {net_id} }} name fullName
      number {pin_id} functions electricalType description propagationDelay parameters {{ name value }} }}'''


def _is_field_selection_error(error: transport.exceptions.TransportQueryError) -> bool:
  if error.data is not None:
    return False
  for detail in error.errors or ():
    if isinstance(detail, GraphQLError):
      detail = detail.formatted
    if not isinstance(detail, dict):
      continue
    specified_by = (detail.get('extensions') or {}).get('specifiedBy')
    if isinstance(specified_by, str) and specified_by.endswith(
      '#sec-Field-Selections-on-Objects-Interfaces-and-Unions-Types'
    ):
      return True
    if not detail.get('path') and detail.get('message', '').startswith('Cannot query field '):
      return True
  return False


def get_design_data(
  context: ExecutionContext, input_parameters: dict, *, variant_name: Optional[str] = None, variant_id: Optional[str] = None
) -> ProjectData:
    """Fetches and returns the latest design data for a design.

    Executes a GraphQL query to retrieve the latest generation of design data,
    including documents, components, nets, variants, and configuration.

    Args:
        context: The Altium provided execution context containing the authenticated GQL client.
        input_parameters: A dict containing either a 'projectId' or 'ProjectId' key
            with the project GUID to query; or a 'uploadId' or 'UploadId' key with the upload GUID to query.

    Returns:
        A ProjectData instance populated with documents, variants, and configuration.

    Raises:
        ValueError: If no valid ID is present in input_parameters.
        RuntimeError: If the design data generation has a FAILED status.
        RuntimeError: If the design data generation status is not COMPLETED.
    """
    print("Preparing query")

    variables = {}
    primary_id = _try_get_upload_grid(input_parameters)
    upload = bool(primary_id)
    if primary_id:
        print(f"Upload grid provided: {primary_id}.")
        latest_generation_field = 'byUploadId'
        variables["uploadId"] = primary_id
    else:
        primary_id = get_project_grid(input_parameters, context.workspace_id)
        print(f"Project ID: {primary_id}")
        latest_generation_field = 'byDesignId'
        variables["designId"] = primary_id
        
        revision_id = input_parameters.get("ProjectRevisionId")
        if revision_id:
            variables["revisionId"] = revision_id

    filtered = variant_name is not None or variant_id is not None
    contract = _schema_contract(context.gql_client)
    if variant_name is not None:
      variables["variantName"] = variant_name
    if variant_id is not None:
      variables["variantGuid"] = variant_id

    def request_for(schema_contract):
      if filtered and schema_contract in ('preview_flat', 'legacy'):
        raise ValueError('This gateway does not support variant filters. Omit variant_name and variant_id to load the full project.') from None
      if schema_contract in ('placement_direct', 'placement', 'canonical', 'canonical_previous'):
        query = _canonical_query(
            upload, filtered, schema_contract,
            component_id_selection=_legacy_component_id_selection(context.gql_client),
        )
      elif schema_contract == 'preview_flat':
        query = _flat_preview_query(upload)
      elif schema_contract == 'preview_lookup':
        query = _schematic_query(upload, filtered, preview_lookup=True)
      elif schema_contract == 'schematic':
        query = _schematic_query(upload, filtered)
      else:
        query = _build_upload_status_query() if upload else build_status_query()
      request = gql(query)
      request.variable_values = variables
      return request

    gql_query = request_for(contract)

    try:
      try:
        response = context.gql_client.execute(gql_query)
      except (GraphQLError, transport.exceptions.TransportQueryError) as error:
        if isinstance(error, transport.exceptions.TransportQueryError):
          if not _is_field_selection_error(error):
            raise
          introspection = context.gql_client.execute(gql(get_introspection_query()))
          context.gql_client.schema = build_client_schema(introspection)
        discovered = _schema_contract(context.gql_client)
        retry_query = request_for(discovered)
        if gql_query.document == retry_query.document:
          raise
        contract = discovered
        gql_query = retry_query
        response = context.gql_client.execute(gql_query)
    except transport.exceptions.TransportQueryError as e:
        # By default printing the exception only includes the first error message, which is often not useful 
        # (ex. "Cannot return null for non-nullable field" - caused by failure to resolve some fields, described in further errors).
        print(f"GraphQL query execution failed: {e}")
        print()
        for error in e.errors:
            print(f"GraphQL error: {error}")
        
        print()
        print(f"GraphQL query: {gql_query}")
        print(f"GraphQL variables: {variables}")
        raise

    if contract in ('placement_direct', 'placement', 'canonical', 'canonical_previous', 'preview_lookup', 'preview_flat'):
      print("Polling data...")
      lookup = response['design']['designData']
      data = lookup[latest_generation_field]
      if data is not None:
        if contract in ('placement', 'placement_direct') and filtered:
          matches = [variant for variant in data.get('variants') or ()
                     if (variant_id is not None and variant['variantGuid'] == variant_id)
                     or (variant_name is not None and variant['name'] == variant_name)]
          if len(matches) == 1:
            for component in (data.get('schematicModel') or {}).get('components') or ():
              component['variant'] = {'variantId': matches[0]['variantGuid'], 'variantName': matches[0]['name']}
        return ProjectData.from_dict(data)
      if lookup['isGenerating']:
        raise RuntimeError(f"Design data generation status is not completed yet for design: '{primary_id}'. Please try again later.")
      raise RuntimeError('The gateway returned no design data.')
    latest_generation = response.get('design', {}).get('latestGeneration', {}).get(latest_generation_field, {})
    ensure_generation_completed(latest_generation.get('status'), latest_generation.get('message'), primary_id)

    design_data_dict = latest_generation.get('designData_Preview', {})

    # Map to ProjectData class
    print("Mapping response to data classes...")
    project_data = ProjectData.from_dict(design_data_dict)
    print("Returning data")

    return project_data


def build_project_parameters_query() -> str:
    """Builds a GraphQL query string to retrieve parameters for a given project.
    Uses GraphQL variables for parameterization.

    Returns:
        A GraphQL query string targeting the desProjectById endpoint.
    """
    return """
query ($id: ID!) {
  desProjectById(id: $id) {
    parameters {
      name
      value
    }
  }
}
    """


def get_design_parameters(context: ExecutionContext, input_parameters: dict) -> List[Parameter]:
    """Fetches and returns the parameters for a given project.

    Executes a GraphQL query to retrieve all name/value parameters
    associated with the specified project.

    Args:
        context: The Altium provided execution context containing the authenticated GQL client.
        input_parameters: A dict containing either a 'projectId' or 'ProjectId' key
            with the project GUID to query.

    Returns:
        A list of Parameter instances representing the project's parameters.

    Raises:
        ValueError: If neither 'projectId' nor 'ProjectId' is present in input_parameters.
    """
    print("Preparing query")

    project_id = get_project_grid(input_parameters, context.workspace_id)
    print(f"Project ID: {project_id}")

    response = context.gql_client.execute(gql(build_project_parameters_query()), variable_values={"id": project_id})

    print("Polling data...")
    parameters = [
        Parameter.from_dict(p)
        for p in response.get('desProjectById', {}).get('parameters', [])
    ]

    print(f"Current parameters count: {len(parameters)}")
    print("Returning data")
    return parameters