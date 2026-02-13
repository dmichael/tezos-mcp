"""File hash tracking for incremental index updates."""

import hashlib
import json
import re
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from ..logging import get_logger

logger = get_logger("manifest")

MAX_MANIFEST_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_CHUNKS_PER_FILE = 10_000
MANIFEST_VERSION = "1.0.0"


@dataclass
class FileEntry:
    """Tracked state for a single source file."""

    sha256: str
    mtime_ns: int
    chunk_ids: list[str] = field(default_factory=list)


@dataclass
class Manifest:
    """Index manifest tracking file states and chunk IDs."""

    version: str = MANIFEST_VERSION
    updated_at: str = ""
    embedding_model: str = ""
    chunk_config: dict = field(default_factory=dict)
    files: dict[str, FileEntry] = field(default_factory=dict)
    repo_versions: dict[str, str] = field(default_factory=dict)

    def save(self, path: Path) -> None:
        """Atomically save manifest to disk."""
        data = {
            "version": self.version,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "embedding_model": self.embedding_model,
            "chunk_config": self.chunk_config,
            "files": {
                k: {"sha256": v.sha256, "mtime_ns": v.mtime_ns, "chunk_ids": v.chunk_ids}
                for k, v in self.files.items()
            },
            "repo_versions": self.repo_versions,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        # Atomic write via temp file + rename
        with tempfile.NamedTemporaryFile(
            mode="w", dir=path.parent, suffix=".tmp", delete=False
        ) as tmp:
            json.dump(data, tmp, indent=2)
            tmp_path = Path(tmp.name)
        tmp_path.rename(path)
        logger.info("Manifest saved to %s (%d files)", path, len(self.files))

    @classmethod
    def load(cls, path: Path) -> "Manifest":
        """Load manifest from disk."""
        if not path.exists():
            return cls()

        size = path.stat().st_size
        if size > MAX_MANIFEST_SIZE:
            logger.warning("Manifest too large (%d bytes), starting fresh", size)
            return cls()

        try:
            with open(path) as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("Failed to load manifest: %s", e)
            return cls()

        manifest = cls(
            version=data.get("version", MANIFEST_VERSION),
            updated_at=data.get("updated_at", ""),
            embedding_model=data.get("embedding_model", ""),
            chunk_config=data.get("chunk_config", {}),
            repo_versions=data.get("repo_versions", {}),
        )

        for rel_path, entry_data in data.get("files", {}).items():
            if not _validate_path(rel_path):
                continue
            chunk_ids = entry_data.get("chunk_ids", [])
            if len(chunk_ids) > MAX_CHUNKS_PER_FILE:
                logger.warning("Too many chunks for %s, skipping", rel_path)
                continue
            # Validate chunk IDs
            chunk_ids = [cid for cid in chunk_ids if _validate_chunk_id(cid)]
            manifest.files[rel_path] = FileEntry(
                sha256=entry_data["sha256"],
                mtime_ns=entry_data["mtime_ns"],
                chunk_ids=chunk_ids,
            )

        return manifest

    def needs_full_rebuild(self, model: str, chunk_size: int, chunk_overlap: int) -> bool:
        """Check if config changes require a full rebuild."""
        if not self.files:
            return True
        if self.embedding_model != model:
            logger.info("Embedding model changed: %s -> %s", self.embedding_model, model)
            return True
        current_config = {"chunk_size": chunk_size, "chunk_overlap": chunk_overlap}
        if self.chunk_config != current_config:
            logger.info("Chunk config changed")
            return True
        return False


def compute_file_hash(path: Path) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            h.update(block)
    return h.hexdigest()


@dataclass
class FileChange:
    """A detected file change."""

    rel_path: str
    change_type: str  # "added", "modified", "deleted"
    old_chunk_ids: list[str] = field(default_factory=list)


def compute_changes(
    manifest: Manifest, source_files: dict[str, Path]
) -> list[FileChange]:
    """Compare current files against manifest to find changes.

    Uses two-phase detection: fast mtime check, then SHA256 if mtime changed.
    """
    changes: list[FileChange] = []

    # Check for added and modified files
    for rel_path, abs_path in source_files.items():
        if not abs_path.exists():
            continue

        stat = abs_path.stat()
        current_mtime = stat.st_mtime_ns

        if rel_path not in manifest.files:
            changes.append(FileChange(rel_path=rel_path, change_type="added"))
            continue

        entry = manifest.files[rel_path]
        # Fast path: mtime unchanged
        if entry.mtime_ns == current_mtime:
            continue

        # Slow path: check hash
        current_hash = compute_file_hash(abs_path)
        if current_hash != entry.sha256:
            changes.append(
                FileChange(
                    rel_path=rel_path,
                    change_type="modified",
                    old_chunk_ids=entry.chunk_ids,
                )
            )

    # Check for deleted files
    for rel_path, entry in manifest.files.items():
        if rel_path not in source_files:
            changes.append(
                FileChange(
                    rel_path=rel_path,
                    change_type="deleted",
                    old_chunk_ids=entry.chunk_ids,
                )
            )

    return changes


def _validate_path(path: str) -> bool:
    """Validate a relative file path for safety."""
    if ".." in path or path.startswith("/") or "\x00" in path:
        logger.warning("Invalid path in manifest: %s", path)
        return False
    return True


def _validate_chunk_id(chunk_id: str) -> bool:
    """Validate a chunk ID string."""
    if len(chunk_id) > 200:
        return False
    return bool(re.match(r"^[a-zA-Z0-9_:.\-]+$", chunk_id))
