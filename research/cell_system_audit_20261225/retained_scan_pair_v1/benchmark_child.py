"""Predeclared 3 x 1024 stable-prefix paired scans in a fresh child process."""
import argparse
import hashlib
import json
import os
import pathlib
import sys
import time
import traceback

REPLICATES = 3
STEPS = 1024
CHECKPOINTS = (16, 64, 256, 1024)
MANIFEST_SHA = "989ee64712568f96c5261d20689550476c70310a4df4b5a2893d9c752bc66e73"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def put(path, raw):
    with path.open("xb") as stream:
        require(stream.write(raw) == len(raw), "complete create-only write")
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def event(stream, value):
    raw = encoded(value)
    require(stream.write(raw) == len(raw), "complete unbuffered evidence row")


def gate(deadline):
    require(time.monotonic_ns() < deadline, "original shared work deadline")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--deadline-monotonic-ns", type=int, required=True)
    args = parser.parse_args()
    began, cpu_began = time.monotonic_ns(), time.process_time_ns()
    deadline = args.deadline_monotonic_ns
    require(0 < deadline - began <= 180 * 10**9, "finite inherited work budget")
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "fresh -I -S -B child")
    bundle, output = pathlib.Path(args.bundle), pathlib.Path(args.output)
    require(bundle.is_absolute() and output.is_absolute() and not output.exists()
            and output.parent.is_dir(), "fresh absolute paired output")
    output.mkdir(mode=0o700)
    completed_files = completed_scans = completed_pairs = 0
    active_scan = None
    checkpoints = []
    totals = {name: {"wall_ns": 0, "process_cpu_ns": 0, "scans": 0, "errors": 0}
              for name in ("original", "candidate")}
    put(output / "BEGIN.json", encoded({"schema": "hepta.retained-pair.begin.v1", "replicates": REPLICATES,
        "steps_per_replicate": STEPS, "payload_bytes": 32, "maximum_scans": 2 * REPLICATES * STEPS,
        "deadline_monotonic_ns": deadline, "process_pid": os.getpid(), "parent_pid": os.getppid(),
        "order_rule": "original first iff (replicate + step - 1) is even", "automatic_retries": 0}))
    try:
        sys.path.insert(0, str(bundle / "qualification"))
        import retained_stat_fixture as support
        require(pathlib.Path(support.__file__).absolute() == bundle / "qualification/retained_stat_fixture.py",
                "exact frozen helper module")
        manifest, files = support.source_guard(MANIFEST_SHA)
        original, candidate = support.load_modules(files)
        modules = {"original": original, "candidate": candidate}
        source_pins = {entry["path"]: entry for entry in manifest["files"]}
        put(output / "SOURCE_IDENTITIES.json", encoded({"source_manifest_sha256": MANIFEST_SHA,
            "source_files": manifest["files"], "python_version": sys.version,
            "fixture_probe_called": False, "snapshot_or_runtime_owner_calls": 0}))
        with (output / "SCAN_TRACE.jsonl").open("xb", buffering=0) as trace, (
                output / "FILE_PINS.jsonl").open("xb", buffering=0) as pins:
            try:
                for replicate in range(REPLICATES):
                    gate(deadline)
                    data = output / f"replicate.{replicate}" / "data"
                    data.mkdir(parents=True)
                    subtotal = {name: {"wall_ns": 0, "process_cpu_ns": 0} for name in modules}
                    for step in range(1, STEPS + 1):
                        gate(deadline)
                        raw = step.to_bytes(8, "big") * 4
                        payload = data / f"leaf.{step:04d}.bin"
                        selected = put(payload, raw)
                        actual = support.read_source(payload, 32, selected["sha256"])
                        require(actual == raw, "actual post-fsync payload readback")
                        completed_files += 1
                        event(pins, {"replicate": replicate, "step": step, **selected})
                        order = ("original", "candidate") if (replicate + step - 1) % 2 == 0 else (
                            "candidate", "original")
                        results = {}
                        for position, name in enumerate(order):
                            gate(deadline)
                            active_scan = {"replicate": replicate, "step": step, "implementation": name,
                                           "order_position": position, "attempt": 1}
                            event(trace, {"kind": "SCAN_BEGIN", **active_scan,
                                  "source_sha256": source_pins[name + "/runtime_measure.py"]["sha256"],
                                  "expected_logical_bytes": 32 * step})
                            wall_start, cpu_start = time.monotonic_ns(), time.process_time_ns()
                            try:
                                observed = modules[name].retained(data)
                            except BaseException:
                                cpu_end, wall_end = time.process_time_ns(), time.monotonic_ns()
                                active_scan["terminal_status"] = "ERROR"
                                active_scan["error"] = traceback.format_exc()
                                totals[name]["wall_ns"] += wall_end - wall_start
                                totals[name]["process_cpu_ns"] += cpu_end - cpu_start
                                totals[name]["scans"] += 1
                                totals[name]["errors"] += 1
                                event(trace, {"kind": "SCAN_END", **active_scan, "status": "ERROR",
                                      "wall_started_ns": wall_start, "wall_finished_ns": wall_end,
                                      "cpu_started_ns": cpu_start, "cpu_finished_ns": cpu_end,
                                      "wall_ns": wall_end - wall_start, "process_cpu_ns": cpu_end - cpu_start,
                                      "logical_bytes": None})
                                raise
                            cpu_end, wall_end = time.process_time_ns(), time.monotonic_ns()
                            active_scan["terminal_status"] = "RETURNED"
                            observation = {"kind": "SCAN_END", **active_scan, "status": "RETURNED",
                                           "wall_started_ns": wall_start, "wall_finished_ns": wall_end,
                                           "cpu_started_ns": cpu_start, "cpu_finished_ns": cpu_end,
                                           "wall_ns": wall_end - wall_start, "process_cpu_ns": cpu_end - cpu_start,
                                           "logical_bytes": observed}
                            completed_scans += 1
                            for metric in ("wall_ns", "process_cpu_ns"):
                                totals[name][metric] += observation[metric]
                                subtotal[name][metric] += observation[metric]
                            totals[name]["scans"] += 1
                            event(trace, observation)
                            results[name] = observed
                            active_scan = None
                            require(observed == 32 * step, "same exact generated logical bytes at every scan")
                        require(results["original"] == results["candidate"], "each predeclared stable-prefix pair agrees")
                        completed_pairs += 1
                        event(trace, {"kind": "PAIR_COMPLETE", "replicate": replicate, "step": step,
                                      "order": list(order), "logical_bytes": 32 * step})
                        if step in CHECKPOINTS:
                            checkpoint = {"replicate": replicate, "step": step, "logical_bytes": 32 * step,
                                          "cumulative_cost_in_replicate": json.loads(json.dumps(subtotal))}
                            checkpoints.append(checkpoint)
                            event(trace, {"kind": "CHECKPOINT", **checkpoint})
                        if step % 64 == 0:
                            os.fsync(trace.fileno())
                            os.fsync(pins.fileno())
            finally:
                os.fsync(trace.fileno())
                os.fsync(pins.fileno())
        require((completed_files, completed_scans, completed_pairs) == (3072, 6144, 3072), "entire fixed roster")
        support.source_guard(MANIFEST_SHA)
        put(output / "CHECKPOINTS.json", encoded(checkpoints))
        gate(deadline)
        ended, cpu_ended = time.monotonic_ns(), time.process_time_ns()
        result = {"schema": "hepta.retained-pair.result.v1", "status": "PAIRED_METADATA_MEASUREMENT_ONLY",
                  "source_manifest_sha256": MANIFEST_SHA, "completed_files": completed_files,
                  "completed_scans": completed_scans, "completed_pairs": completed_pairs,
                  "all_predeclared_pairs_equal": True, "totals": totals, "checkpoints": checkpoints,
                  "process_pid": os.getpid(), "parent_pid": os.getppid(),
                  "whole_child_observed_wall_ns": ended - began, "child_process_cpu_ns": cpu_ended - cpu_began,
                  "whole_cgroup_cpu_ns": None, "physical_write_bytes": None, "rss_bytes": None,
                  "scan_probes_or_monkeypatches": False, "readback_and_journal_work_outside_scan_samples": True,
                  "process_crash_prefix_retained": True, "power_loss_durability_between_fsync_boundaries_claimed": False,
                  "automatic_retries": 0, "reader_native_model_calls": 0, "formal_payload_reads": 0,
                  "actual_runtime_owner_qualified": False, "formal_1200s_budget_qualification_established": False,
                  "startup_final_result_write_and_exit_require_original_external_receipts": True}
        selected = put(output / "RESULT.json", encoded(result))
        print(json.dumps(selected, sort_keys=True))
        return 0
    except BaseException:
        put(output / "FAILURE.json", encoded({"schema": "hepta.retained-pair.failure.v1",
            "error": traceback.format_exc(), "completed_files": completed_files, "completed_scans": completed_scans,
            "completed_pairs": completed_pairs, "active_scan": active_scan, "recorded_scan_totals": totals,
            "recorded_scan_totals_include_observed_error_cost": True,
            "observed_wall_ns_before_failure_record": time.monotonic_ns() - began,
            "process_cpu_ns_before_failure_record": time.process_time_ns() - cpu_began,
            "whole_cgroup_cpu_ns": None, "physical_write_bytes": None, "automatic_retries": 0,
            "unknown_or_unreturned_scan_cost_is_not_zero": True, "no_failed_pair_removed": True}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
