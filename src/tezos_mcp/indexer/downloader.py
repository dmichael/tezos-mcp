"""Git clone/pull operations for Tezos GitLab repositories."""

from pathlib import Path

import git

from ..config import GITLAB_REPOS, Config
from ..logging import get_logger
from ..protocols import get_recent_protocol_dirs

logger = get_logger("downloader")


def _sparse_checkout_paths(config: Config) -> list[str]:
    """Build the list of sparse checkout paths for the Octez monorepo."""
    paths = []

    # Protocol directories (recent + alpha)
    for dir_name in get_recent_protocol_dirs(config.protocol_depth):
        paths.append(f"src/{dir_name}/lib_protocol/")

    # Shell components
    for lib in ["lib_shell", "lib_p2p", "lib_store", "lib_context", "lib_crypto"]:
        paths.append(f"src/{lib}/")

    # Executables
    for binary in ["bin_node", "bin_client", "bin_baker"]:
        paths.append(f"src/{binary}/")

    # Documentation
    paths.append("docs/")

    return paths


def download_repo(
    repo_name: str, dest_dir: Path, sparse_paths: list[str] | None = None
) -> Path:
    """Clone or pull a single repository.

    Args:
        repo_name: Key in GITLAB_REPOS
        dest_dir: Parent directory to clone into
        sparse_paths: If provided, use sparse checkout (for large repos)

    Returns:
        Path to the cloned repo directory
    """
    repo_info = GITLAB_REPOS[repo_name]
    url = repo_info["url"]
    branch = repo_info["branch"]
    repo_dir = dest_dir / repo_name

    if repo_dir.exists() and (repo_dir / ".git").exists():
        # Pull existing repo
        logger.info("Pulling updates for %s", repo_name)
        try:
            repo = git.Repo(repo_dir)
            origin = repo.remotes.origin
            origin.pull(branch)
            logger.info("Updated %s to latest", repo_name)
        except git.GitCommandError as e:
            logger.warning("Pull failed for %s: %s", repo_name, e)
        return repo_dir

    # Fresh clone
    repo_dir.mkdir(parents=True, exist_ok=True)

    if sparse_paths:
        logger.info("Sparse cloning %s (%d paths)", repo_name, len(sparse_paths))
        _sparse_clone(url, branch, repo_dir, sparse_paths)
    else:
        logger.info("Cloning %s (shallow)", repo_name)
        git.Repo.clone_from(url, repo_dir, branch=branch, depth=1)

    logger.info("Cloned %s to %s", repo_name, repo_dir)
    return repo_dir


def _sparse_clone(url: str, branch: str, dest: Path, paths: list[str]) -> None:
    """Perform a sparse checkout clone."""
    # Initialize repo
    repo = git.Repo.init(dest)

    # Add remote
    origin = repo.create_remote("origin", url)

    # Configure sparse checkout
    repo.git.config("core.sparseCheckout", "true")
    sparse_file = dest / ".git" / "info" / "sparse-checkout"
    sparse_file.parent.mkdir(parents=True, exist_ok=True)
    sparse_file.write_text("\n".join(paths) + "\n")

    # Fetch and checkout
    origin.fetch(branch, depth=1)
    repo.git.checkout(f"origin/{branch}", b=branch)


def download_all(config: Config) -> dict[str, Path]:
    """Download all configured repositories.

    Returns:
        Mapping of repo name to local path
    """
    dest_dir = config.data_dir / "repos"
    dest_dir.mkdir(parents=True, exist_ok=True)

    results = {}

    # Clone/pull TZIP repo (small, full clone)
    results["tzip"] = download_repo("tzip", dest_dir)

    # Clone/pull Octez repo (large, sparse checkout)
    sparse_paths = _sparse_checkout_paths(config)
    results["tezos"] = download_repo("tezos", dest_dir, sparse_paths=sparse_paths)

    return results


def get_repo_version(repo_dir: Path) -> str:
    """Get the current HEAD commit hash of a repo."""
    try:
        repo = git.Repo(repo_dir)
        return repo.head.commit.hexsha[:12]
    except Exception:
        return "unknown"
