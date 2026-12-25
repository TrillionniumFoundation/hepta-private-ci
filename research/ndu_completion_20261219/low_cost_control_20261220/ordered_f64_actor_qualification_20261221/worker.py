"""Exactly 532 component calls after the actual completed-build gate; no model."""
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import gzip
import hashlib
import json
import os
import resource
import sys
import time
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import Capture, verify_capture
from ieee_reference import evaluate
from micro_cases import ENVIRONMENTS, MICRO_STATUS_PER_ENV, cases as micro_cases
from owned_buffers import OwnedBuffers
from qualification_common import (PLAN, arguments, identity, loaded_runtime, new_output,
    read_json, require, save, seal, verify)
from retained_cases import load as retained_cases
from retained_gate import SEEDS
from worker_checks import build_gate, case_record, compare_legacy, reference, reference_record


class Journal:
    def __init__(self, raw, compressed):
        self.raw, self.compressed, self.rows = raw, compressed, 0

    def emit(self, value):
        data = (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()
        require(len(data) <= 1 << 20, "Bounded per-call record")
        self.compressed.write(data)
        self.compressed.flush()
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.rows += 1


def invoke(case, environment, scope, ordinal, capture, journal, closures, state):
    pending = dict(ordinal=ordinal, name=case["name"], scope=scope,
                   environment=environment[0], validated=False, buffers_initialized=False)
    state["pending"] = pending
    buffers = None
    try:
        buffers = OwnedBuffers(case)
        pending["buffers_initialized"] = True
        pending["owned"] = buffers.description()
        expected = reference(case, buffers.abi_status(), evaluate)
        before = {name: raw.hex() for name, raw in buffers.before.items()}
        journal.emit(dict(event="before_call", **pending, case=case_record(case),
            reference=reference_record(expected), owned_before_hex=before))
        state["capture_intents"] += 1
        observed = capture.call(buffers, case["mask"], environment)
        state["capture_returns"] += 1
        pending["capture"] = observed
        after = buffers.snapshot()
        journal.emit(dict(event="returned", ordinal=ordinal, name=case["name"],
            capture=observed, owned_after_hex={name: raw.hex() for name, raw in after.items()}))
        require(observed["actor_called"] in (0, 1), "Well-formed actual C actor-call observation")
        state["actor_calls_observed"] += observed["actor_called"]
        environment_check = verify_capture(observed, environment)
        returned = observed["actor_returned_u64"]
        require(returned == expected["status"], "Full u64 native result matches independent range/RNE reference")
        require(buffers.check(returned, expected["output"]) == after,
                "Saved after-bytes are the exact complete bytes verified")
        allocation, offset = buffers.roles["out"]
        actual_output = after[allocation.name][offset:offset + 32] if returned == 0 else None
        comparison = compare_legacy(case, returned, actual_output)
        pending.update(validated=True, returned_u64=returned, environment_check=environment_check,
            oracle_products=expected["products"], oracle_additions=expected["additions"],
            reference_scope="reference arithmetic counts, not native hardware instruction observations")
        return returned, comparison
    finally:
        if buffers is not None:
            try:
                buffers.close()
            except BaseException:
                pending["mmap_cleanup_failure"] = traceback.format_exc()
                raise
            finally:
                pending["all_mmaps_closed"] = buffers.closed
                pending["mmap_count"] = len(buffers.allocations)
                pending["closed_mmap_count"] = sum(int(a.closed) for a in buffers.allocations)
        closure = dict(pending)
        closures.write(json.dumps(closure, sort_keys=True, allow_nan=False) + "\n")
        closures.flush()
        os.fsync(closures.fileno())


def main():
    args = arguments()
    require(args.build is not None, "Explicit completed owned build artifact")
    plan = read_json(args.plan)
    output = new_output(args.output, plan)
    build = Path(args.build).resolve()
    require(not output.is_relative_to(build) and not build.is_relative_to(output), "Independent immutable build and worker output")
    record = dict(schema="hepta.ordered-f64-actor.worker.v1", publication=args.publication,
        source_freeze_sha256=args.freeze_sha256, automatic_retry=False, passed=False, exit_code=1,
        model_calls=0, generator_calls=0, optimizer_updates=0, validation_or_test_inputs_read=False)
    state = dict(capture_intents=0, capture_returns=0, actor_calls_observed=0,
                 validated_cases=0, pending=None, mmap_created=0, mmap_closed=0)
    record["state"] = state
    save(output / "START.json", record)
    started = time.monotonic_ns()
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (PLAN["native_worker_cpu_seconds"], PLAN["native_worker_cpu_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
        plan, frozen, before = verify(args)
        record["identity_before"] = before
        kernel, kid, helper, hid, build_before = build_gate(build, args)
        record["build_gate_before"] = build_before
        profile_paths = {s: plan["profiles"][str(s)] for s in SEEDS}
        retained, old_gate = retained_cases(plan["retained"], profile_paths)
        record["retained_gate"] = old_gate
        fixtures = list(micro_cases())
        require(len(fixtures) == 58 and len({c["name"] for c in fixtures}) == 58 and len(retained) == 300,
                "Exactly the frozen finite case inventory")
        parameters = {}
        for seed in SEEDS:
            unique = {case["parameters"] for case in retained if case["seed"] == seed}
            require(len(unique) == 1, "One unchanged raw parameter wire per fixed profile")
            raw = unique.pop()
            parameters[str(seed)] = save(output / f"parameters_{seed}.bin", raw, raw=True)
        record["parameter_wires"] = parameters
        require("numpy" not in sys.modules and "torch" not in sys.modules, "No model/NumPy import")
        capsule = Capture(kernel, kid, helper, hid)
        record["loaded_runtime_before"] = loaded_runtime(plan, frozen)
        sequence = [(case, environment, "micro") for environment in ENVIRONMENTS for case in fixtures]
        sequence += [(case, ENVIRONMENTS[0], "retained") for case in retained]
        require(len(sequence) == 532, "No extra component calls are permitted")
        micro_status = {environment[0]: Counter() for environment in ENVIRONMENTS}
        retained_status, groups = Counter(), Counter()
        comparison_counts = Counter()
        with ExitStack() as stack:
            raw = stack.enter_context((output / "records.jsonl.gz").open("xb"))
            compressed = stack.enter_context(gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0, compresslevel=1))
            closures = stack.enter_context((output / "closures.jsonl").open("x", encoding="utf-8"))
            comparisons = stack.enter_context((output / "comparisons.jsonl").open("x", encoding="utf-8"))
            journal = Journal(raw, compressed)
            for ordinal, (case, environment, scope) in enumerate(sequence):
                returned, comparison = invoke(case, environment, scope, ordinal, capsule, journal, closures, state)
                pending = state["pending"]
                require(pending["validated"] and pending["all_mmaps_closed"]
                        and pending["mmap_count"] == pending["closed_mmap_count"], "Successful case also closed every mapping")
                state["mmap_created"] += pending["mmap_count"]
                state["mmap_closed"] += pending["closed_mmap_count"]
                state["validated_cases"] += 1
                state["pending"] = None
                groups[scope + "/" + case["group"]] += 1
                if scope == "micro":
                    micro_status[environment[0]][returned] += 1
                else:
                    retained_status[returned] += 1
                    comparisons.write(json.dumps(comparison, sort_keys=True, allow_nan=False) + "\n")
                    comparisons.flush(); os.fsync(comparisons.fileno())
                    comparison_counts["retained_cases"] += 1
                    comparison_counts["legacy_f64_logits_available"] += int(comparison["legacy_f64_logits_available"])
                    comparison_counts["legacy_action_comparisons"] += int(comparison["action_comparison_available"])
                    if comparison["action_comparison_available"]:
                        for name in ("action_diff_vs_original_softmax", "action_diff_vs_saved_logit_argmax",
                                     "saved_softmax_vs_logit_argmax"):
                            comparison_counts[name] += int(comparison[name])
                        comparison_counts["different_logit_bits"] += int(not comparison["logits_bitwise_equal"])
            record["record_rows"] = journal.rows
        with (output / "records.jsonl.gz").open("rb") as finalized:
            os.fsync(finalized.fileno())
        require(all(dict(counter) == MICRO_STATUS_PER_ENV for counter in micro_status.values()),
                "All four complete predeclared micro status tables")
        require(state["capture_intents"] == state["capture_returns"] == state["actor_calls_observed"] ==
                state["validated_cases"] == 532 and record["record_rows"] == 1064
                and state["mmap_created"] == state["mmap_closed"], "Exact actual call/record/ownership counts")
        require(comparison_counts["retained_cases"] == 300
                and comparison_counts["legacy_f64_logits_available"] == 60, "All old available references kept")
        record.update(micro_status={key: {str(k): v for k, v in value.items()} for key, value in micro_status.items()},
            retained_status={str(k): v for k, v in retained_status.items()}, groups=dict(groups),
            comparison_counts=dict(comparison_counts),
            legacy_equivalence_required=False, no_new_fallback_or_generator_execution=True)
        record["build_gate_after"] = build_gate(build, args)[-1]
        record["loaded_runtime_after"] = loaded_runtime(plan, frozen)
        _, _, record["identity_after"] = verify(args)
        require(record["identity_after"] == before and record["build_gate_after"] == build_before
                and record["loaded_runtime_after"] == record["loaded_runtime_before"]
                and "numpy" not in sys.modules and "torch" not in sys.modules,
                "Fixed sources, old evidence, profiles, both libraries and host remained unchanged")
        record.update(passed=True, exit_code=0)
    except BaseException:
        record["first_failure"] = traceback.format_exc()
        save(output / "FIRST_FAILURE.json", dict(failure=record["first_failure"], state=state))
    record["elapsed_ns"] = time.monotonic_ns() - started
    save(output / "RESULT.json", record)
    seal(output, record["passed"])
    print(json.dumps({"passed": record["passed"], "exit_code": record["exit_code"],
                      "actual_observed_actor_calls": state["actor_calls_observed"]}), flush=True)
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())

