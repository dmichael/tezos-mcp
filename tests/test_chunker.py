"""Tests for document chunking."""

from tezos_mcp.indexer.chunker import (
    Chunk,
    chunk_ocaml_items,
    chunk_octez_doc,
    chunk_tzip,
    generate_chunk_id,
)
from tezos_mcp.indexer.ocaml_compiler import ExtractedItem


def test_generate_chunk_id_deterministic():
    id1 = generate_chunk_id("tzip", "proposals/tzip-12/tzip-12.md", 0, "hello world")
    id2 = generate_chunk_id("tzip", "proposals/tzip-12/tzip-12.md", 0, "hello world")
    assert id1 == id2


def test_generate_chunk_id_format():
    cid = generate_chunk_id("tzip", "test.md", 5, "content")
    assert cid.startswith("tez:tzip:")
    parts = cid.split(":")
    assert len(parts) == 5


def test_generate_chunk_id_different_content():
    id1 = generate_chunk_id("tzip", "test.md", 0, "content A")
    id2 = generate_chunk_id("tzip", "test.md", 0, "content B")
    assert id1 != id2


def test_chunk_tzip():
    doc = {
        "title": "FA2 - Multi-Asset Interface",
        "source_path": "proposals/tzip-12/tzip-12.md",
        "doc_type": "tzip",
        "sections": [
            {"heading": "Abstract", "level": 2, "content": "FA2 is a token standard."},
            {"heading": "Motivation", "level": 2, "content": "We need a unified token interface."},
        ],
        "metadata": {"tzip_number": 12, "status": "Final"},
    }
    chunks = chunk_tzip(doc)
    assert len(chunks) == 2
    assert all(c.chunk_type == "tzip" for c in chunks)
    assert all(c.repo == "tzip" for c in chunks)
    assert chunks[0].metadata.get("tzip_number") == 12


def test_chunk_octez_doc():
    doc = {
        "title": "Shell Architecture",
        "source_path": "docs/shell/architecture.rst",
        "doc_type": "octez_doc",
        "sections": [
            {"heading": "Overview", "level": 1, "content": "The shell handles networking."},
        ],
        "metadata": {},
    }
    chunks = chunk_octez_doc(doc)
    assert len(chunks) == 1
    assert chunks[0].chunk_type == "octez_doc"
    assert chunks[0].metadata.get("title") == "Shell Architecture"


def test_chunk_tzip_empty_sections():
    doc = {
        "title": "Empty",
        "source_path": "test.md",
        "doc_type": "tzip",
        "sections": [{"heading": "Empty", "level": 1, "content": ""}],
        "metadata": {},
    }
    chunks = chunk_tzip(doc)
    assert len(chunks) == 0


def test_chunk_ocaml_items():
    items = [
        ExtractedItem(
            name="apply_operation",
            kind="function",
            body="let apply_operation ctxt op = ...",
            doc_comment="Apply an operation",
            source_file="src/proto_alpha/lib_protocol/apply.ml",
            line_number=42,
        ),
        ExtractedItem(
            name="operation_result",
            kind="type",
            body="type operation_result = Applied | Failed",
            source_file="src/proto_alpha/lib_protocol/apply.ml",
            line_number=10,
        ),
    ]
    chunks = chunk_ocaml_items(items, protocol="alpha")
    assert len(chunks) == 2

    func_chunk = next(c for c in chunks if c.chunk_type == "ocaml_function")
    assert func_chunk.protocol == "alpha"
    assert func_chunk.metadata["function_name"] == "apply_operation"

    type_chunk = next(c for c in chunks if c.chunk_type == "ocaml_type")
    assert type_chunk.metadata["type_name"] == "operation_result"


def test_chunk_ocaml_truncation():
    """Large OCaml items should be truncated at 3000 chars."""
    item = ExtractedItem(
        name="huge_function",
        kind="function",
        body="let huge_function x = " + "a" * 5000,
        source_file="test.ml",
        line_number=1,
    )
    chunks = chunk_ocaml_items([item])
    assert len(chunks) == 1
    assert len(chunks[0].content) <= 3100  # 3000 + some doc comment overhead
