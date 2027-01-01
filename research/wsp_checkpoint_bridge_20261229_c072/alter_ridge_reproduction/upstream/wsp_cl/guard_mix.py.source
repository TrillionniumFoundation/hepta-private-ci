"""Mixing guarded-task second moments.

The paper's guarded set has two parts: tier "a" (the old task that shares the new task's instruction, the most
conflicting one) and the "anchor" tasks. The statistics are stored as two roles:

    guard_practice     all guarded inputs pooled (n_g samples, second moment C_guard)
    guard_practice_a   the tier-a inputs only (n_a samples, second moment C_a)

The anchor-only moment is recovered exactly from the pooled one, and the recipe F_s weights the two parts as the
objective of the agent's brief does (R_guard = 1/4 D_a + 3/4 D_anchor):

    C_anchor = (n_g C_guard - n_a C_a) / (n_g - n_a)
    C_g      = w_a C_a + (1 - w_a) C_anchor,     w_a = 1/4
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def anchor_moment(n_guard: int, C_guard: np.ndarray, n_a: int, C_a: np.ndarray) -> np.ndarray:
    """Second moment of the guarded inputs that are not tier a, from the pooled and the tier-a moments."""
    if not n_guard > n_a:
        raise ValueError(f"the pooled guard set ({n_guard} samples) must be larger than tier a ({n_a})")
    return (n_guard * C_guard - n_a * C_a) / (n_guard - n_a)


def recipe_guard(n_guard: int, C_guard: np.ndarray, n_a: int, C_a: np.ndarray, w_a: float = 0.25) -> np.ndarray:
    """C_g = w_a C_a + (1 - w_a) C_anchor, written with the same floating-point operations as programs/session_s3."""
    if not n_guard > n_a:
        raise ValueError(f"the pooled guard set ({n_guard} samples) must be larger than tier a ({n_a})")
    anchor = (n_guard * C_guard - n_a * C_a) / (n_guard - n_a)
    return w_a * C_a + (1.0 - w_a) * anchor


def pool(parts: Sequence[tuple[int, np.ndarray]]) -> tuple[int, np.ndarray]:
    """(n, C) of the union of sample sets given as (n_i, C_i): C = sum n_i C_i / sum n_i.

    Used for task sequences: at step k the guarded set adds the earlier tasks' demonstrations."""
    n = sum(int(k) for k, _ in parts)
    if n <= 0:
        raise ValueError("no samples")
    return n, sum(k * np.asarray(C, np.float64) for k, C in parts) / n


def weighted(parts: Sequence[tuple[float, np.ndarray]]) -> np.ndarray:
    """sum w_i C_i for non-negative weights summing to 1 (a fixed mixture, independent of sample counts)."""
    w = np.array([float(k) for k, _ in parts])
    if (w < 0).any() or abs(w.sum() - 1.0) > 1e-12:
        raise ValueError(f"mixture weights must be non-negative and sum to 1, got {w.tolist()}")
    return sum(k * np.asarray(C, np.float64) for k, C in parts)
