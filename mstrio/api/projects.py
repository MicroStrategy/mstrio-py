import json
from typing import TYPE_CHECKING, Literal

from requests import Response

from mstrio.utils.api_helpers import add_comment_to_dict, changeset_manager
from mstrio.utils.error_handlers import ErrorHandler, response_handler

if TYPE_CHECKING:
    from mstrio.connection import Connection


@ErrorHandler(
    err_msg="Selected project {name} does not exist or is not loaded."
    " Please load the project or select a valid project "
    "or create a new project using `create_new` method"
)
def get_project(
    connection: 'Connection',
    name: str,
    error_msg: str | None = None,
    throw_error: bool = True,
    whitelist: list = [('ERR001', 500), ('ERR014', 403)],  # noqa: B006
) -> Response:
    """Get a specific project that the authenticated user has access to.

    Args:
        connection (Connection): Strategy REST API connection object
        name (string): Strategy project name
        error_msg (string, optional): Custom Error Message for Error Handling
        whitelist(list, optional): list of tuples of I-Server Error and
            HTTP errors codes respectively, which will not be handled
            i.e. whitelist = [('ERR001', 500),('ERR004', 404)]

    Returns:
        Complete HTTP response object.
    """
    return connection.get(endpoint=f'/api/projects/{name}')


@ErrorHandler(err_msg="Error fetching list of available projects.")
def get_projects(
    connection: 'Connection',
    error_msg: str | None = None,
    whitelist: list | None = None,
) -> Response:
    """Get a list of all projects that the authenticated user has access to.

    Args:
        connection (Connection): Strategy REST API connection object
        error_msg (string, optional): Custom Error Message for Error Handling
        whitelist(list, optional): list of tuples of I-Server Error and
            HTTP errors codes respectively, which will not be handled
            i.e. whitelist = [('ERR001', 500),('ERR004', 404)]

    Returns:
        Complete HTTP response object.
    """

    return connection.get(endpoint='/api/projects', headers={'X-MSTR-ProjectID': None})


@ErrorHandler(err_msg="Error creating a new project.")
def create_project(
    connection: 'Connection',
    name: str,
    description: str | None = None,
    async_request: bool = False,
    error_msg: str | None = None,
) -> Response:
    """Create a new project, either synchronously or asynchronously.

    Args:
        connection (Connection): Strategy REST API connection object
        name (string): Name of the new project
        description (string, optional): Description of the new project
        async_request (bool, optional): Whether to create the project
            asynchronously (do not wait for creation, just request it).
            Defaults to False.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    body = {'name': name, 'description': description}

    headers = {'X-MSTR-ProjectID': None}

    if async_request:
        headers['Prefer'] = 'respond-async'

    return connection.post(
        endpoint='/api/v2/projects',
        headers=headers,
        json=body,
    )


@ErrorHandler(err_msg='Error setting project as Platform Analytics project.')
def set_project_platform_analytics(
    connection: 'Connection',
    project_id: str,
    platform_analytics_type: Literal['global', 'tenant'],
    error_msg: str | None = None,
) -> Response:
    """Set an existing project as a Platform Analytics project.

    Args:
        connection (Connection): Strategy REST API connection object
        project_id (string): Project ID
        platform_analytics_type (Literal['global', 'tenant']): Type of the
            Platform Analytics project.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint='/api/v2/projects/setPlatformAnalytics',
        params={
            'projectId': project_id,
            'platformAnalyticsType': platform_analytics_type,
        },
        headers={'X-MSTR-ProjectID': None},
    )


@ErrorHandler(err_msg="Error getting project import quota for project with ID {id}")
def get_project_import_quota(
    connection: 'Connection', id: str, error_msg: str | None = None
) -> Response:
    """Get the amount of space, in MB, that can be used for the Data Import
    function for a specific project. This is the default value applied to all
    users.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project id string
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(endpoint=f'/api/projects/{id}/quotas')


@ErrorHandler(err_msg="Error setting import quota for project with ID {id}")
def set_project_import_quota(
    connection: 'Connection', id: str, body: dict, error_msg: str | None = None
) -> Response:
    """Set the amount of space, in MB, that can be used for the Data Import
    function for a specific project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project id string
        body (dict): JSON-formatted definition of the dataset. Generated by
            `utils.formjson()`.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.put(
        endpoint=f'/api/projects/{id}/quotas',
        headers={'X-MSTR-ProjectID': None},
        json=body,
    )


@ErrorHandler(
    err_msg="Error setting user {user_id} import quota for project with ID {id}"
)
def set_user_import_quota(
    connection: 'Connection',
    id: str,
    user_id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Set the amount of space, in MB, that can be used for the Data Import
    function for a specific user. The value provided is rounded to an integer.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project id string
        user_id (string): User ID string
        body (dict): JSON-formatted definition of the dataset. Generated by
            `utils.formjson()`.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.put(
        endpoint=f'/api/projects/{id}/users/{user_id}/quotas',
        headers={'X-MSTR-ProjectID': None},
        json=body,
    )


@ErrorHandler(err_msg="Error getting user import quota for project with ID {id}")
def get_user_import_quota(
    connection: 'Connection',
    id: str,
    user_id: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Get a list of users for whom Data Import quotas have been set and their
    quotas.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project id string
        user_id (string, optional): User id string
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/projects/{id}/users/quotas',
        headers={'X-MSTR-ProjectID': None},
        params={'user_id': user_id},
    )


@ErrorHandler(err_msg="Error fetching project {id} settings configuration.")
def get_project_settings_config(
    connection: 'Connection', id: str, error_msg: str | None = None
) -> Response:
    """Get project settings configurations.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/v2/projects/{id}/settings/config',
        headers={'X-MSTR-ProjectID': None},
    )


@ErrorHandler(err_msg="Error getting project settings for project with ID {id}")
def get_project_settings(
    connection: 'Connection',
    id: str,
    error_msg: str | None = None,
    whitelist: list | None = None,
) -> Response:
    """Get project settings.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project id string
        error_msg (string, optional): Custom Error Message for Error Handling
        whitelist(list, optional): list of tuples of I-Server Error and
            HTTP errors codes respectively, which will not be handled
            i.e. whitelist = [('ERR001', 500),('ERR004', 404)]

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/v2/projects/{id}/settings',
        headers={'X-MSTR-ProjectID': None},
    )


@ErrorHandler(err_msg="Error setting project settings for project with ID {id}")
def set_project_settings(
    connection: 'Connection', id: str, body: dict, error_msg: str | None = None
) -> Response:
    """Set new project settings.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string, optional): Project id string
        body (dict): body of the request
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.put(
        endpoint=f'/api/v2/projects/{id}/settings',
        headers={'X-MSTR-ProjectID': None},
        json=body,
    )


@ErrorHandler(err_msg="Error updating project settings for project with ID {id}")
def update_project_settings(
    connection: 'Connection', id: str, body: dict, error_msg: str | None = None
) -> Response:
    """Update project settings.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project id string
        body (dict): body of the request
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint=f'/api/v2/projects/{id}/settings',
        headers={'X-MSTR-ProjectID': None},
        json=body,
    )


@ErrorHandler(err_msg="Error getting engine setting for project with ID {id}")
def get_engine_settings(
    connection: 'Connection', id: str, error_msg: str | None = None
) -> Response:
    """Get available and current engine settings for a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project id string
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/projects/{id}/settings/engine',
        headers={'X-MSTR-ProjectID': None},
    )


@ErrorHandler(err_msg="Error getting project startup settings.")
def get_projects_on_startup(
    connection: 'Connection',
    error_msg: str | None = None,
    whitelist: list | None = None,
) -> Response:
    """Get a list of projects along with the nodes on which they would be
    available when the iServer starts up.

    Args:
        connection (Connection): Strategy REST API connection object
        error_msg (string, optional): Custom Error Message for Error Handling
        whitelist(list, optional): list of tuples of I-Server Error and
            HTTP errors codes respectively, which will not be handled
            i.e. whitelist = [('ERR001', 500),('ERR004', 404)]

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint='/api/projects/settings/onStartup',
        headers={'X-MSTR-ProjectID': None},
    )


@ErrorHandler(err_msg="Error updating project startup settings.")
def update_projects_on_startup(
    connection: 'Connection',
    body: dict,
    error_msg: str | None = None,
    whitelist: list | None = None,
) -> Response:
    """Update status of projects on iServer nodes at start up. You provide
    the request body as of list of replace operations to be performed on the
    value of array of nodes with the path URI containing the corresponding
    project id that needs to be updated.

    Args:
        connection (Connection): Strategy REST API connection object
        body (dict): JSON-formatted data used to update project startup settings
            {
            "operationList": [
                {
                    "op": "replace",
                    "path": "/projects/B7CA92F04B9FAE8D941C3E9B7E0CD754/nodes",
                    "value": ["env-183260laio2use1"],
                }
            ]
            }
        error_msg (string, optional): Custom Error Message for Error Handling
        whitelist(list, optional): list of tuples of I-Server Error and
            HTTP errors codes respectively, which will not be handled
            i.e. whitelist = [('ERR001', 500),('ERR004', 404)]

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint='/api/projects/settings/onStartup',
        headers={'X-MSTR-ProjectID': None},
        json=body,
    )


@ErrorHandler(err_msg="Error getting VLDB settings for project with ID {id}")
def get_vldb_settings(
    connection: 'Connection', id: str, error_msg: str | None = None
) -> Response:
    """Get advanced VLDB settings for a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/model/projects/{id}?showAdvancedProperties=true',
        headers={'X-MSTR-ProjectID': id},
    )


@ErrorHandler(err_msg="Error updating VLDB settings for project with ID {id}")
def update_vldb_settings(
    connection: 'Connection', id: str, body: dict, error_msg: str | None = None
) -> Response:
    """Update metadata of advanced VLDB settings for a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        body (dict): JSON-formatted data used to update VLDB settings
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    with changeset_manager(connection, project_id=id) as changeset_id:
        return connection.put(
            endpoint=f'/api/model/projects/{id}',
            headers={'X-MSTR-MS-Changeset': changeset_id},
            json=body,
        )


@ErrorHandler(
    err_msg="Error getting metadata of VLDB settings for project with ID {id}"
)
def get_applicable_vldb_settings(
    connection: 'Connection', id: str, error_msg: str | None = None
) -> Response:
    """Get metadata of advanced VLDB settings for a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/model/projects/{id}/applicableAdvancedProperties',
        headers={'X-MSTR-ProjectID': id},
    )


@ErrorHandler(err_msg="Error deleting project with ID {id}")
def delete_project(
    connection: 'Connection',
    id: str,
    delete_sessions: bool | None = None,
    error_msg: str | None = None,
    journal_comment: str | None = None,
) -> Response:
    """Delete a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        error_msg (string, optional): Custom Error Message for Error Handling
        journal_comment (str, optional): Comment that will be added to the
            project's change journal entry.

    Returns:
        Complete HTTP response object.
    """
    params = None

    if delete_sessions:
        params = {"deleteSessions": True}

    params = add_comment_to_dict(params, journal_comment)
    return connection.delete(endpoint=f'/api/projects/{id}', params=params)


@ErrorHandler(err_msg="Error getting languages for project with ID {id}")
def get_project_languages(
    connection: 'Connection',
    id: str,
    fields: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Get languages for a specified project

    Args:
        connection (Connection): Strategy connection object returned by
            `connection.Connection()`
        id (string): Project ID
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/projects/{id}/languages',
        params={'fields': fields},
    )


@ErrorHandler(err_msg="Error updating languages for project with ID {id}")
def update_project_languages(
    connection: 'Connection',
    id: str,
    body: dict,
    fields: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Update project language configurations.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        body (dict): JSON-formatted data used to update Project Languages
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint=f'/api/projects/{id}/languages',
        json=body,
        params={'fields': fields},
    )


@ErrorHandler(err_msg="Error getting project lock status for project with ID {id}")
def get_project_lock(
    connection: 'Connection',
    id: str,
    fields: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Get the lock status of a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/projects/{id}/lock', params={'fields': fields}
    )


@ErrorHandler(err_msg="Error updating project lock status for project with ID {id}")
def update_project_lock(
    connection: 'Connection', id: str, body: dict, error_msg: str | None = None
) -> Response:
    """Update the lock status of a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        body (dict): JSON-formatted data used to update Project Lock
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.put(endpoint=f'/api/projects/{id}/lock', json=body)


@ErrorHandler(err_msg="Error unlocking project lock for project with ID {id}")
def delete_project_lock(
    connection: 'Connection',
    id: str,
    lock_type: str,
    force: bool = False,
    lock_id: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Unlock a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        lock_type (str): The type of the lock to unlock
        force (bool, optional): Whether to force unlock the lock
        lock_id (str, optional): The id of the lock to unlock when
            not force unlock
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.delete(
        endpoint=f'/api/projects/{id}/lock',
        params={'lockType': lock_type, 'force': force, 'lockId': lock_id},
    )


@ErrorHandler(err_msg="Error getting status message for project with ID {id}")
def get_project_status_message(
    connection: 'Connection', id: str, error_msg: str | None = None
) -> Response:
    """Get the status message configuration of a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(endpoint=f'/api/projects/{id}/statusMessage')


@ErrorHandler(err_msg="Error updating status message for project with ID {id}")
def update_project_status_message(
    connection: 'Connection', id: str, body: dict, error_msg: str | None = None
) -> Response:
    """Update the status message configuration of a project. Only the fields
    provided in the body are modified.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        body (dict): JSON-formatted data used to update the status message
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(endpoint=f'/api/projects/{id}/statusMessage', json=body)


@ErrorHandler(err_msg="Error updating project with ID {id}")
def update_project(
    connection: 'Connection',
    id: str,
    body: dict,
    fields: str | None = None,
) -> 'Response':
    """Update a project.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        body (dict): JSON-formatted data used to update Project
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint=f'/api/projects/{id}',
        json=body,
        headers={
            'Content-Type': 'application/json-patch+json',
        },
        params={'fields': fields},
    )


# region Duplications


@ErrorHandler(err_msg="Error getting project duplications")
def get_project_duplications(
    connection: 'Connection',
    offset: int = 0,
    limit: int = 100,
    error_msg: str | None = None,
) -> Response:
    """Get project duplications.

    Args:
        connection (Connection): Strategy REST API connection object
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object. 200 on success.
    """
    return connection.get(
        endpoint='/api/projectDuplications', params={'offset': offset, 'limit': limit}
    )


@ErrorHandler(err_msg="Error triggering a new project duplication")
def trigger_project_duplication(
    connection: 'Connection',
    id: str,
    body: dict,
    prefer: str = 'respond-async',
    error_msg: str | None = None,
) -> Response:
    """Trigger a new project duplication.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project ID
        body (dict): Dictionary containing the project duplication settings
        prefer (str, optional): The preferred response mode. Defaults to
            'respond-async'
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object. 201 on success.
    """
    return connection.post(
        endpoint='/api/projectDuplications',
        json=body,
        headers={'X-MSTR-ProjectID': id, 'Prefer': prefer},
    )


@ErrorHandler(err_msg="Error getting project duplication with ID {id}")
def get_project_duplication(
    connection: 'Connection',
    id: str,
    error_msg: str | None = None,
) -> Response:
    """Get a specific project duplication.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project duplication ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object. 200 on success.
    """
    return connection.get(endpoint=f'/api/projectDuplications/{id}')


@ErrorHandler(err_msg="Error cancelling project duplication with ID: {id}")
def cancel_project_duplication(
    connection: 'Connection',
    id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Cancel a specific project duplication.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project duplication ID
        body (dict): Dictionary containing status update properties
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        HTTP response object. 204 on success.
    """
    return connection.put(endpoint=f'/api/projectDuplications/{id}/status', json=body)


@ErrorHandler(err_msg='Error getting project duplication compatibility info')
def get_project_duplication_compatibility(
    connection: 'Connection',
    fields: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Get project duplication compatibility versions.

    Args:
        connection (Connection): Strategy REST API connection object
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object. 200 on success.
    """
    return connection.get(
        endpoint='/api/projectDuplications/versions',
        params={'fields': fields},
    )


@ErrorHandler(err_msg='Error validating project duplication compatibility')
def validate_project_duplication_compatibility(
    connection: 'Connection',
    body: dict,
    fields: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Validate project duplication compatibility versions between source and
    target environments.

    Args:
        connection (Connection): Strategy REST API connection object
        body (dict): Dictionary containing the project duplication compatibility
            info acquired from GET '/api/projectDuplications/validations'
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object. 200 on success.
    """
    return connection.post(
        endpoint='/api/projectDuplications/validations',
        json=body,
        params={'fields': fields},
    )


@ErrorHandler(err_msg='Error triggering project restoration on target environment')
def trigger_project_restoration_on_target_env(
    connection: 'Connection',
    package: bytes,
    metadata: dict,
    prefer: str = 'respond-async',
    fields: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Trigger project restoration from backup package on target environment.

    Args:
        connection (Connection): Strategy REST API connection object
        package (bytes): Binary content of the project duplication package
        metadata (dict): Dictionary containing the project duplication metadata
        prefer (str, optional): The preferred response mode. Defaults to
            'respond-async'
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object. 201 on success.
    """
    files = {
        'file': ('package.projdup', package, 'application/octet-stream'),
    }
    data = {'metadata': json.dumps(metadata)}

    return connection.post(
        endpoint='/api/projectDuplications/restoration',
        files=files,
        data=data,
        headers={'Prefer': prefer},
        params={'fields': fields},
    )


@ErrorHandler(err_msg='Error triggering project duplication on target environment')
def trigger_project_duplication_on_target_env(
    connection: 'Connection',
    id: str,
    body: dict,
    prefer: str = 'respond-async',
    fields: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Trigger a new project duplication from target environment.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project duplication ID
        body (dict): Dictionary containing the project duplication settings.
        prefer (str, optional): The preferred response mode. Defaults to
            'respond-async'
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object. 201 on success.
    """
    return connection.put(
        endpoint=f'/api/projectDuplications/{id}',
        json=body,
        headers={'Prefer': prefer},
        params={'fields': fields},
    )


def get_project_duplication_package(
    connection: 'Connection',
    id: str,
    fields: str | None = None,
    error_msg: str | None = None,
) -> Response:
    """Get project duplication package binary file.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project duplication ID
        fields (string, optional): A whitelist of top-level fields separated by
            commas. Allow the client to selectively retrieve fields in the
            response.
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object. 200 on success.
    """
    res = connection.get(
        endpoint=f'/api/projectDuplications/{id}/backup', params={'fields': fields}
    )
    if not res.ok:
        response_handler(res, f'Failed to get project duplication package with ID {id}')
    return res


@ErrorHandler(err_msg='Error deleting project duplication with ID {id}')
def delete_project_duplication(
    connection: 'Connection',
    id: str,
    error_msg: str | None = None,
) -> Response:
    """Delete a specific project duplication.

    Args:
        connection (Connection): Strategy REST API connection object
        id (string): Project duplication ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        HTTP response object. 200 on success.
    """
    return connection.delete(endpoint=f'/api/projectDuplications/{id}')


# endregion


# region Web Prefs


@ErrorHandler(err_msg="Error getting web preferences for the current user.")
def get_web_preferences_current_user(
    connection: 'Connection',
    error_msg: str | None = None,
) -> Response:
    """List web preferences for the current user.

    Args:
        connection (Connection): Strategy REST API connection object
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(endpoint='/api/preferences/webpreferences/currentuser')


@ErrorHandler(err_msg="Error setting web preferences for the current user.")
def set_web_preferences_current_user(
    connection: 'Connection',
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Set or reset web preferences for the current user.

    Args:
        connection (Connection): Strategy REST API connection object
        body (dict): JSON-formatted web preferences data, e.g.
            ``{"items": [{"name": "...", "value": "..."}]}``
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint='/api/preferences/webpreferences/currentuser',
        json=body,
    )


@ErrorHandler(
    err_msg="Error getting web preferences for the current user "
    "and project with ID {project_id}."
)
def get_web_preferences_current_user_per_project(
    connection: 'Connection',
    project_id: str,
    error_msg: str | None = None,
) -> Response:
    """List web preferences for the current user and a given project.

    Args:
        connection (Connection): Strategy REST API connection object
        project_id (string): Project ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/preferences/webpreferences/currentuser/project/{project_id}'
    )


@ErrorHandler(
    err_msg="Error setting web preferences for the current user "
    "and project with ID {project_id}."
)
def set_web_preferences_current_user_per_project(
    connection: 'Connection',
    project_id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Set or reset web preferences for the current user and a given project.

    Args:
        connection (Connection): Strategy REST API connection object
        project_id (string): Project ID
        body (dict): JSON-formatted web preferences data, e.g.
            ``{"items": [{"name": "...", "value": "..."}]}``
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint=f'/api/preferences/webpreferences/currentuser/project/{project_id}',
        json=body,
    )


@ErrorHandler(err_msg="Error getting web preferences for user with ID {user_id}.")
def get_web_preferences_user(
    connection: 'Connection',
    user_id: str,
    error_msg: str | None = None,
) -> Response:
    """List web preferences for a given user or user group.

    Args:
        connection (Connection): Strategy REST API connection object
        user_id (string): User or user group ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(endpoint=f'/api/preferences/webpreferences/user/{user_id}')


@ErrorHandler(err_msg="Error setting web preferences for user with ID {user_id}.")
def set_web_preferences_user(
    connection: 'Connection',
    user_id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Set or reset web preferences for a given user or user group.

    Args:
        connection (Connection): Strategy REST API connection object
        user_id (string): User or user group ID
        body (dict): JSON-formatted web preferences data, e.g.
            ``{"items": [{"name": "...", "value": "..."}]}``
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint=f'/api/preferences/webpreferences/user/{user_id}',
        json=body,
    )


@ErrorHandler(
    err_msg="Error getting web preferences for user with ID {user_id} "
    "and project with ID {project_id}."
)
def get_web_preferences_user_project(
    connection: 'Connection',
    user_id: str,
    project_id: str,
    error_msg: str | None = None,
) -> Response:
    """List web preferences for a given user or user group and project.

    Args:
        connection (Connection): Strategy REST API connection object
        user_id (string): User or user group ID
        project_id (string): Project ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/preferences/webpreferences/user/{user_id}/project/{project_id}'
    )


@ErrorHandler(
    err_msg="Error setting web preferences for user with ID {user_id} "
    "and project with ID {project_id}."
)
def set_web_preferences_user_project(
    connection: 'Connection',
    user_id: str,
    project_id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Set or reset web preferences for a given user or user group and project.

    Args:
        connection (Connection): Strategy REST API connection object
        user_id (string): User or user group ID
        project_id (string): Project ID
        body (dict): JSON-formatted web preferences data, e.g.
            ``{"items": [{"name": "...", "value": "..."}]}``
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint=f'/api/preferences/webpreferences/user/{user_id}/project/{project_id}',
        json=body,
    )


@ErrorHandler(err_msg="Error getting web preferences for project with ID {project_id}.")
def get_web_preferences_project(
    connection: 'Connection',
    project_id: str,
    error_msg: str | None = None,
) -> Response:
    """List web preferences for all users in a given project.

    Args:
        connection (Connection): Strategy REST API connection object
        project_id (string): Project ID
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.get(
        endpoint=f'/api/preferences/webpreferences/project/{project_id}'
    )


@ErrorHandler(err_msg="Error setting web preferences for project with ID {project_id}.")
def set_web_preferences_project(
    connection: 'Connection',
    project_id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Set or reset web preferences for all users in a given project.

    Args:
        connection (Connection): Strategy REST API connection object
        project_id (string): Project ID
        body (dict): JSON-formatted web preferences data, e.g.
            ``{"items": [{"name": "...", "value": "..."}]}``
        error_msg (string, optional): Custom Error Message for Error Handling

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint=f'/api/preferences/webpreferences/project/{project_id}',
        json=body,
    )


@ErrorHandler(
    err_msg="Error getting schedule preferences for project with ID {project_id}."
)
def get_project_schedule_preferences(
    connection: 'Connection',
    project_id: str,
    error_msg: str | None = None,
) -> Response:
    """Get schedules allowed for a project.

    An empty ``schedules`` list in the response means that schedules are not
    restricted for the project.

    Args:
        connection (Connection): Strategy REST API connection object.
        project_id (str): Project ID.
        error_msg (str, optional): Custom error message for error handling.

    Returns:
        Complete HTTP response object.
    """
    return connection.get(endpoint=f'/api/preferences/project/{project_id}/schedules')


@ErrorHandler(
    err_msg="Error setting schedule preferences for project with ID {project_id}."
)
def set_project_schedule_preferences(
    connection: 'Connection',
    project_id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Set schedules allowed for a project.

    Args:
        connection (Connection): Strategy REST API connection object.
        project_id (str): Project ID.
        body (dict): JSON-formatted schedule preferences data.
        error_msg (str, optional): Custom error message for error handling.

    Returns:
        Complete HTTP response object.
    """
    return connection.put(
        endpoint=f'/api/preferences/project/{project_id}/schedules',
        json=body,
    )


@ErrorHandler(
    err_msg="Error updating schedule preferences for project with ID {project_id}."
)
def update_project_schedule_preferences(
    connection: 'Connection',
    project_id: str,
    body: dict,
    error_msg: str | None = None,
) -> Response:
    """Add schedules to or remove schedules from a project's allowlist.

    Args:
        connection (Connection): Strategy REST API connection object.
        project_id (str): Project ID.
        body (dict): JSON-formatted patch operations.
        error_msg (str, optional): Custom error message for error handling.

    Returns:
        Complete HTTP response object.
    """
    return connection.patch(
        endpoint=f'/api/preferences/project/{project_id}/schedules',
        json=body,
    )


# endregion
