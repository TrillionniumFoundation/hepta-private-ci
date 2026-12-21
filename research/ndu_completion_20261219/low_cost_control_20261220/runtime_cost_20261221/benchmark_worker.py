"""One fixed policy/model in a fresh process; no label or scorer imports."""
import time
ENTRY_NS = time.perf_counter_ns()
import argparse
from collections import Counter
import json
from pathlib import Path
import resource
import sys

from benchmark_common import (HERE, PARENT, SEEDS, POLICIES, ROUNDS, WARMUP, COUNT,
    digest, read_json, write_json, read_npz, save_npz, require, verify_inputs,
    software_snapshot, payload_digest, moment)

sys.path.insert(0, str(PARENT))
import numpy as np
from frozen_generator import FrozenGenerator
from run_single_path import checked_rollout
from hia_preconditioned_profile import SelectionBridge, native_path, NativeF32Selector
IMPORTS_DONE_NS = time.perf_counter_ns()


def run(args, out):
    phases = {"module_entry_through_imports_ns": IMPORTS_DONE_NS - ENTRY_NS}
    before = time.perf_counter_ns()
    freeze_sha = digest(HERE / "SOURCE_FREEZE.json")
    frozen = verify_inputs(args.package, args.cohort, args.reference)
    require(digest(HERE / "SOURCE_FREEZE.json") == freeze_sha, "Freeze changed during admission")
    phases["preflight_identity_ns"] = time.perf_counter_ns() - before
    before = time.perf_counter_ns()
    software = software_snapshot()
    phases["environment_metadata_ns"] = time.perf_counter_ns() - before
    package, reference = Path(args.package), Path(args.reference)
    before = time.perf_counter_ns()
    data = read_npz(Path(args.cohort) / "inputs.npz")
    selection = read_json(package / "selection.json")["choices"][str(args.seed)]
    require(set(data) == {"id", "x"} and data["x"].shape == (COUNT, 128)
            and np.array_equal(data["id"], np.arange(1000000, 1000000 + COUNT)),
            "Wrong external public-input cohort")
    require(selection["confidence"] == "confidence_greedy" and selection["original"]
            == "original_greedy" and selection["static"] == "static_T", "Changed policy choice")
    generator = FrozenGenerator(package / f"bundle/run/training/seed_{args.seed}/joint.npz")
    actor, selector = None, None
    if args.policy in ("confidence", "hia_confidence"):
        params = read_npz(package / f"training/{args.seed}_confidence.npz")
        actor = params["weight"], params["bias"]
    if args.policy == "hia_confidence":
        selector = NativeF32Selector()
    phases["model_and_public_input_load_ns"] = time.perf_counter_ns() - before
    before = time.perf_counter_ns()
    ref_arm = "confidence" if args.policy == "hia_confidence" else args.policy
    expected = read_npz(reference / f"{args.seed}_{ref_arm}.npz")
    require(np.array_equal(expected["id"], data["id"]), "Reference input order differs")
    phases["reference_audit_load_ns"] = time.perf_counter_ns() - before

    def measured(index):
        wall_before, cpu_before = time.perf_counter_ns(), time.process_time_ns()
        x = data["x"][index:index + 1]
        random_seed = int(np.random.SeedSequence([20261220, args.seed, int(data["id"][index])]).
                          generate_state(1, dtype=np.uint64)[0])
        if selector is not None:
            result = native_path(generator, x, actor, "confidence", random_seed,
                                 SelectionBridge(selector))
        else:
            arm = "original" if args.policy == "original" else "confidence"
            route = "T" if args.policy == "static" else None
            result = checked_rollout(generator, x, actor, arm, random_seed, True, route)
        cpu_ns, wall_ns = time.process_time_ns() - cpu_before, time.perf_counter_ns() - wall_before
        return result, wall_ns, cpu_ns

    def differences(result, index, phase):
        mismatch = [key for key in ("token", "image", "macs", "route", "forced_stop")
                    if not np.array_equal(result[key], expected[key][index])]
        divergent = [event for event in result.get("native_selection", []) if not event["matches_f64"]]
        if mismatch and not divergent:
            write_json(out / f"unexpected_payload_{phase}_{index}.json", dict(
                id=int(data["id"][index]), fields=mismatch, actual_token=result["token"],
                actual_image=result["image"].tolist(), actual_route=result["route"],
                actual_macs=result["macs"], native_selection=result.get("native_selection", [])))
            raise ValueError("Payload differs without any observed F32/F64 action divergence")
        return mismatch

    first, first_wall, first_cpu = measured(0)
    initial_diff = differences(first, 0, "first")
    first_summary = dict(wall_ns=first_wall, cpu_ns=first_cpu, macs=first["macs"],
                         route=first["route"], f64_reference_differences=initial_diff,
                         native_selection=first.get("native_selection", []),
                         actual_token=first["token"], actual_image=first["image"].tolist())
    before = time.perf_counter_ns()
    warmup_differences = []
    for index in range(WARMUP):
        result, _, _ = measured(index)
        mismatch = differences(result, index, "warmup")
        divergent = [e for e in result.get("native_selection", []) if not e["matches_f64"]]
        if mismatch or divergent:
            warmup_differences.append(dict(id=int(data["id"][index]), fields=mismatch,
                native_selection=divergent, actual_token=result["token"], actual_route=result["route"],
                actual_image=result["image"].tolist(), actual_macs=result["macs"]))
    phases["warmup_with_reference_checks_ns"] = time.perf_counter_ns() - before
    native_before = selector.native_calls if selector is not None else 0
    memory_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    payload = dict(id=data["id"].copy(), token=np.empty(COUNT, dtype=np.int64),
                   image=np.empty((COUNT, 64), dtype=np.float64), macs=np.empty(COUNT, dtype=np.int64),
                   route=np.empty(COUNT, dtype="<U2"), forced_stop=np.empty(COUNT, dtype=np.bool_))
    wall, cpu = np.empty(COUNT, dtype=np.int64), np.empty(COUNT, dtype=np.int64)
    mismatch_rows, rounding_rows, actual_calls, bridge_sums = [], [], Counter(), Counter()
    before = time.perf_counter_ns()
    for index in range(COUNT):
        result, wall[index], cpu[index] = measured(index)
        for key in payload:
            if key != "id":
                payload[key][index] = result[key]
        mismatch = differences(result, index, "measured")
        if mismatch:
            mismatch_rows.append(dict(id=int(data["id"][index]), fields=mismatch,
                                      actual_token=result["token"], actual_route=result["route"],
                                      actual_image=result["image"].tolist(), actual_macs=result["macs"],
                                      explained_by_observed_action_divergence=True))
        actual_calls.update(call["layer"] for call in result["linear_calls"])
        for event in result.get("native_selection", []):
            require(event["matches_f32"], "Native F32 selection differs")
            for key in ("conversion_ns", "selector_ffi_ns", "control_bridge_ns"):
                bridge_sums[key] += event[key]
            if not event["matches_f64"]:
                rounding_rows.append(dict(id=int(data["id"][index]), **event))
    phases["measured_loop_including_post_return_audit_ns"] = time.perf_counter_ns() - before
    native_after = selector.native_calls if selector is not None else 0
    before = time.perf_counter_ns()
    require(verify_inputs(args.package, args.cohort, args.reference) == frozen
            and digest(HERE / "SOURCE_FREEZE.json") == freeze_sha, "Freeze changed during run")
    phases["postflight_identity_ns"] = time.perf_counter_ns() - before
    before = time.perf_counter_ns()
    summary = dict(schema="hepta.ndu.runtime-cost.worker.v1", seed=args.seed, policy=args.policy,
        round=args.round, source_freeze_sha256=freeze_sha,
        measured_paths=COUNT, first_request_paths=1, warmup_paths=WARMUP,
        first_request=first_summary, warmup_f64_differences=warmup_differences,
        measured_wall_ns=moment(wall), measured_cpu_ns=moment(cpu),
        actual_linear_calls=dict(actual_calls), actual_macs=int(payload["macs"].sum()),
        maximum_path_macs=int(payload["macs"].max()),
        measured_native_calls=native_after - native_before, total_native_calls=native_after,
        hia_nested_time_ns=dict(bridge_sums),
        measured_routes=dict(Counter(str(route) or "STOP" for route in payload["route"])),
        f64_payload_mismatch_rows=mismatch_rows, f32_f64_selection_differences=rounding_rows,
        payload_sha256=payload_digest(payload),
        media_payload_sha256=payload_digest(payload, ("id", "token", "image")), phases_ns=phases, software=software,
        ru_maxrss_before_measured_loop_kib=memory_before,
        ru_maxrss_after_output_arrays_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        native_f32_failures=0, unexplained_payload_mismatches=0, parameter_updates=0, labels_read=False,
        full_payload_retained=args.round == 0,
        passed=all(row["explained_by_observed_action_divergence"] for row in mismatch_rows))
    stored = dict(id=payload["id"], wall_ns=wall, cpu_ns=cpu, macs=payload["macs"],
                  route=payload["route"], token=payload["token"], forced_stop=payload["forced_stop"])
    if args.round == 0:
        stored["image"] = payload["image"]
    save_npz(out / "requests.npz", **stored)
    summary["requests_npz_sha256"] = digest(out / "requests.npz")
    phases["summary_and_array_export_ns"] = time.perf_counter_ns() - before
    summary["module_entry_to_before_summary_write_ns"] = time.perf_counter_ns() - ENTRY_NS
    summary["ru_maxrss_final_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write_json(out / "summary.json", summary)
    print(json.dumps({key: summary[key] for key in ("seed", "policy", "round", "passed",
          "measured_paths", "measured_native_calls", "payload_sha256")}), flush=True)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("package", "cohort", "reference", "output"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--seed", type=int, choices=SEEDS, required=True)
    parser.add_argument("--policy", choices=POLICIES, required=True)
    parser.add_argument("--round", type=int, choices=range(ROUNDS), required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    try:
        result = run(args, output)
    except Exception as error:
        write_json(output / "failure.json", dict(error_type=type(error).__name__, error=str(error),
                   seed=args.seed, policy=args.policy, round=args.round, retry_performed=False))
        raise
    raise SystemExit(result)
