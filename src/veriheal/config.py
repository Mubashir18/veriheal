"""YAML configuration loading with `extends` inheritance and content hashing."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from .hashing import sha256_json

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge `override` into a copy of `base` (lists are replaced, not merged)."""
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def load_config(path: str | Path) -> dict:
    """Load a YAML config, resolving `extends:` chains relative to each file."""
    path = Path(path).resolve()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    parent = data.pop("extends", None)
    if parent:
        data = deep_merge(load_config(path.parent / parent), data)
    return data


def resolve_project_path(p: str | Path) -> Path:
    """Resolve a path from a config: absolute paths stay, relative ones are taken from the project root."""
    p = Path(p)
    return p if p.is_absolute() else PROJECT_ROOT / p


def validate_config(cfg: dict) -> None:
    """Fail early on typos: every active/shadow layer must exist in layer_defs."""
    defs = cfg.get("layer_defs", {})
    for group in ("active", "shadow"):
        for name in cfg.get("layers", {}).get(group, []):
            if name not in defs:
                raise ValueError(f"layers.{group} references unknown layer '{name}'")
    overlap = set(cfg["layers"].get("active", [])) & set(cfg["layers"].get("shadow", []))
    if overlap:
        raise ValueError(f"layers both active and shadow: {sorted(overlap)}")


def config_id(cfg: dict) -> str:
    """Short content hash of a resolved config (part of every run manifest)."""
    return sha256_json(cfg)[:12]


def dump_config(cfg: dict, path: str | Path) -> None:
    Path(path).write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")


def load_yaml(path: str | Path) -> Any:
    return yaml.safe_load(Path(resolve_project_path(path)).read_text(encoding="utf-8"))
