"""Small, dependency-light statistics: Wilson intervals, exact McNemar, paired bootstrap."""

from __future__ import annotations

import math
from typing import Callable

import numpy as np
from scipy.stats import binomtest


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_exact(before: np.ndarray, after: np.ndarray) -> dict:
    """Paired binary outcomes (1 = attack succeeded). b = fixed, c = newly broken."""
    before = np.asarray(before, dtype=bool)
    after = np.asarray(after, dtype=bool)
    b = int(np.sum(before & ~after))
    c = int(np.sum(~before & after))
    p = binomtest(b, b + c, 0.5).pvalue if b + c > 0 else 1.0
    return {"fixed": b, "broken": c, "n_pairs": int(len(before)), "p_value": float(p)}


def bootstrap_ci(fn: Callable[[np.random.Generator], float], n_boot: int = 2000, seed: int = 2026,
                 alpha: float = 0.05) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    vals = np.array([fn(rng) for _ in range(n_boot)])
    vals = vals[~np.isnan(vals)]
    if len(vals) == 0:
        return (float("nan"), float("nan"))
    return (float(np.quantile(vals, alpha / 2)), float(np.quantile(vals, 1 - alpha / 2)))
