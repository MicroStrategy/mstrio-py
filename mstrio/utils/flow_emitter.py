"""Emit standalone Python source for a normalized Flow graph."""

import ast
from collections.abc import Callable
from functools import partial
from importlib import resources
from inspect import getsource
from math import isfinite
from textwrap import dedent
from textwrap import indent as _indent_orig
from typing import Any, Literal

from mstrio.utils.exit_code import validate_exit_code

from .flow_nodes.base import BaseNode, InvalidInput
from .flow_nodes.registry import NODE_SPECS
from .flow_references import FlowVariableExpression, emit_reference

INDENTATION = " " * 4
FLOW_ENGINE_RESOURCE = resources.files("mstrio.utils").joinpath("flow_engine.py")


def _exit_code_validator_source() -> str:
    """Embed the validator without runtime typing dependencies or arrows."""
    tree = ast.parse(getsource(validate_exit_code))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            node.returns = None
        elif isinstance(node, ast.arg):
            node.annotation = None
    return ast.unparse(tree)


GLOBALS = "\n\n".join(
    (
        FLOW_ENGINE_RESOURCE.read_text(encoding="utf-8").strip(),
        _exit_code_validator_source(),
    )
)
AnyEntry = dict[str, Any]

indent_once: Callable[[str], str] = partial(
    _indent_orig, prefix=INDENTATION, predicate=None
)


def _emit_literal(value: Any) -> str:
    if isinstance(value, FlowVariableExpression):
        return f"(lambda: ${value.name})"
    if isinstance(value, dict):
        return _emit_mapping(value)
    if isinstance(value, list):
        return "[" + ", ".join(_emit_literal(item) for item in value) + "]"
    if isinstance(value, tuple):
        content = ", ".join(_emit_literal(item) for item in value)
        if len(value) == 1:
            content += ","
        return "(" + content + ")"
    if isinstance(value, str):
        # The server replaces `$name` by text search over the whole Flow
        # script, string literals included, so no raw `$` may be emitted.
        return repr(value).replace("$", "\\x24")
    if isinstance(value, float) and not isfinite(value):
        # Python has no literal for these: the generated Flow would fail with
        # NameError when it starts.
        raise InvalidInput(f"Flow values should be finite numbers, is: {value}.")
    return repr(value)


def _emit_mapping(
    value: dict[Any, Any], overrides: dict[str, str] | None = None
) -> str:
    overrides = overrides or {}
    return (
        "{"
        + ", ".join(
            f"{_emit_literal(key)}: "
            f"{overrides[key] if key in overrides else _emit_literal(item)}"
            for key, item in value.items()
        )
        + "}"
    )


def _emit_graph_literal(graph: AnyEntry) -> str:
    nodes = [
        NODE_SPECS[node["kind"]].emit(node, _emit_mapping) for node in graph["nodes"]
    ]
    return _emit_mapping(graph, {"nodes": "[" + ", ".join(nodes) + "]"})


def merge_code_sections(sections: list[str]) -> str:
    return "\n".join(sections).strip()


def _defined_symbols(source: str) -> set[str]:
    tree = ast.parse(source, filename="<flow-engine>")
    symbols = set()

    def collect(statements):
        for statement in statements:
            if isinstance(
                statement,
                (ast.AsyncFunctionDef, ast.ClassDef, ast.FunctionDef),
            ):
                symbols.add(statement.name)
            elif isinstance(statement, (ast.Import, ast.ImportFrom)):
                symbols.update(
                    alias.asname or alias.name.split(".", 1)[0]
                    for alias in statement.names
                )
            elif isinstance(statement, ast.Assign):
                symbols.update(
                    target.id
                    for target in statement.targets
                    if isinstance(target, ast.Name)
                )
            elif isinstance(statement, ast.AnnAssign) and isinstance(
                statement.target, ast.Name
            ):
                symbols.add(statement.target.id)
            elif isinstance(statement, ast.If):
                collect(statement.body)
                collect(statement.orelse)
            elif isinstance(statement, ast.Try):
                collect(statement.body)
                for handler in statement.handlers:
                    collect(handler.body)
                collect(statement.orelse)
                collect(statement.finalbody)

    collect(tree.body)
    return symbols


ENGINE_SYMBOLS = _defined_symbols(GLOBALS)
RUNTIME_SUPPORT_SYMBOLS = set().union(
    *(
        _defined_symbols(node_spec.runtime_support_source_text.strip())
        for node_spec in NODE_SPECS.values()
        if node_spec.runtime_support_source_text
    )
)


def _validated_runtime_source(kind: str, node_spec: type[BaseNode]) -> str:
    source = dedent(node_spec.runtime_source()).strip()
    tree = ast.parse(source, filename=f"<{kind}-runtime>")
    function_names = {
        statement.name
        for statement in tree.body
        if isinstance(statement, (ast.AsyncFunctionDef, ast.FunctionDef))
    }
    handler_name = node_spec.runtime_handler_name
    if not handler_name or handler_name not in function_names:
        raise RuntimeError(
            f"Runtime source for node type '{kind}' does not define '{handler_name}'."
        )

    missing_helpers = set(node_spec.runtime_required_helpers) - (
        ENGINE_SYMBOLS | RUNTIME_SUPPORT_SYMBOLS | {"conn", "conn_lock"}
    )
    if missing_helpers:
        missing = ", ".join(sorted(missing_helpers))
        raise RuntimeError(
            f"Runtime source for node type '{kind}' requires unavailable "
            f"engine helpers: {missing}."
        )
    return source


def _runtime_support_sections(graph: AnyEntry) -> list[str]:
    node_kinds = {node["kind"] for node in graph["nodes"]}
    sources = {
        kind: dedent(node_spec.runtime_support_source_text).strip()
        for kind, node_spec in NODE_SPECS.items()
    }
    # A node may need helpers owned by another kind's support source, e.g. a
    # loop condition uses the decision helpers even without a decision step.
    available = ENGINE_SYMBOLS.union(
        *(_defined_symbols(sources[kind]) for kind in node_kinds if kind in sources)
    )
    missing = (
        set().union(
            *(
                NODE_SPECS[kind].runtime_required_helpers
                for kind in node_kinds
                if kind in NODE_SPECS
            )
        )
        - available
    )
    sections = []
    for kind, source in sources.items():
        if kind not in node_kinds and not missing & _defined_symbols(source):
            continue
        if source:
            try:
                ast.parse(source, filename=f"<{kind}-runtime-support>")
            except SyntaxError as error:
                raise SyntaxError(
                    f"Invalid runtime support source for node type '{kind}'."
                ) from error
            sections.append(source)
    return sections


def generate_code_for_connection(
    connection_entry: AnyEntry | Literal["get_connection"],
) -> str:
    if connection_entry == "get_connection":
        return "conn = get_connection(workstationData)\nconn_lock = t.Lock()"

    lines = ["conn = Connection("]
    for key, var_name in connection_entry.items():
        lines.append(indent_once(f"{key}=${var_name.removeprefix('flow_var.')},"))
    lines.append(")")
    lines.append("conn_lock = t.Lock()")
    return "\n".join(lines)


def build_variable_reference(reference: str) -> str:
    return emit_reference(reference)


def _runtime_sections(graph: AnyEntry) -> list[str]:
    node_kinds = {node["kind"] for node in graph["nodes"]}
    sections = []
    handlers = []
    for kind, node_spec in NODE_SPECS.items():
        if kind not in node_kinds:
            continue

        source = _validated_runtime_source(kind, node_spec)
        try:
            ast.parse(source, filename=f"<{kind}-runtime>")
        except SyntaxError as error:
            raise SyntaxError(
                f"Invalid runtime source for node type '{kind}'."
            ) from error

        sections.append(source)
        handlers.append(f"    {kind!r}: {node_spec.runtime_handler_name},")

    sections.append("_NODE_HANDLERS = {\n" + "\n".join(handlers) + "\n}")
    return sections


def emit_flow_code(
    graph: AnyEntry,
    connection_entry: AnyEntry | Literal["get_connection"] | None = None,
    include_globals: bool = True,
) -> str:
    sections = [GLOBALS] if include_globals else []
    if connection_entry is not None:
        sections.append(generate_code_for_connection(connection_entry))

    return merge_code_sections(
        [
            *sections,
            *_runtime_support_sections(graph),
            *_runtime_sections(graph),
            f"_FLOW_GRAPH = {_emit_graph_literal(graph)}",
            "_run_flow(_FLOW_GRAPH)",
        ]
    )
