"""One fixed synthetic preparation check; never loads retained teacher arrays."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import numpy as np
from scipy.special import logsumexp
import dense_core as core
import independent_check as independent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    if sha(root / "SOURCE_MANIFEST.json") != args.manifest_sha256:
        raise ValueError("preparation source manifest mismatch")
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    before = {name: sha(root / name) for name in manifest["files"]}
    if before != {name: row["sha256"] for name, row in manifest["files"].items()}:
        raise ValueError("preparation source identity mismatch")
    source = Path(args.family) / "field.py"
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    if sha(source) != protocol["input_sha256"]["scalar_source"]:
        raise ValueError("frozen scalar source mismatch")
    spec = importlib.util.spec_from_file_location("synthetic_scalar", source)
    scalar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scalar)
    started, cpu = time.perf_counter(), time.process_time()
    checks, detail = {}, {}
    try:
        z32 = np.array([[0, 2, -3, -20, 0.5, -8, -1],
                       [-1, 0.4, -5, 1.2, -18, 0.1, -2]], dtype=np.float32)
        z, q, y = z32.astype(np.float64), np.array([12000., 13000.]), np.array([0, 3])
        rows, alpha = np.arange(2), 0.05
        budget = core.Budget(time.perf_counter(), seconds=30)
        state = core.evaluate(z, q, y, np.zeros_like(z), 0.5, budget, "synthetic")
        actual = core.inverse(q, state["p"], 0.5, state["g"], budget)
        errors = []
        for i in range(2):
            p = state["p"][i]
            h = np.eye(7) / q[i] + 0.5 * (np.diag(p) - np.outer(p, p))
            reference = np.linalg.solve(h, state["g"][i])
            errors.append(float(np.max(np.abs(actual[i] - reference))) / max(1., float(np.max(np.abs(reference)))))
        checks["inverse_dense_SPD_reference"] = max(errors) <= 1e-8
        rivals = z.copy()
        rivals[rows, y] = -np.inf
        margins = logsumexp(rivals, axis=1) - z[rows, y]
        amplitudes, multiplier, _ = scalar.solve_boundary(margins, q, alpha)
        v = np.zeros_like(z)
        v[rows, y] = amplitudes
        gauge = core.zero_sum(v)
        baseline = core.evaluate(z, q, y, v, multiplier, budget, "synthetic_scalar")
        projected = core.evaluate(z, q, y, gauge, multiplier, budget, "synthetic_gauge")
        checks["real_gauge_numeric_identity"] = (
            abs(baseline["loss"] - projected["loss"]) <= 1e-12
            and abs(projected["energy"] - baseline["energy"] * 6 / 7) <= 1e-12)
        stored, storage = independent.directed_storage(z32, gauge, y)
        proposed_logits, stored_logits = z + gauge, z + stored
        target_monotone = np.all(stored_logits[rows, y] >= proposed_logits[rows, y])
        mask = np.ones(z.shape, bool)
        mask[rows, y] = False
        checks["directed_storage_monotone"] = bool(target_monotone and
            np.all(stored_logits[mask] <= proposed_logits[mask]) and storage["roundtrip_bitwise"])
        anchor = np.zeros_like(z)
        anchor[rows, y] = np.maximum(0., margins - np.log(np.expm1(alpha / 4))) + 1e-8
        fitted = core.fit(z, q, y, alpha, gauge, multiplier, core.zero_sum(anchor), budget)
        fitted_v = fitted.pop("v")
        fitted_lambda = fitted.pop("multiplier")
        mixed, mixing = core.finish(z, q, y, alpha, fitted_v, fitted_lambda,
                                   core.zero_sum(anchor), budget, "synthetic_finish")
        saved, storage = independent.directed_storage(z32, mixed, y)
        assessment = independent.check(z32, q, y, saved, fitted_lambda,
                                       alpha, budget, "synthetic_dense")
        checks["fixed_synthetic_end_to_end"] = assessment["all_checks"]
        detail.update(max_inverse_relative_error=max(errors), dense=fitted,
                      assessment=assessment, mixing=mixing, storage=storage,
                      evaluation_budget=budget.record())
        limited = core.Budget(time.perf_counter(), maximum=3, reserve=1)
        limited.charge("one")
        limited.charge("two")
        optimization_rejected = False
        try:
            limited.charge("blocked")
        except core.BudgetStop:
            optimization_rejected = True
        limited.charge("reserved", True)
        total_rejected = False
        try:
            limited.charge("blocked_final", True)
        except core.BudgetStop:
            total_rejected = True
        expired = core.Budget(time.perf_counter() - 110)
        time_rejected = False
        try:
            expired.charge("expired")
        except core.BudgetStop:
            time_rejected = True
        checks["budget_failure_preserved"] = optimization_rejected and total_rejected and time_rejected and limited.full_evaluations == 3
    except Exception as error:
        checks["execution_without_error"] = False
        detail["error"] = {"type": type(error).__name__, "message": str(error)}
    after = {name: sha(root / name) for name in manifest["files"]}
    checks["source_unchanged"] = before == after
    result = {"schema": "real_dense_preparation_v1", "checks": checks,
        "all_passed": all(checks.values()), "details": detail,
        "manifest_sha256": args.manifest_sha256, "source_before": before, "source_after": after,
        "real_teacher_arrays_read": 0, "new_model_calls": 0, "real_dense_fits": 0,
        "new_corpus_reads": 0, "IID_arrays_read": 0,
        "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu}
    with Path(args.output).open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"all_passed": result["all_passed"], "result_sha256": sha(args.output)}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
