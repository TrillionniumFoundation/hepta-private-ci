"""Independent NumPy equations for a fixed, previously observed 96-row cache."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np


def identity(path):
    path = Path(path)
    return {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", type=Path)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("head", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    profile, data, head_path, out = args.profile, args.prepared, args.head, args.output
    assert identity(head_path)["sha256"] == "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6"
    head = np.fromfile(head_path, dtype="<f4").reshape(50304, 128).astype(np.float64)
    hidden = np.fromfile(data / "hidden.f32le.bin", dtype="<f4").reshape(96, 128)
    basis = np.fromfile(profile / "basis.f64le.bin", dtype="<f8").reshape(128, 8)
    coefficients = np.concatenate([
        np.fromfile(data / f"owner_{owner}.f64le.bin", dtype="<f8").reshape(25152, 9)
        for owner in range(2)
    ])
    projected = hidden.astype(np.float64) @ basis
    projected /= np.maximum(1.0, np.linalg.norm(projected, axis=1))[:, None]
    phi = np.column_stack([np.ones(96), projected]) / np.sqrt(2.0)
    base = hidden.astype(np.float64) @ head.T
    corrected = base + phi @ coefficients.T
    rust_base = np.fromfile(out / "rust_base.f64le.bin", dtype="<f8").reshape(96, 50304)
    rust_corrected = np.fromfile(out / "rust_hidden_logits.f64le.bin", dtype="<f8").reshape(96, 50304)
    rust_phi = np.fromfile(out / "rust_phi.f64le.bin", dtype="<f8").reshape(96, 9)
    cached_base = np.fromfile(data / "base.f64le.bin", dtype="<f8").reshape(96, 50304)
    cached_corrected = cached_base + phi @ coefficients.T
    # Under the declared F32 dot model, with no overflow/underflow contribution,
    # this is the classical gamma_128 forward bound. It is checked empirically
    # here; it does not certify an unspecified accelerator's reduction profile.
    unit_roundoff = 2.0 ** -24
    gamma = 128 * unit_roundoff / (1 - 128 * unit_roundoff)
    absolute_products = np.abs(hidden.astype(np.float64)) @ np.abs(head).T
    fp32_bound = gamma * absolute_products + 1e-10
    cache_error = np.abs(rust_base - cached_base)
    report = json.loads((out / "RUST_REPORT.json").read_text())
    row_ids = [hashlib.sha256(row.astype("<f4", copy=False).tobytes()).hexdigest() for row in hidden]
    metrics = {
        "base_f64_reference_max_abs": float(np.max(np.abs(rust_base - base))),
        "corrected_f64_reference_max_abs": float(np.max(np.abs(rust_corrected - corrected))),
        "phi_reference_max_abs": float(np.max(np.abs(rust_phi - phi))),
        "base_cached_f32_max_abs": float(cache_error.max()),
        "base_cached_f32_mean_abs": float(cache_error.mean()),
        "base_cached_f32_gamma128_max_ratio": float(np.max(cache_error / fp32_bound)),
        "base_argmax_changes_against_cached_f32": int(np.sum(np.argmax(rust_base, axis=1) != np.argmax(cached_base, axis=1))),
        "corrected_argmax_changes_against_cached_f32": int(np.sum(np.argmax(rust_corrected, axis=1) != np.argmax(cached_corrected, axis=1))),
    }
    checks = {
        "finite_outputs": bool(np.isfinite(rust_base).all() and np.isfinite(rust_corrected).all() and np.isfinite(rust_phi).all()),
        "base_f64_reference": metrics["base_f64_reference_max_abs"] <= 1e-10,
        "corrected_f64_reference": metrics["corrected_f64_reference_max_abs"] <= 1e-10,
        "phi_reference": metrics["phi_reference_max_abs"] <= 1e-12,
        "cached_f32_dot_bound": metrics["base_cached_f32_gamma128_max_ratio"] <= 1.0,
        "base_argmax_preserved": metrics["base_argmax_changes_against_cached_f32"] == 0,
        "corrected_argmax_preserved": metrics["corrected_argmax_changes_against_cached_f32"] == 0,
        "all_row_hidden_identities": report["row_hidden_digests"] == row_ids,
        "new_input_rejections": all(report["head_rejections"].values()),
        "previous_input_rejections": report["all_rejections_passed"],
        "read_only_advice": report["authority"] == "DENY_ALL",
    }
    result = {
        "schema": "pft.same-hidden.independent-comparison.v1",
        "rows": 96, "logits": 96 * 50304, "metrics": metrics, "checks": checks,
        "all_checks_passed": all(checks.values()),
        "new_data_or_training": False, "online_backbone": False,
        "same_math_vs_cached_f32_bitwise_equivalence_claim": False,
        "elapsed_seconds": time.perf_counter() - started,
        "numpy_version": np.__version__,
        "outputs": {p.name: identity(p) for p in sorted(out.glob("rust_*.bin"))},
    }
    (out / "INDEPENDENT_COMPARISON.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))
    if not result["all_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
