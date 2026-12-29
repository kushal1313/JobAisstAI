import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load() -> dict:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and value.strip() and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip())
    path = ROOT / "config.toml"
    if not path.exists():
        raise SystemExit("config.toml not found. Run: cp config.example.toml config.toml")
    return tomllib.loads(path.read_text())
