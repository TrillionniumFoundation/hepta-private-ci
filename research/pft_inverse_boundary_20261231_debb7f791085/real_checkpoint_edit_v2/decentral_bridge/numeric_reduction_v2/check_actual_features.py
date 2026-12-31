"""One bounded real-feature retained-basis repair and independent comparison.

This soft L2 diagnostic does not accept a weight edit, replay a model, or
execute distributed workers. Original rank gates and frozen source checks stay active.
"""
import argparse
from contextlib import contextmanager
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

PROTOCOL = {'schema': 'pft.actual-feature-reduction-reprojection-numeric.v2', 'parents': ['configured_parent', 'latest_retained'], 'dimensions': {'physical': 768, 'training_rows': 32, 'choices': 7, 'observations': 224, 'protection_rows': 16, 'protection_columns': 112}, 'target_rule': 'Copy frozen actual FP32 logits as F64; only the true class is raised to max(its old value, maximum competitor + 0.01).', 'target_reference': 'Frozen actual full-forward logits; no new Torch head replay.', 'residual_rule': 'target minus ideal F64 (base + B @ A) parent logit, including frozen base bias', 'objective': '0.5 * sum_i w_i * (H.T @ delta - r)_i**2 + 0.5 * ||delta||_2**2, K.T @ delta = 0', 'regularizer': 1.0, 'physical_prior': 'zero', 'global_weights': '224 individually stored F64 values from float(1.0 / 224); no local renormalization', 'rank_atol': 1e-12, 'rank_rtol': 1e-12, 'independent_comparison': 'Full null basis from SVD(K.T), then augmented least squares without reduced Gram or reduced coordinates', 'resources': {'cpu_soft_seconds': 30, 'cpu_hard_seconds': 31, 'wall_seconds': 60, 'address_space_bytes': 2147483648, 'file_size_bytes': 8388608, 'threads': 1}, 'new_model_loads': 0, 'new_model_forwards': 0, 'training_steps': 0, 'physical_distributed_workers': 0, 'strict_margin_acceptance': False, 'deployment_accepted': False, 'all_840_records_executed': False, 'terminal': {'bytes': 61947, 'sha256': '3c270700a5d33253a0e73667903158cec51cea0d390ab69e3d238dc71faf356d'}, 'frozen_cloud_protocol': {'bytes': 3342, 'sha256': '7f8e9cc3c615cf63086088a2b1a9fc9b780e6fc0e64c94757fc703d931c7d567'}, 'artifacts': {'configured_parent.features.private.npz': {'bytes': 2209173, 'sha256': '71a79fd8f8c56c5127c59f29964d8c4275e49453319a107669e860e32fc859a2'}, 'latest_retained.features.private.npz': {'bytes': 2209187, 'sha256': 'a0a8155f6782415d4b25e9e5ebb84b360d63600be843330af080897a46c17080'}, 'head_weights.private.npz': {'bytes': 506815, 'sha256': 'b953dcddc847f4d3e8ac6f8e78e02ce6b9cd91c46a3b7498324a83369c808a73'}}, 'repair': 'Keep original rank/width; project retained U twice against QK, then thin QR; fail on rank loss, never drop directions.', 'comparisons': 'Original frozen v1 result and an independent full-nullspace augmented least-squares solution', 'historical_result': {'bytes': 17035, 'sha256': 'c5ecd29c3142af4c8fb5c4ddad1007bcfe1356a446f51bcd6eb83c8e4705c439'}, 'source_array_reference': {'bytes': 28023, 'sha256': '9811796571abdd7b444f6f09d03cfe444daa246e50d58d3948ef7ee2c250f4a7', 'provenance': 'New post-reset bounded rebuild; all six projected/context/stat artifacts match historical complete SHA. Original full historical trace was not recovered.'}, 'typed_operations': 0, 'numeric_acceptance_scope': 'No model acceptance threshold is introduced; preserve rank and data identities, report finite numerical measurements.'}


class ResourceDeadline(BaseException):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def demand(condition, message):
    if not condition:
        raise ValueError(message)


def pinned_bytes(path, identity):
    raw = path.read_bytes()
    demand(len(raw) == identity["bytes"] and sha(raw) == identity["sha256"],
           "Frozen byte identity differs: " + path.name)
    return raw


def write_new(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
    return {"name": path.name, "bytes": len(raw), "sha256": sha(raw)}


def error_detail(error):
    return {"type": type(error).__name__, "message": str(error),
            "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}


@contextmanager
def measured(trace, name):
    rec = {"name": name, "status": "RUNNING"}
    trace["stages"].append(rec)
    trace["phase"] = name
    wall, cpu = time.monotonic(), time.process_time()
    try:
        yield rec
        rec["status"] = "COMPLETED"
    except BaseException as error:
        rec["status"] = "FAILED"
        rec["exception"] = error_detail(error)
        raise
    finally:
        rec["wall_seconds"] = time.monotonic() - wall
        rec["cpu_seconds"] = time.process_time() - cpu


def signal_deadline(signum, frame):
    raise ResourceDeadline("Bounded probe deadline signal " + str(signum))


def main(args, report, trace, output):
    task = args.task_root.resolve(strict=True)
    manifest_raw = args.source_manifest.read_bytes()
    demand(sha(manifest_raw) == args.source_manifest_sha256, "Source manifest identity differs")
    manifest = json.loads(manifest_raw)
    for item in manifest["files"]:
        demand(not Path(item["path"]).is_absolute() and ".." not in Path(item["path"]).parts,
               "Invalid frozen source path")
        pinned_bytes(task / item["path"], item)
    report["source_manifest_sha256"] = sha(manifest_raw)
    report["executed_source_sha256"] = sha(Path(__file__).read_bytes())
    report["protocol_sha256"] = sha(canonical(PROTOCOL))
    trace["source_manifest"] = manifest
    sys.path[:0] = [str(task / "decentral_bridge/numeric_reduction_v2"),
                   str(task / "decentral_bridge/block_l2_v1"),
                   str(task / "decentral_bridge"), str(task / "decentral_bridge/actual_feature_probe_dependencies_v2")]
    with measured(trace, "imports_and_existing_thread_contract"):
        import numpy as np
        from threadpoolctl import threadpool_info
        from input_contract import verified_npz, validate_heads, validate_parent, strict_json, binding
        from protected_reduction_v2 import reduce_protected_l2
        from protected_reduction import array_identity, digest_object, problem_descriptor
        pools = threadpool_info()
        demand(pools and all(p.get("num_threads") == 1 for p in pools), "Existing numeric library is not single-threaded")
        demand("torch" not in sys.modules, "Torch was imported")
        report["software"] = {"python": sys.version.split()[0], "numpy": np.__version__,
                              "threadpoolctl": importlib.metadata.version("threadpoolctl")}
        report["numeric_thread_pools"] = [{key: item.get(key) for key in
                                          ("user_api", "internal_api", "prefix", "version", "num_threads")}
                                         for item in pools]
        trace["numeric_thread_pools"] = pools
    with measured(trace, "frozen_terminal_and_three_npz_admission"):
        terminal_raw = pinned_bytes(task / "actual_extraction_v3/terminal.private.json", PROTOCOL["terminal"])
        terminal = strict_json(terminal_raw)
        demand(terminal["status"] == "COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION", "Extraction not completed")
        for key, expected in {"model_load_attempts": 2, "model_loads": 2,
                              "full_forward_attempts": 98, "full_forwards": 98}.items():
            demand(type(terminal[key]) is int and terminal[key] == expected, "Actual extraction count changed")
        for key in ("development_labels_read", "independent_evaluation_qualified", "optimizer_created",
                    "production_mutated", "torch_cuda_initialized_at_end"):
            demand(terminal[key] is False, "Extraction scope flag changed: " + key)
        demand(all(item["status"] == "COMPLETED" for item in terminal["stages"]),
               "Incomplete extraction stage")
        protocol_raw = pinned_bytes(task / "cloud_frozen_v3_identity/private_inputs/experiment_protocol.json",
                                    PROTOCOL["frozen_cloud_protocol"])
        protocol = strict_json(protocol_raw)
        demand(protocol["artifacts"] == PROTOCOL["artifacts"], "Frozen input roster differs")
        demand(protocol["feature_extraction_identity"] == sha(terminal_raw), "Extraction protocol binding differs")
        actual_roster = {item["name"]: {"bytes": item["bytes"], "sha256": item["sha256"]}
                         for item in terminal["artifacts"]}
        demand(actual_roster == PROTOCOL["artifacts"], "Terminal NPZ roster differs")
        for name in ("input_contract.py", "runner_body.py"):
            demand(sha((task / "decentral_bridge/actual_feature_probe_dependencies_v2" / name).read_bytes()) == protocol["source_files_sha256"][name],
                   "Prior runner or admission source differs")
        heads = verified_npz(task / "actual_extraction_v3", "head_weights.private.npz", protocol)
        validate_heads(heads)
        parents = {}
        for parent in PROTOCOL["parents"]:
            data = verified_npz(task / "actual_extraction_v3", parent + ".features.private.npz", protocol)
            observed = validate_parent(parent, data, heads, protocol)
            demand(observed == terminal["baselines"][parent], "Terminal and NPZ parent binding differ")
            parents[parent] = (data, observed)
        report["input_admission"] = {"terminal_sha256": sha(terminal_raw),
                                     "three_npz_bytes_and_sha256_verified": True,
                                     "original_4_and_6_tensor_masks_verified": True,
                                     "terminal_bindings_equal_npz_bindings": True,
                                     "training_labels_bound_to_raw_input": True,
                                     "protection_and_development_labels_absent": True,
                                     "prior_full_model_loads": 2, "prior_full_forwards": 98,
                                     "new_full_model_loads": 0, "new_full_forwards": 0,
                                     "independent_evaluation_qualified": False}
    with measured(trace, "historical_result_and_rebuild_source_identity"):
        historical = strict_json(pinned_bytes(
            task / "decentral_bridge/actual_feature_probe_v2/RESULT.json", PROTOCOL["historical_result"]))
        source_trace = strict_json(pinned_bytes(
            task / "decentral_bridge/actual_feature_probe_rebuild_r1/TRACE.private.json", PROTOCOL["source_array_reference"]))
        demand(historical["status"] == "COMPLETED_WITH_TYPED_INTERFACE_BLOCKER", "Historical result is not the frozen v1 result")
        source_array_reference = source_trace["source_array_identities"]
        report["historical_comparison"] = {
            "result_sha256": PROTOCOL["historical_result"]["sha256"],
            "source_array_reference_sha256": PROTOCOL["source_array_reference"]["sha256"],
            "source_array_reference_provenance": PROTOCOL["source_array_reference"]["provenance"],
            "original_thresholds_preserved": True,
            "historical_relative_field_uses_unit_floor": True,
            "correct_relative_definition": "norm(delta - full_delta) / norm(full_delta), with nonzero denominator"}
    numeric = {}
    for parent in PROTOCOL["parents"]:
        with measured(trace, "numeric_reduction_and_independent_full_nullspace:" + parent) as stage:
            data, observed = parents[parent]
            prefix = parent + "__"
            h = np.ascontiguousarray(data["training_features"].reshape(224, 768).T, dtype=np.float64)
            k = np.ascontiguousarray(data["protection_features"].reshape(112, 768).T, dtype=np.float64)
            labels = data["training_labels"]
            actual = data["training_logits"].astype(np.float64)
            target = actual.copy()
            for i, label in enumerate(labels):
                target[i, label] = max(target[i, label], float(np.delete(target[i], label).max()) + .01)
            ideal_row = heads["base_scorer3_weight"].astype(np.float64) + (
                heads[prefix + "scorer3_B"].astype(np.float64) @ heads[prefix + "scorer3_A"].astype(np.float64))
            ideal = (ideal_row @ h + heads["base_scorer3_bias"].astype(np.float64)[:, None]).reshape(32, 7)
            residual = np.ascontiguousarray((target - ideal).reshape(224), dtype=np.float64)
            weights = np.full(224, float(1.0 / 224), dtype=np.float64)
            prior = np.zeros(768, dtype=np.float64)
            start_wall, start_cpu = time.monotonic(), time.process_time()
            problem, diagnostics = reduce_protected_l2(h, k, residual, weights, prior, 1.0,
                rank_atol=1e-12, rank_rtol=1e-12)
            q = problem.basis.shape[1]
            old_record = historical["parents"][parent]
            demand(q == old_record["reduction"]["numerical_reduced_width"] == 224,
                   "Original reduced width changed")
            demand(diagnostics["numerical_protection_rank"] == old_record["reduction"]["numerical_protection_rank"] == 112,
                   "Original protection rank changed")
            demand(problem.provenance["source_arrays"] == source_array_reference[parent]["source_arrays"],
                   "Fixed H/K/target/weights/prior identity changed")
            lhs = problem.observation.T @ (weights[:, None] * problem.observation) + problem.metric
            rhs = problem.observation.T @ (weights * problem.target) + problem.metric @ problem.prior_point
            point = np.linalg.solve(lhs, rhs) if q else np.empty(0, dtype=np.float64)
            delta = problem.offset + problem.basis @ point
            reduced_cost = {"wall_seconds": time.monotonic() - start_wall,
                            "cpu_seconds": time.process_time() - start_cpu}
            start_wall, start_cpu = time.monotonic(), time.process_time()
            _, singular, vh = np.linalg.svd(k.T, full_matrices=True)
            threshold = 1e-12 + 1e-12 * float(singular[0])
            rank = int(np.count_nonzero(singular > threshold))
            null = vh[rank:].T.copy()
            augmented = np.vstack((np.sqrt(weights)[:, None] * (h.T @ null), null))
            augmented_target = np.concatenate((np.sqrt(weights) * residual, prior))
            full_point, _, augmented_rank, _ = np.linalg.lstsq(augmented, augmented_target, rcond=None)
            full_delta = null @ full_point
            independent_cost = {"wall_seconds": time.monotonic() - start_wall,
                                "cpu_seconds": time.process_time() - start_cpu}
            demand(all(np.isfinite(v).all() for v in (delta, full_delta, point, full_point)), "Nonfinite numerical solution")
            objective = lambda value: float((np.dot(weights, (h.T @ value - residual) ** 2)
                                             + np.dot(value, value)) / 2)
            gradient = h @ (weights * (h.T @ delta - residual)) + delta
            original_gradient = h @ (weights * (h.T @ full_delta - residual)) + full_delta
            reduced_objective, full_objective = objective(delta), objective(full_delta)
            full_delta_norm = float(np.linalg.norm(full_delta))
            difference_norm = float(np.linalg.norm(delta - full_delta))
            demand(full_delta_norm > 0.0, "True relative error denominator is zero")
            old_comparison = old_record["comparison"]
            old_true_relative = (old_comparison["physical_delta_relative_l2_difference"]
                                 * max(1.0, old_comparison["full_delta_l2"])
                                 / old_comparison["full_delta_l2"])
            measurements = {
                "physical_delta_max_abs_difference": float(np.max(np.abs(delta - full_delta))),
                "physical_delta_l2_difference": difference_norm,
                "physical_delta_true_relative_l2_difference": difference_norm / full_delta_norm,
                "reduced_physical_objective": reduced_objective,
                "full_nullspace_physical_objective": full_objective,
                "objective_abs_difference": abs(reduced_objective - full_objective),
                "zero_delta_objective": objective(prior),
                "reduced_original_projected_gradient_max_abs": float(np.max(np.abs(null.T @ gradient))),
                "full_original_projected_gradient_max_abs": float(np.max(np.abs(null.T @ original_gradient))),
                "reduced_normal_residual_max_abs": float(np.max(np.abs(lhs @ point - rhs), initial=0.)),
                "reduced_protection_max_abs": float(np.max(np.abs(k.T @ delta))),
                "full_protection_max_abs": float(np.max(np.abs(k.T @ full_delta))),
                "full_null_basis_protection_max_abs": float(np.max(np.abs(k.T @ null))),
                "full_null_basis_orthogonality_max_abs": float(np.max(np.abs(null.T @ null - np.eye(null.shape[1])))),
                "reduced_delta_l2": float(np.linalg.norm(delta)),
                "full_delta_l2": float(np.linalg.norm(full_delta)),
                "weighted_equality_residual_rms": float(np.sqrt(np.dot(weights, (h.T @ delta - residual) ** 2))),
                "original_ideal_vs_frozen_actual_logit_max_abs": float(np.max(np.abs(ideal - actual))),
                "stored_global_weight_sum": float(weights.sum())}
            demand(all(math.isfinite(v) for v in measurements.values()), "Nonfinite diagnostic metric")
            record = {"status": "NUMERICAL_DIAGNOSTIC_COMPLETED", "reduction": diagnostics,
                      "independent_protection_rank": rank, "independent_nullity": null.shape[1],
                      "independent_augmented_rank": int(augmented_rank),
                      "rank_decisions_agree": rank == diagnostics["numerical_protection_rank"],
                      "comparison": measurements,
                      "cost": {"reduced": reduced_cost, "full_nullspace_augmented_lstsq": independent_cost},
                      "strict_margin_acceptance": False, "F32_model_acceptance_checked": False,
                      "deployment_accepted": False, "physical_distributed_workers": 0,
                      "same_five_source_array_identities": True,
                      "historical_comparison": {
                          "basis_K_overlap_max_abs": old_record["reduction"]["basis_protection_max_abs"],
                          "delta_K_overlap_max_abs": old_comparison["reduced_protection_max_abs"],
                          "delta_l2_difference": old_comparison["physical_delta_relative_l2_difference"] * max(1.0, old_comparison["full_delta_l2"]),
                          "delta_true_relative_l2_difference": old_true_relative,
                          "original_projected_gradient_max_abs": old_comparison["reduced_original_projected_gradient_max_abs"]},
                      "typed_operations": 0}
            report["parents"][parent] = record
            numeric[parent] = (problem, data, observed, h, k, weights)
            trace.setdefault("source_array_identities", {})[parent] = problem.provenance
    demand("torch" not in sys.modules, "Torch appeared during numeric comparison")
    report["torch_imported"] = False
    report["physical_model_calls"] = 0
    report["physical_distributed_workers"] = 0
    report["typed_operations"] = 0
    report["strict_margin_acceptance"] = False
    report["deployment_accepted"] = False
    return "COMPLETED_BOUNDED_NUMERICAL_DIAGNOSTIC"


def entry():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    start_wall, start_cpu = time.monotonic(), time.process_time()
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = {"schema": "pft.actual-feature-reduction-reprojection-result.v2", "status": "RUNNING",
              "scope": "Two fixed actual parent feature sets; retained-rank protected-basis repair and independent full-nullspace soft-L2 comparison; no model, Typed, or distributed execution",
              "parents": {}, "protocol": PROTOCOL, "torch_imported": False,
              "physical_model_calls": 0, "physical_distributed_workers": 0,
              "strict_margin_acceptance": False, "deployment_accepted": False}
    trace = {"schema": "pft.actual-feature-reprojection-private-trace.v2", "stages": [], "phase": "entry"}
    resources = PROTOCOL["resources"]
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.dont_write_bytecode = True
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (resources["cpu_soft_seconds"], resources["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (resources["address_space_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (resources["file_size_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        if hasattr(os, "sched_getaffinity"):
            os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        for sig in (signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, signal_deadline)
        signal.alarm(resources["wall_seconds"])
        report["actual_resource_limits"] = {name: list(resource.getrlimit(getattr(resource, name)))
            for name in ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_CORE")}
        report["cpu_affinity_count"] = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None
        report["status"] = main(args, report, trace, output)
    except BaseException as error:
        report["status"] = "RESOURCE_LIMIT" if isinstance(error, ResourceDeadline) else "FAILED"
        report["failure"] = {"type": type(error).__name__, "phase": trace.get("phase"), "message": str(error)}
        trace["failure"] = error_detail(error)
    finally:
        signal.alarm(0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report["cost"] = {"entry_to_result_wall_seconds": time.monotonic() - start_wall,
                          "entry_to_result_cpu_seconds": time.process_time() - start_cpu,
                          "process_cpu_user_seconds": usage.ru_utime,
                          "process_cpu_system_seconds": usage.ru_stime,
                          "peak_rss_bytes": usage.ru_maxrss * 1024,
                          "scope": "New process entry through result construction, including numeric imports and comparisons; excludes final serialization/write and controller overhead"}
        report["torch_imported"] = "torch" in sys.modules
        trace["result_status"] = report["status"]
        trace["resources"] = report.get("actual_resource_limits")
        private_raw = json.dumps(trace, ensure_ascii=True, allow_nan=False, indent=2).encode() + b"\n"
        write_new(output / "TRACE.private.json", private_raw)
        raw = json.dumps(report, ensure_ascii=True, allow_nan=False, indent=2).encode() + b"\n"
        identity = write_new(output / "RESULT.json", raw)
        print(json.dumps({"status": report["status"], "result": identity,
                          "parents": {name: {"q": item["reduction"]["numerical_reduced_width"],
                                              "basis_protection_max_abs": item["reduction"]["basis_protection_max_abs"],
                                              "true_relative_delta_error": item["comparison"]["physical_delta_true_relative_l2_difference"]}
                                      for name, item in report["parents"].items()},
                          "physical_model_calls": 0, "torch_imported": report["torch_imported"]}))
    return 1 if report["status"] in ("FAILED", "RESOURCE_LIMIT") else 0


if __name__ == "__main__":
    raise SystemExit(entry())
