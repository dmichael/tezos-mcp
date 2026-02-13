"""CLI for tezos-mcp: build, update, search, and serve."""

import json
import sys
from pathlib import Path

import click

from .config import EMBEDDING_MODELS, Config
from .logging import get_logger, setup_logging
from .protocols import get_current_protocol, list_protocols

logger = get_logger("cli")


@click.group(invoke_without_command=True)
@click.pass_context
def main(ctx):
    """tezos-mcp: RAG-powered Tezos knowledge server."""
    setup_logging()
    if ctx.invoked_subcommand is None:
        ctx.invoke(serve)


@main.command()
@click.option("--full", is_flag=True, help="Force full rebuild (ignore manifest)")
def build(full):
    """Download repos, compile specs, and build the search index."""
    config = Config.load()
    config.data_dir.mkdir(parents=True, exist_ok=True)

    click.echo("Step 1/4: Downloading repositories...")
    from .indexer.downloader import download_all

    repos = download_all(config)

    click.echo("Step 2/4: Compiling documentation...")
    from .indexer.compiler import compile_all

    compiled_dir = config.data_dir / "compiled"
    compile_all(repos, compiled_dir)

    click.echo("Step 3/4: Parsing OCaml source...")
    from .indexer.chunker import chunk_all_compiled, chunk_ocaml_items
    from .indexer.ocaml_compiler import compile_ocaml_source

    all_chunks = chunk_all_compiled(
        compiled_dir, config.chunk_size, config.chunk_overlap
    )

    # Parse OCaml protocol source
    tezos_dir = repos.get("tezos")
    if tezos_dir:
        from .protocols import get_recent_protocol_dirs

        for dir_name in get_recent_protocol_dirs(config.protocol_depth):
            proto_dir = tezos_dir / "src" / dir_name / "lib_protocol"
            if proto_dir.exists():
                # Extract protocol name from dir
                proto_name = dir_name.split("_")[1] if "_" in dir_name else dir_name
                items = compile_ocaml_source(proto_dir, protocol_name=proto_name)
                ocaml_chunks = chunk_ocaml_items(items, protocol=proto_name)
                all_chunks.extend(ocaml_chunks)
                click.echo(f"  Parsed {len(items)} items from {dir_name}")

        # Also parse shell/client source
        for shell_dir_name in [
            "lib_shell", "lib_p2p", "lib_store", "lib_context",
            "bin_node", "bin_client", "bin_baker",
        ]:
            shell_dir = tezos_dir / "src" / shell_dir_name
            if shell_dir.exists():
                items = compile_ocaml_source(shell_dir)
                ocaml_chunks = chunk_ocaml_items(items)
                all_chunks.extend(ocaml_chunks)

    click.echo(f"Step 4/4: Embedding {len(all_chunks)} chunks...")
    from .indexer.embedder import IncrementalEmbedder

    embedder = IncrementalEmbedder(config)
    if full:
        count = embedder.full_index(all_chunks)
        click.echo(f"Full index complete: {count} chunks")
    else:
        # For first build, full index is required
        manifest_path = config.data_dir / "manifest.json"
        if not manifest_path.exists():
            count = embedder.full_index(all_chunks)
            click.echo(f"Initial index complete: {count} chunks")
        else:
            result = embedder.incremental_index(all_chunks, {})
            click.echo(f"Incremental index: {json.dumps(result)}")

    click.echo("Build complete!")


@main.command()
def update():
    """Pull latest changes and incrementally update the index."""
    config = Config.load()

    click.echo("Pulling repository updates...")
    from .indexer.downloader import download_all

    repos = download_all(config)

    click.echo("Recompiling documentation...")
    from .indexer.compiler import compile_all

    compiled_dir = config.data_dir / "compiled"
    compile_all(repos, compiled_dir)

    click.echo("Parsing OCaml source...")
    from .indexer.chunker import chunk_all_compiled, chunk_ocaml_items
    from .indexer.ocaml_compiler import compile_ocaml_source

    all_chunks = chunk_all_compiled(
        compiled_dir, config.chunk_size, config.chunk_overlap
    )

    tezos_dir = repos.get("tezos")
    if tezos_dir:
        from .protocols import get_recent_protocol_dirs

        for dir_name in get_recent_protocol_dirs(config.protocol_depth):
            proto_dir = tezos_dir / "src" / dir_name / "lib_protocol"
            if proto_dir.exists():
                proto_name = dir_name.split("_")[1] if "_" in dir_name else dir_name
                items = compile_ocaml_source(proto_dir, protocol_name=proto_name)
                all_chunks.extend(chunk_ocaml_items(items, protocol=proto_name))

    click.echo(f"Re-indexing {len(all_chunks)} chunks...")
    from .indexer.embedder import IncrementalEmbedder

    embedder = IncrementalEmbedder(config)
    result = embedder.incremental_index(all_chunks, {})
    click.echo(f"Update complete: {json.dumps(result)}")


@main.command()
def download():
    """Clone or pull Tezos repositories only."""
    config = Config.load()
    from .indexer.downloader import download_all

    repos = download_all(config)
    for name, path in repos.items():
        click.echo(f"  {name}: {path}")
    click.echo("Download complete.")


@main.command()
def compile():
    """Extract and compile specs to JSON only."""
    config = Config.load()
    repos_dir = config.data_dir / "repos"

    repos = {}
    for name in ["tzip", "tezos"]:
        repo_path = repos_dir / name
        if repo_path.exists():
            repos[name] = repo_path

    if not repos:
        click.echo("No repos found. Run 'tezos-mcp download' first.", err=True)
        sys.exit(1)

    from .indexer.compiler import compile_all

    compiled_dir = config.data_dir / "compiled"
    outputs = compile_all(repos, compiled_dir)
    click.echo(f"Compiled {len(outputs)} documents to {compiled_dir}")


@main.command()
@click.option("--full", is_flag=True, help="Force full rebuild")
def index(full):
    """Generate embeddings and build vector index."""
    config = Config.load()
    compiled_dir = config.data_dir / "compiled"

    if not compiled_dir.exists():
        click.echo("No compiled data found. Run 'tezos-mcp compile' first.", err=True)
        sys.exit(1)

    from .indexer.chunker import chunk_all_compiled
    from .indexer.embedder import IncrementalEmbedder

    all_chunks = chunk_all_compiled(
        compiled_dir, config.chunk_size, config.chunk_overlap
    )
    click.echo(f"Chunked into {len(all_chunks)} pieces")

    embedder = IncrementalEmbedder(config)
    if full:
        count = embedder.full_index(all_chunks)
        click.echo(f"Full index: {count} chunks")
    else:
        result = embedder.incremental_index(all_chunks, {})
        click.echo(f"Index result: {json.dumps(result)}")


@main.command()
@click.argument("query")
@click.option("--protocol", "-p", default=None, help="Filter by protocol name")
@click.option("--limit", "-n", default=5, help="Number of results")
def search(query, protocol, limit):
    """Search the Tezos knowledge index."""
    from .indexer.embedder import EmbeddingSearcher

    config = Config.load()
    searcher = EmbeddingSearcher(config.db_path)

    results = searcher.search(query, limit=limit, protocol=protocol)
    if not results:
        click.echo("No results found.")
        return

    for i, r in enumerate(results, 1):
        click.echo(f"\n--- Result {i} (score: {r['score']:.4f}) ---")
        click.echo(f"Type: {r['chunk_type']}  Source: {r['source']}")
        if r.get("protocol"):
            click.echo(f"Protocol: {r['protocol']}")
        if r.get("section"):
            click.echo(f"Section: {r['section']}")
        click.echo(r["content"][:500])


@main.command()
def status():
    """Show index status and statistics."""
    config = Config.load()

    click.echo(f"Data directory: {config.data_dir}")
    click.echo(f"Embedding model: {config.embedding_model}")
    click.echo(f"Chunk config: size={config.chunk_size}, overlap={config.chunk_overlap}")
    click.echo(f"Protocol depth: {config.protocol_depth}")

    current = get_current_protocol()
    click.echo(f"\nCurrent protocol: {current.name} (#{current.number}, {current.date})")
    click.echo(f"Total protocols: {len(list_protocols())}")

    # Check repos
    repos_dir = config.data_dir / "repos"
    if repos_dir.exists():
        click.echo("\nRepositories:")
        for name in ["tzip", "tezos"]:
            repo_path = repos_dir / name
            if repo_path.exists():
                from .indexer.downloader import get_repo_version

                version = get_repo_version(repo_path)
                click.echo(f"  {name}: {version}")
            else:
                click.echo(f"  {name}: not downloaded")
    else:
        click.echo("\nRepositories: not downloaded")

    # Check index
    try:
        from .indexer.embedder import EmbeddingSearcher

        searcher = EmbeddingSearcher(config.db_path)
        stats = searcher.get_stats()
        click.echo(f"\nIndex: {stats.get('total_chunks', 0)} chunks")
    except Exception:
        click.echo("\nIndex: not built")

    # Check manifest
    manifest_path = config.data_dir / "manifest.json"
    if manifest_path.exists():
        from .indexer.manifest import Manifest

        manifest = Manifest.load(manifest_path)
        click.echo(f"Manifest: {len(manifest.files)} files tracked")
        click.echo(f"Last updated: {manifest.updated_at}")
    else:
        click.echo("Manifest: none")


@main.command()
def models():
    """List available embedding models."""
    for name, info in EMBEDDING_MODELS.items():
        marker = " (default)" if name == "all-MiniLM-L6-v2" else ""
        click.echo(f"  {name}{marker}")
        click.echo(f"    Dims: {info['dimensions']}, Max tokens: {info['max_tokens']}")
        click.echo(f"    Type: {info['type']} — {info['description']}")


@main.command()
def serve():
    """Start the MCP server (default command)."""
    from .server import run

    run()


if __name__ == "__main__":
    main()
