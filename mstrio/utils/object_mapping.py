import sys
from enum import Enum
from typing import TYPE_CHECKING

from mstrio.access_and_security.security_role import SecurityRole  # noqa: F401
from mstrio.datasources import (  # noqa: F401
    DatasourceConnection,
    DatasourceInstance,
    DatasourceLogin,
)
from mstrio.datasources.driver import Driver  # noqa: F401
from mstrio.distribution_services.device.device import Device  # noqa: F401
from mstrio.distribution_services.event import Event  # noqa: F401
from mstrio.distribution_services.schedule import Schedule  # noqa: F401
from mstrio.distribution_services.transmitter.transmitter import (  # noqa: F401
    Transmitter,
)
from mstrio.modeling.custom_group import CustomGroup  # noqa: F401
from mstrio.modeling.filter import Filter  # noqa: F401
from mstrio.modeling.metric import Metric  # noqa: F401
from mstrio.modeling.schema import (  # noqa: F401
    Attribute,
    Fact,
    LogicalTable,
    Transformation,
    UserHierarchy,
)
from mstrio.modeling.schema.attribute.attribute_form import AttributeForm  # noqa: F401
from mstrio.modeling.schema.table.physical_table import PhysicalTable  # noqa: F401
from mstrio.modeling.security_filter import SecurityFilter  # noqa: F401
from mstrio.object_management.folder import Folder  # noqa: F401
from mstrio.object_management.object import Object
from mstrio.object_management.search_operations import SearchObject  # noqa: F401
from mstrio.object_management.shortcut import Shortcut  # noqa: F401
from mstrio.project_objects import Document, Report  # noqa: F401
from mstrio.project_objects.agents import Agent  # noqa: F401
from mstrio.project_objects.applications import Application  # noqa: F401
from mstrio.project_objects.content_group import ContentGroup  # noqa: F401
from mstrio.project_objects.datasets import OlapCube, SuperCube  # noqa: F401
from mstrio.project_objects.palette import Palette  # noqa: F401
from mstrio.python_execution import Script  # noqa F401
from mstrio.server import Project  # noqa: F401
from mstrio.server.language import Language  # noqa: F401
from mstrio.server.tenant import Tenant  # noqa: F401
from mstrio.types import ObjectSubTypes, ObjectTypes
from mstrio.users_and_groups import User, UserGroup  # noqa: F401

if TYPE_CHECKING:
    from mstrio.connection import Connection


class TypeObjectMapping(Enum):
    Filter = ObjectTypes.FILTER
    Report = ObjectTypes.REPORT_DEFINITION
    Metric = ObjectTypes.METRIC
    Folder = ObjectTypes.FOLDER
    Device = ObjectTypes.SUBSCRIPTION_DEVICE
    Attribute = ObjectTypes.ATTRIBUTE
    Fact = ObjectTypes.FACT
    UserHierarchy = ObjectTypes.DIMENSION
    LogicalTable = ObjectTypes.TABLE
    Shortcut = ObjectTypes.SHORTCUT_TYPE
    AttributeForm = ObjectTypes.ATTRIBUTE_FORM
    DatasourceInstance = ObjectTypes.DBROLE
    DatasourceLogin = ObjectTypes.DBLOGIN
    DatasourceConnection = ObjectTypes.DBCONNECTION
    Project = ObjectTypes.PROJECT
    User = ObjectTypes.USER
    UserGroup = ObjectTypes.USERGROUP
    Transmitter = ObjectTypes.SUBSCRIPTION_TRANSMITTER
    SearchObject = ObjectTypes.SEARCH
    Transformation = ObjectTypes.ROLE
    SecurityRole = ObjectTypes.SECURITY_ROLE
    Language = ObjectTypes.LOCALE
    Event = ObjectTypes.SCHEDULE_EVENT
    Schedule = ObjectTypes.SCHEDULE_TRIGGER
    PhysicalTable = ObjectTypes.DBTABLE
    Document = ObjectTypes.DOCUMENT_DEFINITION
    SecurityFilter = ObjectTypes.SECURITY_FILTER
    ContentGroup = ObjectTypes.CONTENT_BUNDLE
    Application = ObjectTypes.APPLICATION
    Driver = ObjectTypes.DRIVER
    Palette = ObjectTypes.PALETTE
    Script = ObjectTypes.SCRIPT


class SubTypeObjectMapping(Enum):
    Filter = ObjectSubTypes.FILTER
    CustomGroup = ObjectSubTypes.CUSTOM_GROUP
    OlapCube = ObjectSubTypes.OLAP_CUBE
    SuperCube = ObjectSubTypes.SUPER_CUBE
    User = ObjectSubTypes.USER
    UserGroup = ObjectSubTypes.USER_GROUP
    Agent = ObjectSubTypes.DOCUMENT_AGENT
    AgentUniversal = ObjectSubTypes.DOCUMENT_AGENT_UNIVERSAL
    Tenant = ObjectSubTypes.TENANT


def __str_to_class(classname):
    return getattr(sys.modules[__name__], classname)


def map_to_object(
    object_type: int | ObjectTypes, subtype: int | ObjectSubTypes | None = None
):
    if not isinstance(object_type, ObjectTypes):
        try:
            object_type = ObjectTypes(object_type)
        except ValueError:
            object_type = ObjectTypes.NOT_SUPPORTED
    if not isinstance(subtype, ObjectSubTypes):
        try:
            subtype = ObjectSubTypes(subtype)
        except ValueError:
            subtype = ObjectSubTypes.NOT_SUPPORTED

    if (
        (
            object_type == ObjectTypes.REPORT_DEFINITION
            and subtype in (ObjectSubTypes.OLAP_CUBE, ObjectSubTypes.SUPER_CUBE)
        )
        or (
            object_type == ObjectTypes.USER
            and subtype
            in (ObjectSubTypes.USER, ObjectSubTypes.USER_GROUP, ObjectSubTypes.TENANT)
        )
        or (
            object_type == ObjectTypes.FILTER
            and subtype in (ObjectSubTypes.FILTER, ObjectSubTypes.CUSTOM_GROUP)
        )
    ):
        return __str_to_class(SubTypeObjectMapping(subtype).name)
    elif object_type in [v.value for v in TypeObjectMapping]:
        return __str_to_class(TypeObjectMapping(object_type).name)
    else:
        return Object


def map_object(connection: "Connection", obj: dict):
    """Map a dict that represents an object to an instance of the corresponding
    mstrio class.
    """

    return map_to_object(obj.get("type"), obj.get("subtype")).from_dict(
        source=obj, connection=connection
    )


def map_objects_list(connection: "Connection", objects_list: list):
    """Map a list of dict that represent objects to instances of
    the corresponding mstrio classes.
    """

    return [map_object(connection, obj) for obj in objects_list]
