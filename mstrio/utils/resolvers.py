import typing as t

from mstrio import config
from mstrio.api import projects as projects_api
from mstrio.helpers import IServerError

if t.TYPE_CHECKING:
    from mstrio.connection import Connection
    from mstrio.object_management.folder import Folder
    from mstrio.object_management.object import Object
    from mstrio.server.documentation import Documentation, DocumentationDefinition
    from mstrio.server.environment import Environment
    from mstrio.server.project import Project
    from mstrio.server.tenant import Tenant
    from mstrio.utils.entity import EntityBase

    T = t.TypeVar('T', bound=EntityBase)


# --- PARAMETERS Resolvers ---
def _get_id_from_params_set(
    object: 'T | str | None',
    object_id: str | None,
    object_prop: str | None,
    object_class: 'type[T]',
    object_listing_method: (
        't.Callable[[], list[T | dict]] | t.Generator[T | dict, None, None]'
    ),
    fallback_value: str | None = None,
    property_name: str = 'name',
) -> str | None:
    """
    Utility function to get an object's ID from a set of parameters.

    Should be used inside a method that has a set of parameters that can hold
    the object's ID, but only one of those is required to be passed.

    Example:
        >>> # Method signature
        >>> def some_method(
        >>>     self,
        >>>     conn: Connection,
        >>>     project: Project | None = None,
        >>>     project_id: str | None = None,
        >>>     project_name: str | None = None,
        >>>     ...
        >>> ): ...
        >>>
        >>> # Method body
        >>> project_id = get_id_from_params_set(
        >>>     project,
        >>>     project_id,
        >>>     project_name,
        >>>     Project,
        >>>     lambda: list_projects(conn),
        >>>     fallback_value=conn.project_id,
        >>> )
        >>> ...

    Note:
        If an `object_listing_method` is provided as generator, it will accept
        first valid object as the one to return.

    Args:
        object: An instance of the `object_class` or its ID or name.
        object_id: ID of the object.
        object_prop: `property_name` of the object.
        object_class: The class of the object.
        object_listing_method: A method that returns a list of all objects of
            the given type OR a Generator of them.
        fallback_value: A value to return if none of the parameters are set.
        property_name: The name of the property to use for matching.

    Returns:
        The ID of the object if found, otherwise the `fallback_value`.
    """

    if object is not None:
        if isinstance(object, object_class):
            return object.id
        return _get_id_from_params_set(
            object=None,
            object_id=object,  # assume ID was provided as `object`
            object_prop=None,
            object_class=object_class,
            object_listing_method=object_listing_method,
            fallback_value=fallback_value,
            property_name=property_name,
        )
    if object_id is not None:
        from mstrio.utils.helper import is_valid_str_id

        if is_valid_str_id(object_id):
            return object_id
        return _get_id_from_params_set(
            object=None,
            object_id=None,
            object_prop=object_id,  # assume `object_prop` was provided as `object_id`
            object_class=object_class,
            object_listing_method=object_listing_method,
            fallback_value=fallback_value,
            property_name=property_name,
        )
    if object_prop is not None:
        if property_name == 'name':
            assert object_prop, "Property 'name' cannot be empty."

        items = object_listing_method()

        assert isinstance(items, (list, tuple, t.Generator)), (
            f"Expected listing method to return a list, tuple or Generator, "
            f"but found: {type(items).__name__}"
        )

        def get_prop_val(itm):
            if isinstance(itm, object_class):
                return getattr(itm, property_name, None)
            return itm.get(property_name)

        if not isinstance(items, t.Generator):
            item_types = {type(obj).__name__ for obj in items}
            assert all(isinstance(obj, (object_class, dict)) for obj in items), (
                f"Expected all objects to be of type {object_class.__name__} "
                "or pure dicts, but found types are: "
                f"{item_types}"
            )

            valid_objects = [obj for obj in items if get_prop_val(obj) == object_prop]
        else:
            try:
                valid_objects = next(  # first find the first valid item...
                    (obj for obj in items if get_prop_val(obj) == object_prop),
                    None,
                )
            except (KeyError, ValueError) as err:
                raise AssertionError(
                    f"Expected all objects to be of type {object_class.__name__} "
                    "or pure dicts, but found at least one invalid one."
                ) from err

            # ... then convert to list
            valid_objects = [valid_objects] if valid_objects else []

        assert len(valid_objects) == 1, (
            f"Could not uniquely identify the {object_class.__name__} "
            f"by it's {property_name} '{object_prop}'. "
            f"Found {len(valid_objects)} items. "
            f"Please provide a {object_class.__name__} class instance "
            "or ID instead."
        )

        itm = valid_objects[0]
        return itm.id if isinstance(itm, object_class) else itm.get('id')

    return fallback_value


def get_project_id_from_params_set(
    conn: 'Connection | None',
    project: 'Project | str | None' = None,
    project_id: str | None = None,
    project_name: str | None = None,
    assert_id_exists: bool = True,
    no_fallback_from_connection: bool = False,
) -> str | None:
    """
    Utility function to get a project's ID from a set of parameters.

    Should be used inside a method that has a set of parameters that can hold
    the project's ID, but only one of those is required to be passed.

    Args:
        conn: A Strategy connection object.
        project: An instance of the `Project` class or its ID or name.
        project_id: ID of the project.
        project_name: Name of the project.
        assert_id_exists: If `False`, return `None` if no project is found.
            If `True`, raises an `AssertionError` if no project is found.
        no_fallback_from_connection: If `True`, the function will return `None`
            instead of the connection's default project ID if no project is
            found.

    Returns:
        The ID of the project if found, otherwise the connection's default
        project ID, unless `no_fallback_from_connection` is True.
    """

    from mstrio.server.project import Project

    try:
        ret = _get_id_from_params_set(
            project,
            project_id,
            project_name,
            Project,
            lambda: projects_api.get_projects(conn).json() if conn else [],
            fallback_value=(
                conn.project_id if not no_fallback_from_connection and conn else None
            ),
        )
    except AssertionError as err:
        raise ValueError(err) from err

    if assert_id_exists and not ret:
        from mstrio.utils.helper import exception_handler

        msg = (
            "Could not determine the project ID. Please provide a Project "
            "class instance or ID directly or check read privileges."
        )
        exception_handler(msg, exception_type=ValueError)

    return ret


# FYI: Copy-pastable parts for project-related parameters:
"""
[params to the method]
        project: 'Project | str | None' = None,
        project_id: str | None = None,
        project_name: str | None = None,

[DOCSTRING for "Args" part]
        project (Project | str, optional): Project object or ID or name
            specifying the project. May be used instead of `project_id` or
            `project_name`.
        project_id (str, optional): Project ID
        project_name (str, optional): Project name

[implementation of usual use]
        proj_id = get_project_id_from_params_set(
            connection,
            project,
            project_id,
            project_name,
        )
"""


FolderPathType: t.TypeAlias = tuple[str, ...] | list[str] | str


def get_folder_id_from_params_set(
    conn: 'Connection',
    project: 'Project | str | None' = None,
    folder: 'Folder | str | FolderPathType | None' = None,
    folder_id: str | None = None,
    folder_name: str | None = None,
    folder_path: FolderPathType | None = None,
    assert_id_exists: bool = True,
) -> str | None:
    """
    Utility function to get a folder's ID from a set of parameters.

    Should be used inside a method that has a set of parameters that can hold
    the folder's ID, but only one of those is required to be passed.

    Args:
        conn: A Strategy connection object.
        project: An instance of the `Project` class or its ID or name where the
            search for folders need to happen if some search is required.
        folder: An instance of the `Folder` class or its ID, name or path (in
            all supported forms).
        folder_id: ID of the folder as string.
        folder_name: Name of the folder as string.
        folder_path: Path of the folder, either as string separated with "/" or
            as a list or tuple of strings representing folders in path's names.
        assert_id_exists: If `False`, return `None` if no folder is found.
            If `True`, raises an `AssertionError` if no folder is found.

    Returns:
        The ID of the folder if found, otherwise `None`.

    Raises:
        ValueError: If no folder is found and `assert_id_exists` is `True`.
    """

    # method's logical resolution order (done due to implementation ease):
    # - PATH, first via `folder` then `folder_path`
    # - `folder`
    # - `folder_id`
    # - `folder_name`

    from mstrio.connection import Connection
    from mstrio.object_management.folder import (
        Folder,
        get_folder_id_from_path,
        list_folders,
    )

    assert isinstance(conn, Connection), (
        "Connection object is required for the method to find the Folder id."
    )

    def apply_not_found_but_expected_flow():
        from mstrio.utils.helper import exception_handler

        FINAL_ERR_MSG = (
            "Could not determine the folder ID. Please provide a Folder class "
            "instance or ID directly or check read privileges."
        )

        exception_handler(FINAL_ERR_MSG, exception_type=ValueError)

    path = folder_path

    if (isinstance(folder, str) and "/" in folder) or (
        isinstance(folder, (tuple, list))
    ):
        path = folder

    if path is not None:
        with conn.temporary_project_change(project=project):
            ret = None
            try:
                ret = get_folder_id_from_path(conn, path)
            except ValueError as err:
                if "Couldn't find folder with given name" in str(err):
                    if not assert_id_exists:
                        return None
                else:
                    raise err

            if assert_id_exists and not ret:
                apply_not_found_but_expected_flow()

            return ret

    # PATH logic flow is done at this point, we assume we have
    # class, id or name here
    try:

        def listing_gen():
            root_folders = list_folders(
                conn, project=project, to_dictionary=False, include_subfolders=False
            )
            yield from Folder.traverse_folders(root_folders)

        ret = _get_id_from_params_set(
            folder,
            folder_id,
            folder_name,
            Folder,
            listing_gen,
        )
    except AssertionError as err:
        raise ValueError(err) from err

    if assert_id_exists:
        if not ret:
            apply_not_found_but_expected_flow()
        else:
            with (
                config.temp_verbose_disable(),
                conn.temporary_project_change(project or conn.project_id),
            ):
                try:
                    Folder(conn, id=ret)
                except IServerError:
                    apply_not_found_but_expected_flow()

    return ret


# FYI: Copy-pastable parts for folder-related parameters:
"""
[params to the method]
    folder: 'Folder | str | FolderPathType | None' = None,
    folder_id: str | None = None,
    folder_name: str | None = None,
    folder_path: FolderPathType | None = None,

    destination_folder: 'Folder | str | FolderPathType | None' = None,
    destination_folder_path: FolderPathType | None = None,

[DOCSTRING for "Args" part]
        folder (Folder | str | FolderPathType, optional): Folder object or ID or
            name or path specifying the folder. See `folder_id`, `folder_name`
            or `folder_path` for more info.
        folder_id (str, optional): ID of a folder as string.
        folder_name (str, optional): Name of a folder as string.
        folder_path (FolderPathType, optional): Path of the folder. It can
            be a string with "/" as path separator
            (e.g. "folder/subfolder1/subfolder2") or a tuple or list of path
            parts (e.g. `("folder", "subfolder1", "subfolder2")`).

            The path has to be provided in the following format:
                if it's inside of a project, start with a Project Name:
                    `/MicroStrategy Tutorial/Public Objects/Metrics`
                if it's a root folder, start with `CASTOR_SERVER_CONFIGURATION`:
                    `/CASTOR_SERVER_CONFIGURATION/Users`


            destination_folder (Folder | str | FolderPathType, optional): Folder
                object or ID or name or path specifying the folder where to
                create object. See `destination_folder_path` for more info about
                path type.
            destination_folder_path (FolderPathType, optional): Path of the
                folder. It can be a string with "/" as path separator
                (e.g. "folder/subfolder1/subfolder2") or a tuple or list of path
                parts (e.g. `("folder", "subfolder1", "subfolder2")`).

                The path has to be provided in the following format:
                    `/MicroStrategy Tutorial/Public Objects/Metrics`


[implementation of usual use]
    fold_id = get_folder_id_from_params_set(
        connection,
        proj_id,
        folder,
        folder_id,
        folder_name,
        folder_path,
        assert_id_exists=False,
    )

        dest_id = get_folder_id_from_params_set(
            connection,
            connection.project_id,
            folder=destination_folder,
            folder_path=destination_folder_path,
        )

  [OR full_search params]
        root=folder,
        root_id=folder_id,
        root_name=folder_name,
        root_path=folder_path,
"""


def get_drill_map_id_from_params_set(
    conn: 'Connection',
    drill_map: 'Object | str | None' = None,
    drill_map_id: str | None = None,
    drill_map_name: str | None = None,
) -> str | None:
    from mstrio.modeling.custom_group import CustomGroup
    from mstrio.object_management.object import Object

    return _get_id_from_params_set(
        drill_map,
        drill_map_id,
        drill_map_name,
        Object,
        lambda: CustomGroup._list_drill_maps(conn),
    )


# FYI: Copy-pastable parts for drill map-related parameters:
"""
[DOCSTRING for "Args" part]
            drill_map (Object | str, optional): Object or ID or name specifying
                the drill map. May be used instead of `drill_map_id` or
                `drill_map_name`.
            drill_map_id (str, optional): ID of a drill map.
            drill_map_name (str, optional): Name of a drill map.

[implementation of usual use]
        drill_map_id = get_drill_map_id_from_params_set(
            connection,
            drill_map=drill_map,
            drill_map_id=drill_map_id,
            drill_map_name=drill_map_name,
        )
"""


def get_tenant_id_from_params_set(
    conn: 'Connection',
    tenant: 'Tenant | str | None' = None,
    tenant_id: str | None = None,
    tenant_name: str | None = None,
    assert_id_exists: bool = True,
) -> str | None:
    """Utility function to get a tenant's ID from a set of parameters.

    Should be used inside a method that has a set of parameters that can hold
    the tenant's ID, but only one of those is required to be passed.

    Args:
        conn: A Strategy connection object.
        tenant: An instance of the `Tenant` class or its ID or name.
        tenant_id: ID of the tenant.
        tenant_name: Name of the tenant.
        assert_id_exists: If `False`, return `None` if no tenant is found.
            If `True`, raises a `ValueError` if no tenant is found.

    Returns:
        The ID of the tenant if found, otherwise None.
    """
    from mstrio.server.tenant import Tenant, list_tenants

    try:
        ret = _get_id_from_params_set(
            tenant,
            tenant_id,
            tenant_name,
            Tenant,
            lambda: list_tenants(conn, to_dictionary=True),
            fallback_value=None,
        )
    except AssertionError as err:
        raise ValueError(err) from err

    if assert_id_exists and not ret:
        from mstrio.utils.helper import exception_handler

        msg = (
            "Could not determine the tenant ID. Please provide a Tenant "
            "class instance or tenant ID. "
            "If this persists, it may mean that the tenant does not exist "
            "or has been deleted."
        )
        exception_handler(msg, exception_type=ValueError)

    return ret


# FYI: Copy-pastable parts for tenant-related parameters:
"""
[implementation of usual use]
    final_tenant_id = get_tenant_id_from_params_set(
        connection,
        tenant,
        tenant_id,
        tenant_name,
    )
"""


def get_documentation_id_from_params_set(
    conn: 'Connection',
    documentation: 'Documentation | str | None' = None,
    documentation_id: str | None = None,
    documentation_name: str | None = None,
) -> str | None:
    """Utility function to get a Documentation job ID from a set of parameters.

    Should be used inside a method that has a set of parameters that can hold
    the documentation ID, but only one of those is required to be passed.

    Args:
        conn: A Strategy connection object.
        documentation: An instance of the `Documentation` class or its ID or
            name.
        documentation_id: ID of the documentation job.
        documentation_name: Name of the documentation job.

    Returns:
        The ID of the documentation job if found, otherwise None.
    """
    from mstrio.server.documentation import Documentation, list_documentations

    try:
        return _get_id_from_params_set(
            documentation,
            documentation_id,
            documentation_name,
            Documentation,
            lambda: list_documentations(conn, to_dictionary=True),
            fallback_value=None,
        )
    except AssertionError as err:
        raise ValueError(err) from err


# FYI: Copy-pastable parts for documentation-related parameters:
"""
[params to the method]
        documentation: 'Documentation | str | None' = None,
        documentation_id: str | None = None,
        documentation_name: str | None = None,

[DOCSTRING for "Args" part]
        documentation (Documentation | str, optional): Documentation object or
            ID or name. May be used instead of `documentation_id` or
            `documentation_name`.
        documentation_id (str, optional): ID of the documentation job.
        documentation_name (str, optional): Name of the documentation job.

[implementation of usual use]
        documentation_id = get_documentation_id_from_params_set(
            connection,
            documentation=documentation,
            documentation_id=documentation_id,
            documentation_name=documentation_name,
        )
"""


def get_documentation_definition_id_from_params_set(
    conn: 'Connection',
    definition: 'DocumentationDefinition | str | None' = None,
    definition_id: str | None = None,
    definition_name: str | None = None,
) -> str | None:
    """Utility function to get a DocumentationDefinition ID from a set of
    parameters.

    Should be used inside a method that has a set of parameters that can hold
    the definition ID, but only one of those is required to be passed.

    Args:
        conn: A Strategy connection object.
        definition: An instance of the `DocumentationDefinition` class or its
            ID or name.
        definition_id: ID of the documentation definition.
        definition_name: Name of the documentation definition.

    Returns:
        The ID of the documentation definition if found, otherwise None.
    """
    from mstrio.server.documentation import (
        DocumentationDefinition,
        list_documentation_definitions,
    )

    try:
        return _get_id_from_params_set(
            definition,
            definition_id,
            definition_name,
            DocumentationDefinition,
            lambda: list_documentation_definitions(conn, to_dictionary=True),
            fallback_value=None,
        )
    except AssertionError as err:
        raise ValueError(err) from err


# FYI: Copy-pastable parts for documentation definition-related parameters:
"""
[params to the method]
        definition: 'DocumentationDefinition | str | None' = None,
        definition_id: str | None = None,
        definition_name: str | None = None,

[DOCSTRING for "Args" part]
        definition (DocumentationDefinition | str, optional): Documentation
            definition object or ID or name. May be used instead of
            `definition_id` or `definition_name`.
        definition_id (str, optional): ID of the documentation definition.
        definition_name (str, optional): Name of the documentation definition.

[implementation of usual use]
        definition_id = get_documentation_definition_id_from_params_set(
            connection,
            definition=definition,
            definition_id=definition_id,
            definition_name=definition_name,
        )
"""


def get_conn_and_env_from_mixed_param(
    param: 'Connection | Environment',
    allow_miss: bool = False,
) -> 'tuple[Connection, Environment] | None':
    """Utility function to get a connection and environment from a mixed
    parameter.

    Should be used inside a method that has a parameter that can be either a
    connection or an environment.

    Args:
        param: A parameter that can be either a `Connection` or an `Environment`
            class instance.
        allow_miss: If `True`, the function will return `None` if the parameter
            is neither a `Connection` nor an `Environment` class instance.

    Returns:
        A tuple of (`Connection`, `Environment`) if the parameter is valid.

    Raises:
        ValueError: If the parameter is neither a `Connection` nor an
            `Environment` class instance.
    """

    from mstrio.connection import Connection
    from mstrio.server.environment import Environment

    if isinstance(param, Connection):
        return param, param.environment

    if isinstance(param, Environment):
        return param.connection, param

    if not allow_miss:
        raise ValueError(
            "Parameter is neither a Connection nor Environment class instance."
        )

    return None


# FYI: Copy-pastable parts for mixed connection/environment parameter:
"""
[implementation of usual use]
        t_conn, t_env = get_conn_and_env_from_mixed_param(target_env)
"""


# --- END: PARAMETERS Resolvers ---


# --- FILTERS KWARGS Resolvers ---
def _validate_some_complex_key_in_filters(
    filters_kwargs: dict[str, t.Any], key: str
) -> None:
    if key not in filters_kwargs:
        return  # NOOP

    val = filters_kwargs[key]
    if val is None:
        del filters_kwargs[key]
        return

    from mstrio.utils.entity import Entity

    if isinstance(val, Entity):
        # We do not care for more specific module than `Entity`
        # REST will handle invalid ID
        val = val.id

    if isinstance(val, str):
        filters_kwargs[key] = {"id": val}
        return

    if isinstance(val, dict) and "id" in val:
        filters_kwargs[key] = {"id": val["id"]}  # sanitize: remove other keys
        return

    raise AttributeError(
        f"`{key}` filter has incorrect value. It should be a class instance, "
        "item ID as string or dict in a shape `{'id': <id>}`"
    )


def validate_owner_key_in_filters(filters_kwargs: dict[str, t.Any]) -> None:
    """Validate if `owner` filter kwarg is in valid shape.

    Note:
        REST requires the shape to be `{'id': <id>}`. However, not everywhere!
        There are places where `owner` needs to be an ID and places where it
        needs to be string of exact match on name. Use at your own discretion.

    Note:
        This method does not return a value, it modifies the input dict
        in-place!

    Args:
        filters_kwargs: Dictionary of filter kwargs to validate `owner` in.
    """

    return _validate_some_complex_key_in_filters(filters_kwargs, "owner")


def validate_content_key_in_filters(filters_kwargs: dict[str, t.Any]) -> None:
    """Validate if `content` filter kwarg is in valid shape.

    Note:
        This method does not return a value, it modifies the input dict
        in-place!

    Args:
        filters_kwargs: Dictionary of filter kwargs to validate `content` in.
    """

    return _validate_some_complex_key_in_filters(filters_kwargs, "content")


# --- END: FILTERS KWARGS Resolvers ---
