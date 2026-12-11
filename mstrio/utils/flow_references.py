"""Reference parsing and providers used by the Flow compiler and runtime."""

import re
from dataclasses import dataclass
from typing import Any

from .flow_nodes.base import InvalidInput

REFERENCE_PATTERN = r"^[a-zA-Z0-9_]+$"
_REFERENCE_RE = re.compile(REFERENCE_PATTERN)
LOOP_FIELDS_BY_MODE = {
    "count": ("index",),
    "for_each": ("index", "item"),
    "while": ("index",),
    "until": ("index",),
    "retry": ("index", "attempt"),
}


class FlowVariableExpression:
    """Deferred expression for a Flow variable in generated source."""

    def __init__(self, name: str):
        self.name = name


@dataclass(frozen=True)
class ParsedReference:
    """A validated reference split into its provider and components."""

    kind: str
    name: str
    field: str | None = None


class ReferenceProvider:
    """Describe one family of references understood by Flow."""

    def __init__(self, name: str, fields: tuple[str, ...] = ()):
        self.name = name
        self.fields = fields

    def parse(
        self,
        parts: list[str],
        context: Any | None = None,
    ) -> ParsedReference | None:
        if self.name == "flow_var":
            if len(parts) == 1 and _REFERENCE_RE.fullmatch(parts[0]):
                return ParsedReference(self.name, parts[0])
            return None

        if self.name == "step":
            if len(parts) == 1 and parts[0] in self.fields:
                return ParsedReference(self.name, "", parts[0])
            return None

        if (
            len(parts) == 2
            and _REFERENCE_RE.fullmatch(parts[0])
            and parts[1] in self.fields
        ):
            if context is not None and not context.is_loop_field_available(
                parts[0], parts[1]
            ):
                raise InvalidInput(
                    f"Loop variable reference '{self.name}.{parts[0]}.{parts[1]}' "
                    "is not available in this scope."
                )
            return ParsedReference(self.name, parts[0], parts[1])
        return None


REFERENCE_PROVIDERS = (
    ReferenceProvider("flow_var"),
    ReferenceProvider("step", ("stdout", "stderr", "return", "error", "exit_code")),
    ReferenceProvider("loop_var", ("index", "item", "attempt")),
)


def _build_provider_registry(
    providers: tuple[ReferenceProvider, ...],
) -> dict[str, ReferenceProvider]:
    registry: dict[str, ReferenceProvider] = {}
    for provider in providers:
        if provider.name in registry:
            raise RuntimeError(f"Duplicate Flow reference provider: '{provider.name}'.")
        registry[provider.name] = provider
    return registry


PROVIDERS = _build_provider_registry(REFERENCE_PROVIDERS)


def parse_reference(reference: Any, context: Any | None = None) -> ParsedReference:
    """Parse and validate a Flow reference."""
    if not isinstance(reference, str):
        raise InvalidInput(f"Variable source should be a string, is: {reference}.")

    parts = reference.split(".")
    if len(parts) < 2:
        raise InvalidInput(
            f"Variable source should be in format 'key.ref', is: {reference}."
        )

    source = parts.pop(0)
    provider = PROVIDERS.get(source)
    if provider is None and _REFERENCE_RE.fullmatch(source):
        provider = PROVIDERS["step"]
    parsed = provider.parse(parts, context) if provider is not None else None
    if parsed is not None:
        if parsed.kind == "step":
            return ParsedReference(parsed.kind, source, parsed.field)
        return parsed

    raise InvalidInput(
        "Variable source should be either reference to Flow variable in "
        "format 'flow_var.var_name', reference to previous step output in "
        "format 'step_id.stdout', 'step_id.stderr', 'step_id.return', "
        "'step_id.error' or 'step_id.exit_code', or "
        "reference to a visible loop variable in format "
        "'loop_var.loop_id.index', 'loop_var.loop_id.item' or "
        f"'loop_var.loop_id.attempt', is: {reference}."
    )


def validate_reference(reference: Any, context: Any | None = None) -> None:
    """Validate a reference without returning its parsed representation."""
    parse_reference(reference, context)


def compile_reference(
    reference: str,
    context: Any | None = None,
) -> tuple[Any, ...]:
    """Compile a reference into the small runtime representation."""
    parsed = parse_reference(reference, context)
    if parsed.kind == "flow_var":
        return ("flow_var", FlowVariableExpression(parsed.name))
    if parsed.kind == "step":
        return ("step", parsed.name, parsed.field)
    return ("loop_var", parsed.name, parsed.field)


def emit_reference(reference: str) -> str:
    """Return the source expression used for a legacy direct reference."""
    parsed = parse_reference(reference)
    if parsed.kind == "flow_var":
        return f"${parsed.name}"
    if parsed.kind == "step":
        if parsed.field == "exit_code":
            return f"_get_script_exit_code(glob['_{parsed.name}'])"
        property_name = {
            "stdout": "execution_stdout",
            "stderr": "execution_stderr",
            "return": "execution_result",
            "error": "execution_pod_executor_message",
        }[parsed.field]
        return f"glob['_{parsed.name}'].{property_name}"
    return f"loop_var.{parsed.name}.{parsed.field}"
