"""One create-only, bounded standard-library gate; no model or native execution."""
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
    "geometry_producer/rational_geometry.py": (10092, "91e62fe51e3c16e4a540445d9efa97935e374763374fce9a86340a84bfd304aa"),
    "quantization_bridge/partition_quantization.py": (4881, "83b762fca413a05e38c3189534c029f53acc2659f3e2ee2305e6c8b5226e907f"),
    "geometry_producer/verify_rational_geometry.py": (15023, "689b009f0505e201bff1e0e01778025335391fd752ab7374830826806fe10420"),
}
GROUPS = ("G1_exact_units", "G2_full_bank", "G3_irrational_enclosures",
          "G4_errors_and_paid_cache", "G5_domain_rejections", "G6_finite_limits", "G7_withheld_admission")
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
    argv = [sys.executable, "-I", "-B", str(stage/"geometry_producer/verify_rational_geometry.py"),
            "--source-root", str(stage), "--output", str(out/"verification.json")]
    os.execv(sys.executable, argv)


def validate(result):
    groups = result.get("groups", {})
    if result.get("complete") is not True or result.get("groups_passed") != 7 or tuple(groups) != GROUPS:
        raise RuntimeError("incomplete declared cohort")
    if any(groups[k].get("passed") is not True for k in GROUPS):
        raise RuntimeError("failed cohort group")
    lengths = (len(groups[GROUPS[0]]["exact_unit_rows"]), len(groups[GROUPS[1]]["coverage_rejections"]),
               len(groups[GROUPS[2]]["rows"]), len(groups[GROUPS[3]]["error_rows"]),
               len(groups[GROUPS[4]]["rejections"]), len(groups[GROUPS[5]]["rejections"]),
               len(groups[GROUPS[5]]["accepted_256_bit_scales"]))
    if lengths != (7, 2, 6, 4, 23, 6, 2):
        raise RuntimeError("cohort counts differ from the frozen plan")
    if groups[GROUPS[5]]["accepted_dimension"] != 768 or groups[GROUPS[5]]["accepted_endpoint_count"] != 64:
        raise RuntimeError("finite-domain boundary coverage missing")
    if groups[GROUPS[6]]["arguments_not_executed"] != ["5", "3", "2", "65", "68", "0"]:
        raise RuntimeError("admission not withheld")
    if any(result.get(k) != 0 for k in ("model_calls", "native_calls", "training_updates")):
        raise RuntimeError("unexpected execution scope")
    return {"groups": 7, "exact_unit_rows": 7, "irrational_rows": 6, "explicit_rejections": 32}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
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
    receipt = {"schema": "hepta.finite-geometry-bounded-gate.v1", "passed": False,
               "source_before": before, "runner": identity(runner_raw), "argv": argv,
               "limits": {"child_cpu_affinity": [cpu], "address_space_bytes": MEMORY, "cpu_seconds": list(CPU),
                          "whole_gate_wall_seconds": WALL, "child_wall_is_remaining_phase_budget": True,
                          "cleanup_only_seconds": CLEANUP},
               "model_calls": 0, "native_calls": 0, "training_updates": 0, "automatic_retries": 0}
    process, expired, unexpected = None, False, False
    cleanup_until = None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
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
                kill_group(process.pid)
            cleanup_until = time.monotonic()+CLEANUP
            while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                time.sleep(0.01)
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
        if process is not None and group_exists(process.pid):
            kill_group(process.pid)
        if process is not None:
            if cleanup_until is None:
                cleanup_until = time.monotonic()+CLEANUP
            while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                time.sleep(0.01)
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid))
    finally:
        try:
            _, receipt["source_after"] = inputs(args.source_root)
            _, receipt["staged_after"] = inputs(stage)
            if receipt["source_after"] != before or receipt["staged_after"] != staged_before or Path(__file__).read_bytes() != runner_raw:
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
        (args.out/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps({"passed": receipt["passed"], "actual_cohort": receipt.get("actual_cohort"),
                      "wall_seconds": receipt["elapsed_wall_seconds"], "model_calls": 0, "native_calls": 0}))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit(main())

