"""Validate transferred raw receipts, then call native wide finalizer once per row."""
from pathlib import Path
import argparse
import copy
import struct
import time
from bindings import (ASSIGNMENTS, BOUND, NAMES, NATIVE_SHA, REQUEST, SOURCE_COMMIT,
                      canonical, check_context, check_host, decimal, identity, ivec,
                      new_json, require, seal, sha, strict_json, unseal, verified)
from native_bridge import Native, PAD


def emit(value):
    print(canonical(value).decode(), flush=True)


def check_observation(observed, case_id, row, value, buffers):
    require(observed["kind"] == "native_partial" and observed["case_id"] == case_id
            and type(observed["row"]) is int and observed["row"] == row, "OBSERVATION_ORDER")
    require(observed["n"] == 256 and observed["input_bytes"] == [2048, 2048]
            and observed["output_bytes"] == 8, "OBSERVATION_ABI")
    require(observed["raw_return"] == "0" and observed["abi_status"] == 0
            and observed["core_status"] == 0, "OBSERVATION_STATUS")
    require(observed["actual"] == str(value), "OBSERVATION_RAW")
    require(all(observed[key] is True for key in (
            "input_bytes_unchanged", "output_canaries_unchanged", "output_contract",
            "actual_in_domain")), "OBSERVATION_CONTRACT")
    require(observed["x_before_sha256"] == observed["x_after_sha256"] == buffers["x"]
            and observed["w_before_sha256"] == observed["w_after_sha256"] == buffers["w"][row],
            "OBSERVATION_INPUT_HASH")
    before = bytes([0x71]) * PAD + bytes([0xa5]) * 8 + bytes([0x72]) * PAD
    after = bytes([0x71]) * PAD + struct.pack("<q", value) + bytes([0x72]) * PAD
    require(observed["output_before_hex"] == before.hex()
            and observed["output_after_hex"] == after.hex(), "OBSERVATION_OUTPUT_BYTES")
    require(type(observed["ctypes_call_ns"]) is int and observed["ctypes_call_ns"] >= 0,
            "OBSERVATION_TIMER")


def validate_receipts(receipts, data, plan, freeze, freeze_sha):
    """Pure logical validation; no Native construction and no native call here."""
    require(len(receipts) == 2, "PARTITION_COUNT")
    bodies = [unseal(receipt) for receipt in receipts]
    for body in bodies:
        require(body["artifact_kind"] == "hia-native-q24-partial-receipt-v1", "RECEIPT_KIND")
        require(body["source_commit"] == SOURCE_COMMIT, "SOURCE_VERSION")
        require(body["work_request_id"] == REQUEST, "WORK_REQUEST")
        require(body["freeze_sha256"] == freeze_sha, "RECEIPT_FREEZE")
        require(body["native_sha256"] == NATIVE_SHA, "RECEIPT_NATIVE_IMAGE")
        require(body["generation"] == 1, "GENERATION")
        side = body["side"]
        require(side in ASSIGNMENTS, "SIDE")
        host, begin, end = ASSIGNMENTS[side]
        require(body["configured_host"] == host and body["columns"] == [begin, end],
                "HOST_PARTITION")
        check_host(body["identity"], plan["hosts"][host])
        for name, key in (("worker.py", "worker_source_sha256"),
                          ("native_bridge.py", "native_bridge_source_sha256"),
                          ("bindings.py", "bindings_source_sha256"),
                          ("plan.json", "plan_sha256"),
                          ("input_" + side + ".json", "input_sha256")):
            require(body[key] == freeze["files"][name]["sha256"], "RECEIPT_SOURCE:" + name)
        require(len(body["cases"]) == 20, "CASE_COUNT")
        require(len(body["observations"]) == 300, "OBSERVATION_COUNT")
        require(body["expected_native_calls"] == body["observed_native_calls"] == 300
                and body["scalar_products_executed"] == 300 * 256, "RECEIPT_COUNTS")
        require(body["bias_applications"] == 0 and body["truncations"] == 0,
                "WORKER_BIAS_OR_TRUNCATION")
        require(body["oracle_in_worker_input"] is False and
                body["worker_reads_oracle"] is False and body["bias_values_in_worker_input"] is False
                and body["python_mac_executed"] is False, "WORKER_SCOPE")
    require({body["side"] for body in bodies} == {"left", "right"}, "PARTITION_COVERAGE")
    require(len({body["identity"]["machine_id_sha256"] for body in bodies}) == 2,
            "HOSTS_NOT_DISTINCT")
    bodies.sort(key=lambda value: value["columns"][0])
    require(data["schema"] == "pft-native-coordinator-input-v1"
            and data["work_request_id"] == REQUEST, "COORDINATOR_SCHEMA")
    require(len(data["cases"]) == 20, "COORDINATOR_CASE_COUNT")
    result = []
    observation_index = 0
    for position, expected in enumerate(data["cases"]):
        ctx = expected["context"]
        check_context(ctx)
        require(ctx["fixture"] == NAMES[position // 4] and ctx["case_index"] == position % 4,
                "COORDINATOR_ORDER")
        nr = ctx["row_count"]
        bias = expected["bias"]
        require(len(bias) == nr and all(type(v) is int and abs(v) <= BOUND for v in bias),
                "COORDINATOR_BIAS_DOMAIN")
        require(sha(ivec(bias)) == ctx["bias_sha256"], "COORDINATOR_BIAS_DIGEST")
        require(len(expected["expected_scores"]) == nr, "ORACLE_SCORE_COUNT")
        values = {}
        case_id = ctx["fixture"] + ":" + str(ctx["case_index"])
        for body in bodies:
            side = body["side"]
            part = body["cases"][position]
            require(part["context"] == ctx, "CASE_BINDING")
            require(part["slice"] == expected["slices"][side], "SLICE_BINDING")
            require(len(part["raw_sums"]) == nr, "RAW_ROW_COUNT")
            require(len(expected["expected_raw"][side]) == nr, "ORACLE_RAW_COUNT")
            values[side] = []
            for row, raw in enumerate(part["raw_sums"]):
                value = decimal(raw)
                require(raw == expected["expected_raw"][side][row], "SAVED_RAW_ORACLE")
                check_observation(body["observations"][observation_index + row],
                                  case_id, row, value, expected["buffer_sha256"][side])
                values[side].append(value)
        for row in range(nr):
            result.append({"case_id": case_id, "row": row, "left": values["left"][row],
                           "right": values["right"][row], "bias": bias[row],
                           "expected": decimal(expected["expected_scores"][row], 8 * (1 << 24)),
                           "is_action": row < ctx["action_width"]})
        observation_index += nr
    require(observation_index == len(result) == 300, "AGGREGATE_COUNTS")
    return result, bodies


def logical_controls(left, right, data, plan, freeze, freeze_sha):
    controls = []
    def rejected(name, receipts, code, changed_data=None, oracle=False):
        try:
            validate_receipts(receipts, data if changed_data is None else changed_data,
                              plan, freeze, freeze_sha)
        except ValueError as exc:
            require(str(exc) == code, "CONTROL_REASON:" + name + ":" + str(exc))
            controls.append({"case": name, "rejected": True, "reason": str(exc),
                             "native_calls": 0, "uses_saved_fixture_oracle": oracle,
                             "scope": "logical mutated-receipt replay; not an adversarial remote node"})
        else:
            raise ValueError("CONTROL_ADMITTED:" + name)
    def mutate(name, change, code, oracle=False):
        body = copy.deepcopy(right["body"])
        change(body)
        rejected(name, [left, seal(body)], code, oracle=oracle)
    mutate("wrong_version_resealed", lambda b: b.update(source_commit="0" * 40), "SOURCE_VERSION")
    mutate("wrong_request_resealed", lambda b: b.update(work_request_id=REQUEST + "-wrong"), "WORK_REQUEST")
    mutate("wrong_freeze_resealed", lambda b: b.update(freeze_sha256="0" * 64), "RECEIPT_FREEZE")
    mutate("wrong_elf_resealed", lambda b: b.update(native_sha256="0" * 64), "RECEIPT_NATIVE_IMAGE")
    mutate("wrong_columns_resealed", lambda b: b.update(columns=[255, 512]), "HOST_PARTITION")
    mutate("wrong_worker_source_resealed", lambda b: b.update(worker_source_sha256="0" * 64),
           "RECEIPT_SOURCE:worker.py")
    mutate("wrong_head_resealed", lambda b: b["cases"][0]["context"].update(head_digest="0" * 64),
           "CASE_BINDING")
    mutate("wrong_feature_resealed", lambda b: b["cases"][0]["context"].update(feature_digest="0" * 64),
           "CASE_BINDING")
    mutate("worker_bias_resealed", lambda b: b["cases"][0]["slice"].update(worker_bias_contribution="applied"),
           "SLICE_BINDING")
    rejected("duplicate_partition", [left, left], "PARTITION_COVERAGE")
    rejected("missing_partition", [left], "PARTITION_COUNT")
    def tamper_raw(body):
        value = int(body["cases"][0]["raw_sums"][0]) + 3 * (1 << 24)
        body["cases"][0]["raw_sums"][0] = str(value)
        body["observations"][0]["actual"] = str(value)
        body["observations"][0]["output_after_hex"] = (
            bytes([0x71]) * PAD + struct.pack("<q", value) + bytes([0x72]) * PAD).hex()
    mutate("hidden_raw_bias_resealed", tamper_raw, "SAVED_RAW_ORACLE", oracle=True)
    changed = copy.deepcopy(data)
    changed["cases"][0]["bias"][0] += 1
    rejected("wrong_coordinator_bias", [left, right], "COORDINATOR_BIAS_DIGEST", changed)
    return controls


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--left-receipt", type=Path, required=True)
    parser.add_argument("--right-receipt", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--expected-left-sha256", required=True)
    parser.add_argument("--expected-right-sha256", required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    started_wall = str(time.time_ns())
    freeze, plan = verified(args.root, "aggregate", args.freeze_sha256)
    machine = identity()
    check_host(machine, plan["hosts"]["rog"])
    left_raw, right_raw = args.left_receipt.read_bytes(), args.right_receipt.read_bytes()
    require(sha(left_raw) == args.expected_left_sha256 and
            sha(right_raw) == args.expected_right_sha256, "TRANSFERRED_RECEIPT_IDENTITY")
    left, right = strict_json(left_raw), strict_json(right_raw)
    data = strict_json((args.root / "coordinator.json").read_bytes())
    validation_start = time.perf_counter_ns()
    rows, bodies = validate_receipts([left, right], data, plan, freeze, args.freeze_sha256)
    validation_ns = time.perf_counter_ns() - validation_start
    controls_start = time.perf_counter_ns()
    controls = logical_controls(left, right, data, plan, freeze, args.freeze_sha256)
    controls_ns = time.perf_counter_ns() - controls_start
    load_start = time.perf_counter_ns()
    native = Native(args.root / "native.so")
    load_ns = time.perf_counter_ns() - load_start
    observed = []
    loop_start = time.perf_counter_ns()
    for row in rows:
        record = native.finalize(row["case_id"], row["row"], row["left"], row["right"], row["bias"])
        record["expected"] = str(row["expected"])
        record["is_action"] = row["is_action"]
        record["passed"] = record["actual"] == record["expected"]
        observed.append(record)
        emit(record)
        require(record["passed"], "SAVED_SCORE_ORACLE")
    loop_ns = time.perf_counter_ns() - loop_start
    require(len(observed) == 300 and sum(r["is_action"] for r in observed) == 260,
            "FINALIZE_OBSERVED_COUNTS")
    report = {
        "artifact_kind": "hia-native-q24-twohost-aggregation-v1",
        "source_commit": SOURCE_COMMIT, "work_request_id": REQUEST,
        "native_sha256": NATIVE_SHA, "freeze_sha256": args.freeze_sha256,
        "configured_host": "rog", "identity": machine,
        "receipt_body_sha256": {"left": left["sha256"], "right": right["sha256"]},
        "received_receipt_file_sha256": {"left": sha(left_raw), "right": sha(right_raw)},
        "worker_machine_id_sha256": [b["identity"]["machine_id_sha256"] for b in bodies],
        "observations": observed, "negative_controls": controls,
        "expected_native_finalize_calls": 300, "observed_native_finalize_calls": len(observed),
        "saved_raw_partials_compared": 600, "action_scores_compared": 260,
        "auxiliary_scores_compared": 40, "bias_applications_per_score": 1,
        "truncations_per_score": 1, "all_passed": True,
        "started_unix_ns": started_wall, "finished_unix_ns": str(time.time_ns()),
        "receipt_validation_ns": validation_ns, "logical_controls_ns": controls_ns,
        "cdll_load_ns": load_ns, "finalize_loop_and_emit_ns": loop_ns,
        "ctypes_finalize_ns_total": sum(r["ctypes_call_ns"] for r in observed),
        "post_import_before_report_save_ns": time.perf_counter_ns() - started,
        "new_model_forward": False, "production_owner_invoked": False,
        "independent_operators": False, "byzantine_proof": False,
        "raw_tamper_detection_uses_saved_fixture_oracle": True,
        "worker_partial_recomputed_by_coordinator": False, "python_mac_executed": False,
    }
    artifact = new_json(args.output, seal(report))
    emit({"kind": "aggregate_summary", "phase": "aggregate", "passed": True,
          "expected_native_calls": 300, "observed_native_calls": len(observed),
          "logical_controls": len(controls), "receipt": artifact,
          "receipt_path": args.output.name, "freeze_sha256": args.freeze_sha256,
          "native_sha256": NATIVE_SHA,
          "post_import_through_report_save_ns": time.perf_counter_ns() - started})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
