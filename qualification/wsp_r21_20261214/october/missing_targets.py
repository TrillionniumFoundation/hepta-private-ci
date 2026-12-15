"""Sharp box sensitivity of the locked ridge head to unavailable fit payments.

This is a diagnostic only. It never changes R20 targets, fitted weights,
thresholds, validation rules, or held-out data. Only the first eight Y dates
are permitted at the CLI boundary.
"""

from pathlib import Path
import hashlib
import json
import os
import sys

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parents[1] / "wsp_r20_20261214"
sys.path.insert(0, str(PRIOR / "october"))
import match


def bounds(x, y, missing, query, ridge=16.0, target_bound=4.0):
    """Per-query exact real-arithmetic extrema over independent missing targets.

    The implementation returns binary64 numerical evaluations and residuals,
    not outward-rounded interval arithmetic. The mathematical box includes
    every permitted unknown clipped target, although not all simultaneous
    completions need correspond to a realizable market path.
    """
    x, y, query = (np.asarray(v, dtype=np.float64) for v in (x, y, query))
    missing = np.asarray(missing)
    if (x.ndim != 2 or y.shape != (len(x),) or query.ndim != 2 or
            query.shape[1] != x.shape[1] or missing.shape != y.shape or
            missing.dtype != np.dtype(bool) or not len(x) or not x.shape[1]):
        raise ValueError("array contract")
    if (not all(np.isfinite(v).all() for v in (x, y, query)) or
            not np.isfinite(ridge) or ridge <= 0 or
            not np.isfinite(target_bound) or target_bound < 0):
        raise ValueError("finite positive-ridge contract")
    if np.any(y[missing] != 0) or np.any(abs(y) > target_bound):
        raise ValueError("diagnostic requires locked zero imputation and clipped targets")
    h = x.T @ x + ridge * np.eye(x.shape[1])
    w = np.linalg.solve(h, x.T @ y)
    sensitivity = np.linalg.solve(h, x[missing].T)
    coefficient = query @ sensitivity
    radius = target_bound * abs(coefficient).sum(axis=1)
    center = query @ w
    return {
        "weights": w, "center": center, "radius": radius,
        "lower": center - radius, "upper": center + radius,
        "coefficients": coefficient,
        "normal_residual": float(np.linalg.norm(h @ w - x.T @ y, np.inf)),
        "solve_residual": float(np.max(abs(h @ sensitivity - x[missing].T), initial=0)),
    }


def inspect(root):
    published = json.loads((PRIOR / "october/fit.json").read_text())
    days = match.DATES[:8]
    if days != published["fit"]:
        raise ValueError("fit dates differ")
    for day, digest in zip(days, published["data"]):
        if match.digest(root / f"{day:02}.npz") != digest:
            raise ValueError("fitting input is not the published R20 checkpoint input")
    panels = [match.read(root, d, "Y") for d in days]
    x = np.vstack([match.features(p, "direct") for p in panels])
    y = np.concatenate([match.target(p, "direct") for p in panels])
    missing = np.concatenate([np.isnan(p["pay"][p["ix"], 1, 0]) for p in panels])
    states = np.arange(8)
    f = 2. * (states % 2) - 1
    z, b = (states // 2) % 2, states // 4
    query = np.c_[f, f * z, f * b, f * z * b]
    result = bounds(x, y, missing, query)
    digest = hashlib.sha256(result["weights"].astype("<f8").tobytes()).hexdigest()
    if digest != published["weights"]["direct"]:
        raise ValueError("ridge solution does not reproduce the published fit")
    coded = np.concatenate([p["code"] + 4 * (p["post"][:, 0] > .5) for p in panels])
    rows = []
    for state in states:
        lo, hi = float(result["lower"][state]), float(result["upper"][state])
        rows.append({"state": int(state), "fit_inputs": int((coded == state).sum()),
                     "missing_payments": int(((coded == state) & missing).sum()),
                     "center": float(result["center"][state]),
                     "lower": lo, "upper": hi,
                     "sign_robust_in_numeric_box": lo > 0 or hi < 0})
    return {"study": "fit_only_missing_target_sensitivity", "fit_dates": days,
            "inputs": len(x), "known_payments": int((~missing).sum()),
            "missing_payments": int(missing.sum()), "weights_sha256": digest,
            "ridge": 16, "unknown_target_interval": [-4, 4],
            "normal_residual": result["normal_residual"],
            "solve_residual": result["solve_residual"], "states": rows,
            "changes_primary_protocol": False, "outward_rounding": False}


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), indent=1, allow_nan=False))
