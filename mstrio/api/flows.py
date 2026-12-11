from typing import TYPE_CHECKING

from requests import Response

from mstrio.helpers import IServerError
from mstrio.utils.error_handlers import ErrorHandler

if TYPE_CHECKING:
    from mstrio.connection import Connection


@ErrorHandler(err_msg="Error listing Flows.")
def list_flows(
    connection: "Connection",
    flow_creation_id: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """List Flow creation statuses.

    Args:
        connection (Connection): Strategy connection object returned by
            `connection.Connection()`.
        flow_creation_id (str, optional): Flow creation evaluation ID used to
            return a single matching creation status.
        error_msg (str, optional): Custom error message for error handling.

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint="/api/flows",
        params={"flowCreationId": flow_creation_id},
    )


@ErrorHandler(err_msg="Error creating Flow.")
def create_flow(
    connection: "Connection",
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Create a Flow.

    Args:
        connection (Connection): Strategy connection object returned by
            `connection.Connection()`.
        body (dict): JSON-formatted Flow creation body.
        error_msg (str, optional): Custom error message for error handling.

    Returns:
        Complete HTTP response object.
    """
    return connection.post(endpoint="/api/flows", json=body)


@ErrorHandler(err_msg="Error updating Flow with ID: {id}.")
def update_flow(
    connection: "Connection",
    id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Update a Flow.

    Args:
        connection (Connection): Strategy connection object returned by
            `connection.Connection()`.
        id (str): ID of the Flow to update.
        body (dict): JSON-formatted Flow update body.
        error_msg (str, optional): Custom error message for error handling.

    Returns:
        Complete HTTP response object.
    """
    response = connection.patch(endpoint=f"/api/flows/{id}", json=body)
    if response.status_code == 409 and (
        evaluation_id := response.json().get('evaluationId')
    ):
        raise IServerError(
            message=(
                f"Flow '{id}' already has an operation in progress "
                f"(evaluation ID: '{evaluation_id}'). The requested update "
                "was not accepted. Wait for that operation before retrying."
            ),
            http_code=409,
        )
    return response
