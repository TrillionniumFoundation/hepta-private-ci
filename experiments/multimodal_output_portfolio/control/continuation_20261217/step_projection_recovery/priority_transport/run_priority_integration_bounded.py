"""One bounded synthetic integration gate; no scientific preparation or model calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

PINS = {
    "priority_common.py": (10494, "5d4a74a429bb453e4d863d6569c9cf762e70c3962c2e574e60fc08375ce01b4e"),
    "priority_writer.py": (13175, "d0486a1e847da35e97f0100418b4df15e06ccd8d45a2d6b7c873432c1d08d46a"),
    "provider_export_mirror.py": (9889, "222a86b7b484dc2e65304ba04f15893f759e19392c9cf10889e849b421c7f185"),
    "priority_phase.py": (5614, "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71"),
    "cloud_priority_wrapper_template.py": (11672, "dfeb21502554de2239d016250cd079e6c14a54e42e003588877e3d16bcdcbf03"),
    "verify_priority_integration.py": (17600, "c38373649a844dc661504fa692b81c63db67aa06cbaf6b96b91bcd2c41c62dc6"),
}
GROUPS = tuple(f"I{i}" for i in range(1, 6))
MEMORY, CPU, WALL, CLEANUP = 268435456, (5, 6), 10, 2


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inputs(root):
    content, identities = {}, {}
    for name, (size, sha) in PINS.items():
        with (root/name).open("rb") as stream:
            raw = stream.read(size+1)
        if identity(raw) != {"bytes": size, "sha256": sha}:
            raise RuntimeError("frozen source mismatch: " + name)
        content[name], identities[name] = raw, identity(raw)
    return content, identities


def group_exists(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False


def kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def child(cpu, stage, out):
    if sys.flags.optimize or not sys.flags.isolated:
        raise RuntimeError("isolated nonoptimized child required")
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, CPU)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    observed = {"pid": os.getpid(), "optimize": sys.flags.optimize, "isolated": sys.flags.isolated,
                "cpu_affinity": sorted(os.sched_getaffinity(0)),
                "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
                "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU))}
    (out/"child_limits.json").write_text(json.dumps(observed, indent=2)+"\n")
    argv = [sys.executable, "-I", "-B", str(stage/"verify_priority_integration.py"),
            "--output", str(out/"verification.json")]
    os.execv(sys.executable, argv)


def validate(result):
    groups = result.get("groups", [])
    if (result.get("schema") != "hepta-priority-integration-synthetic-v1"
            or result.get("passed") is not True or type(groups) is not list
            or tuple(g.get("group") for g in groups) != GROUPS
            or any(g.get("passed") is not True for g in groups)):
        raise RuntimeError("incomplete declared integration cohort")
    expected = {k: {"bytes": size, "sha256": digest} for k, (size, digest) in PINS.items()
                if k != "verify_priority_integration.py"}
    if result.get("source_before") != expected or result.get("source_after") != expected:
        raise RuntimeError("integration input sources changed")
    if groups[0].get("work_files") != 30 or groups[0].get("changed_copies") != 1:
        raise RuntimeError("mirror positive control incomplete")
    if groups[1].get("old_work_bytes_retained") is not True:
        raise RuntimeError("atomic replacement failure missing")
    modes = ["success", "input_changed", "prepare_throw", "prepare_alive", "science_alive",
             "mirror_latched", "after_emit_deadline"]
    if [row.get("mode") for row in groups[2].get("cases", [])] != modes:
        raise RuntimeError("wrapper failure cases changed")
    if [row.get("exit_code") for row in groups[2]["cases"]] != [0, 1, 1, 1, 1, 1, 1]:
        raise RuntimeError("wrapper accepted synthetic failure")
    if (groups[3].get("real_short_stdlib_children") != 3
            or [row.get("mode") for row in groups[3].get("cases", [])] !=
            ["success", "stdout_overflow", "stderr_overflow"]):
        raise RuntimeError("real short logging children differ")
    if [row.get("mode") for row in groups[4].get("cases", [])] != [
            "leader_left_group", "cleanup_overrun", "late_hash"]:
        raise RuntimeError("simulated process/deadline edges missing")
    if any(row.get("real_process_created") is not False for row in groups[4]["cases"]):
        raise RuntimeError("simulated process unexpectedly launched")
    if any(type(result.get(k)) is not int or result[k] != 0 for k in
           ("scientific_runs", "provider_calls", "original_scientific_inputs_prepared")):
        raise RuntimeError("unexpected scientific/provider scope")
    if result.get("real_short_stdlib_children") != 3 or result.get("temporary_fixture_trees_retained") is not False:
        raise RuntimeError("execution or retention declaration differs")
    return {"groups": 5, "wrapper_stub_cases": 7, "short_stdlib_children": 3,
            "simulated_phase_edges": 3, "declared_work_files": 30}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if sys.flags.optimize or not sys.flags.isolated or sys.version_info[:3] != (3, 12, 16):
        raise RuntimeError("run once with Python 3.12.16 -I -B and optimization zero")
    started = time.monotonic()
    original, before = inputs(args.source_root)
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    stage = args.out/"source_snapshot"
    stage.mkdir(mode=0o700)
    for name, raw in original.items():
        destination = stage/name
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(raw)
    _, staged_before = inputs(stage)
    runner_raw = Path(__file__).read_bytes()
    runner_copy = args.out/"runner_snapshot.py"
    runner_copy.write_bytes(runner_raw)
    cpu = min(os.sched_getaffinity(0))
    argv = [sys.executable, "-I", "-B", str(runner_copy), "_child", str(cpu), str(stage.resolve()), str(args.out.resolve())]
    receipt = {"schema": "hepta.priority-integration-bounded-gate.v1", "passed": False,
               "source_before": before, "runner": identity(runner_raw), "argv": argv,
               "limits": {"child_cpu_affinity": [cpu], "address_space_bytes": MEMORY, "cpu_seconds": list(CPU),
                          "whole_gate_wall_seconds": WALL, "child_wall_is_remaining_phase_budget": True,
                          "cleanup_only_seconds": CLEANUP},
               "model_calls": 0, "scientific_runs": 0, "short_stdlib_children_expected": 3,
                "training_updates": 0, "automatic_retries": 0}
    process, expired, unexpected = None, False, False
    cleanup_started, cleanup_until = None, None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        runner_snapshot_before = runner_copy.read_bytes()
        if runner_snapshot_before != runner_raw:
            raise RuntimeError("runner snapshot differs before execution")
        receipt["runner_snapshot_before"] = identity(runner_snapshot_before)
        if time.monotonic() >= started+WALL:
            expired = True
            raise TimeoutError("gate deadline expired before child launch")
        with (args.out/"stdout.txt").open("xb") as stdout, (args.out/"stderr.txt").open("xb") as stderr:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                process.wait(timeout=max(0, started+WALL-time.monotonic()))
            except subprocess.TimeoutExpired:
                expired = True
            unexpected = process.poll() is not None and group_exists(process.pid)
            if expired or group_exists(process.pid):
                cleanup_started = time.monotonic()
                cleanup_until = cleanup_started+CLEANUP
                kill_group(process.pid)
            while cleanup_until is not None and (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                time.sleep(max(0.0, min(0.01, cleanup_until-time.monotonic())))
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid),
                           unexpected_group_after_leader=unexpected)
        result = json.loads((args.out/"verification.json").read_bytes())
        receipt["actual_cohort"] = validate(result)
        observed = json.loads((args.out/"child_limits.json").read_bytes())
        if observed != {"pid": process.pid, "optimize": 0, "isolated": 1, "cpu_affinity": [cpu],
                        "address_space": [MEMORY, MEMORY], "cpu_seconds": list(CPU)}:
            raise RuntimeError("observed child limits differ")
        receipt["observed_limits"] = observed
        if (args.out/"stderr.txt").stat().st_size:
            raise RuntimeError("unexpected child stderr")
        receipt["passed"] = receipt["exit_code"] == 0 and receipt["group_absent"] and not unexpected
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        if process is not None:
            if process.poll() is None or group_exists(process.pid):
                if cleanup_until is None:
                    cleanup_started = time.monotonic()
                    cleanup_until = cleanup_started+CLEANUP
                kill_group(process.pid)
            while cleanup_until is not None and (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                time.sleep(max(0.0, min(0.01, cleanup_until-time.monotonic())))
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid))
    finally:
        cleanup_observed = time.monotonic()
        receipt["cleanup_elapsed_seconds"] = 0 if cleanup_started is None else cleanup_observed-cleanup_started
        receipt["cleanup_deadline_exceeded"] = cleanup_until is not None and cleanup_observed > cleanup_until
        if receipt["cleanup_deadline_exceeded"]:
            receipt["passed"] = False
        try:
            _, receipt["source_after"] = inputs(args.source_root)
            _, receipt["staged_after"] = inputs(stage)
            runner_snapshot_after = runner_copy.read_bytes()
            receipt["runner_snapshot_after"] = identity(runner_snapshot_after)
            if (receipt["source_after"] != before or receipt["staged_after"] != staged_before
                    or Path(__file__).read_bytes() != runner_raw or runner_snapshot_after != runner_raw):
                raise RuntimeError("sources changed")
        except Exception as error:
            receipt.update(passed=False, final_identity_error=str(error))
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["artifacts"] = {name: identity((args.out/name).read_bytes()) for name in
            ("stdout.txt", "stderr.txt", "verification.json", "child_limits.json") if (args.out/name).is_file()}
        receipt["elapsed_wall_seconds"] = time.monotonic()-started
        receipt["wall_exceeded_at_final_observation"] = receipt["elapsed_wall_seconds"] > WALL
        receipt["timed_out"] = expired or receipt["wall_exceeded_at_final_observation"]
        receipt["passed"] = receipt["passed"] and not receipt["timed_out"]
        receipt["cpu_user_seconds"] = usage_after.ru_utime-usage_before.ru_utime
        receipt["cpu_system_seconds"] = usage_after.ru_stime-usage_before.ru_stime
        receipt["max_child_rss_kib"] = usage_after.ru_maxrss
        receipt["elapsed_observation_scope"] = "before initial receipt write; success also requires post-write wall check and process exit zero"
        receipt_path = args.out/"receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2)+"\n")
        final_elapsed = time.monotonic()-started
        if final_elapsed > WALL:
            receipt.update(passed=False, timed_out=True, wall_exceeded_at_final_observation=True,
                           elapsed_wall_seconds=final_elapsed,
                           elapsed_observation_scope="after initial receipt write; failure-only rewrite follows")
            receipt_path.write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps({"passed": receipt["passed"], "actual_cohort": receipt.get("actual_cohort"),
                      "wall_seconds": final_elapsed, "model_calls": 0, "scientific_runs": 0}))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit(main())

