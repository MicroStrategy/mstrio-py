"""Common contracts for Flow node specifications."""

from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, ClassVar, Protocol

AnyEntry = dict[str, Any]
EntrySteps = list[AnyEntry]
CompiledValue = tuple[Any, ...]
MappingEmitter = Callable[[AnyEntry, dict[str, str]], str]


class InvalidInput(ValueError):
    """Exception raised for invalid input in the Flow generator."""


class ValidationContext:
    """State accumulated while validating one Flow document."""

    def __init__(self) -> None:
        self.found_objects: set[tuple[str, str]] = set()
        self._loop_bindings: list[tuple[str, str]] = []

    def add_object(self, object_id: str, project_id: str) -> None:
        self.found_objects.add((object_id, project_id))

    @property
    def loop_bindings(self) -> tuple[tuple[str, str], ...]:
        """Return active lexical loop bindings from outermost to innermost."""
        return tuple(self._loop_bindings)

    def is_loop_field_available(self, loop_id: str, field: str) -> bool:
        """Return whether a loop field is visible and supported by its mode."""
        from ..flow_references import LOOP_FIELDS_BY_MODE

        for active_id, mode in reversed(self._loop_bindings):
            if active_id != loop_id:
                continue
            return field in LOOP_FIELDS_BY_MODE.get(mode, ())
        return False

    @contextmanager
    def loop_body(self, loop_id: str, mode: str) -> Iterator[None]:
        """Temporarily make a loop binding visible to its body."""
        if any(active_id == loop_id for active_id, _ in self._loop_bindings):
            raise InvalidInput(
                f"Loop unique_id '{loop_id}' is already active in this scope."
            )
        self._loop_bindings.append((loop_id, mode))
        try:
            yield
        finally:
            self._loop_bindings.pop()

    @contextmanager
    def child_scope(self, entry: AnyEntry, descriptor: "ChildScopeDescriptor"):
        """Enter the lexical context associated with a child execution scope."""
        if descriptor.scope_kind == "loop_body" and entry.get("type") == "loop":
            with self.loop_body(entry["unique_id"], entry["mode"]):
                yield
            return
        yield


class CompileContext(Protocol):
    """Compiler services exposed to node specifications."""

    def get_step_id(self, step: AnyEntry, node_id: int) -> str: ...

    def compile_variable(self, value: Any) -> CompiledValue: ...

    def compile_condition(self, condition: AnyEntry) -> CompiledValue: ...

    def compile_loop_value(self, value: Any) -> Any: ...


@dataclass(frozen=True)
class ChildScopeDescriptor:
    """Describe one family of nested execution scopes owned by a node."""

    name: str
    source_key: str
    scope_kind: str = "nested"
    ownership: str = "node"


@dataclass(frozen=True)
class ControlFlowSpec:
    """Declarative control-flow capabilities for one node type."""

    outcomes: tuple[str, ...] = ()
    fallthrough: bool = True
    terminal: bool = False
    reference_target: bool = False
    child_scopes: tuple[ChildScopeDescriptor, ...] = ()


ChildScopeEntry = tuple[ChildScopeDescriptor, EntrySteps]
OutcomeEntry = tuple[str, EntrySteps]


class BaseNode:
    """Contract implemented by every supported Flow node type."""

    type_name: ClassVar[str]
    control_flow: ClassVar[ControlFlowSpec] = ControlFlowSpec()
    runtime_handler_name: ClassVar[str | None] = None
    runtime_support_source_text: ClassVar[str] = ""
    runtime_source_text: ClassVar[str] = ""
    runtime_required_helpers: ClassVar[tuple[str, ...]] = ()
    provides_failure_reason: ClassVar[bool] = False

    @classmethod
    def validate(
        cls,
        entry: AnyEntry,
        previous_entry: AnyEntry | None,
        context: ValidationContext,
    ) -> None:
        """Validate fields specific to this node type."""
        raise NotImplementedError

    @classmethod
    def child_scopes(cls, entry: AnyEntry) -> Iterable[ChildScopeEntry]:
        """Return nested step lists and their scope descriptors."""
        return ()

    @classmethod
    def outcome_step_lists(cls, entry: AnyEntry) -> Iterable[OutcomeEntry]:
        """Return outcome names mapped to their nested step lists."""
        return (
            (outcome, entry[outcome])
            for outcome in cls.control_flow.outcomes
            if outcome in entry
        )

    @classmethod
    def compile(
        cls, compiler: CompileContext, node_id: int, entry: AnyEntry
    ) -> AnyEntry:
        """Compile this node into a normalized graph record."""
        raise NotImplementedError

    @classmethod
    def emit(cls, node: AnyEntry, emit_mapping: MappingEmitter) -> str:
        """Emit this node's graph record as Python source."""
        return emit_mapping(node, {})

    @classmethod
    def runtime_source(cls) -> str:
        """Return the embeddable runtime source for this node."""
        return cls.runtime_source_text.strip()
