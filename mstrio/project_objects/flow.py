import logging
import time
from datetime import datetime
from enum import auto
from typing import TYPE_CHECKING

from mstrio import config
from mstrio.object_management.search_enums import SearchDomain, SearchPattern
from mstrio.object_management.search_operations import full_search
from mstrio.python_execution.script import (
    Script,
    ScriptResultType,
    ScriptType,
    Variable,
)
from mstrio.types import ObjectSubTypes
from mstrio.utils.enum_helper import AutoName
from mstrio.utils.helper import Dictable
from mstrio.utils.resolvers import (
    FolderPathType,
    get_folder_id_from_params_set,
    get_project_id_from_params_set,
    validate_owner_key_in_filters,
)
from mstrio.utils.response_processors import flows as flows_processors

if TYPE_CHECKING:
    from mstrio.connection import Connection
    from mstrio.object_management.folder import Folder
    from mstrio.server.project import Project


logger = logging.getLogger(__name__)


class FlowCreationStatus(AutoName):
    """Lifecycle status of a Flow creation request."""

    EVALUATING = auto()
    CREATING_SCRIPT = auto()
    SUCCESS = auto()
    FAILED = auto()
    CANCELLED = auto()


class FlowExecutionStatus(AutoName):
    """Outcome status of a Flow creation pipeline step."""

    SUCCEEDED = auto()
    FAILED = auto()
    CANCELLED = auto()


class FlowCreation(Dictable):
    """Status of an asynchronous Flow creation or content update."""

    _FROM_DICT_MAP = {"status": FlowCreationStatus}
    _TERMINAL_STATUSES = {
        FlowCreationStatus.SUCCESS,
        FlowCreationStatus.FAILED,
        FlowCreationStatus.CANCELLED,
    }

    def __init__(
        self,
        connection: "Connection",
        evaluation_id: str,
        id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        project_id: str | None = None,
        folder_id: str | None = None,
        status: FlowCreationStatus | str | None = None,
        evaluation_status: FlowExecutionStatus | str | None = None,
        flow_creation_status: FlowExecutionStatus | str | None = None,
        error_phase: str | None = None,
        error_message: str | None = None,
        created_at: datetime | str | None = None,
        updated_at: datetime | str | None = None,
    ) -> None:
        self.connection = connection
        self.evaluation_id = evaluation_id
        self.id = id
        self.name = name
        self.description = description
        self.project_id = project_id
        self.folder_id = folder_id
        self.status = (
            status
            if isinstance(status, FlowCreationStatus) or status is None
            else FlowCreationStatus(status)
        )
        self.evaluation_status = (
            evaluation_status
            if isinstance(evaluation_status, FlowExecutionStatus)
            or evaluation_status is None
            else FlowExecutionStatus(evaluation_status)
        )
        self.flow_creation_status = (
            flow_creation_status
            if isinstance(flow_creation_status, FlowExecutionStatus)
            or flow_creation_status is None
            else FlowExecutionStatus(flow_creation_status)
        )
        self.error_phase = error_phase
        self.error_message = error_message
        self.created_at = self._parse_datetime(created_at)
        self.updated_at = self._parse_datetime(updated_at)

    @staticmethod
    def _parse_datetime(value: datetime | str | None) -> datetime | None:
        if isinstance(value, str):
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        return value

    @classmethod
    def from_dict(
        cls,
        source: dict,
        connection: "Connection",
        to_snake_case: bool = True,
    ) -> "FlowCreation":
        return super().from_dict(
            source=source,
            connection=connection,
            to_snake_case=to_snake_case,
        )

    def fetch(self) -> None:
        """Refresh this Flow creation status."""
        data = flows_processors.get_flow_creation_status(
            connection=self.connection,
            flow_creation_id=self.evaluation_id,
        )
        fresh_status = self.from_dict(data, self.connection)
        self.__dict__.update(fresh_status.__dict__)

    def wait_for_completion(
        self,
        timeout: int | None = None,
        interval: int | None = None,
    ) -> "FlowCreation":
        """Wait until Flow creation finishes.

        Args:
            timeout (int, optional): Maximum time to wait in seconds. If not
                specified, waits until the server reports a terminal status.
            interval (int, optional): Time interval in seconds between polling
                requests. If not provided, the value is taken from mstrio-py's
                `config`.

        Returns:
            FlowCreation: This refreshed status object.

        """
        poll_interval = config.delay_between_polling if interval is None else interval
        deadline = None if timeout is None else time.monotonic() + timeout

        while self.status not in self._TERMINAL_STATUSES:
            if deadline is not None and time.monotonic() >= deadline:
                raise TimeoutError(
                    f"Flow operation '{self.evaluation_id}' did not finish within "
                    f"{timeout} seconds."
                )
            self.fetch()
            if self.status in self._TERMINAL_STATUSES:
                break
            delay = poll_interval
            if deadline is not None:
                delay = min(delay, max(0, deadline - time.monotonic()))
            time.sleep(delay)

        return self

    def to_flow(self) -> "Flow":
        """Return the created Flow object.

        Raises:
            ValueError: If Flow creation has not succeeded yet.
        """
        if self.status != FlowCreationStatus.SUCCESS or not self.id:
            raise ValueError(
                "Flow object is available only after Flow creation succeeds."
            )
        return Flow(
            connection=self.connection,
            id=self.id,
            project_id=self.project_id,
        )


def list_flows(
    connection: "Connection",
    name: str | None = None,
    search_pattern: SearchPattern | int = SearchPattern.CONTAINS,
    project: "Project | str | None" = None,
    project_id: str | None = None,
    project_name: str | None = None,
    to_dictionary: bool = False,
    limit: int | None = None,
    folder: "Folder | str | FolderPathType | None" = None,
    folder_id: str | None = None,
    folder_name: str | None = None,
    folder_path: FolderPathType | None = None,
    **filters,
) -> "list[Flow] | list[dict]":
    """List saved Flows visible to the caller in the selected project.

    Args:
        connection (Connection): Strategy connection object.
        name (str, optional): Name or part of the name of the Flow.
        search_pattern (SearchPattern | int, optional): Name search pattern.
            Defaults to `SearchPattern.CONTAINS`.
        project (Project | str, optional): Project object, ID, or name.
        project_id (str, optional): Project ID.
        project_name (str, optional): Project name.
        to_dictionary (bool, optional): Return dictionaries instead of Flow
            objects. Defaults to False. Object mode fetches script details;
            dictionary mode returns search metadata only.
        limit (int, optional): Maximum number of Flows. Defaults to all matches.
        folder (Folder | str | FolderPathType, optional): Root folder object,
            ID, name, or path for the search.
        folder_id (str, optional): Root folder ID.
        folder_name (str, optional): Root folder name.
        folder_path (FolderPathType, optional): Root folder path, as a string
            separated by slashes or a tuple or list of path parts.
        **filters: Metadata filters such as `id`, `description`, `owner`,
            `date_created`, `date_modified`, `version`, or `acg`.

    Returns:
        List of saved Flows as Flow objects or dictionaries.

    """
    proj_id = get_project_id_from_params_set(
        connection, project, project_id, project_name
    )
    validate_owner_key_in_filters(filters)
    objects = full_search(
        connection=connection,
        project=proj_id,
        object_types=ObjectSubTypes.FLOW_SCRIPT,
        name=name,
        pattern=search_pattern,
        domain=SearchDomain.PROJECT,
        limit=limit,
        root=folder,
        root_id=folder_id,
        root_name=folder_name,
        root_path=folder_path,
        **filters,
    )
    if to_dictionary:
        return objects
    return [
        Flow(
            connection=connection,
            id=item['id'],
            project_id=proj_id,
        )
        for item in objects
    ]


def list_flow_creations(
    connection: "Connection",
    flow_creation_id: str | None = None,
    to_dictionary: bool = False,
) -> list[FlowCreation] | list[dict]:
    """List temporary Flow creation and content-update statuses.

    Note:
        Reading a terminal status marks it as delivered. The server eventually
        removes these records, not the saved Flows. This is not execution
        history or an inventory of saved objects; use `list_flows` for those
        objects.

    Args:
        connection (Connection): Strategy connection object returned by
            `connection.Connection()`.
        flow_creation_id (str, optional): Flow creation evaluation ID used to
            return a single matching creation status.
        to_dictionary (bool, optional): If True returns dicts, otherwise
            returns FlowCreation objects.

    Returns:
        A list of Flow creation statuses as dictionaries or objects.
    """
    statuses = flows_processors.list_flows(
        connection=connection,
        flow_creation_id=flow_creation_id,
    )

    if to_dictionary:
        return statuses

    return [
        FlowCreation.from_dict(source=status, connection=connection)
        for status in statuses
    ]


class Flow(Script):
    """Class representing a Flow object in Strategy."""

    _OBJECT_SUBTYPES = [ObjectSubTypes.FLOW_SCRIPT]

    def __init__(
        self,
        connection: "Connection",
        id: str | None = None,
        name: str | None = None,
        project: "Project | str | None" = None,
        project_id: str | None = None,
        project_name: str | None = None,
    ) -> None:
        """Initialize Flow object by passing in either its ID or name.

        Args:
            connection (Connection): Strategy connection object returned by
                `connection.Connection()`.
            id (str, optional): ID of the Flow.
            name (str, optional): Name of the Flow.
            project (Project | str, optional): Project object or ID or name
                specifying the project. May be used instead of `project_id` or
                `project_name`.
            project_id (str, optional): Project ID.
            project_name (str, optional): Project name.
        """
        proj_id = get_project_id_from_params_set(
            connection,
            project,
            project_id,
            project_name,
        )

        if id is None:
            if name is None:
                raise ValueError(
                    "Please specify either 'id' or 'name' parameter in the constructor."
                )

            opts = full_search(
                connection=connection,
                project=proj_id,
                object_types=self._OBJECT_SUBTYPES,
                name=name,
                pattern=SearchPattern.EXACTLY,
                domain=SearchDomain.PROJECT,
            )

            if len(opts) != 1:
                raise ValueError(
                    f"Cannot uniquely identify {self.__class__.__name__} with name "
                    f"'{name}'. Found {len(opts)} hits. "
                    "Please provide ID instead."
                )

            id = opts[0]["id"]

        with connection.temporary_project_change(project=proj_id):
            super().__init__(connection=connection, id=id, name=name)

        self._project_id = proj_id

    @classmethod
    def create(
        cls,
        connection: "Connection",
        name: str,
        flow_content: str,
        destination_folder: "Folder | str | FolderPathType | None" = None,
        destination_folder_path: FolderPathType | None = None,
        description: str | None = None,
        variables: "list[Variable | dict] | None" = None,
        project: "Project | str | None" = None,
        project_id: str | None = None,
        project_name: str | None = None,
        wait_for_completion: bool = False,
        timeout: int | None = None,
        interval: int | None = None,
    ) -> "Flow | FlowCreation":
        """Create a new Flow in Strategy.

        Args:
            connection (Connection): Strategy connection object returned by
                `connection.Connection()`.
            name (str): Name of the Flow.
            flow_content (str): Flow YAML content, either base64-encoded or as
                original text.
            destination_folder (Folder | tuple | list | str, optional): Folder
                object or ID or name or path specifying the folder where to
                create object.
            destination_folder_path (str, optional): Path of the folder.
            description (str, optional): Description of the Flow.
            variables (list[Variable | dict], optional): List of Variables'
                definitions (as raw dicts or as Variable class instances) to be
                saved in metadata of the Flow.
            project (Project | str, optional): Project object or ID or name
                specifying the project. May be used instead of `project_id` or
                `project_name`.
            project_id (str, optional): Project ID.
            project_name (str, optional): Project name.
            wait_for_completion (bool, optional): If True, block until the
                asynchronous Flow creation finishes and return a Flow object.
                Otherwise return FlowCreation status. Defaults to False.
            timeout (int, optional): Maximum time to wait in seconds when
                `wait_for_completion=True`.
            interval (int, optional): Time interval in seconds between polling
                requests when `wait_for_completion=True`.

        Returns:
            FlowCreation or Flow: Creation status by default, or the created
                Flow object when `wait_for_completion=True`.
        """
        proj_id = get_project_id_from_params_set(
            connection,
            project,
            project_id,
            project_name,
        )
        dest_id = get_folder_id_from_params_set(
            connection,
            proj_id,
            folder=destination_folder,
            folder_path=destination_folder_path,
        )
        variables_data = [
            variable.to_dict() if isinstance(variable, Variable) else variable
            for variable in variables or []
        ]

        evaluation_id = flows_processors.create_flow(
            connection=connection,
            name=name,
            flow_content=flow_content,
            project_id=proj_id,
            folder_id=dest_id,
            description=description,
            variables=variables_data or None,
        )
        creation = FlowCreation(
            connection=connection,
            evaluation_id=evaluation_id,
            name=name,
            description=description,
            project_id=proj_id,
            folder_id=dest_id,
            status=FlowCreationStatus.EVALUATING,
        )

        if config.verbose:
            logger.info(
                f"Started creating Flow named: '{name}' with evaluation ID: "
                f"'{evaluation_id}'"
            )

        if wait_for_completion:
            return creation.wait_for_completion(
                timeout=timeout,
                interval=interval,
            ).to_flow()

        return creation

    def alter(
        self,
        name: str | None = None,
        description: str | None = None,
        flow_content: str | None = None,
        variables: "list[Variable | dict] | None" = None,
        destination_folder: "Folder | str | FolderPathType | None" = None,
        destination_folder_path: FolderPathType | None = None,
    ) -> FlowCreation | None:
        """Alter Flow properties.

        Args:
            name (str, optional): New name of the Flow.
            description (str, optional): New description of the Flow.
            flow_content (str, optional): New Flow YAML content, either
                base64-encoded or as original text. When provided, the server
                re-evaluates the Flow asynchronously.
            variables (list[Variable | dict], optional): List of Variables to
                set for the Flow.
            destination_folder (Folder | tuple | list | str, optional): Folder
                object or ID or name or path specifying where to move the Flow.
            destination_folder_path (str, optional): Path of the folder where
                the Flow should be moved.

        Returns:
            FlowCreation: Creation status for asynchronous content updates.
            None for synchronous metadata-only updates.
        """
        folder_id = None
        if destination_folder or destination_folder_path:
            folder_id = get_folder_id_from_params_set(
                self.connection,
                self.project_id,
                folder=destination_folder,
                folder_path=destination_folder_path,
            )

        variables_data = (
            [
                variable.to_dict() if isinstance(variable, Variable) else variable
                for variable in variables
            ]
            if variables is not None
            else None
        )
        response = flows_processors.update_flow(
            connection=self.connection,
            id=self.id,
            project_id=self.project_id,
            name=name,
            description=description,
            flow_content=flow_content,
            variables=variables_data,
            folder_id=folder_id,
        )

        if not response:
            self.fetch()
            return None

        return FlowCreation(
            connection=self.connection,
            evaluation_id=response["evaluationId"],
            id=self.id,
            name=name or self.name,
            description=description if description is not None else self.description,
            project_id=self.project_id,
            folder_id=folder_id or self.folder_id,
            status=FlowCreationStatus.EVALUATING,
        )

    def move(
        self,
        folder: "Folder | str | FolderPathType | None" = None,
        folder_id: str | None = None,
        folder_name: str | None = None,
        folder_path: FolderPathType | None = None,
    ) -> None:
        """Move the Flow to a folder.

        Args:
            folder (Folder | tuple | list | str, optional): Folder object or ID
                or name or path specifying the folder. May be used instead of
                `folder_id`, `folder_name`, or `folder_path`.
            folder_id (str, optional): ID of a folder.
            folder_name (str, optional): Name of a folder.
            folder_path (str, optional): Path of the folder.
        """
        destination_folder_id = get_folder_id_from_params_set(
            self.connection,
            self.project_id,
            folder,
            folder_id,
            folder_name,
            folder_path,
        )
        self.alter(destination_folder=destination_folder_id)

    @property
    def script_type(self) -> ScriptType:
        return self._script_type

    @property
    def script_result_type(self) -> ScriptResultType:
        return self._script_result_type or ScriptResultType.UNKNOWN
