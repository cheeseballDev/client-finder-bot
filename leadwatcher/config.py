"""Paths, environment and config.yaml loading/saving."""

import os

import yaml
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

CONFIG_PATH = os.environ.get("LEADBOT_CONFIG") or os.path.join(ROOT, "config.yaml")
DB_PATH = os.environ.get("LEADBOT_DB") or os.path.join(ROOT, "seen.db")

TIERS = ("strong", "weak", "negative")
DEFAULT_WEIGHTS = {"strong": 3, "weak": 1, "negative": -5}


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_config(cfg):
    """Write to a temp file, then swap it in. A power cut mid-write leaves
    the old config.yaml intact instead of a half-written file."""
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, CONFIG_PATH)


def get_weights(cfg):
    """Points per tier from config.yaml, falling back to the defaults."""
    return {**DEFAULT_WEIGHTS, **(cfg.get("weights") or {})}
