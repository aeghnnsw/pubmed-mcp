"""Load NCBI credentials without creating config files on server start."""

from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

HOME_CONFIG_DIR = ".pubmed-mcp"
REPO_ROOT = Path(__file__).resolve().parent.parent


def home_env_path() -> Path:
    return Path.home() / HOME_CONFIG_DIR / ".env"


def repo_env_path(repo_dir: Optional[Path] = None) -> Path:
    root = repo_dir if repo_dir is not None else REPO_ROOT
    return root / ".env"


def load_pubmed_env(repo_dir: Optional[Path] = None) -> None:
    """Load env files. Process env wins; then ~/.pubmed-mcp/.env; then repo .env."""
    for path in (home_env_path(), repo_env_path(repo_dir)):
        if path.is_file():
            load_dotenv(path, override=False)
