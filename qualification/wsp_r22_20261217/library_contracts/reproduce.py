"""Run pinned, unmodified WSP primitives against independent contract oracles.

This is a deterministic synthetic reproduction. It neither reproduces the paper's
agent benchmark nor loads a trained Hepta checkpoint. Every declared case is kept.
"""

import argparse
import hashlib
import importlib
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import sympy as sp


ROOT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rational_matrix(values):
    arr = np.asarray(values, dtype=np.float64)
    return sp.Matrix(arr.shape[0], arr.shape[1], [sp.Rational(float(v)) for v in arr.flat])


def exact_oracle(keys, target, protected, max_rank=None):
    """Solve all declared equalities, independently of the upstream algorithm."""
    ke, vd = rational_matrix(keys), rational_matrix(target)
    kp = rational_matrix(protected) if len(protected) else sp.zeros(0, ke.cols)
    design = kp.col_join(ke)
    rhs = sp.zeros(kp.rows, vd.cols).col_join(vd)
    feasible = design.rank() == design.row_join(rhs).rank()
    result = {
        "protected_rank": int(kp.rank()),
        "protected_kernel_dimension": int(ke.cols - kp.rank()),
        "all_equalities_feasible": bool(feasible),
        "declared_rank_cap": max_rank,
        "equalities_and_rank_cap_feasible": bool(feasible and (max_rank is None or rhs.rank() <= max_rank)),
    }
    if feasible:
        w = (design.pinv() * rhs).T
        assert w * kp.T == sp.zeros(vd.cols, kp.rows)
        assert w * ke.T == vd.T
        result["minimum_frobenius_patch"] = [[str(v) for v in row] for row in w.tolist()]
        result["minimum_squared_norm"] = str(sum(v * v for v in w))
    return result


def residuals(keys, target, protected, patch):
    w = np.asarray(patch, dtype=np.float64)
    ke, vd = np.asarray(keys, dtype=np.float64), np.asarray(target, dtype=np.float64)
    out = {
        "edit_rel_err": float(np.linalg.norm(ke @ w.T - vd) / max(np.linalg.norm(vd), 1e-12)),
        "delta_frobenius_norm": float(np.linalg.norm(w)),
        "bg_mean_output_norm": 0.0,
        "exact_dyadic_protected_output_zero": True,
    }
    if len(protected):
        kb = np.asarray(protected, dtype=np.float64)
        out["bg_mean_output_norm"] = float(np.mean(np.linalg.norm(kb @ w.T, axis=-1)))
        exact_bg = rational_matrix(patch) * rational_matrix(protected).T
        out["exact_dyadic_protected_output_zero"] = exact_bg == sp.zeros(*exact_bg.shape)
        out["exact_dyadic_protected_output"] = [[str(v) for v in row] for row in exact_bg.tolist()]
    return out


def run_linear(linear):
    fixtures = [
        ("axis_aligned_exact_kernel", [[0, 0, 1]], [[1]], [[1, 0, 0], [0, 1, 0]], {"null_frac": 1 / 3, "ridge": 0}),
        ("full_rank_low_variance_is_not_kernel", [[0, 1, 0]], [[1]], [[1, 0, 0], [0, 0.001, 0], [0, 0, 1]], {"null_frac": 1 / 3, "ridge": 0}),
        ("inconsistent_duplicate_edit_keys", [[0, 0, 1], [0, 0, 1]], [[1], [2]], [], {"ridge": 0.01}),
        ("explicit_rank_truncation", [[1, 0], [0, 1]], [[1, 0], [0, 0.5]], [], {"ridge": 0.01, "max_rank": 1}),
        ("stored_float32_diagnostics", [[1, 2, 3], [2, -1, 0.5]], [[0.2], [0.7]], [], {"ridge": 0.01}),
        ("non_axis_aligned_exact_kernel", [[1, 0, 0]], [[1]], [[1, 2, 3], [2, 4, 6]], {"null_frac": 2 / 3, "ridge": 0}),
    ]
    reports = []
    for name, keys, target, protected, kwargs in fixtures:
        response = linear.nullspace_linear_patch(
            np.array(keys), np.array(target), np.array(protected) if protected else None, **kwargs
        )
        patch = response["delta_w"]
        stored = residuals(keys, target, protected, patch)
        oracle = exact_oracle(keys, target, protected, kwargs.get("max_rank"))
        reports.append({
            "case": name,
            "keys": keys, "target": target, "protected": protected, "arguments": kwargs,
            "exact_oracle": oracle,
            "upstream_diagnostics": response["diagnostics"],
            "stored_patch_diagnostics": stored,
            "diagnostic_absolute_differences": {
                k: abs(stored[k] - v) for k, v in response["diagnostics"].items()
            },
            "patch_dtype": str(patch.dtype),
            "patch": patch.tolist(),
            "patch_little_endian_f32_sha256": digest(patch.astype("<f4").tobytes()),
        })
    assert [r["case"] for r in reports] == json.loads((ROOT / "PROTOCOL.json").read_text())["linear_cases"]
    assert reports[0]["exact_oracle"]["all_equalities_feasible"]
    assert reports[0]["stored_patch_diagnostics"]["exact_dyadic_protected_output_zero"]
    assert not reports[1]["exact_oracle"]["all_equalities_feasible"]
    assert not reports[1]["stored_patch_diagnostics"]["exact_dyadic_protected_output_zero"]
    assert not reports[2]["exact_oracle"]["all_equalities_feasible"]
    assert reports[5]["exact_oracle"]["all_equalities_feasible"]
    return reports


def run_rank1(rank1, protocol):
    """Contrast stored representations; evaluate synthetic fixed-gate block drift."""
    rows = []
    for seed in range(protocol["rank1_seeds"]["first"], protocol["rank1_seeds"]["first"] + protocol["rank1_seeds"]["count"]):
        rng = np.random.default_rng(seed)
        hp = rng.normal(size=(4, 6)) + np.array([0.5, 0, 0, 0, 0, 0])
        hn = rng.normal(size=(4, 6))
        hb = rng.normal(size=(6, 6))
        wg = rng.normal(scale=0.3, size=(8, 6))
        wu = rng.normal(scale=0.3, size=(8, 6))
        wd = rng.normal(scale=0.3, size=(6, 8))
        target = rng.normal(size=6)
        answer = rank1.residual_rank1_edit(hp, hn, hb, wg, wu, wd, target)
        dense = answer["delta_w"]
        # Each F32 multiplication is exactly representable in F64 before rounding.
        factored = np.outer(answer["u"].astype(np.float64), answer["v"].astype(np.float64)).astype(np.float32)
        different = dense.view(np.uint32) != factored.view(np.uint32)
        exact_rank = int(rational_matrix(dense).rank()) if seed in protocol["exact_dyadic_rank_seeds"] else None
        # A diagnostic synthetic SwiGLU evaluation, not a metered benchmark run.
        x = np.concatenate([hp, hn, hb])
        gate = x @ wg.T
        silu_gate = gate / (1 + np.exp(-gate))
        actual_delta = (silu_gate * (x @ dense.astype(np.float64).T)) @ wd.T
        t_unit = target / np.linalg.norm(target)
        rows.append({
            "seed": seed,
            "dense_f32_sha256": digest(dense.astype("<f4").tobytes()),
            "factored_f32_sha256": digest(factored.astype("<f4").tobytes()),
            "different_f32_words": int(np.count_nonzero(different)),
            "dense_factor_max_abs_difference": float(np.max(np.abs(dense.astype(np.float64) - factored.astype(np.float64)))),
            "dense_factor_relative_frobenius_difference": float(np.linalg.norm(dense.astype(np.float64) - factored.astype(np.float64)) / np.linalg.norm(dense.astype(np.float64))),
            "numerical_f32_rank": int(np.linalg.matrix_rank(dense)),
            "exact_dyadic_rank": exact_rank,
            "upstream_diagnostics": answer["diagnostics"],
            "input_max_abs": float(max(np.max(np.abs(v)) for v in (hp, hn, hb, wg, wu, wd, target))),
            "factor_u_norm": float(np.linalg.norm(answer["u"].astype(np.float64))),
            "factor_v_norm": float(np.linalg.norm(answer["v"].astype(np.float64))),
            "synthetic_positive_mean_target_projection": float(np.mean(actual_delta[:4] @ t_unit)),
            "surrogate_requested_projection_magnitude": 0.9 * answer["diagnostics"]["target_norm_used"],
            "synthetic_background_mean_delta_norm": float(np.mean(np.linalg.norm(actual_delta[8:], axis=1))),
            "synthetic_background_max_delta_norm": float(np.max(np.linalg.norm(actual_delta[8:], axis=1))),
        })
    return {
        "cases": rows,
        "n_cases": len(rows),
        "dense_and_factored_differ_cases": sum(r["different_f32_words"] > 0 for r in rows),
        "different_words_total": sum(r["different_f32_words"] for r in rows),
        "total_words": len(rows) * 8 * 6,
        "max_relative_dense_factor_difference": max(r["dense_factor_relative_frobenius_difference"] for r in rows),
        "exact_rank_evaluated_cases": sum(r["exact_dyadic_rank"] is not None for r in rows),
        "exact_rank_greater_than_one_cases": sum(r["exact_dyadic_rank"] is not None and r["exact_dyadic_rank"] > 1 for r in rows),
        "numerical_rank_greater_than_one_cases": sum(r["numerical_f32_rank"] > 1 for r in rows),
        "nonpositive_true_swiglu_target_projection_cases": sum(r["synthetic_positive_mean_target_projection"] <= 0 for r in rows),
        "finite_patch_norm_range": [min(r["upstream_diagnostics"]["delta_frobenius_norm"] for r in rows), max(r["upstream_diagnostics"]["delta_frobenius_norm"] for r in rows)],
        "scope": "Moderate deterministic synthetic states; no trained network, task labels, gradient training or quality selection",
    }


def run_verification(verify):
    with tempfile.TemporaryDirectory(prefix="wsp-r22-contract-") as directory:
        d = Path(directory)
        np.savez(d / "base.npz", weight=np.ones((4, 4), dtype=np.float32))
        np.savez(d / "delta.npz", weight=2 * np.eye(4, dtype=np.float32))
        out = verify.inspect_delta_patch(d / "delta.npz", d / "base.npz", max_l0=0.1, max_rank=1)
    assert out["ok"] is True
    assert out["within_l0_budget"] is False and out["within_rank_budget"] is False
    return {
        "upstream_report": out,
        "explicit_and_budget_admissible": bool(out["ok"] and out["within_l0_budget"] and out["within_rank_budget"]),
        "explicit_or_budget_admissible": bool(out["ok"] and (out["within_l0_budget"] or out["within_rank_budget"])),
        "interpretation": "ok is a finite/shape/nonzero diagnostic, not acceptance of a declared budget policy",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "RESULT.json")
    args = parser.parse_args()
    protocol_bytes = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    source_manifest = json.loads((ROOT / "UPSTREAM.json").read_text())
    for source in source_manifest["files"]:
        b = (ROOT / source["path"]).read_bytes()
        assert digest(b) == source["sha256"]
        assert hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest() == source["git_blob"]
    sys.path.insert(0, str(ROOT / "vendor"))
    linear = importlib.import_module("wsp_toolkit.linear_patch")
    rank1 = importlib.import_module("wsp_toolkit.rank1_steer")
    verify = importlib.import_module("wsp_toolkit.verify_ops")
    for module in (linear, rank1, verify):
        assert Path(module.__file__).resolve().is_relative_to(ROOT / "vendor")
    started = time.perf_counter()
    result = {
        "schema": "hepta.wsp.r22.library_contract_result.v1",
        "experiment_kind": protocol["experiment_kind"],
        "protocol_sha256": digest(protocol_bytes),
        "runner_sha256": digest(Path(__file__).read_bytes()),
        "source_manifest_sha256": digest((ROOT / "UPSTREAM.json").read_bytes()),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__, "sympy": sp.__version__},
        "linear_cases": run_linear(linear),
        "rank1_cases": run_rank1(rank1, protocol),
        "verification_case": run_verification(verify),
        "quality_evaluation": None,
        "ndu_evaluation": None,
        "production_activation": False,
        "all_declared_cases_retained": True,
    }
    result["execution_seconds"] = time.perf_counter() - started
    args.output.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    args.output.write_bytes(raw)
    print(json.dumps({"output": str(args.output), "sha256": digest(raw), "bytes": len(raw), "execution_seconds": result["execution_seconds"], "linear_cases": len(result["linear_cases"]), "rank1_cases": result["rank1_cases"]["n_cases"], "different_rank1_representations": result["rank1_cases"]["dense_and_factored_differ_cases"], "budget_ok_is_not_approval": result["verification_case"]["upstream_report"]["ok"] and not result["verification_case"]["explicit_or_budget_admissible"]}, sort_keys=True))


if __name__ == "__main__":
    main()
