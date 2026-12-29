import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load() -> dict:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            key, sep, value = line.partition("=")
            value = value.strip()
            if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]  # KEY="value" means value, without the quotes
            if sep and value and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value)
    path = ROOT / "config.toml"
    if not path.exists():
        raise SystemExit("config.toml not found. Run: cp config.example.toml config.toml")
    return tomllib.loads(path.read_text())
