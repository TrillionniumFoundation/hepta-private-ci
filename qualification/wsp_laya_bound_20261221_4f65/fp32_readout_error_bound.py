#!/usr/bin/env python3
"""Conditional FP32 forward error bounds for the frozen Laya readout only.

Assumes finite round-to-nearest FP32 products/sums (or FMA), no overflow,
frozen captured H and base/bias/B, and exact ||B*(A'-A)|| <= rho.
This does not establish that a particular GPU kernel obeys this contract.
"""
from pathlib import Path
from fractions import Fraction as F
from math import isqrt, sqrt
import argparse
import hashlib
import json
import numpy as np


def ex(x):
    return F.from_float(float(x))


def sqrt_upper(x):
    """Rational upper bound within 2^-60, checked without floating point."""
    if x < 0:
        raise ValueError("negative squared quantity")
    scale = 1 << 60
    top = x.numerator * scale * scale
    den = x.denominator
    n = isqrt(top // den)
    if n * n * den < top:
        n += 1
    bound = F(n, scale)
    if bound * bound < x:
        raise ArithmeticError("upper square root failed")
    return bound


def run(root, output):
    pins = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    for p in pins["files"]:
        raw = (root / p["name"]).read_bytes()
        if len(raw) != p["bytes"] or hashlib.sha256(raw).hexdigest() != p["sha256"]:
            raise ValueError("source identity mismatch: " + p["name"])
    load = lambda name: np.fromfile(root / name, dtype="<f4")
    cfg = json.loads((root / "CPU_INPUTS.json").read_text())
    labels = [p["target_class"] for p in cfg["targets"]]
    base = list(map(ex, load("parent-scorer-3.base.weight.bin")))
    a = list(map(ex, load("parent-scorer-3.A.bin")))
    b = ex(load("parent-scorer-3.B.bin")[0])
    bias = ex(load("parent-scorer-3.base.bias.bin")[0])
    if not 0 < abs(b) <= 1:
        raise ValueError("this bound requires fixed B with 0 < |B| <= 1")
    n = len(base)
    u = F(1, 1 << 24)
    k = 2 * n + 6
    gamma = k * u / (1 - k * u)
    # Includes conservative underflow/flush-to-zero additive allowance.
    eta = F(1, 1 << 126)
    underflow = (4 * n + 16) * eta / (1 - k * u)
    rho2 = sum((x * x for x in base), F(0)) / 40000
    rho = sqrt_upper(rho2)
    rows, baseline_error, worst_accepted_error = [], F(0), F(0)
    for i, target in enumerate(labels):
        h = load(f"row-{i:02d}-parent-scorer3-input.f32.bin").reshape(7, n)
        z = load(f"row-{i:02d}-parent-logits.f32.bin")
        predicted = int(z.argmax())
        exact_h = [list(map(ex, row)) for row in h]
        exact_z = list(map(ex, z))
        old_bounds, new_bounds = [], []
        for j in range(7):
            hh = exact_h[j]
            dot0 = sum((x * w for x, w in zip(hh, base)), F(0))
            dot_a = sum((x * w for x, w in zip(hh, a)), F(0))
            ideal = dot0 + bias + b * dot_a
            s = (sum((abs(x * w) for x, w in zip(hh, base)), F(0))
                 + abs(bias) + abs(b) * sum((abs(x * w) for x, w in zip(hh, a)), F(0)))
            hnorm = sqrt_upper(sum((x * x for x in hh), F(0)))
            old = gamma * s + underflow
            new = gamma * (s + rho * hnorm) + underflow
            residual = abs(exact_z[j] - ideal)
            if residual > old:
                raise ValueError("archived baseline violates the assumed error envelope")
            baseline_error = max(baseline_error, residual)
            worst_accepted_error = max(worst_accepted_error, old)
            old_bounds.append(old)
            new_bounds.append(new)
        diff2 = sum(((x - y) ** 2 for x, y in zip(exact_h[target], exact_h[predicted])), F(0))
        gain = sqrt_upper(rho2 * diff2)
        margin = exact_z[predicted] - exact_z[target]
        rounding = (old_bounds[target] + old_bounds[predicted]
                    + new_bounds[target] + new_bounds[predicted])
        remaining = margin - gain - rounding
        rows.append({
            "index": i, "target": target, "prediction": predicted,
            "native_observed_margin_exact": str(margin),
            "linear_gain_upper_exact": str(gain),
            "conditional_four_score_roundoff_upper_exact": str(rounding),
            "remaining_margin_lower_exact": str(remaining),
            "remaining_margin_lower": float(remaining),
            "wrong_and_still_separated": bool(predicted != target and remaining > 0),
        })
    wrong = [r for r in rows if r["target"] != r["prediction"]]
    result = {
        "schema": "hepta.actual-laya-conditional-fp32-readout-bound.v1",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "frozen_input_manifest_sha256": hashlib.sha256((root / "SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
        "rows": len(rows), "wrong_rows": len(wrong),
        "conditional_fp32_separated_wrong_rows": sum(r["wrong_and_still_separated"] for r in wrong),
        "minimum_conditional_remaining_margin_lower": min(r["remaining_margin_lower"] for r in wrong),
        "gamma_operation_path_bound": k, "gamma_exact": str(gamma),
        "unit_roundoff_exact": str(u), "underflow_absolute_allowance_exact": str(underflow),
        "radius_squared_exact": str(rho2), "radius_upper_exact": str(rho),
        "archived_native_vs_exact_real_baseline_max_error": float(baseline_error),
        "maximum_baseline_roundoff_envelope": float(worst_accepted_error),
        "baseline_rows_satisfy_conditional_envelope": True,
        "kernel_operation_contract_independently_verified": False,
        "full_native_candidate_universal_proof": False,
        "new_model_calls": 0, "new_training_calls": 0, "new_labels": 0,
        "limitations": [
            "This is conditional on finite RN32 products/sums or FMA, no overflow and the stated frozen-head graph.",
            "The effective change B*(A'-A) must obey this exact radius; a rounded merged-weight gate is not automatically equivalent.",
            "The archived native baseline fits the bound; that observation alone does not establish every candidate's GPU kernel arithmetic.",
            "Upstream and joint scorer.1 edits, changed B, changed feature extraction and future data are outside scope."
        ],
        "rows_detail": rows,
    }
    output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rows_detail"}, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    run(a.inputs, a.output)

