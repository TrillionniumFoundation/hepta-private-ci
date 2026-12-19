"""One bounded read of the pinned original Euler ZIP, without executing archived code."""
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
    "reader.py": (21804, "49f12783dcbe93119b3489874a388b38e48122cbda2d4cee23a5f1ba84d090c6"),
    "original.zip": (206543, "cbfa2fd58df16ea93abff7a68022f37e1d76f580655ed97e6ea4b7f5be0faad8"),
}
MEMORY, CPU, WALL, CLEANUP, NICE = 256*1024**2, (5, 6), 10, 2, 15


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inputs(paths):
    content, hashes = {}, {}
    for name, (size, sha) in PINS.items():
        with paths[name].open("rb") as stream:
            raw = stream.read(size+1)
        if identity(raw) != {"bytes": size, "sha256": sha}:
            raise ValueError("fixed input mismatch: " + name)
        content[name], hashes[name] = raw, identity(raw)
    return content, hashes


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
    os.setpriority(os.PRIO_PROCESS, 0, NICE)
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, CPU)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    limits = {"pid": os.getpid(), "optimize": sys.flags.optimize, "isolated": sys.flags.isolated,
              "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
              "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
              "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
              "core_bytes": list(resource.getrlimit(resource.RLIMIT_CORE))}
    (out/"child_limits.json").write_text(json.dumps(limits, indent=2)+"\n")
    os.execv(sys.executable, [sys.executable, "-I", "-B", str(stage/"reader.py"),
              "--zip", str(stage/"original.zip"), "--output", str(out/"review")])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reader", type=Path, required=True)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if sys.version_info[:3] != (3, 12, 16) or sys.flags.optimize or not sys.flags.isolated:
        raise RuntimeError("requires Python 3.12.16 -I -B with optimization zero")
    started = time.monotonic()
    out = args.output
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    stage = out/"source_snapshot"
    stage.mkdir(mode=0o700)
    paths = {"reader.py": args.reader.resolve(), "original.zip": args.zip.resolve()}
    receipt = {"schema": "hepta.euler-original-artifact-reader-bounded.v1", "passed": False,
               "run_id": 50100629981, "artifact_id": 17140596911, "run_attempt": 1,
               "head": "ccb16d202710bc5c0472ba4ca3afd6782049a9f6",
               "python": sys.version, "automatic_retries": 0,
               "limits": {"child_address_space_bytes": MEMORY, "child_cpu_seconds": list(CPU),
                          "child_affinity_count": 1, "nice": NICE, "whole_phase_wall_seconds": WALL,
                          "cleanup_only_seconds": CLEANUP},
               "archived_source_execution": False, "torch_imported": False,
               "model_calls": 0, "new_engineering_gate_execution": False}
    (out/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
    process, expired, unexpected, cleanup_until = None, False, False, None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    before, staged_before, runner_raw = None, None, None
    try:
        original, before = inputs(paths)
        receipt["inputs_before"] = before
        for name, raw in original.items():
            with (stage/name).open("xb") as stream:
                stream.write(raw)
        _, staged_before = inputs({name: stage/name for name in PINS})
        runner_raw = Path(__file__).read_bytes()
        with (out/"runner_snapshot.py").open("xb") as stream:
            stream.write(runner_raw)
        receipt["runner"] = identity(runner_raw)
        cpu = min(os.sched_getaffinity(0))
        argv = [sys.executable, "-I", "-B", str((out/"runner_snapshot.py").resolve()),
                "_child", str(cpu), str(stage.resolve()), str(out.resolve())]
        receipt["argv"] = argv
        if time.monotonic() >= started+WALL:
            expired = True
            raise TimeoutError("deadline expired before child launch")
        with (out/"stdout.txt").open("xb") as stdout, (out/"stderr.txt").open("xb") as stderr:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout,
                                       stderr=stderr, start_new_session=True)
            receipt["pid"] = process.pid
            (out/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
            try:
                process.wait(timeout=max(0, started+WALL-time.monotonic()))
            except subprocess.TimeoutExpired:
                expired = True
            unexpected = process.poll() is not None and group_exists(process.pid)
            if expired or group_exists(process.pid):
                kill_group(process.pid)
            cleanup_until = time.monotonic()+CLEANUP
            while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                time.sleep(.01)
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid),
                           unexpected_group_after_leader=unexpected)
        result_path = out/"review/independent_review.json"
        result_raw = result_path.read_bytes()
        result = json.loads(result_raw)
        if (result.get("status") != "passed" or result.get("actual_uploaded_zip_verified") is not True
                or result.get("run_id") != 50100629981 or result.get("artifact_id") != 17140596911
                or result.get("attempt") != 1 or result.get("source_count") != 18
                or result.get("reran_engineering_gate") is not False
                or result.get("executed_archived_source") is not False):
            raise RuntimeError("original artifact byte review did not pass")
        receipt["review"] = identity(result_raw)
        observed = json.loads((out/"child_limits.json").read_bytes())
        if observed != {"pid": process.pid, "optimize": 0, "isolated": 1, "affinity": [cpu], "nice": NICE,
                        "address_space": [MEMORY, MEMORY], "cpu_seconds": list(CPU), "core_bytes": [0, 0]}:
            raise RuntimeError("observed reader child limits differ")
        receipt["observed_limits"] = observed
        if (out/"stderr.txt").stat().st_size:
            raise RuntimeError("unexpected reader stderr")
        receipt["passed"] = receipt["exit_code"] == 0 and receipt["group_absent"] and not unexpected
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        if process is not None and group_exists(process.pid):
            kill_group(process.pid)
        if process is not None:
            if cleanup_until is None:
                cleanup_until = time.monotonic()+CLEANUP
            while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                time.sleep(.01)
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid))
    finally:
        if before is not None:
            try:
                _, receipt["inputs_after"] = inputs(paths)
                _, receipt["snapshot_after"] = inputs({name: stage/name for name in PINS})
                if (receipt["inputs_after"] != before or receipt["snapshot_after"] != staged_before
                        or Path(__file__).read_bytes() != runner_raw
                        or (out/"runner_snapshot.py").read_bytes() != runner_raw):
                    raise RuntimeError("input or source identity changed")
            except Exception as error:
                receipt.update(passed=False, final_identity_error=str(error))
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["artifacts"] = {name: identity((out/name).read_bytes()) for name in
            ("stdout.txt", "stderr.txt", "child_limits.json", "review/independent_review.json")
            if (out/name).is_file()}
        receipt["elapsed_wall_seconds"] = time.monotonic()-started
        receipt["wall_exceeded_at_final_observation"] = receipt["elapsed_wall_seconds"] > WALL
        receipt["timed_out"] = expired or receipt["wall_exceeded_at_final_observation"]
        receipt["passed"] = receipt["passed"] and not receipt["timed_out"]
        receipt["cpu_user_seconds"] = usage_after.ru_utime-usage_before.ru_utime
        receipt["cpu_system_seconds"] = usage_after.ru_stime-usage_before.ru_stime
        receipt["max_child_rss_kib"] = usage_after.ru_maxrss
        (out/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps({"passed": receipt["passed"], "run_id": 50100629981,
                      "wall_seconds": receipt["elapsed_wall_seconds"]}))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit(main())
