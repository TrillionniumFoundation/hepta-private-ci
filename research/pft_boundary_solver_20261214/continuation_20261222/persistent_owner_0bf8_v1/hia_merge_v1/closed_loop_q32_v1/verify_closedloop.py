"""Verify saved closed-loop arithmetic/dataflow without loading the native ELF."""
import argparse
import base64
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time

START_WALL, START_CPU = time.perf_counter(), time.process_time()
KEYS = ("phi", "base", "labels", "weights", "anchor_phi", "anchor_base",
        "anchor_probs", "anchor_weights")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def frame_bytes(meta, matrix=None):
    record = {"meta": meta}
    if matrix is not None:
        import numpy as np
        value = np.ascontiguousarray(matrix, dtype="<f8")
        record["array"] = {"shape": list(value.shape),
                           "f64le": base64.b64encode(value.tobytes()).decode()}
    return 4 + len(json.dumps(record, separators=(",", ":"), allow_nan=False).encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "owner-source", "native", "freeze", "go-commit", "run", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    root, run = Path(__file__).resolve().parent, Path(args.run).resolve()
    freeze = json.loads(Path(args.freeze).read_text())
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    refs = json.loads((root / "REFERENCES.json").read_text())
    require(freeze.get("schema") == "pft.hia.closed-loop-q32.freeze.v1", "FREEZE_SCHEMA")
    require(freeze.get("git_commit") == args.go_commit and len(args.go_commit) == 40, "GO_IDENTITY")
    require(set(freeze.get("files", {})) == set(protocol["source_files"]), "FREEZE_SOURCE_SET")
    for name in protocol["source_files"]:
        require(sha((root / name).read_bytes()) == freeze["files"][name], "SOURCE:" + name)
    expected_inputs = {}
    for directory, items, label in ((Path(args.inputs), refs["inputs"], "input"),
                                    (Path(args.owner_source), refs["owner_sources"], "owner_source")):
        for item in items:
            raw = (directory / item["name"]).read_bytes()
            require(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "INPUT:" + item["name"])
            expected_inputs[label + "/" + item["name"]] = item
    native_raw = Path(args.native).read_bytes()
    require(len(native_raw) == refs["native"]["bytes"] and sha(native_raw) == refs["native"]["sha256"],
            "NATIVE_IDENTITY")
    manifest = json.loads((run / "MANIFEST.json").read_text())
    required_files = {"worker_stderr.log", "NATIVE_CALLS.jsonl", "OWNER_ROUNDS.jsonl",
                      "NATIVE_ARRAYS.npz", "ARRAYS.npz", "RESULTS.json"}
    require(set(manifest) == required_files, "EXACT_RAW_FILE_SET")
    for name, item in manifest.items():
        raw = (run / name).read_bytes()
        require(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "RAW_FILE:" + name)
    result = json.loads((run / "RESULTS.json").read_text())
    require(result["completed"] is True, "INCOMPLETE_RUN")
    require(result["freeze_commit"] == freeze["git_commit"] and result["source_sha256"] == freeze["files"],
            "RUN_FREEZE_IDENTITY")
    for name, item in expected_inputs.items():
        require(result["identities"][name]["sha256"] == item["sha256"]
                and result["identities"][name]["bytes"] == item["bytes"], "RUN_INPUT_IDENTITY")
    require(result["identities"]["native"]["sha256"] == refs["native"]["sha256"], "RUN_NATIVE_IDENTITY")
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[variable] = "1"
    import numpy as np
    import independent_math as audit
    data = {}
    for name in ("DATA.npz", "shard_0.npz", "shard_1.npz"):
        with np.load(Path(args.inputs) / name, allow_pickle=False) as z:
            require(set(z.files) == set(KEYS), "DATA_KEY_SET")
            data[name] = {key: z[key] for key in KEYS}
    full = data["DATA.npz"]
    require(full["phi"].shape == (256, 12) and full["base"].shape == (256, 8)
            and full["anchor_phi"].shape == (128, 12), "FIXTURE_DIMENSIONS")
    for owner in range(2):
        shard = data["shard_" + str(owner) + ".npz"]
        require(all(np.array_equal(shard[key], full[key][owner::2]) for key in KEYS), "SHARD_PARTITION")
    require(np.all(full["weights"] >= 0) and np.all(full["anchor_weights"] >= 0)
            and np.all(full["anchor_probs"] >= 0), "NONNEGATIVE_FIXED_WEIGHTS_AND_TARGETS")
    require(sum(audit.fexact(v) for v in full["weights"]) == 1, "GLOBAL_TRAIN_WEIGHT")
    require(sum(audit.fexact(v) for v in full["anchor_weights"]) == Fraction(1, 4), "GLOBAL_ANCHOR_WEIGHT")
    with np.load(run / "ARRAYS.npz", allow_pickle=False) as z:
        arrays = {name: z[name] for name in z.files}
    shapes = {"native_states": (25, 8, 12), "owner_gradients": (24, 2, 8, 12),
              "quantized_gradients": (24, 2, 8, 12), "owner_losses": (24, 2),
              "f64_states": (25, 8, 12), "f64_data_gradients": (24, 8, 12),
              "f64_data_losses": (24,), "native_terminal_gradient": (8, 12),
              "f64_terminal_gradient": (8, 12)}
    require(set(arrays) == set(shapes), "ARRAY_KEY_SET")
    for name, shape in shapes.items():
        expected_kind = "i" if name in ("native_states", "quantized_gradients") else "f"
        require(arrays[name].shape == shape and arrays[name].dtype.kind == expected_kind
                and arrays[name].dtype.itemsize == 8 and np.isfinite(arrays[name]).all(), "ARRAY:" + name)
    with np.load(run / "NATIVE_ARRAYS.npz", allow_pickle=False) as z:
        require(set(z.files) == {"native_states", "owner_gradients", "quantized_gradients", "owner_losses"},
                "NATIVE_CHECKPOINT_KEYS")
        require(all(np.array_equal(z[name], arrays[name]) for name in z.files), "NATIVE_CHECKPOINT_IDENTITY")
    require(np.all(arrays["native_states"][0] == 0) and np.all(arrays["f64_states"][0] == 0), "ZERO_INIT")
    rounds = [json.loads(line) for line in (run / "OWNER_ROUNDS.jsonl").read_text().splitlines()]
    calls = [json.loads(line) for line in (run / "NATIVE_CALLS.jsonl").read_text().splitlines()]
    require(len(rounds) == 24 and len(calls) == 2 * 2304, "RAW_OBSERVATION_COUNTS")
    require([meta["owner"] for meta in result["owner_ready"]] == [0, 1], "READY_OWNER_IDS")
    require(len({meta["pid"] for meta in result["owner_ready"]}) == 2, "DISTINCT_OWNER_PIDS")
    model = sha(json.dumps({"schema": protocol["schema"], "freeze": freeze["git_commit"],
                            "input": expected_inputs["input/DATA.npz"]["sha256"],
                            "native": refs["native"]["sha256"]},
                           sort_keys=True, separators=(",", ":")).encode())
    require(result["model_id"] == model and result["session"] == "closed-loop-q32-v1-" + model[:16],
            "MODEL_SESSION_IDENTITY")
    expected_counts = {"owner_process_starts": 2, "owner_accepted_gradient_calls": 48,
                       "owner_training_rows": 6144, "owner_anchor_rows": 3072,
                       "native_calls": 2304, "bigint_checks": 2304,
                       "f64_reference_gradient_calls": 24, "f64_reference_rows": 9216,
                       "terminal_gradient_calls": 2, "terminal_gradient_rows": 768,
                       "model_forward_calls": 0, "model_backward_calls": 0, "torch_module_calls": 0,
                       "automatic_retries": 0, "completed_native_rounds": 24}
    require(result["counters"] == expected_counts, "EXACT_COUNTERS")
    require(result["protocol_sha256"] == freeze["files"]["PROTOCOL.json"], "RUN_PROTOCOL_IDENTITY")
    require(len(result["costs"]["native_ffi_wall_ns"]) == 2304
            and len(result["costs"]["native_ffi_cpu_ns"]) == 2304, "EXACT_NATIVE_TIMING_COUNT")
    native_states, f64_states = arrays["native_states"], arrays["f64_states"]
    native_reals = native_states.astype(np.float64) / audit.Q
    verify_counts = {"independent_owner_gradient_calls": 0, "independent_owner_rows": 0,
                     "independent_f64_gradient_calls": 0, "independent_f64_rows": 0,
                     "terminal_gradient_calls": 0, "terminal_gradient_rows": 0,
                     "bigint_checks": 0, "exact_quantization_checks": 0,
                     "native_execution_calls": 0, "model_forward_calls": 0,
                     "model_backward_calls": 0, "torch_module_calls": 0}
    integer_mismatches = quantization_mismatches = 0
    gradient_discrepancy = loss_discrepancy = 0.0
    gradient_rounds, envelope_rows = [], []
    bound = Fraction(0)
    request_bytes = response_bytes = 0
    for owner, meta in enumerate(result["owner_ready"]):
        require(meta["model_id"] == model and meta["session"] == result["session"]
                and meta["status"] == "ready"
                and meta["shard_sha"] == expected_inputs["input/shard_" + str(owner) + ".npz"]["sha256"],
                "READY_IDENTITY")
        response_bytes += frame_bytes(meta)
    for iteration in range(24):
        bq, b = native_states[iteration], native_reals[iteration]
        row = rounds[iteration]
        require(row["round"] == iteration and row["native_calls_committed"] == 96, "ROUND_ORDER")
        require(row["input_q32_sha256"] == sha(bq.tobytes())
                and row["input_f64_sha256"] == sha(np.ascontiguousarray(b, dtype="<f8").tobytes())
                and row["returned_native_state_sha256"] == sha(native_states[iteration + 1].tobytes()),
                "ROUND_CURRENT_STATE_IDENTITY")
        require([m["owner"] for m in row["responses"]] == [0, 1], "EXACT_OWNER_SET")
        this_discrepancy = 0.0
        for owner, meta in enumerate(row["responses"]):
            expected_meta = {"owner": owner, "model_id": model, "session": result["session"],
                             "status": "ok", "round": iteration, "input_sha": row["input_f64_sha256"],
                             "compute_calls": iteration + 1, "cached": False}
            require(all(meta.get(k) == v for k, v in expected_meta.items()), "OWNER_RESPONSE_IDENTITY")
            gradient = arrays["owner_gradients"][iteration, owner]
            quantized = arrays["quantized_gradients"][iteration, owner]
            request_bytes += frame_bytes({"owner": owner, "model_id": model, "session": result["session"],
                                          "command": "evaluate", "round": iteration}, b)
            response_bytes += frame_bytes(meta, gradient)
            computed_loss, computed_gradient, count = audit.evaluate_rows(
                b, data["shard_" + str(owner) + ".npz"])
            verify_counts["independent_owner_gradient_calls"] += 1
            verify_counts["independent_owner_rows"] += count
            error = float(np.max(np.abs(gradient - np.asarray(computed_gradient))))
            this_discrepancy = max(this_discrepancy, error)
            gradient_discrepancy = max(gradient_discrepancy, error)
            loss_discrepancy = max(loss_discrepancy, abs(computed_loss - arrays["owner_losses"][iteration, owner]))
            require(meta["loss"] == float(arrays["owner_losses"][iteration, owner]), "OWNER_LOSS_PAYLOAD")
            for c in range(8):
                for j in range(12):
                    expected_q = audit.nearest_even_q32(gradient[c, j])
                    verify_counts["exact_quantization_checks"] += 1
                    quantization_mismatches += int(expected_q != int(quantized[c, j]))
        gradient_rounds.append({"round": iteration, "numpy_vs_scalar_max_abs": this_discrepancy,
                                "scope": "Observed implementation discrepancy, not true-gradient error bound."})
        for c in range(8):
            for j in range(12):
                index = iteration * 96 + c * 12 + j
                arguments = [int(bq[c, j]), int(arrays["quantized_gradients"][iteration, 0, c, j]),
                             int(arrays["quantized_gradients"][iteration, 1, c, j])]
                before, after = calls[2 * index], calls[2 * index + 1]
                for event, stage in ((before, "before"), (after, "after")):
                    require(event["stage"] == stage and event["call"] == index
                            and event["round"] == iteration and event["coefficient"] == [c, j],
                            "NATIVE_CALL_ORDER_IDENTITY")
                require(before["arguments"] == arguments, "NATIVE_CALL_CURRENT_INPUT")
                require(after["return"] == int(native_states[iteration + 1, c, j]), "RETURN_DRIVES_STATE")
                require(after["wall_ns"] == result["costs"]["native_ffi_wall_ns"][index]
                        and after["cpu_ns"] == result["costs"]["native_ffi_cpu_ns"][index]
                        and after["wall_ns"] >= 0 and after["cpu_ns"] >= 0, "NATIVE_TIMING_RECEIPT")
                expected_integer = audit.integer_oracle(*arguments)
                verify_counts["bigint_checks"] += 1
                integer_mismatches += int(expected_integer != after["return"])
                require(expected_integer != audit.INVALID and after["return"] != audit.INVALID, "SENTINEL")
                require(abs(after["return"]) <= 2 * audit.Q, "STATE_INVARIANCE")
        f = f64_states[iteration]
        loss, gradient, count = audit.evaluate_rows(f, full)
        verify_counts["independent_f64_gradient_calls"] += 1
        verify_counts["independent_f64_rows"] += count
        require(np.array_equal(np.asarray(gradient, dtype="<f8"), arrays["f64_data_gradients"][iteration]),
                "F64_GRADIENT_REPLAY")
        require(loss == float(arrays["f64_data_losses"][iteration]), "F64_LOSS_REPLAY")
        require(np.array_equal(np.asarray(audit.f64_update(f, gradient), dtype="<f8"),
                               f64_states[iteration + 1]), "F64_CLOSED_LOOP_UPDATE")
        bound, envelope = audit.paired_step_bound(
            bq, native_states[iteration + 1], arrays["owner_gradients"][iteration, 0],
            arrays["owner_gradients"][iteration, 1], f, f64_states[iteration + 1],
            arrays["f64_data_gradients"][iteration], bound)
        envelope_rows.append({"round": iteration, **envelope})
    for owner in range(2):
        request_bytes += frame_bytes({"owner": owner, "model_id": model, "session": result["session"],
                                      "command": "stop"})
    require(request_bytes == result["costs"]["request_bytes"]
            and response_bytes == result["costs"]["response_bytes"], "IPC_BYTE_ACCOUNTING")
    terminal = {}
    for name, state, key in (("native_q32", native_reals[-1], "native_terminal_gradient"),
                             ("independent_f64", f64_states[-1], "f64_terminal_gradient")):
        loss, gradient, count = audit.evaluate_rows(state, full)
        verify_counts["terminal_gradient_calls"] += 1
        verify_counts["terminal_gradient_rows"] += count
        total = audit.total_gradient(state, gradient)
        require(np.array_equal(np.asarray(total, dtype="<f8"), arrays[key]), "TERMINAL_GRADIENT")
        norm = audit.norm_float(total)
        require(norm == result["terminal"][name]["fresh_full_gradient_norm"], "TERMINAL_RESIDUAL")
        terminal[name] = {"fresh_full_gradient_norm": norm, "stationarity_gap_diagnostic": norm * norm / 2,
                          "objective": loss + 0.5 * sum(float(v) ** 2 for v in audit.flat(state)),
                          "scope": "Fresh ordinary-F64 legacy p-target field norm/gap. If stored anchor mass differs from one, this is not the exact derivative of the literal saved KL. A true-gradient bound additionally requires the recorded mass defect and still-unknown exp/BLAS errors."}
    with np.load(Path(args.inputs) / "TRAJECTORIES.npz", allow_pickle=False) as z:
        historic = z["persistent_0"]
    require(historic.shape == (25, 8, 12), "HISTORICAL_TRAJECTORY_SHAPE")
    historical_error = float(np.max(np.abs(native_reals - historic)))
    exact_parameter_error = max(abs(Fraction(int(a), audit.Q) - audit.fexact(b))
                                for a, b in zip(native_states.flat, f64_states.flat))
    curvature = audit.stored_curvature_contract(full)
    expected_worker_wall = sum(meta["wall"] for row in rounds for meta in row["responses"])
    expected_worker_cpu = sum(meta["cpu"] for row in rounds for meta in row["responses"])
    require(expected_worker_wall == result["costs"]["owner_compute_wall_sum"]
            and expected_worker_cpu == result["costs"]["owner_compute_cpu_sum"], "OWNER_COST_REDUCTION")
    threshold = protocol["gates"]
    gates = {
        "all_input_source_and_raw_file_identities": True,
        "complete_24_round_native_feedback_and_independent_f64": True,
        "exact_owner_calls_process_counts_and_ipc_bytes": True,
        "native_bigint_mismatches_zero": integer_mismatches == 0,
        "exact_ties_even_quantization_mismatches_zero": quantization_mismatches == 0,
        "no_sentinel_and_all_integer_state_guards": True,
        "host_gradient_discrepancy_within_registered_tolerance":
            gradient_discrepancy <= threshold["host_gradient_implementation_max_abs_discrepancy"],
        "host_loss_discrepancy_within_registered_tolerance":
            loss_discrepancy <= threshold["host_gradient_implementation_max_abs_discrepancy"],
        "all_same_input_local_defects_le_5_over_Q":
            all(row["native_same_input_defect_le_5_over_q"] for row in envelope_rows),
        "all_paired_observed_q_envelopes":
            all(row["next_error_le_envelope_exact_squared_test"] for row in envelope_rows),
        "native_vs_independent_f64_within_1e_7": exact_parameter_error <= Fraction(1, 10_000_000),
        "fresh_native_terminal_residual_le_1e_6":
            terminal["native_q32"]["fresh_full_gradient_norm"] <= threshold["fresh_native_terminal_gradient_norm"],
        "fresh_f64_terminal_residual_le_1e_6":
            terminal["independent_f64"]["fresh_full_gradient_norm"] <= threshold["fresh_f64_terminal_gradient_norm"],
        "stored_feature_q_curvature_condition": curvature["q_contracting_curvature_condition"],
        "model_forward_backward_torch_module_calls_zero": True,
    }
    expected_verify_counts = {
        "independent_owner_gradient_calls": 48, "independent_owner_rows": 9216,
        "independent_f64_gradient_calls": 24, "independent_f64_rows": 9216,
        "terminal_gradient_calls": 2, "terminal_gradient_rows": 768,
        "bigint_checks": 2304, "exact_quantization_checks": 4608,
        "native_execution_calls": 0, "model_forward_calls": 0,
        "model_backward_calls": 0, "torch_module_calls": 0}
    require(verify_counts == expected_verify_counts, "VERIFY_COMPUTATION_ACCOUNTING")
    ffi = result["costs"]["native_ffi_wall_ns"]
    report = {
        "schema": "pft.hia.closed-loop-q32.independent.v1",
        "all_gates_passed": all(gates.values()), "gates": gates,
        "freeze_commit": freeze["git_commit"], "protocol_sha256": freeze["files"]["PROTOCOL.json"],
        "raw_manifest_sha256": sha((run / "MANIFEST.json").read_bytes()),
        "native_artifact_sha256": refs["native"]["sha256"],
        "counts": {"native_calls_observed": 2304, "owner_gradient_responses": 48,
                   "native_bigint_mismatches": integer_mismatches,
                   "quantization_mismatches": quantization_mismatches,
                   "model_forward_calls": 0, "model_backward_calls": 0, "torch_module_calls": 0},
        "verification_computation": verify_counts,
        "maximum_native_vs_independent_f64_parameter_error": audit.fraction_record(exact_parameter_error),
        "maximum_native_vs_historical_saved_f64_parameter_error_diagnostic": historical_error,
        "gradient_implementation_discrepancy": {
            "max_abs": gradient_discrepancy, "loss_max_abs": loss_discrepancy,
            "rounds": gradient_rounds,
            "epsilon_true_math_gradient": None,
            "interpretation": "Finite observed NumPy/scalar disagreement; not a bound on either implementation's error against the mathematical gradient."},
        "curvature": curvature, "terminal": terminal,
        "observed_q_recurrence": envelope_rows,
        "final_envelope": audit.fraction_record(bound),
        "cost_summary": {
            "native_loop_full_wall": result["costs"]["native_loop_including_start_stop_wall"],
            "native_loop_controller_cpu": result["costs"]["native_loop_controller_cpu"],
            "owner_reaped_child_cpu": result["costs"]["owner_reaped_child_cpu"],
            "owner_compute_wall_sum_nested": expected_worker_wall,
            "owner_compute_cpu_sum_nested": expected_worker_cpu,
            "ffi_wall_ns_sum": sum(ffi), "ffi_cpu_ns_sum": sum(result["costs"]["native_ffi_cpu_ns"]),
            "ffi_wall_ns_median": statistics.median(ffi),
            "ffi_wall_ns_max": max(ffi),
            "request_bytes_reconstructed": request_bytes, "response_bytes_reconstructed": response_bytes,
            "independent_verifier_wall_through_checks": time.perf_counter() - START_WALL,
            "independent_verifier_cpu_through_checks": time.process_time() - START_CPU,
            "no_speedup_claim": True},
        "scope": "Finite real feedback execution of a previously emitted HIA integer kernel. Gradients are host F64, two owner processes are on one host, and the scalar reference is not a matched performance baseline.",
        "limits": [
            "Rational norm brackets certify algebra on saved gradient outputs, not exp/BLAS accuracy.",
            "Observed mapping excess does not prove universal ideal-gradient contraction or future behavior.",
            "Recorded process/FFI observations are consistency checked, not independent hardware attestation.",
            "Full wrapper, supervisor and external control-plane/transfer receipts must be combined without double counting."
        ]}
    with Path(args.out).open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"all_gates_passed": report["all_gates_passed"],
                      "native_calls": 2304, "native_mismatches": integer_mismatches,
                      "max_parameter_error": float(exact_parameter_error)}))
    return 0 if report["all_gates_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
