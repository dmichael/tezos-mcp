"""Tests for markdown/RST spec compiler."""

import tempfile
from pathlib import Path

from tezos_mcp.indexer.compiler import compile_octez_doc, compile_tzip


SAMPLE_TZIP = """\
# TZIP-012: FA2 - Multi-Asset Interface

**Status:** Final
**Authors:** John Doe, Jane Smith
**Created:** 2020-01-15

## Abstract

FA2 proposes a unified token contract interface supporting multiple asset types.

## Motivation

The Tezos ecosystem needs a standard token interface.

## Specification

### Transfer

The transfer entrypoint allows batch transfers.
"""


def test_compile_tzip_extracts_title():
    with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False) as f:
        f.write(SAMPLE_TZIP)
        f.flush()
        doc = compile_tzip(Path(f.name))

    assert doc is not None
    assert "FA2" in doc.title


def test_compile_tzip_extracts_metadata():
    with tempfile.NamedTemporaryFile(
        suffix=".md", mode="w", delete=False, prefix="tzip-12"
    ) as f:
        f.write(SAMPLE_TZIP)
        f.flush()
        doc = compile_tzip(Path(f.name))

    assert doc is not None
    assert doc.metadata.get("status") == "Final"


def test_compile_tzip_extracts_sections():
    with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False) as f:
        f.write(SAMPLE_TZIP)
        f.flush()
        doc = compile_tzip(Path(f.name))

    assert doc is not None
    assert len(doc.sections) >= 3
    headings = [s["heading"] for s in doc.sections]
    assert "Abstract" in headings or any("Abstract" in h for h in headings)


def test_compile_tzip_extracts_abstract():
    with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False) as f:
        f.write(SAMPLE_TZIP)
        f.flush()
        doc = compile_tzip(Path(f.name))

    assert doc is not None
    assert "abstract" in doc.metadata
    assert "unified" in doc.metadata["abstract"].lower()


SAMPLE_RST = """\
Shell Architecture
==================

The shell is responsible for networking and storage.

P2P Layer
---------

The P2P layer handles peer discovery and message passing.
"""


def test_compile_octez_doc_rst():
    with tempfile.NamedTemporaryFile(suffix=".rst", mode="w", delete=False) as f:
        f.write(SAMPLE_RST)
        f.flush()
        doc = compile_octez_doc(Path(f.name))

    assert doc is not None
    assert doc.doc_type == "octez_doc"
    assert len(doc.sections) >= 1


SAMPLE_MD_DOC = """\
# RPC Reference

## GET /chains/main/blocks/head

Returns the current head block.

## POST /injection/operation

Injects an operation.
"""


def test_compile_octez_doc_markdown():
    with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False) as f:
        f.write(SAMPLE_MD_DOC)
        f.flush()
        doc = compile_octez_doc(Path(f.name))

    assert doc is not None
    assert doc.doc_type == "octez_doc"
    assert len(doc.sections) >= 2


def test_compile_tzip_nonexistent_file():
    doc = compile_tzip(Path("/nonexistent/path.md"))
    assert doc is None


def test_compile_octez_doc_nonexistent_file():
    doc = compile_octez_doc(Path("/nonexistent/path.rst"))
    assert doc is None
