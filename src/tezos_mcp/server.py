"""MCP server for Tezos specs search."""

from pathlib import Path

from fastmcp import FastMCP

from .config import DEFAULT_DB_PATH
from .expert.guidance import get_expert_guidance, list_guidance_topics
from .indexer.embedder import EmbeddingSearcher
from .logging import get_logger
from .protocols import (
    CURRENT_PROTOCOL_NAME,
    get_current_protocol,
    get_protocol_by_name,
    list_protocols,
)

logger = get_logger("server")

mcp = FastMCP("tezos-mcp")

# GitLab base URLs for link generation
GITLAB_TEZOS = "https://gitlab.com/tezos/tezos/-/blob/master"
GITLAB_TZIP = "https://gitlab.com/tezos/tzip/-/blob/master"


def _get_searcher() -> EmbeddingSearcher:
    """Get or create embedding searcher."""
    return EmbeddingSearcher(DEFAULT_DB_PATH)


def _add_gitlab_url(result: dict) -> dict:
    """Add a GitLab URL to a search result based on its source path."""
    source = result.get("source", "")
    repo = result.get("repo", "") if "repo" in result else ""

    if not source:
        return result

    # Normalize path
    if "tzip" in source.lower() or repo == "tzip":
        # Try to extract a meaningful relative path
        for prefix in ["proposals/", "drafts/"]:
            idx = source.find(prefix)
            if idx >= 0:
                result["url"] = f"{GITLAB_TZIP}/{source[idx:]}"
                return result
    elif "tezos" in source.lower() or repo == "tezos":
        for prefix in ["src/", "docs/"]:
            idx = source.find(prefix)
            if idx >= 0:
                result["url"] = f"{GITLAB_TEZOS}/{source[idx:]}"
                return result

    return result


@mcp.tool()
def tez_search(query: str, protocol: str | None = None, limit: int = 5) -> list[dict]:
    """Cross-source semantic search across Tezos documentation, TZIPs, and protocol source.

    Args:
        query: Natural language search query
        protocol: Optional protocol name filter (e.g. 'paris', 'tallinn')
        limit: Maximum results (1-50, default 5)
    """
    searcher = _get_searcher()
    results = searcher.search(query, limit=limit, protocol=protocol)
    return [_add_gitlab_url(r) for r in results]


@mcp.tool()
def tez_search_tzip(
    query: str, tzip_number: int | None = None, limit: int = 5
) -> list[dict]:
    """Search TZIP standards (token standards, metadata specs, wallet standards).

    Args:
        query: Search query
        tzip_number: Optional TZIP number filter (e.g. 12 for FA2)
        limit: Maximum results (1-50, default 5)
    """
    searcher = _get_searcher()
    results = searcher.search_tzip(query, tzip_number=tzip_number, limit=limit)
    return [_add_gitlab_url(r) for r in results]


@mcp.tool()
def tez_search_protocol(
    query: str, protocol: str | None = None, limit: int = 5
) -> list[dict]:
    """Search protocol specifications and OCaml source code.

    Args:
        query: Search query
        protocol: Optional protocol name filter (e.g. 'paris', 'tallinn', 'alpha')
        limit: Maximum results (1-50, default 5)
    """
    searcher = _get_searcher()
    results = searcher.search_protocol(query, protocol=protocol, limit=limit)
    return [_add_gitlab_url(r) for r in results]


@mcp.tool()
def tez_search_octez(query: str, limit: int = 5) -> list[dict]:
    """Search Octez node documentation and source code.

    Args:
        query: Search query about Octez node, shell, RPC, P2P, storage, etc.
        limit: Maximum results (1-50, default 5)
    """
    searcher = _get_searcher()
    results = searcher.search_octez(query, limit=limit)
    return [_add_gitlab_url(r) for r in results]


@mcp.tool()
def tez_grep_constant(
    constant_name: str, protocol: str | None = None
) -> dict | None:
    """Look up an OCaml constant definition from the protocol source.

    Args:
        constant_name: Constant name (e.g. 'max_operations_ttl', 'blocks_per_cycle')
        protocol: Optional protocol name filter
    """
    searcher = _get_searcher()
    result = searcher.search_constant(constant_name, protocol=protocol)
    if result:
        return _add_gitlab_url(result)
    return None


@mcp.tool()
def tez_analyze_function(
    function_name: str, protocol: str | None = None
) -> dict | None:
    """Extract an OCaml function implementation from the protocol source.

    Args:
        function_name: Function name (e.g. 'apply_operation', 'bake')
        protocol: Optional protocol name filter
    """
    searcher = _get_searcher()
    result = searcher.search_function(function_name, protocol=protocol)
    if result:
        return _add_gitlab_url(result)
    return None


@mcp.tool()
def tez_get_current_protocol() -> dict:
    """Get the current Tezos mainnet protocol name, number, and features."""
    p = get_current_protocol()
    return {
        "name": p.name,
        "number": p.number,
        "hash_prefix": p.hash_prefix,
        "date": p.date,
        "features": p.features,
        "proto_dir": p.proto_dir,
    }


@mcp.tool()
def tez_list_protocols() -> list[dict]:
    """List all Tezos protocol amendments in chronological order."""
    return [
        {
            "name": p.name,
            "number": p.number,
            "hash_prefix": p.hash_prefix,
            "date": p.date,
            "features": p.features,
        }
        for p in list_protocols()
    ]


@mcp.tool()
def tez_expert_guidance(topic: str) -> dict | None:
    """Get curated expert knowledge about a Tezos topic.

    Available topics: baking, delegation, staking, tenderbake, governance,
    smart_rollups, dal, michelson, fa2, adaptive_issuance, slashing

    Args:
        topic: Topic name (e.g. 'baking', 'governance', 'smart_rollups')
    """
    guidance = get_expert_guidance(topic)
    if guidance:
        return guidance
    return {
        "error": f"Unknown topic '{topic}'",
        "available_topics": list_guidance_topics(),
    }


def run():
    """Run the MCP server."""
    mcp.run()
