"""OCaml source code parser with tree-sitter primary and regex fallback."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from ..logging import get_logger

logger = get_logger("ocaml_compiler")


@dataclass
class ExtractedItem:
    """An extracted OCaml code element."""

    name: str
    kind: str  # "function", "type", "module", "module_type", "val", "constant"
    body: str
    doc_comment: str = ""
    signature: str = ""
    source_file: str = ""
    line_number: int = 0
    metadata: dict = field(default_factory=dict)


# Check for tree-sitter availability
_TREE_SITTER_AVAILABLE = False
try:
    import tree_sitter_ocaml as tsocaml
    from tree_sitter import Language, Parser

    _TREE_SITTER_AVAILABLE = True
    logger.debug("tree-sitter-ocaml available")
except ImportError:
    logger.debug("tree-sitter-ocaml not available, using regex fallback")


def parse_file(path: Path) -> list[ExtractedItem]:
    """Parse an OCaml file and extract definitions.

    Uses tree-sitter if available, otherwise falls back to regex.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        logger.warning("Cannot read %s: %s", path, e)
        return []

    is_mli = path.suffix == ".mli"

    if _TREE_SITTER_AVAILABLE:
        items = _parse_with_tree_sitter(text, is_mli)
    else:
        items = _parse_with_regex(text, is_mli)

    # Annotate with source file info
    for item in items:
        item.source_file = str(path)
        # Classify OCaml module patterns
        stem = path.stem
        if stem.endswith("_repr"):
            item.metadata["module_role"] = "data_types"
        elif stem.endswith("_storage"):
            item.metadata["module_role"] = "state_management"
        elif stem.endswith("_services"):
            item.metadata["module_role"] = "rpc_handlers"

    return items


def parse_source(text: str, is_mli: bool = False) -> list[ExtractedItem]:
    """Parse OCaml source text (for testing without file I/O)."""
    if _TREE_SITTER_AVAILABLE:
        return _parse_with_tree_sitter(text, is_mli)
    return _parse_with_regex(text, is_mli)


# --- Tree-sitter parser ---


def _parse_with_tree_sitter(text: str, is_mli: bool) -> list[ExtractedItem]:
    """Parse OCaml using tree-sitter AST."""
    language = Language(tsocaml.language_ocaml() if not is_mli else tsocaml.language_ocaml_interface())
    parser = Parser(language)
    tree = parser.parse(text.encode())

    items: list[ExtractedItem] = []
    _walk_tree(tree.root_node, text, items, is_mli)
    return items


def _walk_tree(node, text: str, items: list[ExtractedItem], is_mli: bool) -> None:
    """Recursively walk tree-sitter AST to extract definitions."""
    for child in node.children:
        node_type = child.type

        if node_type == "value_definition":
            _extract_ts_let(child, text, items)
        elif node_type == "type_definition":
            _extract_ts_type(child, text, items)
        elif node_type in ("module_definition", "module_type_definition"):
            _extract_ts_module(child, text, items, node_type)
        elif node_type == "value_specification" and is_mli:
            _extract_ts_val(child, text, items)
        else:
            # Recurse into structure items
            _walk_tree(child, text, items, is_mli)


def _extract_ts_let(node, text: str, items: list[ExtractedItem]) -> None:
    """Extract a let binding from a tree-sitter node."""
    body = text[node.start_byte : node.end_byte]
    # Find the binding name
    name_match = re.match(r"let\s+(?:rec\s+)?([a-z_][a-z0-9_']*)", body)
    if not name_match:
        return

    name = name_match.group(1)
    doc = _find_preceding_doc_comment(text, node.start_byte)

    # Detect constants (simple let bindings with no parameters)
    is_constant = bool(re.match(r"let\s+[a-z_][a-z0-9_']*\s*=\s*\S", body))
    kind = "constant" if is_constant and not "fun " in body and not "function" in body else "function"

    items.append(
        ExtractedItem(
            name=name,
            kind=kind,
            body=body[:3000],
            doc_comment=doc,
            line_number=node.start_point[0] + 1,
        )
    )


def _extract_ts_type(node, text: str, items: list[ExtractedItem]) -> None:
    """Extract a type definition from a tree-sitter node."""
    body = text[node.start_byte : node.end_byte]
    name_match = re.match(r"type\s+(?:\w+\s+)*?([a-z_][a-z0-9_']*)", body)
    if not name_match:
        return

    name = name_match.group(1)
    doc = _find_preceding_doc_comment(text, node.start_byte)

    items.append(
        ExtractedItem(
            name=name,
            kind="type",
            body=body[:3000],
            doc_comment=doc,
            line_number=node.start_point[0] + 1,
        )
    )


def _extract_ts_module(
    node, text: str, items: list[ExtractedItem], node_type: str
) -> None:
    """Extract a module definition from a tree-sitter node."""
    body = text[node.start_byte : node.end_byte]
    kind = "module_type" if "type" in node_type else "module"
    name_match = re.match(rf"module\s+(?:type\s+)?([A-Z][a-zA-Z0-9_]*)", body)
    if not name_match:
        return

    name = name_match.group(1)
    doc = _find_preceding_doc_comment(text, node.start_byte)

    items.append(
        ExtractedItem(
            name=name,
            kind=kind,
            body=body[:3000],
            doc_comment=doc,
            line_number=node.start_point[0] + 1,
        )
    )


def _extract_ts_val(node, text: str, items: list[ExtractedItem]) -> None:
    """Extract a val declaration from a tree-sitter node (.mli)."""
    body = text[node.start_byte : node.end_byte]
    name_match = re.match(r"val\s+([a-z_][a-z0-9_']*)", body)
    if not name_match:
        return

    name = name_match.group(1)
    doc = _find_preceding_doc_comment(text, node.start_byte)

    items.append(
        ExtractedItem(
            name=name,
            kind="val",
            body=body[:3000],
            doc_comment=doc,
            signature=body.strip(),
            line_number=node.start_point[0] + 1,
        )
    )


def _find_preceding_doc_comment(text: str, byte_offset: int) -> str:
    """Find an OCaml doc comment (** ... *) immediately before a definition."""
    preceding = text[:byte_offset].rstrip()
    match = re.search(r"\(\*\*(.*?)\*\)\s*$", preceding, re.DOTALL)
    if match:
        return match.group(1).strip()
    return ""


# --- Regex fallback parser ---


def _parse_with_regex(text: str, is_mli: bool) -> list[ExtractedItem]:
    """Parse OCaml source using regex patterns (fallback when tree-sitter unavailable)."""
    items: list[ExtractedItem] = []

    lines = text.split("\n")
    # Pre-compute doc comments by line
    doc_comments = _extract_doc_comments(text)

    # Extract let bindings (including let rec)
    for match in re.finditer(
        r"^(let\s+(?:rec\s+)?([a-z_][a-z0-9_']*)\b.*?)(?=\n(?:let |type |module |val |end\b|\Z))",
        text,
        re.MULTILINE | re.DOTALL,
    ):
        name = match.group(2)
        body = match.group(1).strip()
        line_num = text[: match.start()].count("\n") + 1
        doc = doc_comments.get(line_num - 1, "")

        # Detect constants vs functions
        has_params = bool(re.search(r"let\s+(?:rec\s+)?\w+\s+\w+", body))
        has_fun = "fun " in body or "function " in body
        kind = "function" if has_params or has_fun else "constant"

        items.append(
            ExtractedItem(
                name=name,
                kind=kind,
                body=body[:3000],
                doc_comment=doc,
                line_number=line_num,
            )
        )

    # Extract type definitions
    for match in re.finditer(
        r"^(type\s+(?:\w+\s+)*?([a-z_][a-z0-9_']*)\b.*?)(?=\n(?:let |type |module |val |end\b|\Z))",
        text,
        re.MULTILINE | re.DOTALL,
    ):
        name = match.group(2)
        body = match.group(1).strip()
        line_num = text[: match.start()].count("\n") + 1
        doc = doc_comments.get(line_num - 1, "")

        items.append(
            ExtractedItem(
                name=name,
                kind="type",
                body=body[:3000],
                doc_comment=doc,
                line_number=line_num,
            )
        )

    # Extract val declarations (.mli files)
    if is_mli:
        for match in re.finditer(
            r"^(val\s+([a-z_][a-z0-9_']*)\s*:\s*[^\n]+(?:\n\s+[^\n]+)*)",
            text,
            re.MULTILINE,
        ):
            name = match.group(2)
            body = match.group(1).strip()
            line_num = text[: match.start()].count("\n") + 1
            doc = doc_comments.get(line_num - 1, "")

            items.append(
                ExtractedItem(
                    name=name,
                    kind="val",
                    body=body[:3000],
                    doc_comment=doc,
                    signature=body,
                    line_number=line_num,
                )
            )

    # Extract module definitions
    for match in re.finditer(
        r"^(module\s+(?:type\s+)?([A-Z][a-zA-Z0-9_]*)\b[^\n]*)",
        text,
        re.MULTILINE,
    ):
        name = match.group(2)
        body = match.group(1).strip()
        kind = "module_type" if "module type" in body else "module"
        line_num = text[: match.start()].count("\n") + 1
        doc = doc_comments.get(line_num - 1, "")

        items.append(
            ExtractedItem(
                name=name,
                kind=kind,
                body=body[:3000],
                doc_comment=doc,
                line_number=line_num,
            )
        )

    return items


def _extract_doc_comments(text: str) -> dict[int, str]:
    """Extract doc comments and map them to the line after each comment.

    Returns dict of {line_number: doc_comment_text}.
    """
    comments: dict[int, str] = {}
    for match in re.finditer(r"\(\*\*(.*?)\*\)", text, re.DOTALL):
        comment_text = match.group(1).strip()
        end_line = text[: match.end()].count("\n")
        # Map to the next non-empty line
        comments[end_line + 1] = comment_text
    return comments


def compile_ocaml_source(
    source_dir: Path, protocol_name: str | None = None
) -> list[ExtractedItem]:
    """Parse all OCaml files in a directory tree.

    Args:
        source_dir: Root directory containing .ml/.mli files
        protocol_name: Protocol name for metadata tagging
    """
    items: list[ExtractedItem] = []

    for suffix in ["*.ml", "*.mli"]:
        for path in source_dir.rglob(suffix):
            file_items = parse_file(path)
            if protocol_name:
                for item in file_items:
                    item.metadata["protocol"] = protocol_name
            items.extend(file_items)

    logger.info(
        "Extracted %d items from %s (protocol=%s)", len(items), source_dir, protocol_name
    )
    return items
