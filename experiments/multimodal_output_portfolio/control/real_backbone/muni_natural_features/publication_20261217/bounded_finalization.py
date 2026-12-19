"""One bounded stdlib final-publication fixture gate; no natural module import."""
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
    "run_quality.py": (28023, "d4aafd242e5b965389a0c40f568170ff61e9f2c2466fd182f908ec8e0696e11b"),
    "admit_quality.py": (9117, "63bba8d04fa9d963be2349a9d5e4e2d8c88948283d985e57c0c43083d0c53efd"),
    "verify_finalization.py": (13413, "ec515e100b197c75ebece655169edf59cb9e9ee2374c73eb342cd7ff29b2e403"),
}
CASE_NAMES = (
    "within_deadline", "exact_deadline", "late_result_write", "late_manifest_write",
    "late_final_descriptor", "prior_science_failure", "one_manifest_write_error",
    "permanent_result_write_error", "admission_within_deadline", "admission_exact_deadline",
    "admission_late_descriptor", "admission_permanent_write_error",
)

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
    os.execv(sys.executable, [sys.executable, "-I", "-B", str(stage/"verify_finalization.py"),
              "--source", str(stage/"run_quality.py"), "--admission-source", str(stage/"admit_quality.py"),
              "--output", str(out/"fixtures")])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if sys.version_info[:3] != (3, 12, 16) or sys.flags.optimize or not sys.flags.isolated:
        raise RuntimeError("requires Python 3.12.16 -I -B with optimization zero")
    started = time.monotonic()
    out = args.output
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    stage = out/"source_snapshot"
    stage.mkdir(mode=0o700)
    paths = {name: args.source_directory.resolve()/name for name in PINS}
    receipt = {"schema": "hepta.natural-publication-fixtures-bounded.v1", "passed": False,
               "execution_request_id": "ndu-natural-publication-fixtures-20261217-v1",
               "expected_cases": list(CASE_NAMES),
               "python": sys.version, "automatic_retries": 0,
               "limits": {"child_address_space_bytes": MEMORY, "child_cpu_seconds": list(CPU),
                          "child_affinity_count": 1, "nice": NICE, "whole_phase_wall_seconds": WALL,
                          "cleanup_only_seconds": CLEANUP},
               "natural_module_imported": False, "torch_imported": False,
               "model_calls": 0, "scientific_runs": 0, "fixed_engineering_fixture_gate": True}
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
        if (out/"runner_snapshot.py").read_bytes() != runner_raw:
            raise RuntimeError("runner snapshot differs before launch")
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
        result_path = out/"fixtures/verification.json"
        result_raw = result_path.read_bytes()
        result = json.loads(result_raw)
        if (result.get("status") != "passed" or result.get("expected_cases") != 12
                or result.get("expected_natural_cases") != 8 or result.get("expected_admission_cases") != 4
                or result.get("optimization") != 0 or result.get("python") != "3.12.16"
                or [r.get("name") for r in result.get("cases", [])] != list(CASE_NAMES)
                or not all(r.get("passed") is True for r in result["cases"])
                or result.get("torch_imported") is not False or result.get("natural_runner_imported") is not False
                or any(result.get(k) != 0 for k in ("model_calls", "scientific_runs", "random_draws"))):
            raise RuntimeError("fixed twelve-case final-publication fixture gate did not pass")
        for name, key in (("run_quality.py", "source"), ("admit_quality.py", "admission_source")):
            for suffix in ("_before", "_after"):
                if {k: result[key+suffix][k] for k in ("bytes", "sha256")} != before[name]:
                    raise RuntimeError("fixture result source binding differs")
        if {k: result["verifier"][k] for k in ("bytes", "sha256")} != before["verify_finalization.py"]:
            raise RuntimeError("fixture verifier binding differs")
        receipt["verification"] = identity(result_raw)
        receipt["actual_passed_cases"] = len(result["cases"])
        observed = json.loads((out/"child_limits.json").read_bytes())
        if observed != {"pid": process.pid, "optimize": 0, "isolated": 1, "affinity": [cpu], "nice": NICE,
                        "address_space": [MEMORY, MEMORY], "cpu_seconds": list(CPU), "core_bytes": [0, 0]}:
            raise RuntimeError("observed fixture child limits differ")
        receipt["observed_limits"] = observed
        if (out/"stderr.txt").stat().st_size:
            raise RuntimeError("unexpected fixture stderr")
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
        try:
            receipt["artifacts"] = {
                path.relative_to(out).as_posix(): identity(path.read_bytes())
                for path in sorted(out.rglob("*"))
                if path.is_file() and path.name != "receipt.json"}
        except Exception as error:
            receipt.update(passed=False, artifact_identity_error=str(error))
        receipt["elapsed_wall_seconds"] = time.monotonic()-started
        receipt["elapsed_wall_seconds_scope"] = "before_final_receipt_publication"
        receipt["wall_exceeded_at_final_observation"] = receipt["elapsed_wall_seconds"] > WALL
        receipt["timed_out"] = expired or receipt["wall_exceeded_at_final_observation"]
        receipt["passed"] = receipt["passed"] and not receipt["timed_out"]
        receipt["cpu_user_seconds"] = usage_after.ru_utime-usage_before.ru_utime
        receipt["cpu_system_seconds"] = usage_after.ru_stime-usage_before.ru_stime
        receipt["max_child_rss_kib"] = usage_after.ru_maxrss
        receipt["receipt_publication_attempts"] = 1
        receipt["post_receipt_deadline_observed_in_stdout"] = True
        (out/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
        final_elapsed = time.monotonic()-started
        if final_elapsed > WALL:
            receipt.update(passed=False, timed_out=True, wall_exceeded_at_final_observation=True,
                           receipt_publication_attempts=2,
                           late_receipt_observed_seconds=final_elapsed)
            (out/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
            final_elapsed = time.monotonic()-started
    print(json.dumps({"passed": receipt["passed"], "cases": receipt.get("actual_passed_cases", 0),
                      "post_receipt_wall_seconds": final_elapsed}), flush=True)
    return 0 if receipt["passed"] and final_elapsed <= WALL else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit(main())
