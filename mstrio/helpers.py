import contextlib
import typing as t
from datetime import date, datetime
from enum import Enum, IntFlag

from mstrio.utils.dict_filter import filter_list_of_dicts


class NotSupportedError(Exception):
    pass


class IServerError(IOError):
    # B042: passing http_code to OSError would turn str(exc) into "[Errno ...]"
    def __init__(self, message, http_code):  # noqa: B042
        super().__init__(message)
        self.http_code = http_code


class MstrException(Exception):
    """Base class for exceptions returned by the Strategy REST API.

    Attributes:
        code: Error code
        message: Error message
        ticket_id: MSTR Ticket ID
    """

    def __init__(self, err_data: dict):
        self.code = err_data.get("code")
        self.message = err_data.get("message")
        self.ticket_id = err_data.get("ticketId")
        self.iserver_code = err_data.get("iServerCode")
        self.full_message = (
            f"{self.code}: {self.message} (Ticket ID: {self.ticket_id}, "
            f"iServerCode: {self.iserver_code})"
        )
        super().__init__(self.full_message)


class MstrTimeoutError(MstrException):
    pass


class VersionException(Exception):
    pass


class IServerException(Exception):
    pass


class PromptedContentError(Exception):
    pass


class Success(Exception):
    """This error holds details about the requested operation.

    Attributes:
        succeeded: list of succeeded operations dict elements
    """

    def __init__(self, data: list[dict]):
        assert isinstance(data, list)

        self.succeeded = data
        self.full_message = (
            f"Operation successful:\n{len(self.succeeded)} succeeded requests"
        )
        super().__init__(self.full_message)

    def __bool__(self):
        return True


class PartialSuccess(Exception):
    """This error holds details about the requested operation.

    Attributes:
        succeeded: list of succeeded operations dict elements
        failed: list of failed operations dict elements
    """

    def __init__(self, data: list[dict]):
        assert isinstance(data, list)

        self.succeeded = filter_list_of_dicts(data, status=[200, 204])
        self.failed = filter_list_of_dicts(data, status=">=400")
        self.full_message = (
            f"Operation partially successful:\n{len(self.failed)} failed "
            f"requests\n{len(self.succeeded)} succeeded requests"
        )
        super().__init__(self.full_message)

    def __bool__(self):
        return False


class Rights(IntFlag):
    """Enumeration constants used to specify the access granted attribute of
    the DSS objects."""

    EXECUTE = 0b10000000  # 128
    USE = 0b01000000  # 64
    CONTROL = 0b00100000  # 32
    DELETE = 0b00010000  # 16
    WRITE = 0b00001000  # 8
    READ = 0b00000100  # 4
    USE_EXECUTE = 0b00000010  # 2 (deprecated)
    BROWSE = 0b00000001  # 1
    INHERITABLE = 0b100000000000000000000000000000  # 536870912


class Permissions(Enum):
    """Enumeration constants used to specify combination of Rights values
    similar to Workstation Security Access.

    This has to be string-based to discern between 'Denied All'
    and 'Full Control', which have the same mask.
    """

    DENIED_ALL = 'Denied All'
    DEFAULT_ALL = 'Default All'
    CONSUME = 'Consume'
    VIEW = 'View'
    MODIFY = 'Modify'
    FULL_CONTROL = 'Full Control'


class AggregatedRights(IntFlag):
    """Enumeration constants used to specify combination of Rights values."""

    NONE = 0b00000000  # 0
    CONSUME = 0b01000101  # 69
    VIEW = 0b11000101  # 197
    MODIFY = 0b11011101  # 221
    ALL = 0b11111111  # 255


def is_valid_datetime(date_value: t.Any) -> bool:
    """Checks if the provided value is a valid datetime or date.

    Args:
        date_value (str | datetime): The value to be checked.

    Returns:
        bool: True if the value is a valid datetime or date, False otherwise.
    """

    if isinstance(date_value, (datetime, date)):
        return True

    try:
        date_value: str = str(date_value)
        datetime.fromisoformat(date_value)
    except ValueError:
        return False
    return True


def try_str_to_num(value: str) -> float | int | str:
    """Tries to convert a string value to a numerical value (int or float) but
    returns the original string if conversion is not possible.

    Useful to be used in place of unsafe `"...".isnumeric()` or similar.

    Args:
        value (str): The string value to be converted.

    Returns:
        float | int | str: The converted numerical value or the original string
            if conversion is not possible.
    """

    with contextlib.suppress(ValueError):
        value = float(value)
        if value == int(value):
            value = int(value)

    return value


def int_dict_to_bool_dict(entry: dict[str, int]) -> dict[str, bool]:
    """Converts a dictionary with integer values to a dictionary with boolean
    values.

    Args:
        entry (dict[str, int]): The input dictionary with integer values.

    Returns:
        dict[str, bool]: A new dictionary with the same keys but boolean values.
    """

    if not all(v == 0 or v == 1 for v in entry.values()):
        raise ValueError(
            "To convert integer dictionary to boolean dictionary "
            "all values need to be '0' or '1'."
        )

    return {k: bool(v) for k, v in entry.items()}


def bool_dict_to_int_dict(entry: dict[str, bool]) -> dict[str, int]:
    """Converts a dictionary with boolean values to a dictionary with integer
    values.

    Args:
        entry (dict[str, bool]): The input dictionary with boolean values.

    Returns:
        dict[str, int]: A new dictionary with the same keys but integer values.
    """

    if not all(isinstance(v, bool) for v in entry.values()):
        raise ValueError(
            "To convert boolean dictionary to integer dictionary "
            "all values need to be of type 'bool'."
        )

    return {k: int(v) for k, v in entry.items()}


class classproperty:  # NOSONAR
    def __init__(self, fget):
        self._fget = fget

    def __get__(self, _, owner):
        return self._fget(owner)
