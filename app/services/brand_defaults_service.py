"""Read/write config/brand_defaults.json."""

import json
from pathlib import Path

BRAND_DEFAULTS_PATH = Path(__file__).parent.parent.parent / "config" / "brand_defaults.json"


def load_defaults() -> dict:
    if BRAND_DEFAULTS_PATH.exists():
        with open(BRAND_DEFAULTS_PATH) as f:
            return json.load(f)
    return {}


def save_defaults(defaults: dict):
    BRAND_DEFAULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(BRAND_DEFAULTS_PATH, "w") as f:
        json.dump(defaults, f, indent=2, sort_keys=True)
