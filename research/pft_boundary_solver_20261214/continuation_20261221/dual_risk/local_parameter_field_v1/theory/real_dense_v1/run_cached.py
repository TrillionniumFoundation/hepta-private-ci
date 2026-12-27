"""Prepare-only until publication; one bounded cached dense/scalar comparison."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time

STARTED = time.perf_counter()
CPU_STARTED = time.process_time()
for THREAD_KEY in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                   "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[THREAD_KEY] = "1"


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", required=True)
    parser.add_argument("--shared-parent", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "RUNNING.json", {"started": True, "complete": False,
        "scientific_success": False, "automatic_retry": False})
    stages, candidates, arms, errors = {}, {}, {}, []
    result = {"schema": "real_dense_cached_v1", "complete": False,
              "scientific_success": False, "errors": errors, "stages": stages,
              "arms": arms, "new_model_calls": 0, "new_corpus_reads": 0,
              "iid_arrays_read": 0, "actual_free_generation_run": False,
              "independent_population_evaluation_run": False}
    budget, paths, before = None, {}, {}
    def timed(name, operation):
        wall, cpu = time.perf_counter(), time.process_time()
        ok = False
        try:
            value = operation()
            ok = True
            return value
        finally:
            stages[name] = {"wall_seconds": time.perf_counter() - wall,
                            "cpu_seconds": time.process_time() - cpu, "completed": ok}
    try:
        root, family = Path(__file__).resolve().parent, Path(args.family)
        manifest_path = root / "SOURCE_MANIFEST.json"
        if digest(manifest_path) != args.manifest_sha256:
            raise ValueError("source manifest mismatch")
        manifest = json.loads(manifest_path.read_text())
        source_expected = {name: row["sha256"] for name, row in manifest["files"].items()}
        source_before = {name: digest(root / name) for name in source_expected}
        if source_before != source_expected:
            raise ValueError("frozen source mismatch")
        result["source_before"] = source_before
        protocol = json.loads((root / "PROTOCOL.json").read_text())
        paths = {"shared_parent": Path(args.shared_parent),
                 "field": family / "cloud_fit_v1/run_v1/FIELD.npz",
                 "fit_result": family / "cloud_fit_v1/run_v1/RESULTS.json",
                 "scalar_source": family / "field.py"}
        before = timed("source_input_hashing", lambda: {k: digest(p) for k, p in paths.items()})
        if before != protocol["input_sha256"]:
            raise ValueError("frozen input identity mismatch")
        import_wall, import_cpu = time.perf_counter(), time.process_time()
        import numpy as np
        from scipy.special import logsumexp
        import scipy
        from threadpoolctl import threadpool_limits, threadpool_info
        import dense_core as core
        import independent_check as independent
        limiter = threadpool_limits(limits=1)
        pools = [{k: v for k, v in row.items() if k != "filepath"}
                 for row in threadpool_info()]
        if any(row.get("num_threads") != 1 for row in pools):
            raise RuntimeError("single-thread profile not established")
        stages["imports"] = {"wall_seconds": time.perf_counter() - import_wall,
                             "cpu_seconds": time.process_time() - import_cpu, "completed": True}
        budget = core.Budget(STARTED)
        budget.observer = lambda phase, counts: write_json(output / "PROGRESS.json", {
            "complete": False, "last_charged_phase": phase, "counts": counts,
            "cpu_seconds": time.process_time() - CPU_STARTED,
            "charged_calls_include_incomplete_or_failed_attempts": True})
        result["software"] = {"numpy": np.__version__, "scipy": scipy.__version__,
                              "threadpools": pools}
        spec = importlib.util.spec_from_file_location("frozen_scalar", paths["scalar_source"])
        scalar = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scalar)
        def load_inputs():
            with np.load(paths["shared_parent"], allow_pickle=False) as a:
                z32, hidden, labels = a["teacher_logits"], a["teacher_hidden"], a["teacher_labels"]
            with np.load(paths["field"], allow_pickle=False) as a:
                q, centers, field_labels = a["norms2"], a["centers"], a["labels"]
                archived = a["amplitudes"]
            fit_result = json.loads(paths["fit_result"].read_text())
            if (z32.shape != (33, 50304) or z32.dtype != np.float32
                    or labels.dtype != np.int64 or q.shape != (33,)
                    or not np.array_equal(hidden, centers)
                    or not np.array_equal(labels, field_labels)
                    or not np.isfinite(z32).all() or not np.isfinite(q).all()
                    or not np.all(q > 0)):
                raise ValueError("complete teacher / field binding failed")
            if hashlib.sha256(z32.tobytes(order="C")).hexdigest() != protocol["teacher_raw_sha256"]:
                raise ValueError("complete teacher raw array mismatch")
            alpha = float(fit_result["alpha"])
            if alpha.hex() != float(protocol["alpha"]).hex():
                raise ValueError("boundary identity mismatch")
            return z32, q, labels, alpha, archived
        z32, q, labels, alpha, archived = timed("input_loading", load_inputs)
        z, rows = z32.astype(np.float64), np.arange(len(q))
        def margins_and_slater():
            budget.charge("full_rival_margins")
            rivals = z.copy()
            rivals[rows, labels] = -np.inf
            margins = logsumexp(rivals, axis=1) - z[rows, labels]
            a = np.maximum(0.0, margins - np.log(np.expm1(alpha / (2 * len(q))))) + 1e-8
            anchor = np.zeros_like(z)
            anchor[rows, labels] = a
            return margins, anchor
        margins, scalar_slater = timed("full_problem_preparation", margins_and_slater)
        a, scalar_lambda, scalar_counts = timed("scalar_solve_once", lambda:
            scalar.solve_boundary(margins, q, alpha, outer_steps=80, inner_steps=80))
        result["scalar_solver_counts"] = scalar_counts
        candidates["scalar_ideal_amplitudes"] = a
        scalar_v = np.zeros_like(z)
        scalar_v[rows, labels] = a
        scalar_mixed, mixing = timed("scalar_feasible_mixing", lambda:
            core.finish(z, q, labels, alpha, scalar_v, scalar_lambda,
                        scalar_slater, budget, "scalar_finish"))
        candidates["scalar_mixed_amplitudes"] = scalar_mixed[rows, labels].copy()
        scalar_stored, storage = timed("scalar_directed_storage", lambda:
            independent.directed_storage(z32, scalar_mixed, labels, True))
        scalar_a = scalar_stored[rows, labels].copy()
        candidates["scalar_stored_amplitudes"] = scalar_a
        arms["scalar"] = timed("scalar_independent_checks", lambda:
            independent.check(z32, q, labels, scalar_stored, scalar_lambda,
                alpha, budget, "scalar", "scalar", scalar_a))
        arms["scalar"]["mixing"], arms["scalar"]["storage"] = mixing, storage
        # Gauge baseline is the exact-real projection of this same saved scalar a.
        gauge = np.broadcast_to(-scalar_a[:, None] / z.shape[1], z.shape).copy()
        gauge[rows, labels] += scalar_a
        gauge_lambda = (1 - 1 / z.shape[1]) * scalar_lambda
        arms["gauge"] = timed("gauge_independent_checks", lambda:
            independent.check(z32, q, labels, gauge, gauge_lambda,
                alpha, budget, "gauge", "gauge", scalar_a))
        result["gauge"] = {
            "exact_real_energy_factor": 1 - 1 / z.shape[1],
            "energy_factor_numeric_residual": arms["gauge"]["energy"] -
                (1 - 1 / z.shape[1]) * arms["scalar"]["energy"],
            "f64_loss_difference": arms["gauge"]["f64_loss"] - arms["scalar"]["f64_loss"],
            "f32_loss_difference": arms["gauge"]["f32_loss"] - arms["scalar"]["f32_loss"],
            "finite_rounding_can_break_exact_real_invariance": True}
        dense = timed("dense_solve_once", lambda:
            core.fit(z, q, labels, alpha, gauge, scalar_lambda,
                     core.zero_sum(scalar_slater), budget))
        dense_v, dense_lambda = dense.pop("v"), dense.pop("multiplier")
        candidates["dense_proposal"] = dense_v
        result["dense_solver"], result["dense_lambda"] = dense, dense_lambda
        mixed, mixing = timed("dense_feasible_mixing", lambda:
            core.finish(z, q, labels, alpha, dense_v, dense_lambda,
                        core.zero_sum(scalar_slater), budget, "dense_finish"))
        candidates["dense_mixed"] = mixed
        arms["dense_mixed"] = timed("dense_mixed_independent_checks", lambda:
            independent.check(z32, q, labels, mixed, dense_lambda,
                              alpha, budget, "dense_mixed"))
        stored, storage = timed("dense_directed_storage", lambda:
            independent.directed_storage(z32, mixed, labels))
        candidates["dense_stored"] = stored
        arms["dense"] = timed("dense_stored_independent_checks", lambda:
            independent.check(z32, q, labels, stored, dense_lambda,
                              alpha, budget, "dense"))
        arms["dense"]["mixing"], arms["dense"]["storage"] = mixing, storage
        result["comparisons"] = {
            "dense_energy_minus_scalar": arms["dense"]["energy"] - arms["scalar"]["energy"],
            "dense_energy_minus_gauge": arms["dense"]["energy"] - arms["gauge"]["energy"],
            "scalar_quality_passed": arms["scalar"]["all_checks"],
            "gauge_quality_passed": arms["gauge"]["all_checks"],
            "dense_quality_passed": arms["dense"]["all_checks"],
            "same_profile_scalar_solve_count": 1, "dense_solve_count": 1,
            "training_cache_only": True, "old_G17_reused": False}
        result["scientific_success"] = bool(arms["dense"]["all_checks"] and arms["scalar"]["all_checks"])
        result["complete"] = True
        limiter.restore_original_limits()
    except Exception as error:
        message = str(error)
        for private, alias in ((args.family, "<family>"), (args.shared_parent, "<shared_parent>"),
                               (args.output, "<output>"), (str(Path(__file__).resolve().parent), "<source>")):
            message = message.replace(private, alias)
        for key, path in paths.items():
            message = message.replace(str(path), "<" + key + ">")
        errors.append({"type": type(error).__name__, "message": message})
    if budget is not None:
        result["budget"] = budget.record()
    if before:
        try:
            after = timed("final_input_hashing", lambda: {k: digest(p) for k, p in paths.items()})
            result["input_before"], result["input_after"] = before, after
            if after != before:
                result["scientific_success"] = False
                errors.append({"type": "InputMutation", "message": "source hashes changed"})
        except Exception as error:
            result["scientific_success"] = False
            result["complete"] = False
            errors.append({"type": type(error).__name__, "message": "final input hashing failed"})
    try:
        if candidates:
            def save_candidates():
                path = output / "CANDIDATES.npz"
                with path.with_suffix(".npz.tmp").open("wb") as stream:
                    np.savez_compressed(stream, **candidates)
                path.with_suffix(".npz.tmp").replace(path)
                return {"file_sha256": digest(path), "arrays": {
                    name: {"shape": list(value.shape), "dtype": str(value.dtype),
                        "sha256": hashlib.sha256(value.tobytes(order="C")).hexdigest()}
                    for name, value in candidates.items()}}
            result["candidate_artifact"] = timed("candidate_save_and_hash", save_candidates)
    except Exception as error:
        result["scientific_success"] = False
        result["complete"] = False
        errors.append({"type": type(error).__name__, "message": "candidate persistence failed"})
    if "source_before" in result:
        try:
            result["source_after"] = {name: digest(root / name) for name in source_expected}
            if result["source_after"] != result["source_before"]:
                result["scientific_success"] = False
                errors.append({"type": "SourceMutation", "message": "frozen source changed"})
        except Exception:
            result["complete"], result["scientific_success"] = False, False
            errors.append({"type": "SourceReadFailure", "message": "final source identity unavailable"})
    result["elapsed_before_final_json"] = {"wall_seconds": time.perf_counter() - STARTED,
        "cpu_seconds": time.process_time() - CPU_STARTED}
    result["source_manifest_sha256"] = args.manifest_sha256
    result["failure_costs_retained"] = True
    result["scope"] = ("Frozen training-cache solve. F64 lower bounds are diagnostics; "
        "no actual model/free-generation/population validation and no old G17 inheritance.")
    write_json(output / "RESULTS.json", result)
    print(json.dumps({"complete": result["complete"],
        "scientific_success": result["scientific_success"], "errors": len(errors),
        "result_sha256": digest(output / "RESULTS.json")}))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
