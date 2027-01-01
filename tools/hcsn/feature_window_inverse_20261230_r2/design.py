"""Select and freeze finite physical observation rows from one declared center.

This is a design step only. QR/SVD are never the neighborhood proof.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import mpmath as mp
import numpy as np
from scipy.linalg import qr

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REFERENCE = ROOT / "tools/hcsn/feature_identifiability_20261230_r2/model.py"
KERNEL = ROOT / "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py"
PINS = {
    str(REFERENCE.relative_to(ROOT)): "8b3a1bd89ae014e77ad52497ac584839070f227a4e7e7bdcc452656d7f5c90f0",
    str(KERNEL.relative_to(ROOT)): "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6",
}
for path, expected in PINS.items():
    if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != expected:
        raise ValueError("Frozen dependency differs: " + path)

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

REF, HX = module("finite_inverse_exact", REFERENCE), module("finite_inverse_r11", KERNEL)
SCALES = (".01", ".01", ".1", ".1", ".1", ".01", "10")
ASSETS = ("80", "90", "100", "110", "125", "150")
CHANNELS = ("Call", "F", "G")

def main():
    started = time.perf_counter()
    theta = np.asarray(REF.physical_theta(REF.CENTER), dtype=float)
    derivative_rows, candidates = [], []
    for asset in ASSETS:
        values, full = HX.evaluate(theta, float(asset), coordinate="asset")
        b, equity = values[:2]
        jac = np.vstack(((b * full[1] - equity * full[0]) / (equity + b) ** 2,
                         full[2], full[3]))[:, [0, 1, 2, 3, 4, 5, 8]]
        jac *= np.asarray(SCALES, dtype=float)
        derivative_rows.extend(jac)
        candidates.extend(dict(asset=asset, channel=channel) for channel in CHANNELS)
    _, _, order = qr(np.asarray(derivative_rows).T, pivoting=True, mode="economic")
    indices = list(map(int, order[:7]))
    selected = [candidates[index] for index in indices]
    with mp.workdps(90):
        center, scales = [mp.mpf(x) for x in REF.CENTER], [mp.mpf(x) for x in SCALES]
        rows = []
        for row in selected:
            channel = CHANNELS.index(row["channel"])
            def function(*eta):
                return REF.ClosedHX(REF.physical_theta(eta)).observe(mp.mpf(row["asset"]))[channel]
            rows.append([mp.diff(function, tuple(center), tuple(int(i == j) for i in range(7))) * scales[j]
                         for j in range(7)])
        matrix = mp.matrix(rows)
        inverse = matrix ** -1
        # These finite decimal strings, interpreted as exact rationals, are the
        # only matrix used by the later interval verification.
        preconditioner = [[mp.nstr(inverse[i, j], 25) for j in range(7)] for i in range(7)]
        exact_center_jacobian = [[mp.nstr(matrix[i, j], 35) for j in range(7)] for i in range(7)]
    result = {
        "schema": "hepta.hcsn.finite-window-inverse.design.v1",
        "scope": "Center-only observation design; no uniform invertibility claim here.",
        "center": list(REF.CENTER), "coordinate_scales": list(SCALES),
        "fixed_maturity": REF.MATURITY, "fixed_coupon": REF.COUPON,
        "candidate_assets": list(ASSETS), "channel_order": list(CHANNELS),
        "candidate_index_rule": "asset-major then Call/F/G",
        "selected_indices": indices, "observations": selected,
        "selection": "SciPy column-pivoted QR of the transposed R11 center Jacobian in scaled coordinates.",
        "preconditioner": preconditioner,
        "preconditioner_definition": "Exact rational numbers represented by these finite decimals, not runtime binary64 values.",
        "center_reference_scaled_jacobian": exact_center_jacobian,
        "numeric_condition_diagnostic_only": float(np.linalg.cond(np.asarray(rows, dtype=float))),
        "frozen_dependency_sha256": PINS,
        "design_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "seconds": time.perf_counter() - started,
    }
    destination = HERE / "DESIGN.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
if __name__ == "__main__":
    main()
