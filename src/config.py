"""Load NCBI credentials without creating config files on server start."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

HOME_CONFIG_DIR = ".pubmed-mcp"
REPO_ROOT = Path(__file__).resolve().parent.parent

_PLACEHOLDER_VALUES = {
    "your_api_key_here",
    "your_email@example.com",
}


@dataclass(frozen=True)
class Settings:
    api_key: Optional[str]
    email: Optional[str]


def home_env_path() -> Path:
    return Path.home() / HOME_CONFIG_DIR / ".env"


def repo_env_path(repo_dir: Optional[Path] = None) -> Path:
    root = repo_dir if repo_dir is not None else REPO_ROOT
    return root / ".env"


def clean_credential(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped or stripped.lower() in _PLACEHOLDER_VALUES:
        return None
    return stripped


def load_pubmed_env(repo_dir: Optional[Path] = None) -> Settings:
    """Load env files. Process env wins; then ~/.pubmed-mcp/.env; then repo .env."""
    for path in (home_env_path(), repo_env_path(repo_dir)):
        if path.is_file():
            load_dotenv(path, override=False)
    return Settings(
        api_key=clean_credential(os.getenv("NCBI_API_KEY")),
        email=clean_credential(os.getenv("NCBI_EMAIL")),
    )
