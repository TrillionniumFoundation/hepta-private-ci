"""Bound one fixed teacher round;1CPU,300s whole wall, observed peak RSS<=1GiB.

This supervisor does not impose RLIMIT_AS=1GiB and does not claim a cgroup limit.
It records inherited AS/cgroup facts; poll/ru_maxrss rejection is not hard isolation.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback

PREFIX = "global_ndu_20261216/policy_only_training/"
PINS = {
    PREFIX+"policy_only_step.py": "e608fb62e6bfd9df7615c1b3eb3be48bbd24cae5",
    PREFIX+"held_clock_features.py": "ab1ab98344b197e59ffae591afb2c5a2ec3bfba3",
    PREFIX+"run_policy_only_round.py": "f4bb6270d3d64887a20a66021149886129a082c5",
    PREFIX+"round_io.py": "943b83f506a8e675779f417389ab141aebca1e23",
    PREFIX+"ONE_ROUND_PLAN_ZH.md": "d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c",
    PREFIX+"README.md": "36677e96cf78a5979f7a0ef9d658d7be3afa142a",
    "global_ndu_20261216/budgeted_action_reference/budgeted_four_neuron.py": "39a098712a83959c9484a92588299a60b7d1aa37",
    "global_ndu_20261216/trajectory_partition/partition_utility.py": "a30362c156377ba8538e813210a15735d5bf9fc8",
    "global_ndu_20261216/polynomial_cotangent/torch_polynomial.py": "ec64289e24a55b77cf9fda5291ff1102721af491",
    "global_ndu_20261216/polynomial_cotangent/polynomial_cotangent.py": "4288aef86f1b57718c6d499f5feaf88127c36c4f",
    "renewal/initial_gap_20261217/torch_initial_gap.py": "9934243e291e1d5f78091b75c786f09694052bb7",
    "renewal/initial_gap_20261217/initial_gap_kernel.py": "607ec103d97a4abb6fa4805a658b5abbfb5fc996",
    "neural/step_projection/ci/requirements_cpu.lock": "289f1d16a94510d97255b08926dca12d01303c1f",
}
THREADS = {key: "1" for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "NUMEXPR_MAX_THREADS",
    "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")}
WALL, CLEANUP, RSS, LOG_CAP = 300.0, 2.0, 1024**3, 4*1024**2
CPU = (300, 301)
MAX_SOURCE, MAX_SOURCES, MAX_ARTIFACTS = 262144, 1024**2, 260*1024**2
FINAL_METADATA_CAP = 2*1024**2  # Reserve one cap each for inventory and receipt.


def need(value, message):
    if not value:
        raise RuntimeError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def write_json(path, value, *, replace=False):
    raw = (json.dumps(value, indent=2, allow_nan=False)+"\n").encode()
    if path.name in ("all_artifacts.json", "receipt.json"):
        need(len(raw) <= FINAL_METADATA_CAP, "final metadata cap exceeded")
    with path.open("wb" if replace else "xb") as stream:
        need(stream.write(raw) == len(raw), "short publication write")
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def sources(root):
    content, records, total = {}, {}, 0
    for name, blob in PINS.items():
        path = root/name
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and not path.is_symlink()
             and path.resolve() == root.resolve()/name, "ordinary source required: "+name)
        with path.open("rb") as stream:
            raw = stream.read(MAX_SOURCE+1)
        total += len(raw)
        record = identity(raw)
        need(len(raw) <= MAX_SOURCE and total <= MAX_SOURCES and record["git_blob"] == blob,
             "source identity/cap differs: "+name)
        content[name], records[name] = raw, record
    return content, records


def group_exists(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False


def stop(process, until):
    if process.poll() is None or group_exists(process.pid):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < until:
        time.sleep(max(0.0, min(0.01, until-time.monotonic())))
    return {"exit_code": process.poll(), "group_absent": not group_exists(process.pid),
            "cleanup_deadline_exceeded": time.monotonic() > until}


def proc_memory(pid):
    try:
        raw = Path("/proc")/str(pid)/"status"
        values = {}
        for line in raw.read_text().splitlines():
            key = line.split(":", 1)[0]
            if key in ("VmRSS", "VmHWM", "VmSize", "VmPeak"):
                values[key] = int(line.split()[1])*1024
        return values
    except FileNotFoundError:
        return {}


def child(cpu, stage, out, deadline):
    need(sys.flags.isolated == 1 and sys.flags.optimize == 0, "isolated child required")
    os.sched_setaffinity(0, {cpu})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    resource.setrlimit(resource.RLIMIT_CPU, CPU)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    write_json(out/"child_limits.json", {"pid": os.getpid(), "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0), "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "core": list(resource.getrlimit(resource.RLIMIT_CORE)),
        "inherited_rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
        "rlimit_as_changed_by_supervisor": False,
        "rss_policy": "observation/rejection only; not hard RSS or cgroup isolation",
        "threads": {key: os.environ.get(key) for key in THREADS}})
    os.execv(sys.executable, [sys.executable, "-I", "-B", str(stage/PREFIX/"run_policy_only_round.py"),
        "--control-root", str(stage), "--output", str(out/"experiment"), "--deadline", str(deadline)])


def validate(result, out, before):
    need(result.get("schema") == "hepta.policy-only-single-round.v1"
         and result.get("complete") is True and result.get("synthetic_training_round_complete") is True,
         "fixed round did not complete")
    need(result.get("counts") == {"train": 512, "incumbent": 1024, "candidate": 1024,
                                  "static_stop": 16, "updates": 1}, "cohort or update count differs")
    need(result.get("accepted") is False and result.get("natural_media") is False
         and result.get("global_optimum_claimed") is False
         and result.get("acceptance_reason") == "no_certified_paired_numeric_error_bound",
         "scope or acceptance changed")
    need(result.get("final_memory", {}).get("ru_maxrss_bytes", RSS+1) <= RSS,
         "child final RSS exceeds limit")
    experiment = out/"experiment"
    frozen = json.loads((experiment/"candidate_frozen_before_evaluation.json").read_bytes())
    need(frozen.get("updates") == 1 and frozen.get("frozen_62_equal") is True,
         "candidate freeze record differs")
    expected = {name: value for name, value in before.items() if name not in
                (PREFIX+"run_policy_only_round.py", PREFIX+"round_io.py")}
    for name in ("source_before.json", "source_after.json"):
        record = json.loads((experiment/name).read_bytes())
        need(record["core_and_contracts"] == expected
             and record["entry"] == before[PREFIX+"run_policy_only_round.py"]
             and record["round_io"] == before[PREFIX+"round_io.py"], "entry source record differs")
    need(set(result.get("comparisons", {})) == {"incumbent", "static_stop"}, "missing baseline comparison")
    for row in result["comparisons"].values():
        need(row.get("paired_numeric_error_bound") is None and row.get("accepted") is False
             and row.get("one_sided_delta") == 0.025
             and all(type(row.get(k)) is float and math.isfinite(row[k]) for k in
                 ("utility_gain_mean", "hoeffding_radius", "statistical_lower_without_numeric_bound")),
             "comparison fields differ")
    need(result["summaries"]["static_stop"]["policy_calls"] == 0, "static STOP policy was charged")
    return {"synthetic_round_complete": True, "updates": 1, "accepted": False,
            "natural_media": False, "counts": result["counts"]}


def inventory(root):
    rows, total = {}, 0
    for path in sorted(root.rglob("*")):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        need(stat.S_ISREG(info.st_mode) and not path.is_symlink() and info.st_nlink == 1,
             "ordinary single-link artifact required")
        relative = path.relative_to(root).as_posix()
        if relative in ("receipt.json", "all_artifacts.json"):
            continue
        total += info.st_size
        need(total <= MAX_ARTIFACTS-2*FINAL_METADATA_CAP and len(rows) < 8192,
             "artifact envelope or final metadata reserve exceeded")
        digest, count = hashlib.sha256(), 0
        with path.open("rb") as stream:
            while block := stream.read(1024**2):
                digest.update(block)
                count += len(block)
        need(count == info.st_size, "artifact changed size while hashed")
        rows[relative] = {"bytes": count, "sha256": digest.hexdigest()}
    return {"files": rows, "bytes_before_final_inventory_and_receipt": total,
            "final_metadata_reserve_bytes": 2*FINAL_METADATA_CAP,
            "final_metadata_cap_each": FINAL_METADATA_CAP, "final_envelope_bytes": MAX_ARTIFACTS}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--control-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    need(sys.version_info[:3] == (3, 12, 16) and sys.flags.isolated == 1
         and sys.flags.optimize == 0, "CPython3.12.16 -I -B without optimization required")
    started = time.monotonic()
    deadline = started+WALL
    need(args.out.absolute() == args.out.resolve(), "canonical fresh output required")
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    own = Path(__file__).resolve()
    runner_raw = own.read_bytes()
    stage, copy = args.out/"source_snapshot", args.out/"supervisor_snapshot.py"
    receipt = {"schema": "hepta.policy-only-single-round-supervisor.v1", "passed": False,
        "started_monotonic": started, "deadline_monotonic": deadline,
        "limits": {"one_cpu": True, "nice": 15, "cpu_seconds": list(CPU), "wall_seconds": WALL,
                   "observed_peak_rss_limit": RSS, "rlimit_as_override": None,
                   "hard_cgroup_limit_claimed": False, "cleanup_seconds": CLEANUP,
                   "log_observation_cap_per_stream": LOG_CAP,
                   "final_artifact_envelope_bytes": MAX_ARTIFACTS,
                   "final_metadata_cap_each": FINAL_METADATA_CAP},
        "automatic_retries": 0, "scientific_round_launch_attempts": 0}
    before, process, cleanup_until = None, None, None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        contents, before = sources(args.control_root)
        receipt["source_before"] = before
        stage.mkdir(mode=0o700)
        for name, raw in contents.items():
            path = stage/name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                need(stream.write(raw) == len(raw), "short source snapshot write")
        with copy.open("xb") as stream:
            need(stream.write(runner_raw) == len(runner_raw), "short supervisor snapshot write")
        need(sources(stage)[1] == before and copy.read_bytes() == runner_raw, "snapshot changed")
        receipt["supervisor_before"] = identity(runner_raw)
        cpu = min(os.sched_getaffinity(0))
        argv = [sys.executable, "-I", "-B", str(copy), "_child", str(cpu), str(stage.resolve()),
                str(args.out.resolve()), str(deadline)]
        receipt.update(argv=argv, chosen_cpu=cpu, scientific_round_launch_attempts=1)
        write_json(args.out/"launch.json", receipt)
        need(time.monotonic() < deadline, "deadline expired before launch")
        environment = dict(os.environ, **THREADS, CUDA_VISIBLE_DEVICES="", PYTHONUNBUFFERED="1")
        with (args.out/"stdout.txt").open("xb") as stdout, (args.out/"stderr.txt").open("xb") as stderr:
            process = subprocess.Popen(argv, env=environment, stdin=subprocess.DEVNULL,
                                       stdout=stdout, stderr=stderr, start_new_session=True)
            receipt["pid"], peak = process.pid, {}
            receipt["polled_memory_peaks"] = peak
            while process.poll() is None:
                memory = proc_memory(process.pid)
                for key, value in memory.items():
                    peak[key] = max(peak.get(key, 0), value)
                if max(peak.get("VmRSS", 0), peak.get("VmHWM", 0)) > RSS:
                    raise MemoryError("observed child RSS exceeds1GiB")
                if max(os.fstat(stdout.fileno()).st_size, os.fstat(stderr.fileno()).st_size) > LOG_CAP:
                    raise RuntimeError("observed log cap exceeded")
                if time.monotonic() >= deadline:
                    raise TimeoutError("whole300s wall exceeded")
                time.sleep(max(0.0, min(0.05, deadline-time.monotonic())))
            receipt["polled_memory_peaks"] = peak
            receipt["final_log_bytes"] = {"stdout": os.fstat(stdout.fileno()).st_size,
                                          "stderr": os.fstat(stderr.fileno()).st_size}
            need(max(receipt["final_log_bytes"].values()) <= LOG_CAP, "final log cap exceeded")
            receipt["unexpected_group_after_leader"] = group_exists(process.pid)
            need(process.returncode == 0 and not receipt["unexpected_group_after_leader"],
                 "child failed or left its group")
        limits = json.loads((args.out/"child_limits.json").read_bytes())
        need(limits["pid"] == process.pid and limits["affinity"] == [cpu] and limits["nice"] == 15
             and limits["cpu"] == list(CPU) and limits["core"] == [0, 0] and limits["threads"] == THREADS
             and limits["rlimit_as_changed_by_supervisor"] is False, "actual child limits differ")
        receipt["observed_limits"] = limits
        result = json.loads((args.out/"experiment/round_result.json").read_bytes())
        receipt["round_summary"] = validate(result, args.out, before)
        receipt["passed"] = True
    except Exception:
        receipt.update(passed=False, failure=traceback.format_exc())
    finally:
        if process is not None:
            if process.poll() is None or group_exists(process.pid):
                cleanup_until = time.monotonic()+CLEANUP if cleanup_until is None else cleanup_until
                receipt.update(stop(process, cleanup_until))
                receipt["passed"] = False
            receipt.update(exit_code=process.poll(), group_absent=not group_exists(process.pid))
        try:
            if before is not None:
                receipt["source_after"] = sources(args.control_root)[1]
                receipt["staged_after"] = sources(stage)[1]
                need(receipt["source_after"] == before == receipt["staged_after"], "source changed")
            need(own.read_bytes() == runner_raw and copy.read_bytes() == runner_raw, "supervisor changed")
            receipt["supervisor_after"] = identity(copy.read_bytes())
            rows = inventory(args.out)
            receipt["all_artifacts"] = write_json(args.out/"all_artifacts.json", rows)
        except Exception:
            receipt.update(passed=False, finalization_failure=traceback.format_exc())
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(cpu_user_seconds=usage.ru_utime-usage_before.ru_utime,
            cpu_system_seconds=usage.ru_stime-usage_before.ru_stime,
            child_ru_maxrss_bytes=usage.ru_maxrss*1024,
            elapsed_wall_seconds=time.monotonic()-started)
        receipt["passed"] = (receipt["passed"] and receipt["elapsed_wall_seconds"] <= WALL
                             and receipt["child_ru_maxrss_bytes"] <= RSS
                             and receipt.get("group_absent") is True
                             and not receipt.get("cleanup_deadline_exceeded", False))
        receipt["elapsed_scope"] = "before receipt; post-publication deadline and actual exit zero required"
        receipt["success_requires_supervisor_exit_zero"] = True
        write_json(args.out/"receipt.json", receipt)
        if time.monotonic() > deadline:
            receipt.update(passed=False, deadline_exceeded=True,
                           elapsed_wall_seconds=time.monotonic()-started)
            write_json(args.out/"receipt.json", receipt, replace=True)
    print(json.dumps({"passed": receipt["passed"], "accepted": False,
                      "synthetic_only": True, "elapsed_wall_seconds": time.monotonic()-started}))
    return 0 if receipt["passed"] and time.monotonic() <= deadline else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        child(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), float(sys.argv[5]))
    else:
        raise SystemExit(main())
