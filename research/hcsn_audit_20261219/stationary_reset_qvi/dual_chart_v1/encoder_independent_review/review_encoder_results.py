"""Independent 80-digit review of saved encoder arrays; no producer imports or solves."""
import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import mpmath as mp
import numpy as np

DPS = 80
SOURCE_HASHES = {
    "qualify_encoder.py": "7ba45d7540287fae2a1187e4fa36974bcf6d21681ecbaaa77d6c93dc861c8a6a",
    "risk_preserving_encoder.py": "db25ec4593e977777e17abc399e169767ec8bd5d553a55b26985f0241a37fb2a",
    "encoder_protocol_v1.json": "575705bc4101cabe13b10d949292c6c2860672f23d1b4f0005075e8630750ebd",
    "log_chart.py": "fe063d7de888080de211a63a7e31e001482233b89c6ff52294ce0975450d081a",
}


def identity(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def safe_path(root, relative):
    path = root / relative
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Artifact path escaped its root")
    return path


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        value = {key: archive[key].copy() for key in archive.files}
    if not all(np.isfinite(x).all() for x in value.values()):
        raise ValueError("Non-finite saved array")
    return value


def high(value):
    value = np.asarray(value)
    return np.array([mp.mpf(float(x)) for x in value.flat], dtype=object).reshape(value.shape)


def floats(value):
    value = np.asarray(value)
    return np.array([float(x) for x in value.flat]).reshape(value.shape)


def largest(value):
    return max((abs(mp.mpf(x)) for x in np.asarray(value, dtype=object).flat), default=mp.mpf(0))


def squared(value):
    return mp.fsum(x * x for x in np.asarray(value, dtype=object).flat)


def fields(B, D, X):
    """Direct high-precision F=z+exp(-z)-1 and P=(1+z)exp(-z)."""
    q, v = B @ X, D @ X
    channels = np.empty(q.shape + (2,), dtype=object)
    log_f = np.empty(q.shape, dtype=object)
    hprime, kprime = np.empty(q.shape, dtype=object), np.empty(q.shape, dtype=object)
    for index in np.ndindex(q.shape):
        z = mp.exp(q[index])
        F = z + mp.expm1(-z)
        log_p = mp.log1p(z) - z
        tail = -mp.expm1(log_p)
        log_f[index] = mp.log(F)
        channels[index + (0,)] = log_f[index] - v[index]
        channels[index + (1,)] = log_p - mp.log(tail)
        hprime[index] = z * (-mp.expm1(-z)) / F
        kprime[index] = -z * z / ((1 + z) * tail)
    return {"q": q, "v": v, "log_f": log_f, "channels": channels,
            "hprime": hprime, "kprime": kprime}


class Review:
    def __init__(self, tolerance):
        self.tolerance, self.checks = tolerance, []

    def check(self, name, passed, **extra):
        self.checks.append({"name": name, "passed": bool(passed), **extra})

    def compare(self, name, saved, expected, tolerance=None):
        saved, expected = np.asarray(saved), np.asarray(expected)
        if saved.shape != expected.shape:
            self.check(name, False, saved_shape=list(saved.shape), expected_shape=list(expected.shape))
            return
        error = largest(high(saved) - expected)
        limit = self.tolerance if tolerance is None else tolerance
        self.check(name, error <= limit, maximum_absolute_error=float(error), tolerance=float(limit))


def review_case(result_root, spec, cfg, audit):
    name, d, n, m, protected, gamma, target = spec
    folder, prefix = result_root / name, name + ":"
    raw = arrays(folder / "input.npz")
    B, D, X, Q, T, Rtrue, off, cot = (high(raw[key]) for key in
                                      ("B", "D", "X", "Q", "T", "Rtrue", "off", "cotangent"))
    shapes = {"B": (m, d), "D": (m, d), "X": (d, n), "Q": (d, len(protected)),
              "T": (m, n), "off": (d, cfg["off_training_algebra_inputs"]), "cotangent": (m, n, 2)}
    if any(raw[key].shape != shape for key, shape in shapes.items()):
        raise ValueError("Saved input shape differs from frozen case")
    audit.compare(prefix + "protection_basis", raw["Q"], high(np.eye(d)[:, protected]))
    base, other = fields(B, D, X), fields(B, D, off)
    audit.compare(prefix + "independent_base", arrays(folder / "base_train.npz")["channels"], base["channels"])
    audit.compare(prefix + "independent_off", arrays(folder / "base_off_inputs.npz")["channels"], other["channels"])
    solved, edited = arrays(folder / "raw_solve.npz"), arrays(folder / "edit.npz")
    meta = json.loads((folder / "raw_solve.json").read_text())
    for key, value in solved.items():
        audit.check(prefix + "raw_edit_identity:" + key, np.array_equal(value, edited[key]))
    R = high(solved["R"])
    P = high(np.eye(d)) - Q @ Q.T
    residual = R @ X - T
    normal = (residual @ X.T + mp.mpf(gamma) * R) @ P
    protection = R @ Q
    objective = squared(residual) + mp.mpf(gamma) * squared(R)
    for key, value in {"projector": P, "projected_inputs": P @ X, "target_residual": residual,
                       "projected_normal_residual": normal, "protection_residual": protection}.items():
        audit.compare(prefix + "independent_" + key, solved[key], value)
    audit.compare(prefix + "objective", np.array(meta["objective"]), np.array(objective))
    audit.check(prefix + "protection_gate", largest(protection) <= cfg["algebra_atol"], error=float(largest(protection)))
    audit.check(prefix + "normal_gate", largest(normal) <= cfg["algebra_atol"], error=float(largest(normal)))
    threshold = mp.mpf("1e-10") + mp.mpf("1e-10") * largest(T)
    exact_fit = largest(residual) <= threshold
    audit.check(prefix + "fit_metadata", bool(exact_fit) == meta["exact_fit_within_tolerance"])
    audit.compare(prefix + "fit_threshold", np.array(meta["exact_fit_threshold"]), np.array(threshold))
    audit.check(prefix + "ridge_metadata", meta["ridge"] == gamma)
    if gamma > 0:
        audit.check(prefix + "solver_branch", meta["method"] == ("ridge_dual" if n <= d else "ridge_primal"))
    else:
        singular = solved["singular_values"]
        cutoff = 1e-12 * singular[0]
        audit.check(prefix + "truncated_svd_metadata", meta["method"] == "truncated_svd"
                    and meta["pinv_rcond"] == 1e-12 and meta["retained_rank"] == int(np.sum(singular > cutoff))
                    and meta["singular_cutoff"] == cutoff,
                    scope="Saved spectrum metadata, not an independent SVD or edit solve.")
    if target == "reachable":
        audit.compare(prefix + "known_target", raw["T"], Rtrue @ X)
        audit.compare(prefix + "known_solution", solved["R"], Rtrue)
        audit.check(prefix + "reachable_fit", exact_fit)
    if target in ("duplicate", "protected") or name == "all_protected":
        audit.check(prefix + "intended_fit_failure", not exact_fit)
    if target == "duplicate":
        audit.check(prefix + "geometric_conflict_witness", np.array_equal(raw["X"][:, 0], raw["X"][:, 1])
                    and not np.array_equal(raw["T"][:, 0], raw["T"][:, 1]))
    if target == "protected":
        audit.check(prefix + "protected_conflict_witness", largest(X[:, 0] - Q[:, 0]) == 0 and largest(T[:, 0]) > 0)
    if name == "all_protected":
        audit.check(prefix + "all_protected_witness", largest(P) == 0 and largest(T) > 0)
    Dnew = high(edited["Dnew"])
    audit.compare(prefix + "weight_update", edited["Dnew"], D - R)
    after, off_after = fields(B, Dnew, X), fields(B, Dnew, off)
    for key, reference in {"before": base["channels"], "after": after["channels"],
                           "off_before": other["channels"], "off_after": off_after["channels"]}.items():
        audit.compare(prefix + "edit_" + key, edited[key], reference)
    audit.check(prefix + "train_risk_bitwise", np.array_equal(edited["before"][..., 1], edited["after"][..., 1]))
    audit.check(prefix + "off_risk_bitwise", np.array_equal(edited["off_before"][..., 1], edited["off_after"][..., 1]))
    audit.check(prefix + "independent_fixed_B_risk", largest(after["channels"][..., 1] - base["channels"][..., 1]) == 0
                and largest(off_after["channels"][..., 1] - other["channels"][..., 1]) == 0)
    audit.check(prefix + "independent_call_shift", largest(after["channels"][..., 0] - base["channels"][..., 0] - R @ X) <= cfg["algebra_atol"]
                and largest(off_after["channels"][..., 0] - other["channels"][..., 0] - R @ off) <= cfg["algebra_atol"])
    if protected:
        saved = arrays(folder / "protected.npz")
        old_q, new_q = fields(B, D, Q)["channels"], fields(B, Dnew, Q)["channels"]
        audit.compare(prefix + "protected_before", saved["before"], old_q)
        audit.compare(prefix + "protected_after", saved["after"], new_q)
        audit.check(prefix + "protected_gate", largest(old_q - new_q) <= cfg["algebra_atol"])
    perturb = arrays(folder / "quadratic_optimality.npz")
    actual, expected = [], []
    for e in high(perturb["perturbations"]):
        audit.check(prefix + "feasible_perturbation", largest(e @ Q) <= cfg["algebra_atol"])
        actual.append(squared((R + e) @ X - T) + mp.mpf(gamma) * squared(R + e) - objective)
        expected.append(squared(e @ X) + mp.mpf(gamma) * squared(e))
    audit.compare(prefix + "quadratic_actual", perturb["actual"], np.array(actual, dtype=object))
    audit.compare(prefix + "quadratic_expected", perturb["expected"], np.array(expected, dtype=object))
    audit.check(prefix + "quadratic_identity", largest(np.array(actual) - np.array(expected)) <= cfg["algebra_atol"])
    path = arrays(folder / "paired_path.npz")
    audit.check(prefix + "paired_steps", np.array_equal(path["steps"], cfg["path_steps"]))
    for index, step in enumerate(path["steps"]):
        ref = fields(B, D - mp.mpf(float(step)) * R, X)["channels"]
        audit.compare(prefix + "paired_path:" + str(index), path["channels"][index], ref)
        audit.check(prefix + "paired_linear_call:" + str(index),
                    largest(ref[..., 0] - base["channels"][..., 0] - mp.mpf(float(step)) * (R @ X)) < mp.mpf("1e-65"))
    changed = arrays(folder / "changed_B_control.npz")
    audit.compare(prefix + "B_change", changed["Bchanged"], B + high(np.full(raw["B"].shape, .07)))
    changed_ref = fields(high(changed["Bchanged"]), D, off)["channels"]
    audit.compare(prefix + "changed_B_channels", changed["channels"], changed_ref)
    audit.check(prefix + "B_change_risk", largest(changed_ref[..., 1] - other["channels"][..., 1]) >= cfg["negative_B_change_min"])
    qgrad = cot[..., 0] * base["hprime"] + cot[..., 1] * base["kprime"]
    vgrad = -cot[..., 0]
    gradients = {"B": qgrad @ X.T, "D": vgrad @ X.T, "X": B.T @ qgrad + D.T @ vgrad}
    saved_vjp = arrays(folder / "vjp.npz")
    for key, gradient in gradients.items():
        audit.compare(prefix + "independent_vjp:" + key, saved_vjp[key], gradient)
    fd_records = []
    for variable in ("B", "D", "X"):
        previous = None
        for index, step in enumerate(cfg["fd_steps"]):
            saved = arrays(folder / ("fd_" + variable.lower() + "_" + str(index) + ".npz"))
            direction = high(saved["direction"])
            audit.check(prefix + "fd_step:" + variable + str(index), float(saved["step"]) == step)
            audit.check(prefix + "fd_unit_direction:" + variable + str(index), abs(squared(direction) - 1) <= cfg["algebra_atol"])
            if previous is not None:
                audit.check(prefix + "same_fd_direction:" + variable, np.array_equal(previous, saved["direction"]))
            previous = saved["direction"]
            plus, minus = {"B": B.copy(), "D": D.copy(), "X": X.copy()}, {"B": B.copy(), "D": D.copy(), "X": X.copy()}
            h = mp.mpf(float(step))
            plus[variable] += h * direction
            minus[variable] -= h * direction
            yp, ym = fields(**plus)["channels"], fields(**minus)["channels"]
            analytic = mp.fsum((gradients[variable] * direction).flat)
            fd = mp.fsum((cot * (yp - ym)).flat) / (2 * h)
            saved_array_fd = mp.fsum((cot * (high(saved["plus"]) - high(saved["minus"]))).flat) / (2 * h)
            limit = cfg["fd_atol"] + cfg["fd_rtol"] * abs(analytic)
            label = prefix + "fd:" + variable + ":" + str(index)
            audit.compare(label + ":plus", saved["plus"], yp)
            audit.compare(label + ":minus", saved["minus"], ym)
            audit.compare(label + ":saved_analytic", saved["analytic"], np.array(analytic))
            audit.compare(label + ":saved_fd_arithmetic", saved["fd"], np.array(saved_array_fd), tolerance=cfg["fd_atol"])
            audit.check(label + ":independent_gate", abs(fd - analytic) <= limit, error=float(abs(fd - analytic)), limit=float(limit))
            audit.check(label + ":saved_fd_gate", abs(mp.mpf(float(saved["fd"])) - analytic) <= limit)
            fd_records.append({"variable": variable, "step": step, "analytic": float(analytic),
                               "independent_fd": float(fd), "saved_fd": float(saved["fd"]),
                               "reference_error": float(abs(fd - analytic)), "original_limit": float(limit)})
    return {"case": name, "independent_log_F": floats(base["log_f"]).tolist(),
            "independent_channels": floats(base["channels"]).tolist(),
            "maximum_normal_residual": float(largest(normal)), "maximum_protection_residual": float(largest(protection)),
            "objective": float(objective), "exact_fit_within_tolerance": bool(exact_fit), "fd_records": fd_records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--expected-manifest", required=True)
    parser.add_argument("--expected-summary", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    start = time.perf_counter()
    mp.mp.dps = DPS
    source, results = args.source_root.resolve(), args.results.resolve()
    manifest_path, summary_path = source / "ENCODER_SOURCE_FREEZE.json", results / "summary.json"
    if identity(manifest_path)["sha256"] != args.expected_manifest or identity(summary_path)["sha256"] != args.expected_summary:
        raise ValueError("Published source/result identity differs")
    for name, digest in SOURCE_HASHES.items():
        if identity(source / name)["sha256"] != digest:
            raise ValueError("Expected source/protocol changed")
    manifest, summary = json.loads(manifest_path.read_text()), json.loads(summary_path.read_text())
    for item in manifest["files"]:
        if identity(safe_path(source, item["file"])) != item:
            raise ValueError("Frozen source bytes differ")
    cfg = json.loads((source / "encoder_protocol_v1.json").read_text())
    input_records = []
    for item in summary["files_before_summary"]:
        path = safe_path(results, item["file"])
        actual = identity(path) | {"file": item["file"]}
        if actual != item:
            raise ValueError("Saved artifact identity differs")
        input_records.append(actual)
    audit = Review(cfg["algebra_atol"])
    audit.check("producer_summary_accounting", summary["checks_total"] == len(summary["checks"])
                and summary["checks_failed"] == sum(not row["passed"] for row in summary["checks"])
                and summary["passed"] == all(row["passed"] for row in summary["checks"]))
    cases = [review_case(results, spec, cfg, audit) for spec in cfg["cases"]]
    trunc = arrays(results / "truncation_control.npz")
    Xt, Tt, Rt, known = (high(trunc[key]) for key in ("X", "T", "R", "known_exact_R"))
    audit.compare("truncation:fixed_X", trunc["X"], high(np.diag(cfg["truncation_control"]["X_diagonal"])))
    audit.compare("truncation:fixed_T", trunc["T"], high(cfg["truncation_control"]["target"]))
    audit.compare("truncation:known_singular_values", trunc["singular_values"], high(cfg["truncation_control"]["X_diagonal"]))
    cutoff = mp.mpf("1e-12") * Xt[0, 0]
    audit.compare("truncation:cutoff", trunc["cutoff"], np.array(cutoff))
    audit.check("truncation:rank", int(trunc["retained_rank"]) == cfg["truncation_control"]["retained_rank"])
    audit.check("truncation:known_real_target_reachable", largest(known @ Xt - Tt) <= cfg["algebra_atol"])
    actual_objective, known_objective = squared(Rt @ Xt - Tt), squared(known @ Xt - Tt)
    audit.compare("truncation:returned_objective", trunc["returned_objective"], np.array(actual_objective))
    audit.compare("truncation:known_objective", trunc["known_objective"], np.array(known_objective))
    audit.check("truncation:not_original_problem_optimum", actual_objective > known_objective + mp.mpf(".5"))
    path = arrays(results / "general_path/arrays.npz")
    B0, B1, D0, D1, X = (high(path[key]) for key in ("B0", "B1", "D0", "D1", "X"))
    audit.check("general_path:steps", np.array_equal(path["steps"], cfg["path_steps"]))
    first, last = fields(B0, D0, X)["channels"], fields(B1, D1, X)["channels"]
    dq = (B1 - B0) @ X
    path_records = []
    for index, t in enumerate(high(path["steps"])):
        channels = fields((1 - t) * B0 + t * B1, (1 - t) * D0 + t * D1, X)["channels"]
        deficit = channels[..., 0] - (1 - t) * first[..., 0] - t * last[..., 0]
        bound = t * (1 - t) * dq * dq
        audit.compare("general_path:channels:" + str(index), path["channels"][index], channels)
        audit.compare("general_path:deficit:" + str(index), path["deficit"][index], deficit)
        audit.compare("general_path:bound:" + str(index), path["bound"][index], bound)
        risk_inside = all(min(a, b) - cfg["algebra_atol"] <= x <= max(a, b) + cfg["algebra_atol"]
                          for a, b, x in zip(first[..., 1].flat, last[..., 1].flat, channels[..., 1].flat))
        audit.check("general_path:independent_bounds:" + str(index), risk_inside
                    and all(-cfg["algebra_atol"] <= x <= y + cfg["algebra_atol"] for x, y in zip(deficit.flat, bound.flat)))
        path_records.append({"step": float(t), "minimum_deficit": float(min(deficit.flat)),
                             "maximum_bound_excess": float(max((deficit - bound).flat)), "risk_inside_endpoints": risk_inside})
    audit.check("general_path:q_inverse_one_lipschitz", all(abs(q) <= abs(e) + cfg["algebra_atol"]
                for q, e in zip(dq.flat, (last[..., 1] - first[..., 1]).flat)))
    controls = json.loads((results / "domain_controls.json").read_text())
    audit.check("domain_controls:stored_records_only", len(controls) == cfg["domain_control_count"]
                and all(row["rejected"] for row in controls), scope="Read retained rejection records; original APIs were not invoked.")
    expected_calls = {"forward": len(cfg["cases"]) * 26 + 2 * sum(bool(spec[4]) for spec in cfg["cases"]) + 9,
                      "vjp": len(cfg["cases"]), "edit_solve": len(cfg["cases"]) + 1}
    audit.check("producer_call_accounting", summary["call_counts"] == expected_calls)
    audit.check("review_fd_count", sum(len(case["fd_records"]) for case in cases) == 42)
    audit.check("no_producer_imports", not any(name in sys.modules for name in ("log_chart", "risk_preserving_encoder", "qualify_encoder")))
    for item in input_records:
        if (identity(results / item["file"]) | {"file": item["file"]}) != item:
            raise ValueError("Original artifact changed during read-only review")
    output = {"schema": "hcsn.qvi.encoder-independent-raw-review.v1", "passed": all(row["passed"] for row in audit.checks),
              "review_source": identity(Path(__file__)), "source_manifest_sha256": args.expected_manifest,
              "result_summary": identity(summary_path), "producer_publication": summary["publication"],
              "python": platform.python_version(), "numpy": np.__version__, "mpmath": mp.__version__,
              "precision_decimal_digits": DPS, "checks": audit.checks, "checks_total": len(audit.checks),
              "checks_failed": sum(not row["passed"] for row in audit.checks), "cases": cases,
              "general_path": path_records, "input_artifacts": input_records,
              "producer_passed": summary["passed"], "new_training_or_edit_solves": 0,
              "wall_seconds": time.perf_counter() - start,
              "scope": ["Independent high-precision formulas from saved B,D,X; no producer/operator imports.",
                        "Fixed-B risk preservation for all real admissible inputs is an algebra theorem; the nine off-input vectors are finite arithmetic checks, not statistical generalization.",
                        "Nine general-path samples validate saved arrays; all-path bounds depend on the stated analytic curvature theorem.",
                        "The truncated-SVD control is exactly reachable in real arithmetic; returned fit failure does not prove geometric infeasibility.",
                        "Saved domain rejections and high-precision references are not new production admission or task-quality evidence."]}
    with args.output.open("x") as stream:
        json.dump(output, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: output[key] for key in ("passed", "checks_total", "checks_failed", "wall_seconds", "new_training_or_edit_solves")}, indent=2))


if __name__ == "__main__":
    main()
