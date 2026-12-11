import datetime as dt
import json
import threading as t
import time
from contextlib import ExitStack, suppress

from mstrio import config
from mstrio.connection import Connection, get_connection  # noqa: F401
from mstrio.python_execution import (  # noqa: F401
    ExecutionStatus,
    Script,
    VariableAnswer,
    VariableType,
)

config.verbose = False
config.delay_between_polling = 10
glob = {}
_NODE_HANDLERS = {}
log_lock = t.Lock()
_script_stop_lock = t.Lock()
_script_stop_requests = {}
_MISSING = object()
_PARALLEL_CANCELLATION_GRACE_SECONDS = 30
_control_signal_lock = t.Lock()
_control_signal_sequence = 0


def _next_control_signal_sequence():
    global _control_signal_sequence
    with _control_signal_lock:
        sequence = _control_signal_sequence
        _control_signal_sequence += 1
    return sequence


class FlowControlSignal(RuntimeError):
    """Base signal for non-local Flow control."""

    def __init__(self, *args):
        super().__init__(*args)
        self.sequence = _next_control_signal_sequence()

    def resolve(self):
        """Resolve the signal at the root Flow boundary."""
        raise NotImplementedError


class FlowExecutionAborted(RuntimeError):
    pass


class UnconfiguredStepError(RuntimeError):
    """An unconfigured step failed without `on_fail`: the run fails."""


class ScopeState:
    def __init__(self, loop_frames=None):
        self.last_script_error = None
        self.loop_frames = list(loop_frames or ())
        # True only in a loop pass: the loop, not fail_on_unhandled_error,
        # handles step failures there.
        self.loop_pass = False

    def child(self):
        child = ScopeState(self.loop_frames)
        child.last_script_error = self.last_script_error
        return child


def log(key, unique_id, data=None):
    with log_lock:
        if isinstance(data, dict):
            data = json.dumps(data).replace(r"\n", r"\\n")
        txt = f"{key} | {unique_id} | {data or '-'}"
        print(txt)


_parallel_thread_state = t.local()


class ParallelExecutionContext:
    def __init__(self, timeout_seconds, parent=None, loop_frames=None):
        start_time = time.monotonic()
        own_deadline = start_time + timeout_seconds
        self.deadline = (
            min(own_deadline, parent.deadline) if parent is not None else own_deadline
        )
        self.effective_timeout_seconds = round(max(0.0, self.deadline - start_time), 3)
        self.parent = parent
        self.loop_frames = list(
            loop_frames
            if loop_frames is not None
            else getattr(parent, "loop_frames", ())
        )
        self.cancelled = t.Event()
        self.active_scripts = {}
        self.cancellation_threads = []
        self._stop_requested_scripts = set()
        self.lock = t.Lock()

    def remaining_seconds(self):
        return max(0.0, self.deadline - time.monotonic())

    def contexts(self):
        context = self
        while context is not None:
            yield context
            context = context.parent

    def register_script(self, script):
        timed_out = False
        for context in self.contexts():
            with context.lock:
                context.active_scripts[id(script)] = script
                timed_out = timed_out or (
                    context.cancelled.is_set() or context.remaining_seconds() <= 0
                )

        if timed_out:
            self.unregister_script(script)
            _request_script_stop(script, self.contexts())
            raise TimeoutError("Parallel execution exceeded its completion timeout.")

    def unregister_script(self, script):
        for context in self.contexts():
            with context.lock:
                context.active_scripts.pop(id(script), None)

    def cancel(self):
        with self.lock:
            if any(
                context.cancelled.is_set()
                for context in self.contexts()
                if context is not self
            ):
                return list(self.cancellation_threads)

            if not self.cancelled.is_set():
                self.cancelled.set()

            if self.cancellation_threads and any(
                thread.is_alive() for thread in self.cancellation_threads
            ):
                return list(self.cancellation_threads)

            scripts = [
                script
                for script in self.active_scripts.values()
                if id(script) not in self._stop_requested_scripts
            ]
            requested_script_ids = {id(script) for script in scripts}
            self._stop_requested_scripts.update(requested_script_ids)
            contexts = tuple(self.contexts())
            for context in contexts:
                if context is self:
                    continue
                with context.lock:
                    context._stop_requested_scripts.update(requested_script_ids)
            self.cancellation_threads = [
                t.Thread(
                    target=_stop_script_execution,
                    args=(script, contexts),
                    daemon=True,
                )
                for script in scripts
            ]
            for thread in self.cancellation_threads:
                thread.start()

            return list(self.cancellation_threads)

    def check_cancelled(self):
        for context in self.contexts():
            if context.cancelled.is_set() or context.remaining_seconds() <= 0:
                context.cancel()
                raise TimeoutError(
                    "Parallel execution exceeded its completion timeout."
                )


def _stop_script_execution(script, contexts=()):
    script_id = id(script)
    with _script_stop_lock:
        if script_id in _script_stop_requests:
            return
        _script_stop_requests[script_id] = script

    failed = False
    try:
        script.stop_execution()
    except Exception:
        failed = True
    finally:
        with _script_stop_lock:
            _script_stop_requests.pop(script_id, None)
    if failed:
        for context in contexts:
            with context.lock:
                context._stop_requested_scripts.discard(script_id)


def _request_script_stop(script, contexts):
    contexts = tuple(contexts)
    script_id = id(script)
    with ExitStack() as stack:
        for context in contexts:
            stack.enter_context(context.lock)
        if any(script_id in context._stop_requested_scripts for context in contexts):
            return
        for context in contexts:
            context._stop_requested_scripts.add(script_id)
    _stop_script_execution(script, contexts)


def _current_parallel_context():
    return getattr(_parallel_thread_state, "context", None)


def _check_parallel_cancelled():
    if context := _current_parallel_context():
        context.check_cancelled()


def _flow_sleep(duration):
    context = _current_parallel_context()
    if context is None:
        time.sleep(duration)
        return

    context.check_cancelled()
    wait_seconds = min(duration, context.remaining_seconds())
    context.cancelled.wait(wait_seconds)
    context.check_cancelled()


def _wait_for_flow_script(script):
    context = _current_parallel_context()
    if context is None:
        # One step waits at a time here, so a short poll adds little server
        # load; parallel branches keep the configured delay.
        return script.wait_for_execution_finish(pipe_logs=False, interval=2)

    context.register_script(script)
    try:
        return script.wait_for_execution_finish(pipe_logs=False)
    finally:
        context.unregister_script(script)


def _join_threads_until(threads, deadline):
    for thread in threads:
        thread.join(max(0.0, deadline - time.monotonic()))


class PropagatingThread(t.Thread):
    def run(self):
        self._propagated_exception = None
        self._finished_at = None
        try:
            self._target(*self._args, **self._kwargs)
        except Exception as error:
            self._propagated_exception = error
        finally:
            self._finished_at = time.monotonic()

    def join(self, timeout=None):
        super().join(timeout)
        return None if self.is_alive() else self._propagated_exception


def _get_script_exit_code(script):
    value = getattr(script, "execution_exit_code", None)
    if value is not None:
        try:
            return validate_exit_code(value)  # noqa: F821
        except ValueError:
            pass

    status = getattr(script, "execution_status", None)
    if status is None or not ExecutionStatus.is_done(status):
        return None
    return 1 if ExecutionStatus.is_error(status) else 0


def _resolve_step_output(step_id, output):
    script = glob.get(f"_{step_id}", _MISSING)
    if script is _MISSING:
        return _MISSING

    if output == "stdout":
        return script.execution_stdout
    if output == "stderr":
        return script.execution_stderr
    if output == "return":
        return script.execution_result
    if output == "error":
        return script.execution_pod_executor_message
    if output == "exit_code":
        return _get_script_exit_code(script)
    raise ValueError(f"Unknown step output: {output}.")


def _resolve_reference(reference, state=None):
    kind = reference[0]
    if kind == "flow_var":
        return reference[1]()
    if kind == "step":
        return _resolve_step_output(reference[1], reference[2])
    if state is None:
        return _MISSING
    for frame in reversed(state.loop_frames):
        if frame["loop_id"] == reference[1]:
            return frame.get(reference[2], _MISSING)
    return _MISSING


def _resolve_variable_answer(value, state=None):
    kind = value[0]
    if kind == "default":
        return VariableAnswer.KEEP_GLOBAL_DEFAULT
    if kind == "literal":
        return value[1]
    if kind == "fallback":
        source = _resolve_reference(value[1], state)
        if source is _MISSING or source is None:
            return _resolve_variable_answer(value[2], state)
        return source

    result = _resolve_reference(value, state)
    if result is _MISSING:
        raise KeyError(f"Unknown step output reference: {value[1]}")
    return result


def _serialize_text_value(name, value):
    if isinstance(value, str):
        return value
    if isinstance(value, dt.date):
        return value.isoformat()
    try:
        return json.dumps(value, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Cannot serialize answer for script variable '{name}' as JSON."
        ) from error


def _serialize_variable_answer(name, value, variable):
    if VariableAnswer.is_keep_default_flag(value):
        return value
    if variable is not None:
        if VariableAnswer.is_of_valid_type(variable, value):
            return value
        if variable.multiple and variable.type == VariableType.TEXT:
            items = value
            if isinstance(items, str):
                # Leave legacy list strings to Script's validation.
                with suppress(json.JSONDecodeError):
                    items = json.loads(items)
            if isinstance(items, (list, tuple)):
                return [
                    _serialize_text_value(f"{name}[{index}]", item)
                    for index, item in enumerate(items)
                ]
    return _serialize_text_value(name, value)


def _build_variable_answers(variables, script=None, state=None):
    if not variables:
        return None

    script_variables = script.get_variables() if script is not None else ()
    answers = {}
    for name, reference in variables.items():
        answer = _resolve_variable_answer(reference, state)
        variable = VariableAnswer.get_variable_by_identifier(script_variables, name)
        answers[name] = _serialize_variable_answer(name, answer, variable)
    return answers


def _run_branch(graph, scope_id, context):
    previous_context = _current_parallel_context()
    _parallel_thread_state.context = context
    try:
        return _run_scope(
            graph,
            graph["scopes"][scope_id]["start"],
            ScopeState(getattr(context, "loop_frames", ())),
        )
    finally:
        _parallel_thread_state.context = previous_context


def _run_scope(graph, program_counter, state):
    """Run a scope; return the result of the last step it ran."""
    last_result = True
    while program_counter is not None:
        _check_parallel_cancelled()
        node = graph["nodes"][program_counter]
        try:
            handler = _NODE_HANDLERS[node["kind"]]
        except KeyError:
            raise RuntimeError(f"Unknown compiled Flow node: {node['kind']}.")
        result = handler(graph, node, state)
        if isinstance(result, tuple):
            program_counter, last_result = result
        else:
            program_counter = result
            last_result = True
    return last_result


def _run_flow(graph):
    try:
        return _run_scope(
            graph,
            graph["scopes"][graph["root_scope"]]["start"],
            ScopeState(),
        )
    except FlowControlSignal as signal:
        control_signal = signal
    # Resolve outside the handler to avoid chaining internal control signals.
    return control_signal.resolve()
