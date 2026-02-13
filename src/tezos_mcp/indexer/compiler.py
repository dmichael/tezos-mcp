"""Markdown/RST spec extraction to structured JSON."""

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..logging import get_logger

logger = get_logger("compiler")


@dataclass
class ExtractedDocument:
    """A compiled document with extracted sections."""

    title: str
    source_path: str
    doc_type: str  # "tzip", "octez_doc"
    sections: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


def compile_tzip(path: Path) -> ExtractedDocument | None:
    """Extract structured content from a TZIP markdown file.

    Expected format: proposals/tzip-NNN/tzip-NNN.md with YAML-ish header.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        logger.warning("Cannot read %s: %s", path, e)
        return None

    # Extract TZIP number from path
    tzip_match = re.search(r"tzip-(\d+)", path.name)
    tzip_number = int(tzip_match.group(1)) if tzip_match else None

    # Extract title from first heading
    title_match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else path.stem

    # Extract metadata fields from the header area
    metadata: dict = {}
    if tzip_number:
        metadata["tzip_number"] = tzip_number

    for field_name in ["status", "author", "authors", "type", "created", "date"]:
        pattern = rf"^\*{{0,2}}{field_name}\*{{0,2}}\s*[:]\s*(.+)$"
        m = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
        if m:
            # Strip any trailing bold markers from the value
            value = m.group(1).strip().strip("*").strip()
            metadata[field_name.lower()] = value

    # Extract abstract
    abstract_match = re.search(
        r"##\s*Abstract\s*\n(.*?)(?=\n##|\Z)", text, re.DOTALL | re.IGNORECASE
    )
    if abstract_match:
        metadata["abstract"] = abstract_match.group(1).strip()[:2000]

    # Split into sections by markdown headers
    sections = _split_markdown_sections(text)

    return ExtractedDocument(
        title=title,
        source_path=str(path),
        doc_type="tzip",
        sections=sections,
        metadata=metadata,
    )


def compile_octez_doc(path: Path) -> ExtractedDocument | None:
    """Extract structured content from an Octez documentation file (RST or markdown)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        logger.warning("Cannot read %s: %s", path, e)
        return None

    suffix = path.suffix.lower()

    if suffix == ".rst":
        title = _extract_rst_title(text)
        sections = _split_rst_sections(text)
    else:
        title_match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else path.stem
        sections = _split_markdown_sections(text)

    return ExtractedDocument(
        title=title,
        source_path=str(path),
        doc_type="octez_doc",
        sections=sections,
        metadata={},
    )


def compile_all(repos: dict[str, Path], output_dir: Path) -> list[Path]:
    """Compile all documentation from downloaded repos.

    Returns:
        List of generated JSON file paths.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []

    # Compile TZIPs
    tzip_dir = repos.get("tzip")
    if tzip_dir:
        tzip_docs = _compile_tzips(tzip_dir, output_dir)
        outputs.extend(tzip_docs)

    # Compile Octez docs
    tezos_dir = repos.get("tezos")
    if tezos_dir:
        docs_dir = tezos_dir / "docs"
        if docs_dir.exists():
            octez_docs = _compile_octez_docs(docs_dir, output_dir)
            outputs.extend(octez_docs)

    logger.info("Compiled %d documents total", len(outputs))
    return outputs


def _compile_tzips(tzip_dir: Path, output_dir: Path) -> list[Path]:
    """Find and compile all TZIP markdown files."""
    outputs: list[Path] = []
    tzip_output = output_dir / "tzips"
    tzip_output.mkdir(parents=True, exist_ok=True)

    # Search for TZIP files in common locations
    for pattern in ["proposals/tzip-*/tzip-*.md", "drafts/tzip-*/tzip-*.md", "*.md"]:
        for md_path in tzip_dir.glob(pattern):
            if md_path.name.startswith("tzip-"):
                doc = compile_tzip(md_path)
                if doc:
                    out_path = tzip_output / f"{md_path.stem}.json"
                    out_path.write_text(json.dumps(asdict(doc), indent=2))
                    outputs.append(out_path)

    logger.info("Compiled %d TZIPs", len(outputs))
    return outputs


def _compile_octez_docs(docs_dir: Path, output_dir: Path) -> list[Path]:
    """Find and compile all Octez documentation files."""
    outputs: list[Path] = []
    docs_output = output_dir / "octez_docs"
    docs_output.mkdir(parents=True, exist_ok=True)

    for suffix in ["*.md", "*.rst"]:
        for doc_path in docs_dir.rglob(suffix):
            doc = compile_octez_doc(doc_path)
            if doc and doc.sections:
                # Use relative path as filename to avoid collisions
                rel = doc_path.relative_to(docs_dir)
                safe_name = str(rel).replace("/", "_").replace("\\", "_")
                out_path = docs_output / f"{safe_name}.json"
                out_path.write_text(json.dumps(asdict(doc), indent=2))
                outputs.append(out_path)

    logger.info("Compiled %d Octez docs", len(outputs))
    return outputs


def _split_markdown_sections(text: str) -> list[dict]:
    """Split markdown text by headers into sections."""
    sections: list[dict] = []
    # Split on markdown headers (##, ###, etc.)
    parts = re.split(r"(?=^#{1,4}\s)", text, flags=re.MULTILINE)

    for part in parts:
        part = part.strip()
        if not part:
            continue

        header_match = re.match(r"^(#{1,4})\s+(.+)$", part, re.MULTILINE)
        if header_match:
            level = len(header_match.group(1))
            heading = header_match.group(2).strip()
            body = part[header_match.end() :].strip()
        else:
            level = 0
            heading = ""
            body = part

        if body:
            sections.append({"heading": heading, "level": level, "content": body})

    return sections


def _split_rst_sections(text: str) -> list[dict]:
    """Split RST text by underline-style headers into sections."""
    sections: list[dict] = []
    # RST headers: title followed by a line of ===, ---, ~~~, etc.
    parts = re.split(r"\n(?=[^\n]+\n[=\-~^\"]+\n)", text)

    for part in parts:
        part = part.strip()
        if not part:
            continue

        header_match = re.match(r"^([^\n]+)\n[=\-~^\"]+\n(.*)$", part, re.DOTALL)
        if header_match:
            heading = header_match.group(1).strip()
            body = header_match.group(2).strip()
        else:
            heading = ""
            body = part

        if body:
            sections.append({"heading": heading, "level": 1, "content": body})

    return sections


def _extract_rst_title(text: str) -> str:
    """Extract the first RST title from text."""
    match = re.match(r"^[=\-~^\"]+\n(.+)\n[=\-~^\"]+", text)
    if match:
        return match.group(1).strip()
    match = re.match(r"^(.+)\n[=]+\s*$", text, re.MULTILINE)
    if match:
        return match.group(1).strip()
    return ""
