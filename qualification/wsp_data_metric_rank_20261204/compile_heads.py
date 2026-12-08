"""Seal all fixed-rank heads before opening this experiment's test arrays."""
import time
START = time.perf_counter()
CPU_START = time.process_time()
import io
import json
from pathlib import Path
import sys
import readout_common as common
from readout_common import (checked_json, deadline, metrics, normalized_error,
                            read_array, sha, write_json, write_new)
import numpy as np


def read_plan(root, expected):
    raw = (root / "PLAN.json").read_bytes()
    assert sha(raw) == expected
    plan = json.loads(raw)
    for name, digest in plan["source_sha256"].items():
        assert sha((root / name).read_bytes()) == digest, name
    assert plan["ranks"] == [1, 2, 4, 8, 11]
    assert plan["families"] == ["replacement", "edit_original"]
    return plan


def archive(pin):
    raw = Path(pin["path"]).read_bytes()
    assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
    return np.load(io.BytesIO(raw), allow_pickle=False)


def objective(X, R, D, b, penalty):
    residual = X @ D + b - R
    mse = float(np.sum(residual * residual) / (2 * len(X)))
    regularizer = float(penalty * np.sum(D * D) / 2)
    return {"squared_error_half_mean": mse, "penalty": regularizer,
            "objective": mse + regularizer}


def run(root, plan_sha):
    plan = read_plan(root, plan_sha)
    seal = checked_json(plan["prior_seal"])
    assert seal["test_arrays_read_before_seal"] == 0
    inputs = checked_json(seal["fit_inputs"])
    rows = [row for row in inputs["rows"] if row["mode"] == "native"]
    assert len(rows) == 36 and len({row["key"] for row in rows}) == 36
    selections = {row["key"]: row for row in seal["selected"] if row["method"] == "ridge"}
    Vy = read_array(inputs["validation_labels"])
    validation_ids = read_array(inputs["validation_ids"])
    assert len(Vy) == 275 and len(set(validation_ids.tolist())) == 275
    target = root / "candidate_arrays"
    target.mkdir(mode=0o700)
    results = []
    compiler_times = {"factorization": 0.0, "data_metric": 0.0, "weight_svd": 0.0,
                      "metrics": 0.0, "independent_eigencheck": 0.0}
    maximum_checks = {}

    def checked(name, value, tolerance=1e-8):
        assert np.isfinite(value) and value <= tolerance, (name, value)
        maximum_checks[name] = max(maximum_checks.get(name, 0.0), float(value))

    for ri, row in enumerate(rows):
        deadline(START, plan["fit_wall_cap_seconds"])
        X, y, ids = [read_array(row[key]) for key in ("fit_features", "fit_labels", "fit_ids")]
        V = read_array(row["validation_features"])
        n, d = X.shape
        assert (n, d) == (1845, row["dimension"]) and V.shape == (275, d)
        assert X.dtype == V.dtype == np.float64 and y.shape == (1845,)
        assert len(set(ids.tolist())) == n and not set(ids.tolist()).intersection(validation_ids.tolist())
        assert np.all((y >= 0) & (y < 12))
        Y = np.eye(12)[y]
        parent_W = read_array(row["original_head"]["coefficient"])
        parent_b = read_array(row["original_head"]["head_bias"])
        selection = selections[row["key"]]
        candidate_id = selection["candidate_id"]
        assert candidate_id in ("ridge_0", "ridge_1", "ridge_2")
        penalty = 0.001 * d / 108 * [0.1, 1.0, 10.0][int(candidate_id[-1])]
        saved_prior = archive(selection["candidate_arrays"])
        prior_W, prior_b = saved_prior[candidate_id + "_W"], saved_prior[candidate_id + "_b"]
        saved_prior.close()
        mean = X.mean(0)
        centered = X - mean
        before = time.perf_counter()
        A = centered.T @ centered / n + penalty * np.eye(d)
        L = np.linalg.cholesky(A)
        checked("cholesky", normalized_error(L @ L.T, A), 1e-10)
        compiler_times["factorization"] += time.perf_counter() - before
        arrays = {"original_W": parent_W, "original_b": parent_b}
        output = {k: row[k] for k in ("key", "seed", "arm", "mode", "dimension")}
        output.update(penalty=penalty, prior_selected_id=candidate_id, candidates=[], references=[])
        output["references"].append({"id": "original", "training": metrics(X @ parent_W + parent_b, y),
                                      "validation": metrics(V @ parent_W + parent_b, Vy)})
        for family in plan["families"]:
            base_W = np.zeros_like(parent_W) if family == "replacement" else parent_W
            base_b = np.zeros_like(parent_b) if family == "replacement" else parent_b
            R = Y - (X @ base_W + base_b)
            r_mean = R.mean(0)
            centered_R = R - r_mean
            before = time.perf_counter()
            B = centered.T @ centered_R / n
            C = np.linalg.solve(L, B)
            D0 = np.linalg.solve(L.T, C)
            Uc, sc, Vc = np.linalg.svd(C, full_matrices=False)
            compiler_times["data_metric"] += time.perf_counter() - before
            before = time.perf_counter()
            Uw, sw, Vw = np.linalg.svd(D0, full_matrices=False)
            compiler_times["weight_svd"] += time.perf_counter() - before
            full_b = r_mean - mean @ D0
            full_W, total_b = base_W + D0, base_b + full_b
            full_objective = objective(X, R, D0, full_b, penalty)
            checked("unconstrained_normal_equation", normalized_error(A @ D0, B), 1e-10)
            if family == "replacement":
                checked("previous_selected_weight_parity", normalized_error(full_W, prior_W))
                checked("previous_selected_bias_parity", normalized_error(total_b, prior_b))
            arrays[family + "_full_W"], arrays[family + "_full_b"] = full_W, total_b
            reference = {"id": family + "_full", "family": family, **full_objective,
                         "training": metrics(X @ full_W + total_b, y),
                         "validation": metrics(V @ full_W + total_b, Vy),
                         "whitened_singular_values": sc.tolist()}
            output["references"].append(reference)
            before = time.perf_counter()
            gram = B.T @ np.linalg.solve(A, B)
            checked("right_gram_symmetry", normalized_error(gram, gram.T), 1e-10)
            ev, evec = np.linalg.eigh((gram + gram.T) / 2)
            order = np.argsort(ev)[::-1]
            ev, evec = ev[order], evec[:, order]
            checked("right_eigenvalue_svd_parity", normalized_error(ev, sc * sc))
            compiler_times["independent_eigencheck"] += time.perf_counter() - before
            for rank in plan["ranks"]:
                deadline(START, plan["fit_wall_cap_seconds"])
                comparison = {}
                spectral_gap = float(0.5 * np.sum(sc[rank:] ** 2))
                for method in ("data_metric", "weight_svd"):
                    before = time.perf_counter()
                    if method == "data_metric":
                        left = np.linalg.solve(L.T, Uc[:, :rank] * sc[:rank])
                        right = Vc[:rank]
                    else:
                        left, right = Uw[:, :rank] * sw[:rank], Vw[:rank]
                    D = left @ right
                    db = r_mean - mean @ D
                    W, b = base_W + D, base_b + db
                    compiler_times[method] += time.perf_counter() - before
                    actual = objective(X, R, D, db, penalty)
                    excess = actual["objective"] - full_objective["objective"]
                    weighted_square = float(np.sum((L.T @ (D - D0)) ** 2) / 2)
                    checked("completed_square_identity", normalized_error(excess, weighted_square))
                    tail = np.linalg.svd(D, compute_uv=False)[rank:]
                    checked("materialized_rank_tail", float(np.linalg.norm(tail) / max(1.0, np.linalg.norm(D))), 1e-10)
                    diagnostic = {"objective_excess": excess, "weighted_square": weighted_square,
                                  "optimal_rank_excess_from_spectrum": spectral_gap,
                                  "discarded_singular_tail_norm": float(np.linalg.norm(tail))}
                    if method == "data_metric":
                        checked("optimal_rank_excess_identity", normalized_error(excess, spectral_gap))
                        other = D0 @ evec[:, :rank] @ evec[:, :rank].T
                        other_b = r_mean - mean @ other
                        other_obj = objective(X, R, other, other_b, penalty)["objective"]
                        checked("independent_right_eigen_objective", normalized_error(other_obj, actual["objective"]))
                        diagnostic["independent_eigen_weight_difference"] = normalized_error(D, other)
                    before = time.perf_counter()
                    train = metrics(X @ W + b, y)
                    valid = metrics(V @ W + b, Vy)
                    compiler_times["metrics"] += time.perf_counter() - before
                    name = f"{family}_{method}_r{rank}"
                    arrays[name + "_W"], arrays[name + "_b"] = W, b
                    arrays[name + "_left"], arrays[name + "_right"] = left, right
                    output["candidates"].append({"id": name, "family": family, "method": method,
                        "rank": rank, **actual, "training": train, "validation": valid,
                        "diagnostic": diagnostic, "delta_norm": float(np.linalg.norm(D))})
                    comparison[method] = actual["objective"]
                checked("data_metric_objective_noninferiority", max(0.0, comparison["data_metric"] - comparison["weight_svd"]), 1e-9)
        assert len(output["candidates"]) == 20 and len(output["references"]) == 3
        buffer = io.BytesIO()
        np.savez(buffer, **arrays)
        output["candidate_arrays"] = write_new(target / (row["key"].replace("/", "__") + ".npz"), buffer.getvalue())
        results.append(output)
        print(json.dumps({"phase": "compile", "complete": ri + 1, "of": 36,
                          "wall_seconds": time.perf_counter() - START}), flush=True)
    assert sum(len(row["candidates"]) for row in results) == 720
    assert not any(str(v["key"]).startswith("test/") or "/test/" in str(v["key"])
                   for v in common.ARRAY_READS.values())
    report = {"schema": "data_metric_rank_compiler_fit_v1", "passed": True,
              "plan_sha256": plan_sha, "rows": results, "prior_selection_seal": plan["prior_seal"],
              "candidate_count": 720, "reference_count": 108, "test_arrays_read": 0,
              "source_inputs": {"fit_inputs": seal["fit_inputs"], "test_inputs": seal["test_inputs"]},
              "maximum_numerical_residuals": maximum_checks, "time_categories_seconds": compiler_times,
              "encoder_calls": 0, "backward_passes": 0, "iterative_gradient_updates": 0,
              "fresh_blind_claimed": False, "array_reads": common.ARRAY_READS,
              "wall_seconds": time.perf_counter() - START,
              "cpu_seconds": time.process_time() - CPU_START,
              "runtime": {"python": sys.version, "numpy": np.__version__}}
    fit_pin = write_json(root / "FIT_RESULT.json", report)
    seal_pin = write_json(root / "CANDIDATE_SEAL.json", {
        "schema": "data_metric_rank_candidate_seal_v1", "plan_sha256": plan_sha,
        "fit_report": fit_pin, "candidate_count": 720, "reference_count": 108,
        "selection": "none; every fixed rank, family and compiler is evaluated",
        "test_arrays_read_before_seal": 0, "test_inputs": seal["test_inputs"],
        "created_unix_ns": time.time_ns()})
    receipt = {"passed": True, "fit_report": fit_pin, "seal": seal_pin,
               "wall_seconds": time.perf_counter() - START,
               "cpu_seconds": time.process_time() - CPU_START,
               "maximum_numerical_residuals": maximum_checks, "time_categories_seconds": compiler_times}
    write_json(root / "FIT_EXECUTION.json", receipt)
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    root, digest = Path(sys.argv[1]), sys.argv[2]
    try:
        run(root, digest)
    except BaseException as error:
        write_json(root / "FIT_FAILURE.json", {"error": repr(error), "plan_sha256": digest,
                                               "no_automatic_retry": True})
        raise
