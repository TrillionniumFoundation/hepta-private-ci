"""One preassigned 256-column worker. No expected sums, biases, or Python MAC."""
from pathlib import Path
import argparse
import json
import time
from bindings import (ASSIGNMENTS, BOUND, NAMES, NATIVE_SHA, REQUEST, SOURCE_COMMIT,
                      canonical, check_context, check_host, decimal, identity,
                      new_json, require, seal, sha, slice_binding, strict_json, verified)
from native_bridge import Native


def emit(value):
    print(canonical(value).decode(), flush=True)


def validate_input(data, side):
    host, begin, end = ASSIGNMENTS[side]
    require(data["schema"] == "pft-native-partial-input-v1", "INPUT_SCHEMA")
    require(data["work_request_id"] == REQUEST and data["side"] == side and
            data["configured_host"] == host and data["columns"] == [begin, end],
            "INPUT_ASSIGNMENT")
    require([h["name"] for h in data["heads"]] == list(NAMES), "HEAD_ORDER")
    cases = rows = 0
    for head in data["heads"]:
        weights = head["weights"]
        require(weights and all(len(row) == 256 for row in weights), "SLICE_WIDTH")
        require(all(type(v) is int and abs(v) <= BOUND for row in weights for v in row),
                "SLICE_WEIGHT_DOMAIN")
        require([c["case_index"] for c in head["cases"]] == list(range(4)), "CASE_ORDER")
        for case in head["cases"]:
            ctx = case["context"]
            check_context(ctx)
            require(ctx["fixture"] == head["name"] and ctx["case_index"] == case["case_index"]
                    and ctx["row_count"] == len(weights), "CASE_CONTEXT")
            x = case["features"]
            require(len(x) == 256 and all(type(v) is int and abs(v) <= BOUND for v in x),
                    "SLICE_FEATURE_DOMAIN")
            require(case["slice"] == slice_binding(weights, x, begin, end), "SLICE_BINDING")
            cases += 1
            rows += len(weights)
    require((cases, rows) == (20, 300), "INPUT_COUNTS")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--side", choices=list(ASSIGNMENTS), required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    started_wall = str(time.time_ns())
    freeze, plan = verified(args.root, args.side, args.freeze_sha256)
    host, begin, end = ASSIGNMENTS[args.side]
    machine = identity()
    check_host(machine, plan["hosts"][host])
    input_path = args.root / ("input_" + args.side + ".json")
    data = strict_json(input_path.read_bytes())
    validate_input(data, args.side)
    preparation_ns = time.perf_counter_ns() - started
    load_start = time.perf_counter_ns()
    native = Native(args.root / "native.so")
    load_ns = time.perf_counter_ns() - load_start
    loop_start = time.perf_counter_ns()
    cases = []
    observations = []
    for head in data["heads"]:
        for case in head["cases"]:
            case_id = head["name"] + ":" + str(case["case_index"])
            values = []
            for row_index, weights in enumerate(head["weights"]):
                observed = native.partial(case_id, row_index, case["features"], weights)
                observations.append(observed)
                emit(observed)
                require(observed["raw_return"] == "0" and observed["input_bytes_unchanged"]
                        and observed["output_canaries_unchanged"] and observed["output_contract"]
                        and observed["actual_in_domain"], "NATIVE_PARTIAL_CONTRACT")
                decimal(observed["actual"])
                values.append(observed["actual"])
            cases.append({"context": case["context"], "slice": case["slice"],
                          "raw_sums": values})
    loop_ns = time.perf_counter_ns() - loop_start
    require(len(cases) == 20 and len(observations) == 300, "OBSERVED_COUNTS")
    body = {
        "artifact_kind": "hia-native-q24-partial-receipt-v1",
        "source_commit": SOURCE_COMMIT, "work_request_id": REQUEST,
        "configured_host": host, "side": args.side, "columns": [begin, end],
        "generation": 1, "identity": machine, "native_sha256": NATIVE_SHA,
        "freeze_sha256": args.freeze_sha256,
        "worker_source_sha256": freeze["files"]["worker.py"]["sha256"],
        "native_bridge_source_sha256": freeze["files"]["native_bridge.py"]["sha256"],
        "bindings_source_sha256": freeze["files"]["bindings.py"]["sha256"],
        "input_sha256": sha(input_path.read_bytes()),
        "plan_sha256": freeze["files"]["plan.json"]["sha256"],
        "cases": cases, "observations": observations,
        "expected_native_calls": 300, "observed_native_calls": len(observations),
        "scalar_products_executed": len(observations) * 256,
        "bias_applications": 0, "truncations": 0,
        "started_unix_ns": started_wall, "finished_unix_ns": str(time.time_ns()),
        "post_import_preparation_ns": preparation_ns, "cdll_load_ns": load_ns,
        "native_loop_serialization_and_emit_ns": loop_ns,
        "ctypes_call_ns_total": sum(row["ctypes_call_ns"] for row in observations),
        "post_import_before_receipt_save_ns": time.perf_counter_ns() - started,
        "oracle_in_worker_input": False, "worker_reads_oracle": False,
        "bias_values_in_worker_input": False, "python_mac_executed": False,
        "new_model_forward": False, "production_owner_invoked": False,
        "independent_operator_claim": False,
    }
    artifact = new_json(args.output, seal(body))
    emit({"kind": "worker_summary", "phase": args.side, "passed": True,
          "case_count": 20, "expected_native_calls": 300,
          "observed_native_calls": len(observations), "receipt": artifact,
          "receipt_path": args.output.name, "freeze_sha256": args.freeze_sha256,
          "native_sha256": NATIVE_SHA,
          "success_scope": "native status, bounds, input preservation and canaries; oracle comparison occurs at coordinator",
          "post_import_through_receipt_save_ns": time.perf_counter_ns() - started})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
