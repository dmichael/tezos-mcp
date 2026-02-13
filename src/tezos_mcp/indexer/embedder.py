"""Embedding generation and LanceDB vector storage."""

from pathlib import Path

import lancedb
from sentence_transformers import SentenceTransformer

from ..config import EMBEDDING_MODELS, Config
from ..logging import get_logger
from .chunker import Chunk
from .manifest import (
    FileEntry,
    Manifest,
    compute_changes,
    compute_file_hash,
)

logger = get_logger("embedder")


def _load_model(model_name: str) -> SentenceTransformer:
    """Load a sentence-transformers model."""
    model_info = EMBEDDING_MODELS.get(model_name, {})
    if model_info.get("type") == "api":
        raise ValueError(
            f"API-based model '{model_name}' requires voyageai. "
            "Install with: pip install tezos-mcp[voyage]"
        )
    logger.info("Loading embedding model: %s", model_name)
    return SentenceTransformer(model_name)


def _chunk_to_record(chunk: Chunk, vector: list[float]) -> dict:
    """Convert a Chunk to a flat LanceDB record."""
    return {
        "chunk_id": chunk.chunk_id,
        "content": chunk.content,
        "source": chunk.source,
        "repo": chunk.repo,
        "protocol": chunk.protocol or "",
        "section": chunk.section or "",
        "chunk_type": chunk.chunk_type,
        "vector": vector,
        # Flattened metadata fields for filtering
        "tzip_number": str(chunk.metadata.get("tzip_number", "")),
        "title": chunk.metadata.get("title", ""),
        "heading": chunk.metadata.get("heading", ""),
        "function_name": chunk.metadata.get("function_name", ""),
        "constant_name": chunk.metadata.get("constant_name", ""),
        "type_name": chunk.metadata.get("type_name", ""),
        "module_name": chunk.metadata.get("module_name", ""),
        "kind": chunk.metadata.get("kind", ""),
        "module_role": chunk.metadata.get("module_role", ""),
        "signature": chunk.metadata.get("signature", ""),
    }


class IncrementalEmbedder:
    """Embeds chunks and stores in LanceDB with incremental update support."""

    TABLE_NAME = "tezos_chunks"

    def __init__(self, config: Config):
        self.config = config
        self.db_path = config.db_path
        self.manifest_path = config.data_dir / "manifest.json"
        self.model_name = config.embedding_model
        self._model: SentenceTransformer | None = None

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = _load_model(self.model_name)
        return self._model

    def full_index(self, chunks: list[Chunk]) -> int:
        """Full rebuild: embed all chunks and create a new LanceDB table."""
        if not chunks:
            logger.warning("No chunks to index")
            return 0

        logger.info("Full index: embedding %d chunks", len(chunks))

        # Embed in batches
        texts = [c.content for c in chunks]
        vectors = self.model.encode(texts, show_progress_bar=True, batch_size=self.config.batch_size)

        # Build records
        records = []
        for chunk, vector in zip(chunks, vectors):
            records.append(_chunk_to_record(chunk, vector.tolist()))

        # Write to LanceDB
        self.db_path.mkdir(parents=True, exist_ok=True)
        db = lancedb.connect(str(self.db_path))

        # Drop existing table if present
        try:
            db.drop_table(self.TABLE_NAME)
        except Exception:
            pass

        table = db.create_table(self.TABLE_NAME, records)
        logger.info("Created LanceDB table with %d records", len(records))

        # Create search index
        if len(records) >= 256:
            try:
                table.create_index(metric="cosine", num_partitions=16, num_sub_vectors=32)
                logger.info("Created vector search index")
            except Exception as e:
                logger.warning("Could not create IVF index (will use brute force): %s", e)

        # Save manifest
        manifest = Manifest(
            embedding_model=self.model_name,
            chunk_config={
                "chunk_size": self.config.chunk_size,
                "chunk_overlap": self.config.chunk_overlap,
            },
        )
        # Group chunk IDs by source file
        for chunk in chunks:
            src = chunk.source
            if src not in manifest.files:
                manifest.files[src] = FileEntry(sha256="", mtime_ns=0, chunk_ids=[])
            manifest.files[src].chunk_ids.append(chunk.chunk_id)

        manifest.save(self.manifest_path)
        return len(records)

    def incremental_index(
        self, chunks: list[Chunk], source_files: dict[str, Path]
    ) -> dict:
        """Incremental update: add/modify/delete chunks based on file changes."""
        manifest = Manifest.load(self.manifest_path)

        if manifest.needs_full_rebuild(
            self.model_name, self.config.chunk_size, self.config.chunk_overlap
        ):
            logger.info("Config changed, performing full rebuild")
            count = self.full_index(chunks)
            return {"type": "full", "total": count}

        changes = compute_changes(manifest, source_files)
        if not changes:
            logger.info("No changes detected, index is up to date")
            return {"type": "incremental", "added": 0, "modified": 0, "deleted": 0}

        db = lancedb.connect(str(self.db_path))
        table = db.open_table(self.TABLE_NAME)

        stats = {"added": 0, "modified": 0, "deleted": 0}

        # Collect chunks to delete and add
        ids_to_delete: list[str] = []
        chunks_to_add: list[Chunk] = []

        for change in changes:
            if change.change_type == "deleted":
                ids_to_delete.extend(change.old_chunk_ids)
                stats["deleted"] += 1
                del manifest.files[change.rel_path]
            elif change.change_type == "modified":
                ids_to_delete.extend(change.old_chunk_ids)
                new_chunks = [c for c in chunks if c.source == change.rel_path]
                chunks_to_add.extend(new_chunks)
                stats["modified"] += 1
            elif change.change_type == "added":
                new_chunks = [c for c in chunks if c.source == change.rel_path]
                chunks_to_add.extend(new_chunks)
                stats["added"] += 1

        # Delete old chunks
        if ids_to_delete:
            for chunk_id in ids_to_delete:
                try:
                    table.delete(f"chunk_id = '{chunk_id}'")
                except Exception:
                    pass
            logger.info("Deleted %d chunk IDs", len(ids_to_delete))

        # Add new chunks
        if chunks_to_add:
            texts = [c.content for c in chunks_to_add]
            vectors = self.model.encode(
                texts, show_progress_bar=True, batch_size=self.config.batch_size
            )
            records = []
            for chunk, vector in zip(chunks_to_add, vectors):
                records.append(_chunk_to_record(chunk, vector.tolist()))
            table.add(records)
            logger.info("Added %d new chunks", len(records))

        # Update manifest for changed/added files
        for chunk in chunks_to_add:
            src = chunk.source
            if src not in manifest.files:
                manifest.files[src] = FileEntry(sha256="", mtime_ns=0, chunk_ids=[])
            manifest.files[src].chunk_ids.append(chunk.chunk_id)
            # Update hash if we have the actual file
            if src in source_files and source_files[src].exists():
                manifest.files[src].sha256 = compute_file_hash(source_files[src])
                manifest.files[src].mtime_ns = source_files[src].stat().st_mtime_ns

        manifest.save(self.manifest_path)
        return {"type": "incremental", **stats}


class EmbeddingSearcher:
    """Search interface for the LanceDB vector index."""

    TABLE_NAME = "tezos_chunks"

    def __init__(self, db_path: Path, model_name: str | None = None):
        self.db_path = db_path
        self.model_name = model_name or "all-MiniLM-L6-v2"
        self._model: SentenceTransformer | None = None
        self._db = None
        self._table = None

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = _load_model(self.model_name)
        return self._model

    @property
    def table(self):
        if self._table is None:
            self._db = lancedb.connect(str(self.db_path))
            self._table = self._db.open_table(self.TABLE_NAME)
        return self._table

    def search(
        self,
        query: str,
        limit: int = 5,
        protocol: str | None = None,
        chunk_type: str | None = None,
    ) -> list[dict]:
        """Semantic search across all indexed content."""
        query_vec = self.model.encode(query).tolist()
        # Fetch extra results for post-filtering
        fetch_limit = limit * 3 if (protocol or chunk_type) else limit

        try:
            results = self.table.search(query_vec).limit(fetch_limit).to_list()
        except Exception as e:
            logger.error("Search failed: %s", e)
            return []

        # Post-filter (avoids SQL injection risk from user-controlled strings)
        filtered = []
        for r in results:
            if protocol and r.get("protocol", "").lower() != protocol.lower():
                continue
            if chunk_type and r.get("chunk_type", "") != chunk_type:
                continue
            filtered.append(r)

        # Convert to output format
        output = []
        for r in filtered[:limit]:
            score = 1.0 - r.get("_distance", 0.0)
            output.append({
                "content": r.get("content", ""),
                "source": r.get("source", ""),
                "protocol": r.get("protocol", ""),
                "section": r.get("section", ""),
                "chunk_type": r.get("chunk_type", ""),
                "score": round(score, 4),
                "metadata": {
                    k: r.get(k, "")
                    for k in [
                        "tzip_number", "title", "heading", "function_name",
                        "constant_name", "type_name", "module_name", "kind",
                        "module_role", "signature",
                    ]
                    if r.get(k)
                },
            })

        return output

    def search_constant(self, constant_name: str, protocol: str | None = None) -> dict | None:
        """Fast lookup for an OCaml constant by name."""
        results = self.search(
            f"OCaml constant {constant_name}",
            limit=10,
            protocol=protocol,
            chunk_type="ocaml_constant",
        )
        # Try exact name match first
        for r in results:
            if r.get("metadata", {}).get("constant_name") == constant_name:
                return r
        # Fallback to best semantic match
        return results[0] if results else None

    def search_function(self, function_name: str, protocol: str | None = None) -> dict | None:
        """Extract OCaml function implementation by name."""
        results = self.search(
            f"OCaml function {function_name}",
            limit=10,
            protocol=protocol,
            chunk_type="ocaml_function",
        )
        for r in results:
            if r.get("metadata", {}).get("function_name") == function_name:
                return r
        return results[0] if results else None

    def search_tzip(
        self, query: str, tzip_number: int | None = None, limit: int = 5
    ) -> list[dict]:
        """Search TZIP documents specifically."""
        results = self.search(query, limit=limit * 2, chunk_type="tzip")
        if tzip_number is not None:
            results = [
                r for r in results
                if r.get("metadata", {}).get("tzip_number") == str(tzip_number)
            ]
        return results[:limit]

    def search_protocol(
        self, query: str, protocol: str | None = None, limit: int = 5
    ) -> list[dict]:
        """Search protocol-related content (specs + OCaml source)."""
        results = self.search(query, limit=limit, protocol=protocol)
        return [
            r for r in results
            if r.get("chunk_type", "").startswith("ocaml_") or r.get("protocol")
        ][:limit]

    def search_octez(self, query: str, limit: int = 5) -> list[dict]:
        """Search Octez documentation and source code."""
        results = self.search(query, limit=limit * 2)
        return [
            r for r in results
            if r.get("chunk_type") in ("octez_doc",) or r.get("repo") == "tezos"
        ][:limit]

    def get_stats(self) -> dict:
        """Get index statistics."""
        try:
            total = self.table.count_rows()
            return {"total_chunks": total, "db_path": str(self.db_path)}
        except Exception:
            return {"total_chunks": 0, "db_path": str(self.db_path), "error": "no index"}
