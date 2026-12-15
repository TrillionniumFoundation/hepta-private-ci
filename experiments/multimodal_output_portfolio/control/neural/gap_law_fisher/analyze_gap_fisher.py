"""Descriptive replay of frozen gap scores; no new draws, models or kernel calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import time
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np

EXPECTED = {
    "analysis.json": (318774, "762fdb9ba4616bf070fb6d5eba443811d8efdaa7457c3c6c7c7c65a469566fea"),
    "artifact-manifest.json": (1409, "c5b7fb9f132d22a4e5b97cb5f2ab56b74bb8c7fc21430537daef59cd5039820e"),
    "joint_draws_902501.npz": (4148441, "129dadcf3c403db2c881b77a719714c2087a405ec8acf58b289b3c70c99bedad"),
    "joint_draws_902502.npz": (4223295, "13d0aa6cbc85332e7c5abc96c5d43fc986b0a7029ba1c15b89a5a6a26271b215"),
    "joint_draws_902503.npz": (4304435, "d48bf3619729a577dbd1b922fa44379fcf3175e5d114d6845246bf4e1dc3ca28"),
}
GEOMETRIES = {
    902501: [-0.2, -0.6, 0.7, 0.9, 0.8],
    902502: [0.15, 0.0, 0.7, 0.9, 0.8],
    902503: [0.2, 0.9, 0.7, 0.9, 0.8],
}
IDENTITY_TOLERANCE = 1e-12
LD = np.longdouble


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plain(array):
    return np.asarray(array, dtype=float).tolist()


def checked_input(root, name):
    path = root / name
    size, digest = EXPECTED[name]
    if path.stat().st_size != size or sha256(path) != digest:
        raise ValueError("Frozen input identity mismatch: " + name)
    return path


def analyze_geometry(root, geom):
    seed = geom["seed"]
    physical = GEOMETRIES[seed]
    if geom["physical"] != physical or geom["samples"] != 65536:
        raise ValueError("Unexpected saved geometry")
    path = checked_input(root, f"joint_draws_{seed}.npz")
    with np.load(path, allow_pickle=False) as saved:
        score = saved["score"].astype(LD)
        endpoint = saved["endpoint"].astype(LD)
    size = len(endpoint)
    if score.shape != (65536, 5) or size != 65536:
        raise ValueError("Unexpected retained array dimensions")
    if not np.all(np.isfinite(score)) or not np.all(np.isfinite(endpoint)):
        raise ValueError("Nonfinite saved input")
    v, mu, sigma, b, t = map(LD, physical)
    # Fisher is the uncentered E[S S^T], not the centered sample covariance.
    fisher = score.T @ score / size
    fisher = (fisher + fisher.T) / 2
    entry_se = np.empty((5, 5), dtype=LD)
    for i in range(5):
        for j in range(i, 5):
            product = score[:, i] * score[:, j]
            se = np.sqrt(np.sum((product - product.mean()) ** 2) / (size * (size - 1)))
            entry_se[i, j] = entry_se[j, i] = se
    gauge = np.array([0, -mu, -sigma / 2, 0, t], dtype=LD)
    terms = score * gauge
    residual = terms.sum(axis=1)
    normalized = np.abs(residual) / (1 + np.abs(terms).sum(axis=1))
    fisher_residual = fisher @ gauge
    norm = lambda x: np.sqrt(np.sum(x * x))
    relative_matrix_residual = norm(fisher_residual) / (norm(fisher) * norm(gauge))
    drift_from_endpoint = (endpoint - v - mu * t) / (sigma * sigma)
    drift_residual = score[:, 1] - drift_from_endpoint
    drift_relative = np.abs(drift_residual) / (1 + np.abs(drift_from_endpoint))
    exact_i_mu_mu = t / (sigma * sigma)
    exact_iid_se = np.sqrt(LD(2) / size) * exact_i_mu_mu
    # Signed F64 eigensolver results are preserved: no PSD clipping.
    eigenvalues = np.linalg.eigvalsh(np.asarray(fisher, dtype=np.float64))
    if not all(np.all(np.isfinite(x)) for x in
               (fisher, entry_se, residual, eigenvalues, fisher_residual)):
        raise ValueError("Nonfinite derived diagnostic")
    return {
        "seed": seed,
        "physical_order": ["v", "mu", "sigma", "b", "t"],
        "physical": physical,
        "samples_reused": size,
        "npz_sha256": sha256(path),
        "fisher_estimator": "uncentered S.T @ S / N at fixed (N,U)",
        "empirical_fisher": plain(fisher),
        "empirical_entry_standard_errors": plain(entry_se),
        "score_mean": plain(score.mean(axis=0)),
        "eigenvalues_f64_ascending_signed": plain(eigenvalues),
        "eigenvalue_scope": "sample matrix only; coordinate dependent; no uniform spectral bound or exact rank certificate",
        "gauge_tangent": plain(gauge),
        "pointwise_gauge_max_abs_residual": float(np.max(np.abs(residual))),
        "pointwise_gauge_rms_residual": float(np.sqrt(np.mean(residual * residual))),
        "pointwise_gauge_max_scaled_residual": float(np.max(normalized)),
        "empirical_fisher_times_gauge": plain(fisher_residual),
        "matrix_gauge_relative_frobenius_residual": float(relative_matrix_residual),
        "numerical_identity_tolerance": IDENTITY_TOLERANCE,
        "numerical_gauge_identity_passed": bool(np.max(normalized) <= IDENTITY_TOLERANCE),
        "drift_score_vs_endpoint_max_abs_difference": float(np.max(np.abs(drift_residual))),
        "drift_score_vs_endpoint_max_scaled_difference": float(np.max(drift_relative)),
        "numerical_drift_identity_passed": bool(np.max(drift_relative) <= IDENTITY_TOLERANCE),
        "drift_fisher_exact": float(exact_i_mu_mu),
        "drift_fisher_empirical": float(fisher[1, 1]),
        "drift_fisher_empirical_minus_exact": float(fisher[1, 1] - exact_i_mu_mu),
        "drift_fisher_sample_standard_error": float(entry_se[1, 1]),
        "drift_fisher_exact_iid_standard_error": float(exact_iid_se),
        "drift_fisher_standardized_difference": float((fisher[1, 1] - exact_i_mu_mu) / exact_iid_se),
        "drift_statistic_scope": "descriptive observed difference; not a post-hoc pass/fail gate or confidence guarantee",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    analysis_path = checked_input(args.artifacts, "analysis.json")
    manifest_path = checked_input(args.artifacts, "artifact-manifest.json")
    analysis = json.loads(analysis_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    if not analysis["complete"]:
        raise ValueError("Original result was incomplete")
    geometries = analysis["sample_geometries"]
    if [g["seed"] for g in geometries] != list(GEOMETRIES):
        raise ValueError("Unexpected sample geometry order")
    entries = {entry["path"]: entry for entry in manifest["files"]}
    for name, (size, digest) in EXPECTED.items():
        checked_input(args.artifacts, name)
        if name != "artifact-manifest.json":
            entry = entries[name]
            if entry["bytes"] != size or entry["sha256"] != digest:
                raise ValueError("Manifest binding mismatch: " + name)
    rows = [analyze_geometry(args.artifacts, geom) for geom in geometries]
    complete = all(r["numerical_gauge_identity_passed"] and r["numerical_drift_identity_passed"] for r in rows)
    result = {
        "schema": "hepta-fixed-gap-fisher-retained-draw-analysis-v1",
        "complete": complete,
        "scope": "descriptive reuse of frozen scores; source frozen before this postprocessing execution",
        "analysis_source_sha256": sha256(Path(__file__)),
        "inputs": {name: {"bytes": size, "sha256": digest} for name, (size, digest) in EXPECTED.items()},
        "geometries": rows,
        "total_draws_reused": sum(r["samples_reused"] for r in rows),
        "new_random_draws": 0,
        "new_scientific_verification_runs": 0,
        "model_forward_calls": 0,
        "training_updates": 0,
        "production_kernel_calls": 0,
        "statistical_acceptance_gates": [],
        "uniform_parameter_domain_bound_certified": False,
        "fisher_coordinates": "fixed gap U=b-V; not fixed terminal-voltage observation",
        "floating_point_enclosure": False,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "longdouble_precision_bits": int(np.finfo(LD).nmant + 1),
            "eigensolver_dtype": "float64",
        },
        "elapsed_seconds_before_output_write": time.perf_counter() - started,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": complete, "draws_reused": result["total_draws_reused"],
                      "new_random_draws": 0, "elapsed_seconds": time.perf_counter() - started,
                      "rows": [{"seed": r["seed"], "eigenvalues": r["eigenvalues_f64_ascending_signed"],
                                "gauge_max_abs": r["pointwise_gauge_max_abs_residual"],
                                "I_mu_mu": r["drift_fisher_empirical"],
                                "I_mu_mu_exact": r["drift_fisher_exact"]}
                               for r in rows]}, allow_nan=False))
    if not complete:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
