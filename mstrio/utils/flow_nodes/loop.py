"""Loop Flow node specification."""

import re
from threading import TIMEOUT_MAX
from typing import Any

from ..flow_references import validate_reference
from .base import (
    AnyEntry,
    BaseNode,
    ChildScopeDescriptor,
    CompileContext,
    ControlFlowSpec,
    InvalidInput,
    ValidationContext,
)
from .common import REGEX_PATTERN
from .decision import validate_condition_entry

LOOP_MODES = ("count", "for_each", "while", "until", "retry")
CONDITION_CHECKS = ("before", "after")
LOOP_BODY_DESCRIPTOR = ChildScopeDescriptor(
    name="loop_body",
    source_key="steps",
    scope_kind="loop_body",
)
# Retry only: runs after every failed attempt; loop variables are visible.
LOOP_ATTEMPT_FAIL_DESCRIPTOR = ChildScopeDescriptor(
    name="loop_attempt_fail",
    source_key="on_attempt_fail",
    scope_kind="loop_body",
)


def _body_steps(entry: AnyEntry) -> list[AnyEntry]:
    if "steps" not in entry:
        raise InvalidInput("Loop Entry should contain a `steps` step list.")
    return entry["steps"]


def _has_attempt_fail_steps(entry: AnyEntry) -> bool:
    return entry.get("mode") == "retry" and "on_attempt_fail" in entry


def _is_reference(value: Any, context: ValidationContext) -> bool:
    if not isinstance(value, str):
        return False
    try:
        validate_reference(value, context)
    except InvalidInput:
        return False
    return True


def _is_plain_item(value: Any) -> bool:
    if isinstance(value, list):
        return all(_is_plain_item(item) for item in value)
    if isinstance(value, dict):
        return all(
            isinstance(key, str) and _is_plain_item(item) for key, item in value.items()
        )
    return value is None or isinstance(value, (str, int, float, bool))


def _validate_integer_or_reference(
    value: Any,
    name: str,
    context: ValidationContext,
    minimum: int,
    maximum: float | None = None,
) -> None:
    if _is_reference(value, context):
        validate_reference(value, context)
        return
    if (
        type(value) is not int
        or value < minimum
        or (maximum is not None and value > maximum)
    ):
        raise InvalidInput(
            f"Loop Entry `{name}` should be an integer no less than {minimum} "
            f"or a runtime reference, is: {value!r}."
        )


class LoopNode(BaseNode):
    type_name = "loop"
    provides_failure_reason = True
    control_flow = ControlFlowSpec(
        outcomes=("on_success", "on_fail"),
        child_scopes=(LOOP_BODY_DESCRIPTOR, LOOP_ATTEMPT_FAIL_DESCRIPTOR),
    )
    runtime_handler_name = "_run_loop_node"
    runtime_required_helpers = (
        "FlowControlSignal",
        "_MISSING",
        "_check_parallel_cancelled",
        "_condition_callable",
        "_flow_sleep",
        "_resolve_reference",
        "_run_scope",
        "dt",
        "log",
        "operator",
        "t",
    )
    runtime_source_text = r"""
class LoopConfigurationError(ValueError):
    pass


def _resolve_loop_value(value, state):
    if isinstance(value, tuple) and value and value[0] == "reference":
        result = _resolve_reference(value[1], state)
        if result is _MISSING:
            raise KeyError("Unknown loop configuration reference.")
        return result
    return value


def _loop_integer(node, key, state, minimum, default=None):
    if key not in node:
        return default
    value = _resolve_loop_value(node[key], state)
    if type(value) is not int or value < minimum:
        raise ValueError(f"{key} should be an integer no less than {minimum}")
    return value


def _split_loop_items(text, separator):
    # Like Java's String.split, used by System Manager: trailing empty items drop.
    items = text.split(separator) if text else []
    while items and not items[-1]:
        items.pop()
    return items


def _loop_configuration(node, state):
    try:
        config = {"mode": node["mode"]}
        if node["mode"] == "count":
            config["count"] = _loop_integer(node, "count", state, 0)
        elif node["mode"] == "for_each":
            items = _resolve_loop_value(node["items"], state)
            if "separator" in node:
                if not isinstance(items, str):
                    raise ValueError("items should resolve to text with a separator")
                items = _split_loop_items(items, node["separator"])
            if not isinstance(items, list):
                raise ValueError("items should resolve to a list")
            config["items"] = list(items)
        elif node["mode"] in ("while", "until"):
            config["max_iterations"] = _loop_integer(
                node, "max_iterations", state, 1
            )
            config["condition"] = node["condition"]
            config["check_after"] = node.get("check") == "after"
        else:
            # A missing max_retries keeps retrying until an attempt succeeds.
            config["max_retries"] = _loop_integer(node, "max_retries", state, 0)
            delay = _loop_integer(node, "retry_delay_seconds", state, 0, 0)
            if operator.gt(delay, t.TIMEOUT_MAX):
                raise ValueError("retry_delay_seconds is too large")
            config["retry_delay_seconds"] = delay
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise LoopConfigurationError(str(error)) from error
    return config


def _evaluate_loop_condition(condition, state):
    try:
        return bool(_condition_callable(condition, state)()), None
    except Exception as error:
        return False, f"Failed to evaluate the condition: {error}."


def _run_loop_scope(graph, node, state, scope_name, frame, iteration_data=None):
    _check_parallel_cancelled()
    state.loop_frames.append(frame)
    try:
        if iteration_data is not None:
            log(
                "LOOP_I",
                node["unique_id"],
                {
                    **iteration_data,
                    "timestamp": str(dt.datetime.now(dt.timezone.utc)),
                },
            )
        pass_state = state.child()
        pass_state.loop_pass = True
        passed = _run_scope(
            graph,
            graph["scopes"][node[scope_name][0]]["start"],
            pass_state,
        )
        state.last_script_error = pass_state.last_script_error
        return passed
    finally:
        state.loop_frames.pop()


def _with_last_error(reason, error):
    return f"{reason} Last error: {error}" if error else reason


def _loop_post(node, success, completed, failure_reason):
    data = {
        "status": "SUCCESS" if success else "FAILURE",
        "completed_executions": completed,
        "timestamp": str(dt.datetime.now(dt.timezone.utc)),
    }
    if failure_reason:
        data["failure_reason"] = failure_reason
    log("LOOP_POST", node["unique_id"], data)


def _run_loop_node(graph, node, state):
    log("LOOP_PRE", node["unique_id"], str(dt.datetime.now(dt.timezone.utc)))
    loop_id = node["unique_id"]
    completed = 0
    failure_reason = None
    success = False
    signalled = False
    try:
        config = _loop_configuration(node, state)
        mode = config["mode"]
        if mode in ("count", "for_each"):
            items = range(config["count"]) if mode == "count" else config["items"]
            for index, item in enumerate(items):
                frame = {"loop_id": loop_id, "index": index}
                data = {"i": index}
                if mode == "for_each":
                    frame["item"] = item
                    data["item"] = item
                passed = _run_loop_scope(graph, node, state, "loop_body", frame, data)
                completed += 1
                if not passed and not node.get("continue_on_failed_pass"):
                    failure_reason = _with_last_error(
                        f"Loop stopped after failed pass {completed}.",
                        state.last_script_error,
                    )
                    break
            success = failure_reason is None

        elif mode in ("while", "until"):
            max_iterations = config["max_iterations"]
            while True:
                if completed or not config["check_after"]:
                    result, failure_reason = _evaluate_loop_condition(
                        config["condition"], state
                    )
                    if failure_reason:
                        break
                    should_run = result if mode == "while" else not result
                    if not should_run:
                        success = True
                        break
                if max_iterations is not None and operator.ge(
                    completed, max_iterations
                ):
                    failure_reason = "Loop exceeded the max_iterations limit."
                    break
                passed = _run_loop_scope(
                    graph,
                    node,
                    state,
                    "loop_body",
                    {"loop_id": loop_id, "index": completed},
                    {"i": completed},
                )
                completed += 1
                if not passed:
                    failure_reason = _with_last_error(
                        f"Loop stopped after failed pass {completed}.",
                        state.last_script_error,
                    )
                    break

        else:
            max_retries = config["max_retries"]
            delay = config["retry_delay_seconds"]
            state.last_script_error = None
            attempt = 0
            while True:
                attempt += 1
                frame = {"loop_id": loop_id, "index": attempt - 1, "attempt": attempt}
                passed = _run_loop_scope(
                    graph,
                    node,
                    state,
                    "loop_body",
                    frame,
                    {"i": attempt - 1, "attempt": attempt},
                )
                completed += 1
                if passed:
                    success = True
                    break
                attempt_error = state.last_script_error
                if node["loop_attempt_fail"] and not _run_loop_scope(
                    graph, node, state, "loop_attempt_fail", dict(frame)
                ):
                    failure_reason = _with_last_error(
                        f"Loop retry failure handling failed after attempt {attempt}.",
                        state.last_script_error,
                    )
                    break
                state.last_script_error = attempt_error
                if max_retries is not None and operator.gt(attempt, max_retries):
                    failure_reason = _with_last_error(
                        "Loop retry attempts exhausted after "
                        f"{completed} executions.",
                        attempt_error,
                    )
                    break
                if delay:
                    _flow_sleep(delay)

    except LoopConfigurationError as error:
        failure_reason = f"Loop configuration failed: {error}."
        success = False
    except FlowControlSignal:
        # Like parallel: an exit in a pass ends the Flow, not the loop as failed.
        signalled = True
        raise
    finally:
        if failure_reason:
            state.last_script_error = failure_reason
        if not signalled:
            _loop_post(node, success, completed, failure_reason)

    # In a loop pass the outer loop handles the failure instead.
    if (
        not success
        and not node["has_on_fail"]
        and node.get("fail_on_unhandled_error")
        and not state.loop_pass
    ):
        raise RuntimeError(failure_reason or "A Flow loop failed.")
    return node["on_success" if success else "on_fail"], success
"""

    @classmethod
    def validate(
        cls,
        entry: AnyEntry,
        _previous_entry: AnyEntry | None,
        context: ValidationContext,
    ) -> None:
        unique_id = entry["unique_id"]
        if not re.fullmatch(REGEX_PATTERN, unique_id):
            raise InvalidInput(
                f"Loop Entry `unique_id` should match pattern `{REGEX_PATTERN}`, "
                f"is: {unique_id}."
            )
        mode = entry.get("mode")
        if mode not in LOOP_MODES:
            raise InvalidInput(
                f"Loop Entry `mode` should be one of {LOOP_MODES}, is: {mode!r}."
            )
        body = _body_steps(entry)
        if not isinstance(body, list):
            raise InvalidInput("Loop Entry `steps` should be a list of valid steps.")
        if "fail_on_unhandled_error" in entry and (
            type(entry["fail_on_unhandled_error"]) is not bool
        ):
            raise InvalidInput(
                "Loop Entry `fail_on_unhandled_error` should be a boolean."
            )
        if "separator" in entry:
            if mode != "for_each":
                raise InvalidInput(
                    "Loop Entry `separator` is only supported in `for_each` mode."
                )
            if not isinstance(entry["separator"], str) or not entry["separator"]:
                raise InvalidInput("Loop Entry `separator` should be non-empty text.")
        if "continue_on_failed_pass" in entry:
            if mode not in ("count", "for_each"):
                raise InvalidInput(
                    "Loop Entry `continue_on_failed_pass` is only supported in "
                    "`count` and `for_each` modes."
                )
            if type(entry["continue_on_failed_pass"]) is not bool:
                raise InvalidInput(
                    "Loop Entry `continue_on_failed_pass` should be a boolean."
                )
        if "on_attempt_fail" in entry:
            if mode != "retry":
                raise InvalidInput(
                    "Loop Entry `on_attempt_fail` is only supported in `retry` mode."
                )
            if not isinstance(entry["on_attempt_fail"], list):
                raise InvalidInput(
                    "Loop Entry `on_attempt_fail` should be a list of valid steps."
                )

        if mode == "count":
            if "count" not in entry:
                raise InvalidInput("Loop Entry in `count` mode requires `count`.")
            _validate_integer_or_reference(entry["count"], "count", context, 0)
        elif mode == "for_each":
            if "items" not in entry:
                raise InvalidInput("Loop Entry in `for_each` mode requires `items`.")
            items = entry["items"]
            if _is_reference(items, context):
                validate_reference(items, context)
            elif "separator" in entry:
                raise InvalidInput(
                    "Loop Entry `items` with `separator` should be a runtime "
                    "reference to text."
                )
            elif not isinstance(items, list):
                raise InvalidInput(
                    "Loop Entry `items` should be a list or runtime reference."
                )
            elif not all(_is_plain_item(item) for item in items):
                unsupported = next(item for item in items if not _is_plain_item(item))
                raise InvalidInput(
                    "Loop Entry `items` should hold text, numbers, booleans, null, "
                    f"lists or mappings; quote other values, is: {unsupported!r}."
                )
        elif mode in ("while", "until"):
            if "condition" not in entry:
                raise InvalidInput(f"Loop Entry in `{mode}` mode requires `condition`.")
            validate_condition_entry(entry["condition"], context)
            check = entry.get("check", "before")
            if check not in CONDITION_CHECKS:
                raise InvalidInput(
                    f"Loop Entry `check` should be one of {CONDITION_CHECKS}, "
                    f"is: {check!r}."
                )
        else:
            if "max_retries" in entry:
                _validate_integer_or_reference(
                    entry["max_retries"], "max_retries", context, 0
                )
            if "retry_delay_seconds" in entry:
                _validate_integer_or_reference(
                    entry["retry_delay_seconds"],
                    "retry_delay_seconds",
                    context,
                    0,
                    TIMEOUT_MAX,
                )

        if mode in ("while", "until") and "max_iterations" in entry:
            _validate_integer_or_reference(
                entry["max_iterations"], "max_iterations", context, 1
            )

    @classmethod
    def child_scopes(cls, entry: AnyEntry):
        scopes = [(LOOP_BODY_DESCRIPTOR, _body_steps(entry))]
        if _has_attempt_fail_steps(entry):
            scopes.append((LOOP_ATTEMPT_FAIL_DESCRIPTOR, entry["on_attempt_fail"]))
        return scopes

    @classmethod
    def compile(
        cls, compiler: CompileContext, _node_id: int, entry: AnyEntry
    ) -> AnyEntry:
        mode = entry["mode"]
        node = {
            "kind": cls.type_name,
            "unique_id": entry["unique_id"],
            "next": None,
            "on_success": None,
            "on_fail": None,
            "has_on_success": bool(entry.get("on_success")),
            "has_on_fail": bool(entry.get("on_fail")),
            "mode": mode,
        }
        if entry.get("fail_on_unhandled_error"):
            node["fail_on_unhandled_error"] = True
        if entry.get("continue_on_failed_pass"):
            node["continue_on_failed_pass"] = True
        if not _has_attempt_fail_steps(entry):
            # Every declared child scope must be present; the compiler fills it
            # only when the entry has attempt-fail steps.
            node[LOOP_ATTEMPT_FAIL_DESCRIPTOR.name] = []
        if mode in ("while", "until") and "max_iterations" in entry:
            node["max_iterations"] = compiler.compile_loop_value(
                entry["max_iterations"]
            )
        if mode == "count":
            node["count"] = compiler.compile_loop_value(entry["count"])
        elif mode == "for_each":
            node["items"] = compiler.compile_loop_value(entry["items"])
            if "separator" in entry:
                node["separator"] = entry["separator"]
        elif mode in ("while", "until"):
            node["condition"] = compiler.compile_condition(entry["condition"])
            if "check" in entry:
                node["check"] = entry["check"]
        else:
            for key in ("max_retries", "retry_delay_seconds"):
                if key in entry:
                    node[key] = compiler.compile_loop_value(entry[key])
        return node
