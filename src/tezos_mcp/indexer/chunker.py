"""Document chunking for embedding and search."""

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from ..logging import get_logger

logger = get_logger("chunker")


@dataclass(frozen=True)
class Chunk:
    """A single chunk ready for embedding."""

    content: str
    source: str  # Repo-relative file path
    protocol: str | None  # Protocol name (replaces "fork" from ethereum-mcp)
    section: str | None
    chunk_type: str  # tzip, protocol_spec, octez_doc, ocaml_function, ocaml_type, etc.
    metadata: dict
    repo: str = ""
    chunk_id: str = ""


def generate_chunk_id(
    source_type: str, source_file: str, chunk_index: int, content: str
) -> str:
    """Generate deterministic chunk ID.

    Format: tez:{source_type}:{path_hash}:{index:04d}:{content_hash}
    """
    path_hash = hashlib.sha256(source_file.encode()).hexdigest()[:8]
    content_hash = hashlib.sha256(content.encode()).hexdigest()[:8]
    return f"tez:{source_type}:{path_hash}:{chunk_index:04d}:{content_hash}"


def chunk_tzip(doc_json: dict, chunk_size: int = 1000, chunk_overlap: int = 200) -> list[Chunk]:
    """Chunk a compiled TZIP document."""
    chunks: list[Chunk] = []
    source_path = doc_json.get("source_path", "")
    metadata = doc_json.get("metadata", {})
    tzip_number = metadata.get("tzip_number")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )

    for i, section in enumerate(doc_json.get("sections", [])):
        heading = section.get("heading", "")
        content = section.get("content", "")
        if not content.strip():
            continue

        text_chunks = splitter.split_text(content)
        for j, text in enumerate(text_chunks):
            chunk_idx = i * 100 + j
            chunk_meta = dict(metadata)
            if heading:
                chunk_meta["heading"] = heading

            chunks.append(
                Chunk(
                    content=text,
                    source=source_path,
                    protocol=None,
                    section=heading,
                    chunk_type="tzip",
                    metadata=chunk_meta,
                    repo="tzip",
                    chunk_id=generate_chunk_id("tzip", source_path, chunk_idx, text),
                )
            )

    return chunks


def chunk_octez_doc(
    doc_json: dict, chunk_size: int = 1000, chunk_overlap: int = 200
) -> list[Chunk]:
    """Chunk a compiled Octez documentation file."""
    chunks: list[Chunk] = []
    source_path = doc_json.get("source_path", "")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )

    for i, section in enumerate(doc_json.get("sections", [])):
        heading = section.get("heading", "")
        content = section.get("content", "")
        if not content.strip():
            continue

        text_chunks = splitter.split_text(content)
        for j, text in enumerate(text_chunks):
            chunk_idx = i * 100 + j
            chunk_meta = {"title": doc_json.get("title", "")}
            if heading:
                chunk_meta["heading"] = heading

            chunks.append(
                Chunk(
                    content=text,
                    source=source_path,
                    protocol=None,
                    section=heading,
                    chunk_type="octez_doc",
                    metadata=chunk_meta,
                    repo="tezos",
                    chunk_id=generate_chunk_id("octez_doc", source_path, chunk_idx, text),
                )
            )

    return chunks


def chunk_ocaml_items(
    items: list, protocol: str | None = None, source_file: str = ""
) -> list[Chunk]:
    """Chunk extracted OCaml items (functions, types, modules, etc.).

    Each item becomes its own chunk (no text splitting — code stays intact).
    Large items are truncated at 3000 chars.
    """
    chunks: list[Chunk] = []

    for i, item in enumerate(items):
        # Map item kind to chunk type
        kind = item.kind
        if kind in ("function", "constant"):
            chunk_type = f"ocaml_{kind}"
        elif kind == "type":
            chunk_type = "ocaml_type"
        elif kind in ("module", "module_type"):
            chunk_type = "ocaml_module"
        elif kind == "val":
            chunk_type = "ocaml_val"
        else:
            chunk_type = f"ocaml_{kind}"

        body = item.body[:3000]
        if item.doc_comment:
            body = f"(** {item.doc_comment} *)\n{body}"

        src = item.source_file or source_file
        chunk_meta = {
            "function_name": item.name if kind == "function" else "",
            "constant_name": item.name if kind == "constant" else "",
            "type_name": item.name if kind == "type" else "",
            "module_name": item.name if kind in ("module", "module_type") else "",
            "kind": kind,
            "line_number": item.line_number,
        }
        if item.signature:
            chunk_meta["signature"] = item.signature
        if item.metadata:
            chunk_meta.update(item.metadata)

        chunks.append(
            Chunk(
                content=body,
                source=src,
                protocol=protocol or item.metadata.get("protocol"),
                section=item.name,
                chunk_type=chunk_type,
                metadata=chunk_meta,
                repo="tezos",
                chunk_id=generate_chunk_id(chunk_type, src, i, body),
            )
        )

    return chunks


def chunk_all_compiled(
    compiled_dir: Path, chunk_size: int = 1000, chunk_overlap: int = 200
) -> list[Chunk]:
    """Chunk all compiled JSON documents from the compiled output directory."""
    all_chunks: list[Chunk] = []

    # Chunk TZIPs
    tzips_dir = compiled_dir / "tzips"
    if tzips_dir.exists():
        for json_path in tzips_dir.glob("*.json"):
            doc = json.loads(json_path.read_text())
            all_chunks.extend(chunk_tzip(doc, chunk_size, chunk_overlap))

    # Chunk Octez docs
    docs_dir = compiled_dir / "octez_docs"
    if docs_dir.exists():
        for json_path in docs_dir.glob("*.json"):
            doc = json.loads(json_path.read_text())
            all_chunks.extend(chunk_octez_doc(doc, chunk_size, chunk_overlap))

    logger.info(
        "Chunked %d documents into %d chunks",
        sum(1 for _ in compiled_dir.rglob("*.json")),
        len(all_chunks),
    )
    return all_chunks
