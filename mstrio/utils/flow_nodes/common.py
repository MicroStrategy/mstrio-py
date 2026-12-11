"""Validation helpers shared by Flow node specifications."""

import re
from math import isfinite
from threading import TIMEOUT_MAX
from typing import Any

from ..flow_references import (
    REFERENCE_PATTERN,
    validate_reference,
)
from .base import AnyEntry, InvalidInput, ValidationContext

REGEX_PATTERN = REFERENCE_PATTERN
CURRENT_PROJECT_ID_VARIABLE = "MSTR_CURRENT_PROJECT_ID"


def all_keys_present(entry: AnyEntry, keys: list[str]) -> bool:
    return isinstance(entry, dict) and all(key in entry for key in keys)


def validate_variable_reference(
    reference: Any,
    context: ValidationContext | None = None,
) -> None:
    validate_reference(reference, context)


def _validate_fallback_reference(fallback: Any) -> None:
    if fallback == "default":
        return

    if not isinstance(fallback, str) or not fallback.startswith("flow_var."):
        raise InvalidInput(
            "Variable fallback should be 'default' or a Flow variable "
            f"reference, is: {fallback}."
        )

    validate_variable_reference(fallback)


def _validate_literal_value(definition: dict) -> None:
    if set(definition) != {"value"}:
        raise InvalidInput(
            "Variable definition with a literal `value` should have no other keys, "
            f"has: {list(definition)}."
        )

    literal = definition["value"]
    items = literal if isinstance(literal, list) else [literal]
    if not all(isinstance(item, (str, int, float, bool)) for item in items):
        raise InvalidInput(
            "Variable `value` should be a string, number, boolean, or a list of "
            f"those, is: {literal}."
        )


def validate_variable_definition(
    value: Any,
    context: ValidationContext | None = None,
) -> None:
    if isinstance(value, str):
        if value != "default":
            validate_variable_reference(value, context)
        return

    if not isinstance(value, dict):
        validate_variable_reference(value, context)
        return

    if "value" in value:
        _validate_literal_value(value)
        return

    if "source" not in value:
        raise InvalidInput(
            "Variable definition should be a reference string or a mapping "
            "with a `source` or `value` key."
        )

    source = value["source"]
    validate_variable_reference(source, context)
    if source.startswith("flow_var."):
        raise InvalidInput("Mapping variable `source` should reference a step output.")

    if "fallback" in value:
        _validate_fallback_reference(value["fallback"])


def validate_object_entry(
    entry: AnyEntry, context: ValidationContext | None = None
) -> bool:
    try:
        valid = isinstance(entry, dict) and bool(
            re.fullmatch(REGEX_PATTERN, entry.get("id", ""))
            and re.fullmatch(REGEX_PATTERN, entry.get("project_id", ""))
            and (
                len(entry["project_id"]) == 32
                or entry["project_id"] == CURRENT_PROJECT_ID_VARIABLE
            )
        )
    except TypeError:
        return False

    if valid and context is not None:
        context.add_object(entry["id"], entry["project_id"])
    return valid


def normalize_sleep_duration(duration: Any) -> int | float:
    if isinstance(duration, bool):
        raise ValueError()

    try:
        numeric_duration = float(duration)
    except (TypeError, ValueError, OverflowError):
        raise ValueError()

    if (
        not isfinite(numeric_duration)
        or numeric_duration <= 0
        or numeric_duration > TIMEOUT_MAX
    ):
        raise ValueError()
    if isinstance(duration, (int, float)):
        return duration
    return int(numeric_duration) if numeric_duration.is_integer() else numeric_duration
