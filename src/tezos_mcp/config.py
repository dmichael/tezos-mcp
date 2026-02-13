"""Configuration management for tezos-mcp."""

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .logging import get_logger

logger = get_logger("config")

DEFAULT_DATA_DIR = Path.home() / ".tezos-mcp"
DEFAULT_CONFIG_PATH = DEFAULT_DATA_DIR / "config.yaml"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "lancedb"

# Embedding models (same set as ethereum-mcp)
EMBEDDING_MODELS: dict[str, dict] = {
    "all-MiniLM-L6-v2": {
        "dimensions": 384,
        "max_tokens": 256,
        "type": "local",
        "description": "Fast, lightweight (default)",
    },
    "all-mpnet-base-v2": {
        "dimensions": 768,
        "max_tokens": 384,
        "type": "local",
        "description": "Better quality, slower",
    },
    "codesage/codesage-large": {
        "dimensions": 1024,
        "max_tokens": 1024,
        "type": "local",
        "description": "Code-optimized embeddings",
    },
    "voyage:voyage-code-3": {
        "dimensions": 1024,
        "max_tokens": 16000,
        "type": "api",
        "description": "Premium code embeddings ($0.06/1M tokens)",
    },
}

DEFAULT_EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# GitLab source repositories
GITLAB_REPOS: dict[str, dict[str, str]] = {
    "tezos": {
        "url": "https://gitlab.com/tezos/tezos.git",
        "branch": "master",
    },
    "tzip": {
        "url": "https://gitlab.com/tezos/tzip.git",
        "branch": "master",
    },
}


@dataclass
class Config:
    """Application configuration."""

    data_dir: Path = field(default_factory=lambda: DEFAULT_DATA_DIR)
    db_path: Path = field(default_factory=lambda: DEFAULT_DB_PATH)
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    chunk_size: int = 1000
    chunk_overlap: int = 200
    batch_size: int = 32
    protocol_depth: int = 3  # Number of past protocols to index beyond alpha

    @classmethod
    def load(cls, config_path: Path | None = None) -> "Config":
        """Load config from YAML file, environment variables, and defaults."""
        config = cls()

        # Load from YAML if it exists
        path = config_path or DEFAULT_CONFIG_PATH
        if path.exists():
            try:
                with open(path) as f:
                    data = yaml.safe_load(f) or {}
                if "data_dir" in data:
                    config.data_dir = Path(data["data_dir"])
                    config.db_path = config.data_dir / "lancedb"
                if "embedding_model" in data:
                    config.embedding_model = data["embedding_model"]
                if "chunk_size" in data:
                    config.chunk_size = int(data["chunk_size"])
                if "chunk_overlap" in data:
                    config.chunk_overlap = int(data["chunk_overlap"])
                if "batch_size" in data:
                    config.batch_size = int(data["batch_size"])
                if "protocol_depth" in data:
                    config.protocol_depth = int(data["protocol_depth"])
                logger.info("Loaded config from %s", path)
            except Exception as e:
                logger.warning("Failed to load config from %s: %s", path, e)

        # Environment variable overrides
        if env_model := os.environ.get("TEZOS_MCP_EMBEDDING_MODEL"):
            config.embedding_model = env_model
        if env_batch := os.environ.get("TEZOS_MCP_BATCH_SIZE"):
            config.batch_size = int(env_batch)

        # Validate embedding model
        if config.embedding_model not in EMBEDDING_MODELS:
            logger.warning(
                "Unknown embedding model '%s', falling back to %s",
                config.embedding_model,
                DEFAULT_EMBEDDING_MODEL,
            )
            config.embedding_model = DEFAULT_EMBEDDING_MODEL

        return config

    def save(self, config_path: Path | None = None) -> None:
        """Save current config to YAML."""
        path = config_path or DEFAULT_CONFIG_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "embedding_model": self.embedding_model,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "batch_size": self.batch_size,
            "protocol_depth": self.protocol_depth,
        }
        with open(path, "w") as f:
            yaml.dump(data, f, default_flow_style=False)

    @property
    def model_info(self) -> dict:
        """Get info about the configured embedding model."""
        return EMBEDDING_MODELS[self.embedding_model]
