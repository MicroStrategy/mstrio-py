from typing import TYPE_CHECKING

from mstrio.api import flows as flows_api
from mstrio.utils.encoder import Encoder
from mstrio.utils.helper import delete_none_values, rename_dict_keys
from mstrio.utils.response_processors.scripts import _parse_variables_data_before_submit

if TYPE_CHECKING:
    from mstrio.connection import Connection


REST_ATTRIBUTES_MAP = {"flowId": "id"}


def _encode_flow_content(flow_content: str) -> str:
    if not flow_content.strip():
        raise ValueError("Flow content must not be empty.")
    return (
        flow_content
        if Encoder.is_encoded(flow_content)
        else Encoder(decoded_text=flow_content).encoded_text
    )


def _prepare_variables(variables: list[dict] | None) -> list[dict] | None:
    if variables is None:
        return None

    variables = [dict(variable) for variable in variables]
    _parse_variables_data_before_submit(variables)
    return variables


def create_flow(
    connection: "Connection",
    name: str,
    flow_content: str,
    project_id: str,
    folder_id: str,
    description: str | None = None,
    variables: list[dict] | None = None,
) -> str:
    """Create a new Flow and return its creation evaluation ID."""
    body = {
        "name": name,
        "description": description,
        "flowContent": _encode_flow_content(flow_content),
        "variables": _prepare_variables(variables),
        "projectId": project_id,
        "folderId": folder_id,
    }
    body = delete_none_values(body, recursion=True)

    return flows_api.create_flow(connection=connection, body=body).json()[
        "evaluationId"
    ]


def list_flows(
    connection: "Connection",
    flow_creation_id: str | None = None,
) -> list[dict]:
    """List Flow creation status dictionaries."""
    flows = (
        flows_api.list_flows(
            connection=connection,
            flow_creation_id=flow_creation_id,
        )
        .json()
        .get("flows", [])
    )
    return [rename_dict_keys(flow, REST_ATTRIBUTES_MAP) for flow in flows]


def get_flow_creation_status(
    connection: "Connection",
    flow_creation_id: str,
) -> dict:
    """Get a single Flow creation status dictionary."""
    flows = list_flows(connection=connection, flow_creation_id=flow_creation_id)
    if not flows:
        raise LookupError(
            f"Flow creation status with evaluation ID '{flow_creation_id}' "
            "was not found."
        )
    if len(flows) > 1:
        raise ValueError(
            f"Flow creation status with evaluation ID '{flow_creation_id}' "
            f"is not unique. Found {len(flows)} matches."
        )
    return flows[0]


def update_flow(
    connection: "Connection",
    id: str,
    project_id: str,
    name: str | None = None,
    description: str | None = None,
    flow_content: str | None = None,
    variables: list[dict] | None = None,
    folder_id: str | None = None,
) -> dict:
    """Update a Flow and return a creation status for asynchronous updates."""
    body = {
        "name": name,
        "description": description,
        "flowContent": (
            _encode_flow_content(flow_content) if flow_content is not None else None
        ),
        "variables": _prepare_variables(variables),
        "folderId": folder_id,
    }
    expects_empty_variables = body["variables"] == []
    body = delete_none_values(body, recursion=True)

    if expects_empty_variables:
        body["variables"] = []

    if not body:
        return {}

    body["projectId"] = project_id
    response = flows_api.update_flow(connection=connection, id=id, body=body)
    return response.json() if response.content else {}
