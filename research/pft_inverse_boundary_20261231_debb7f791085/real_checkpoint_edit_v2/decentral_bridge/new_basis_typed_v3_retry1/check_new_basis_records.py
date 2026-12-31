"""One bounded new-basis data block with exact source-Gram verification per parent.

This soft L2 diagnostic does not accept a weight edit, replay a model, or
execute distributed workers. Frozen Typed limits and source checks stay active.
"""
import argparse
import io
from contextlib import contextmanager
from fractions import Fraction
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

PROTOCOL = {'schema': 'pft.new-basis-two-source-gram-records.v3', 'parents': ['configured_parent', 'latest_retained'], 'dimensions': {'physical': 768, 'training_rows': 32, 'choices': 7, 'observations': 224, 'protection_rows': 16, 'protection_columns': 112}, 'target_rule': 'Copy frozen actual FP32 logits as F64; only the true class is raised to max(its old value, maximum competitor + 0.01).', 'target_reference': 'Frozen actual full-forward logits; no new Torch head replay.', 'residual_rule': 'target minus ideal F64 (base + B @ A) parent logit, including frozen base bias', 'objective': '0.5 * sum_i w_i * (H.T @ delta - r)_i**2 + 0.5 * ||delta||_2**2, K.T @ delta = 0', 'regularizer': 1.0, 'physical_prior': 'zero', 'global_weights': '224 individually stored F64 values from float(1.0 / 224); no local renormalization', 'rank_atol': 1e-12, 'rank_rtol': 1e-12, 'typed_slice': {'first_rows': 28, 'first_coordinates_at_most': 32, 'records_per_parent': 1, 'local_prior_applications': 0}, 'independent_comparison': 'Prior completed numeric v2 full-nullspace comparison is referenced, not repeated.', 'resources': {'cpu_soft_seconds': 30, 'cpu_hard_seconds': 31, 'wall_seconds': 60, 'address_space_bytes': 2147483648, 'file_size_bytes': 8388608, 'threads': 1}, 'new_model_loads': 0, 'new_model_forwards': 0, 'training_steps': 0, 'physical_distributed_workers': 0, 'strict_margin_acceptance': False, 'deployment_accepted': False, 'all_840_records_executed': False, 'terminal': {'bytes': 61947, 'sha256': '3c270700a5d33253a0e73667903158cec51cea0d390ab69e3d238dc71faf356d'}, 'frozen_cloud_protocol': {'bytes': 3342, 'sha256': '7f8e9cc3c615cf63086088a2b1a9fc9b780e6fc0e64c94757fc703d931c7d567'}, 'artifacts': {'configured_parent.features.private.npz': {'bytes': 2209173, 'sha256': '71a79fd8f8c56c5127c59f29964d8c4275e49453319a107669e860e32fc859a2'}, 'latest_retained.features.private.npz': {'bytes': 2209187, 'sha256': 'a0a8155f6782415d4b25e9e5ebb84b360d63600be843330af080897a46c17080'}, 'head_weights.private.npz': {'bytes': 506815, 'sha256': 'b953dcddc847f4d3e8ac6f8e78e02ce6b9cd91c46a3b7498324a83369c808a73'}}, 'new_basis_source': {'bytes': 7160, 'sha256': 'b8b0a350948c30ec7a730e4421cc5108f65981ddb8c7eb7964440b81230bb9ca'}, 'numeric_reference_result': {'bytes': 15034, 'sha256': '735c010e417b80880fd819ba174c93bd5539f2022b231ebf203f607dc29721e6'}, 'numeric_reference_trace': {'bytes': 5231, 'sha256': 'e71417010d5b7afb4d404af2ccdd63d2abca9c9f3ff602c8c20a81726308fc93'}, 'basis_K_max_abs_gate': 1e-12, 'basis_QK_max_abs_gate': 1e-12, 'gate_scope': 'Predeclared finite-precision projection diagnostic only; not a model-edit or strict-margin gate.', 'typed_profile': 'hepta.cell-stats.diagonal-source-gram.v2', 'typed_source': {'bytes': 8822, 'sha256': '7157f2052604fa3fbe2a4be6941b3e59d5b55c23e20563769c8d2393ba3a5ef3'}, 'npz_decode': 'BytesIO over already size/SHA-verified bytes; never a second path read.', 'prior_scope': 'One isolated data block per parent, zero local common prior; full q224 physical regularizer not solved in this probe.', 'old_private_blocks_used': False, 'full_nullspace_solutions_computed': 0}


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
    reference_root = args.numeric_reference.resolve(strict=True)
    extraction_root = args.extraction_root.resolve(strict=True)
    for item in manifest["numeric_reference_files"]:
        demand(not Path(item["path"]).is_absolute() and ".." not in Path(item["path"]).parts,
               "Invalid durable reference path")
        pinned_bytes(reference_root / item["path"], item)
    pinned_bytes(Path(__file__), manifest["entry_source"])
    pinned_bytes(Path(__file__).with_name("PROTOCOL.json"), manifest["protocol_file"])
    pinned_bytes(reference_root / "protected_reduction_v2.py", PROTOCOL["new_basis_source"])
    pinned_bytes(task / "decentral_bridge/source_gram_v2/source_gram.py", PROTOCOL["typed_source"])
    report["source_manifest_sha256"] = sha(manifest_raw)
    report["executed_source_sha256"] = sha(Path(__file__).read_bytes())
    report["protocol_sha256"] = sha(canonical(PROTOCOL))
    trace["source_manifest"] = manifest
    sys.path[:0] = [str(reference_root), str(task / "decentral_bridge/source_gram_v2"),
                   str(task / "decentral_bridge/references/typed"),
                   str(task / "decentral_bridge/block_l2_v1"),
                   str(task / "decentral_bridge"), str(task / "decentral_bridge/actual_feature_probe_dependencies_v2")]
    with measured(trace, "imports_and_existing_thread_contract"):
        import numpy as np
        from threadpoolctl import threadpool_info
        from input_contract import verified_npz, validate_heads, validate_parent, strict_json, binding
        from protected_reduction_v2 import reduce_protected_l2
        from protected_reduction import array_identity, digest_object, problem_descriptor
        from row_to_typed_data import array_digest, raw_reference, attach_data_stat
        from records import SharedBindings, DataPartition, DataContext
        from contexts import context_bytes
        from data_axis import stat_object
        from source_gram import decode_verify_diagonal_stat, encode_verified_diagonal_stat, aggregate_diagonal_sources, PROFILE
        from exact_reference import zeros
        import limits_work
        pools = threadpool_info()
        demand(pools and all(p.get("num_threads") == 1 for p in pools), "Existing numeric library is not single-threaded")
        demand("torch" not in sys.modules, "Torch was imported")
        report["software"] = {"python": sys.version.split()[0], "numpy": np.__version__,
                              "threadpoolctl": importlib.metadata.version("threadpoolctl")}
        report["numeric_thread_pools"] = [{key: item.get(key) for key in
                                          ("user_api", "internal_api", "prefix", "version", "num_threads")}
                                         for item in pools]
        report["typed_limits"] = {name: getattr(limits_work, name) for name in
                                   ("MAX_DIM", "MAX_PARTS", "MAX_AXIS", "MAX_BITS", "MAX_BYTES",
                                    "MAX_ARITHMETIC", "MAX_HASH_BYTES", "MAX_VALIDATIONS")}
        trace["numeric_thread_pools"] = pools
    with measured(trace, "frozen_terminal_and_three_npz_admission"):
        terminal_raw = pinned_bytes(extraction_root / "terminal.private.json", PROTOCOL["terminal"])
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
        heads = verified_npz(extraction_root, "head_weights.private.npz", protocol)
        validate_heads(heads)
        parents = {}
        for parent in PROTOCOL["parents"]:
            data = verified_npz(extraction_root, parent + ".features.private.npz", protocol)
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
    with measured(trace, "admit_completed_numeric_v2_reference"):
        reference = strict_json(pinned_bytes(reference_root / "actual_run/RESULT.json",
                                             PROTOCOL["numeric_reference_result"]))
        reference_trace = strict_json(pinned_bytes(reference_root / "actual_run/TRACE.private.json",
                                                   PROTOCOL["numeric_reference_trace"]))
        demand(reference["status"] == "COMPLETED_BOUNDED_NUMERICAL_DIAGNOSTIC",
               "Numeric v2 was not completed")
        demand(reference["software"] == report["software"], "Numeric software versions changed")
        report["numeric_reference_result_sha256"] = PROTOCOL["numeric_reference_result"]["sha256"]
        report["old_private_blocks_used"] = False
        report["full_nullspace_solutions_computed"] = 0
    numeric = {}
    for parent in PROTOCOL["parents"]:
        with measured(trace, "construct_new_protected_basis:" + parent) as stage:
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
            problem, diagnostics = reduce_protected_l2(h, k, residual, weights, prior, 1.0,
                rank_atol=1e-12, rank_rtol=1e-12)
            old = reference["parents"][parent]
            demand(problem.basis.shape == (768, 224)
                   and diagnostics["numerical_reduced_width"] == old["reduction"]["numerical_reduced_width"] == 224
                   and diagnostics["numerical_protection_rank"] == old["reduction"]["numerical_protection_rank"] == 112,
                   "Original rank or reduced width changed")
            demand(problem.provenance["source_arrays"] == reference_trace["source_array_identities"][parent]["source_arrays"],
                   "H/K/target/weights/prior identity changed")
            demand(diagnostics["basis_protection_max_abs"] <= PROTOCOL["basis_K_max_abs_gate"]
                   and diagnostics["basis_QK_overlap_max_abs"] <= PROTOCOL["basis_QK_max_abs_gate"],
                   "New basis projection diagnostic gate failed")
            record = {"status": "NEW_BASIS_READY", "reduction": diagnostics,
                      "basis_sha256": array_identity(problem.basis),
                      "problem_descriptor_sha256": digest_object(problem_descriptor(problem)),
                      "same_five_source_array_identities_as_numeric_v2": True,
                      "same_basis_K_diagnostic_as_numeric_v2": diagnostics["basis_protection_max_abs"] == old["reduction"]["basis_protection_max_abs"],
                      "strict_margin_acceptance": False, "F32_model_acceptance_checked": False,
                      "deployment_accepted": False, "physical_distributed_workers": 0,
                      "typed_probe": {"status": "NOT_STARTED"}}
            report["parents"][parent] = record
            numeric[parent] = (problem, data, observed, h, k, weights)
            trace.setdefault("source_array_identities", {})[parent] = problem.provenance
    # Observe attempted rational operands/results; every call still delegates
    # to the frozen original validator, including its unchanged bit/work caps.
    peaks = {"numerator_abs": 0, "denominator": 0, "observations": 0}
    original_rational = limits_work.Work.rational
    def observe_rational(work, value):
        if type(value) is Fraction:
            peaks["numerator_abs"] = max(peaks["numerator_abs"], abs(value.numerator))
            peaks["denominator"] = max(peaks["denominator"], value.denominator)
            peaks["observations"] += 1
        return original_rational(work, value)
    limits_work.Work.rational = observe_rational
    try:
        for parent in PROTOCOL["parents"]:
            problem, data, observed, h, k, weights = numeric[parent]
            trace["phase"] = "typed_raw_probe:" + parent
            q = problem.basis.shape[1]
            record = report["parents"][parent]["typed_probe"]
            if q == 0:
                record.update(status="NOT_APPLICABLE_ZERO_REDUCED_RANK", records_constructed=0)
                continue
            width, rows = min(32, q), 28
            peaks.update(numerator_abs=0, denominator=0, observations=0)
            local = {"stages": [], "raw_reference": {}, "context_encoding": {},
                     "attachment": {}, "source_verification": {}}
            trace.setdefault("typed_parent_traces", {})[parent] = local
            wall, cpu = time.monotonic(), time.process_time()
            a = np.array(problem.observation[:rows, :width], dtype=np.float64, order="C", copy=True)
            r = problem.target[:rows].copy()
            w = problem.global_weights[:rows].copy()
            record.update(status="RUNNING", rows=rows, coordinates=width,
                          raw_f64_payload_bytes=int(a.nbytes + r.nbytes + w.nbytes),
                          local_prior_applications=0, records_constructed=0,
                          source_verification_completed=False, physical_distributed_workers=0,
                          stored_weight=float(w[0]), stored_weight_hex=float(w[0]).hex(), local_weight_sum=float(w.sum()),
                          full_global_weight_sum=float(weights.sum()), canonical_context_bytes=None,
                          canonical_statistic_bytes=None, context_and_stat_to_raw_payload_ratio=None)
            try:
                with measured(local, "freeze_projected_raw_values"):
                    raw_path = output / (parent + ".projected_raw.private.npz")
                    with raw_path.open("xb") as stream:
                        np.savez(stream, observation=a, target=r, global_weights=w)
                    frozen_npz_bytes = raw_path.read_bytes()
                    local["raw_npz_identity"] = {"bytes": len(frozen_npz_bytes),
                                                 "sha256": sha(frozen_npz_bytes)}
                    with np.load(io.BytesIO(frozen_npz_bytes), allow_pickle=False) as saved:
                        demand(set(saved.files) == {"observation", "target", "global_weights"}, "Saved NPZ roster changed")
                        saved_arrays = [saved[name] for name in ("observation", "target", "global_weights")]
                        for decoded, expected in zip(saved_arrays, (a, r, w)):
                            demand(decoded.dtype == np.dtype("float64") and decoded.shape == expected.shape
                                   and decoded.tobytes(order="C") == expected.tobytes(order="C"),
                                   "Saved NPZ does not reproduce projected F64 bytes")
                        a, r, w = saved_arrays
                    record["raw_npz_consumed_via_hashed_BytesIO"] = True
                    record["raw_npz_consumed_sha256"] = local["raw_npz_identity"]["sha256"]
                    identities = {name: array_digest(value) for name, value in
                                  (("observation", a), ("target", r), ("global_weights", w))}
                    raw = raw_reference(a, r, w, identities, local["raw_reference"])
                ordered_sources = [{"row_id": str(data["training_row_id"][i // 7]), "option_index": i % 7}
                                   for i in range(224)]
                ids = tuple("obs." + digest_object(value)[:60] for value in ordered_sources[:rows])
                axis = tuple("z.%03d" % i for i in range(width))
                implementation = {"source_manifest_sha256": report["source_manifest_sha256"],
                                  "software": report["software"], "rounding_scope": "F64 projection then exact stored-value fractions"}
                bindings = {
                    "parent": digest_object({"terminal_baseline": observed}),
                    "graph": digest_object({"base_id": observed["base_id"], "source_sha256": observed["source_sha256"],
                                             "extractor_sha256": terminal["extractor_sha256"], "port": "scorer.3"}),
                    "features": array_identity(h), "protection": array_identity(k),
                    "objective": digest_object(problem_descriptor(problem)),
                    "basis": array_identity(problem.basis),
                    "variable_layout": digest_object({"full_width": q, "selected_columns": list(range(width)), "axis": axis}),
                    "variable_metric": array_identity(problem.metric),
                    "residual_layout": digest_object({"full_order": ordered_sources, "selected_rows": list(range(rows))}),
                    "residual_metric": digest_object({"kind": "diagonal", "global_weights": array_identity(weights)}),
                    "batch_measure": array_identity(weights),
                    "units": digest_object({"residual": "native logit", "parameter": "physical scorer.3 row", "regularizer": 1.0}),
                    "storage": digest_object({"projection": "stored IEEE754 F64", "rationalization": "Fraction.from_float, no quantization"}),
                    "cost_contract": digest_object({"resources": PROTOCOL["resources"], "typed_limits": report["typed_limits"]}),
                    "implementation": digest_object(implementation), "version": 1}
                shared = SharedBindings(**bindings)
                context = DataContext(shared, axis, (DataPartition("probe.raw28", ids, raw[3]),),
                                      Fraction(0), zeros(width, width), tuple(Fraction(0) for _ in axis))
                with measured(local, "canonical_typed_context"):
                    context_raw = context_bytes(context, local["context_encoding"])
                    context_digest = sha(context_raw)
                    record["canonical_context_bytes"] = len(context_raw)
                    local["context_identity"] = write_new(output / (parent + ".context.private.json"), context_raw)
                with measured(local, "one_raw_statistic_attachment"):
                    stat = attach_data_stat(context, "probe.raw28", raw, shared, context_digest, ids,
                                            local["attachment"])
                    record["records_constructed"] = 1
                    stat_raw = limits_work.canonical_bytes(stat_object(stat))
                    record["canonical_statistic_bytes"] = len(stat_raw)
                    record["context_and_stat_to_raw_payload_ratio"] = (len(context_raw) + len(stat_raw)) / record["raw_f64_payload_bytes"]
                    local["statistic_identity"] = write_new(output / (parent + ".stat.private.json"), stat_raw)
                diagonal_weights = tuple(row[i] for i, row in enumerate(raw[2]))
                local["source_encode"] = {}
                local["source_aggregate"] = {}
                with measured(local, "source_gram_decode_verify_with_frozen_limits"):
                    decoded_stat = decode_verify_diagonal_stat(
                        context, stat_raw, local["statistic_identity"]["sha256"],
                        raw[0], raw[1], diagonal_weights, local["source_verification"])
                    demand(decoded_stat == stat, "Decoded statistic differs from constructed record")
                with measured(local, "source_gram_reencode_exact_bytes"):
                    encoded = encode_verified_diagonal_stat(
                        context, decoded_stat, raw[0], raw[1], diagonal_weights, local["source_encode"])
                    demand(encoded == stat_raw, "Source-verified canonical statistic bytes changed")
                    record["canonical_stat_reencoding_equal"] = True
                with measured(local, "source_gram_single_block_aggregate"):
                    aggregate = aggregate_diagonal_sources(
                        context, (decoded_stat,), ((stat.tag, raw[0], raw[1], diagonal_weights),),
                        local["source_aggregate"])
                    demand(PROFILE == PROTOCOL["typed_profile"] and aggregate.profile == PROFILE,
                           "Explicit source-Gram profile changed")
                    demand(context.regularizer == Fraction(0), "This isolated data block cannot add a local prior")
                    demand((aggregate.normal_matrix, aggregate.normal_vector, aggregate.constant) ==
                           (stat.normal_matrix, stat.normal_vector, stat.constant),
                           "Zero-prior single-block aggregation changed the exact statistic")
                    demand(local["source_aggregate"]["counts"].get("common_prior_applications") == 1,
                           "Common prior count changed")
                    record["single_block_aggregate_equal"] = True
                record["source_verification_completed"] = True
                record["status"] = "COMPLETED_NEW_BASIS_SOURCE_GRAM_RECORD"
            except Exception as error:
                record.update(status="TYPED_INTERFACE_REJECTED", failure={"type": type(error).__name__, "message": str(error)})
                local["failure"] = error_detail(error)
            except BaseException as error:
                record.update(status="INTERRUPTED_BY_RESOURCE_LIMIT", failure={"type": type(error).__name__, "message": str(error)})
                local["failure"] = error_detail(error)
                raise
            finally:
                record["cost"] = {"wall_seconds": time.monotonic() - wall, "cpu_seconds": time.process_time() - cpu}
                record["rational_operands_and_results_observed"] = peaks["observations"]
                record["maximum_attempted_numerator_bits"] = peaks["numerator_abs"].bit_length()
                record["maximum_attempted_denominator_bits"] = peaks["denominator"].bit_length()
                record["maximum_attempted_numerator_decimal_digits"] = len(str(peaks["numerator_abs"]))
                record["maximum_attempted_denominator_decimal_digits"] = len(str(peaks["denominator"]))
                record["rational_peak_scope"] = "All values offered to Work.rational, including a rejected over-cap value; instrumentation delegates every call to the unchanged original validator and limits."
                work_records = []
                def collect(value, path):
                    if isinstance(value, dict):
                        if "arithmetic_attempts" in value and "operation" in value:
                            work_records.append({"path": path, **{key: value.get(key) for key in
                                ("operation", "status", "arithmetic_attempts", "hash_input_bytes", "validation_checks", "error_type", "error")}})
                        for key, child in value.items():
                            if isinstance(child, (dict, list)):
                                collect(child, path + "/" + str(key))
                    elif isinstance(value, list):
                        for i, child in enumerate(value):
                            collect(child, path + "/" + str(i))
                collect(local, "typed")
                record["per_operation_work"] = work_records
    finally:
        limits_work.Work.rational = original_rational
    demand("torch" not in sys.modules, "Torch appeared during probe")
    report["torch_imported"] = False
    report["physical_model_calls"] = 0
    report["physical_distributed_workers"] = 0
    report["strict_margin_acceptance"] = False
    report["deployment_accepted"] = False
    report["closed_new_basis_records"] = sum(
        item["typed_probe"]["status"] == "COMPLETED_NEW_BASIS_SOURCE_GRAM_RECORD"
        for item in report["parents"].values())
    return ("COMPLETED_NEW_BASIS_TWO_TYPED_RECORDS" if report["closed_new_basis_records"] == 2
            else "COMPLETED_WITH_TYPED_INTERFACE_BLOCKER")


def entry():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-root", type=Path, required=True)
    parser.add_argument("--extraction-root", type=Path, required=True)
    parser.add_argument("--numeric-reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    start_wall, start_cpu = time.monotonic(), time.process_time()
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = {"schema": "pft.new-basis-two-source-gram-records-result.v3", "status": "RUNNING",
              "scope": "Two fixed parents; reconstruct repaired q224 basis, then one 28x32 exact source-Gram block each; no new full-nullspace solve, model or physical distributed execution",
              "parents": {}, "protocol": PROTOCOL, "torch_imported": False,
              "physical_model_calls": 0, "physical_distributed_workers": 0,
              "strict_margin_acceptance": False, "deployment_accepted": False}
    trace = {"schema": "pft.new-basis-two-source-gram-private-trace.v3", "stages": [], "phase": "entry"}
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
                          "scope": "New process entry through result construction, including numeric/Typed imports and instrumentation; excludes final serialization/write and controller overhead"}
        report["torch_imported"] = "torch" in sys.modules
        trace["result_status"] = report["status"]
        trace["resources"] = report.get("actual_resource_limits")
        private_raw = json.dumps(trace, ensure_ascii=True, allow_nan=False, indent=2).encode() + b"\n"
        write_new(output / "TRACE.private.json", private_raw)
        raw = json.dumps(report, ensure_ascii=True, allow_nan=False, indent=2).encode() + b"\n"
        identity = write_new(output / "RESULT.json", raw)
        print(json.dumps({"status": report["status"], "result": identity,
                          "parents": {name: {"q": item["reduction"]["numerical_reduced_width"],
                                              "typed_status": item["typed_probe"]["status"]}
                                      for name, item in report["parents"].items()},
                          "physical_model_calls": 0, "torch_imported": report["torch_imported"]}))
    return 1 if report["status"] in ("FAILED", "RESOURCE_LIMIT") else 0


if __name__ == "__main__":
    raise SystemExit(entry())
