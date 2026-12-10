# Bridge generated SDK clients to the runner's already-authenticated gql client.
# Reuse its transport without opening or closing it; authentication and lifetime
# remain the runner's responsibility. gql unwraps responses and raises query or
# transport errors; this adapter requires the resulting data to be a mapping.
#
# This layer knows neither public model classes nor generated UNSET sentinels.
# Each version's generated adapter removes its own omitted-value sentinel first,
# preserving explicit None values, then delegates request execution here.

from typing import Optional

from gql import Client as GqlClient, GraphQLRequest


class GqlClientAdapter:
    def __init__(self, gql_client: GqlClient) -> None:
        self.gql_client = gql_client

    def execute(
        self,
        query: str,
        operation_name: Optional[str] = None,
        variables: Optional[dict[str, object]] = None,
        **kwargs: object,
    ) -> dict[str, object]:
        request = GraphQLRequest(
            query,
            operation_name=operation_name,
            variable_values=variables or {},
        )
        response = self.gql_client.execute(request, **kwargs)
        if not isinstance(response, dict):
            raise TypeError("The generated client requires gql's data mapping result.")
        return response

    def get_data(self, response: dict[str, object]) -> dict[str, object]:
        # gql already unwraps the GraphQL envelope and raises on query errors.
        return response
