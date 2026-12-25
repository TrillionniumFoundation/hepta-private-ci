"""One fresh worker: 32 warmups and all 3823 recorded batch-one requests."""
import time
ENTRY_NS = time.perf_counter_ns()
import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import traceback

from common import (CONFIGS, COUNT, HERE, PARENT, PLAN, SEEDS, WARMUP, finish,
    frozen_generator, identity, moments, read_inputs, read_plan, require, write_json)
sys.path.insert(0, str(PARENT))
import numpy as np
from controller import Controller
from environment import snapshot
from identity import verify
from native_loader import NativeActor, QualifiedProfile
from path import run_path
from timing_driver import qualification_gate
IMPORTS_DONE_NS = time.perf_counter_ns()


def run(args, output, record):
    plan = read_plan(args.plan)
    phases = dict(module_entry_through_imports_ns=IMPORTS_DONE_NS - ENTRY_NS)
    started = time.perf_counter_ns()
    before = verify(plan, args.freeze_sha256, "full")
    gate = qualification_gate(args)
    phases["source_and_qualification_checks_ns"] = time.perf_counter_ns() - started
    record["identity_before"], record["qualification_gate"] = before, gate
    started = time.perf_counter_ns()
    record["environment_before"] = snapshot()
    phases["environment_observation_ns"] = time.perf_counter_ns() - started
    started = time.perf_counter_ns()
    data = read_inputs(Path(plan["assets"]) / "inputs.npz")
    generator, decoded = frozen_generator(Path(plan["assets"]) / f"seed_{args.seed}_joint.npz")
    record["decoded_checkpoint_arrays"] = decoded
    record["decoded_checkpoint_scope"] = "All joint.npz arrays, including unused original actor layers"
    qualified, native, controller = None, None, None
    if args.config != "static_T":
        qualified = QualifiedProfile(plan["audit_root"], plan["audit_terminal"], args.seed)
        native = NativeActor(qualified) if args.config == "guarded_HIA_fused" else None
        controller = Controller(args.config, qualified.profile, native)
        record["profile_binding"] = qualified.binding
    phases["input_model_and_backend_setup_ns"] = time.perf_counter_ns() - started
    require(shutil.disk_usage(output).free >= 512 << 20, "512 MiB worker output reserve before any path")
    wall, cpu, macs = [], [], []
    routes, modes, calls, subtimes = Counter(), Counter(), Counter(), Counter()
    memory_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    first_request = None
    for phase, count in (("warmup", WARMUP), ("formal", COUNT)):
        loop_started = time.perf_counter_ns()
        phase_wall, phase_cpu = [], []
        with (output / (phase + ".jsonl.gz")).open("xb") as raw:
            with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0, compresslevel=1) as stream:
                def emit(value):
                    stream.write((json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode())
                    stream.flush()
                    raw.flush()
                    record["trace_rows"] += 1
                for index in range(count):
                    if index % 128 == 0:
                        require(shutil.disk_usage(output).free >= 512 << 20, "Worker reserve exhausted; stop without retry")
                    sample_id = int(data["id"][index])
                    emit(dict(kind="attempt", phase=phase, index=index, input_id=sample_id, seed=args.seed, config=args.config))
                    record["attempted_paths"] += 1
                    wall_started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
                    result, image = run_path(generator, data["x"][index:index + 1], controller,
                                             args.config, args.seed, sample_id)
                    cpu_ns, wall_ns = time.process_time_ns() - cpu_started, time.perf_counter_ns() - wall_started
                    record["returned_paths"] += 1
                    emit(dict(kind="return", phase=phase, index=index, input_id=sample_id,
                              wall_ns=wall_ns, cpu_ns=cpu_ns, record=result))
                    require(image.astype("<f8", copy=False).tobytes().hex() == result["image_f64_le_hex"],
                            "Returned full image matches the recorded payload")
                    phase_wall.append(wall_ns)
                    phase_cpu.append(cpu_ns)
                    record[phase + "_paths"] += 1
                    if phase == "warmup" and index == 0:
                        first_request = dict(wall_ns=wall_ns, cpu_ns=cpu_ns, input_id=sample_id,
                            macs=result["macs"], route=result["route"], counted_in_32_warmups=True)
                    if phase == "formal":
                        wall.append(wall_ns)
                        cpu.append(cpu_ns)
                        macs.append(result["macs"])
                        routes[result["route"]] += 1
                        calls["generator_linear_calls"] += len(result["linear_calls"])
                        for decision in result["decisions"]:
                            modes[decision["mode"]] += 1
                            calls["actor_decisions"] += 1
                            calls["integer_dot_calls"] += decision["integer_dot_calls"]
                            calls["f64_dot_calls"] += decision["f64_dot_calls"]
                            calls["native_calls"] += decision["implementation"]["native_calls"]
                            for name in ("backend_wall_ns", "fallback_wall_ns"):
                                subtimes[name] += decision["implementation"][name]
            raw.flush()
            os.fsync(raw.fileno())
        phases[phase + "_loop_including_record_io_ns"] = time.perf_counter_ns() - loop_started
        record[phase + "_window_wall_ns"], record[phase + "_window_cpu_ns"] = moments(phase_wall), moments(phase_cpu)
    require(record["warmup_paths"] == WARMUP and record["formal_paths"] == COUNT
            and record["attempted_paths"] == record["returned_paths"] == WARMUP + COUNT
            and record["trace_rows"] == 2 * (WARMUP + COUNT), "Exact warmup/formal path and trace inventory")
    started = time.perf_counter_ns()
    after = verify(plan, args.freeze_sha256, "full")
    require(after == before and qualification_gate(args) == gate, "Inputs or completed qualification changed")
    if qualified is not None:
        qualified.unchanged()
    record["identity_after"] = after
    record["environment_after"] = snapshot()
    phases["postflight_identity_and_environment_ns"] = time.perf_counter_ns() - started
    record.update(first_request=first_request, actual_formal_macs=sum(macs), max_formal_macs=max(macs),
        natural_routes=dict(routes), natural_decision_modes=dict(modes), actual_formal_calls=dict(calls),
        nested_components_ns=dict(subtimes), phases_ns=phases,
        maxrss_before_first_path_kib=memory_before,
        maxrss_after_paths_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        path_window="Recorded checked path including input promotion, RNG, generator, features, actor/FFI/fallback, hex/dicts/checks",
        disk_export_inside_path_window=False, scoring_inside_path_window=False,
        oracle_inside_path_window=False, uninstrumented_production_latency_claimed=False,
        nested_times_are_parts_of_path_window=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "freeze-sha256", "publication", "qualification", "qualification-manifest-sha256",
                 "qualification-terminal", "qualification-terminal-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--seed", type=int, choices=SEEDS, required=True)
    parser.add_argument("--round", type=int, choices=range(PLAN["rounds"]), required=True)
    parser.add_argument("--config", choices=CONFIGS, required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    started, cpu_start, code = time.monotonic(), time.process_time(), 1
    record = dict(schema="hepta.raw96.wholepath.worker.v1", seed=args.seed, config=args.config, round=args.round,
        source_freeze_sha256=args.freeze_sha256, source_publication=args.publication, command=sys.argv,
        attempted_paths=0, returned_paths=0, warmup_paths=0, formal_paths=0, trace_rows=0,
        automatic_retry=False, parameter_updates=0, targets_read=False, all_round_payloads_retained=True)
    write_json(output / "START.json", record)
    try:
        run(args, output, record)
        code = 0
    except BaseException as error:
        record.update(failure=traceback.format_exc(), partial_path=getattr(error, "partial", None))
        print(record["failure"], file=sys.stderr, flush=True)
    if code:
        try:
            plan = read_plan(args.plan)
            record["failure_identity_after"] = verify(plan, args.freeze_sha256, "full")
            record["failure_qualification_gate_after"] = qualification_gate(args)
            record["failure_environment_after"] = snapshot()
            require(record.get("identity_before") == record["failure_identity_after"]
                    and record.get("qualification_gate") == record["failure_qualification_gate_after"],
                    "Failed worker still requires its before/after identities")
        except BaseException:
            record["postflight_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - started,
                  process_cpu_seconds=time.process_time() - cpu_start,
                  process_scope_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    finish(output, record)
    print(json.dumps({key: record[key] for key in ("passed", "exit_code", "seed", "config", "round", "formal_paths")}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
