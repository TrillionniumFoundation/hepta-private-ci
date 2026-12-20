"""One frozen fixed677d LP attempt; 300 s child budget, 330 s outer alarm.

The published launcher commit is an additional provenance input. This launcher
does not retry, reset scientific artifacts, or adopt the any model checkpoint.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parents[1]
ORACLE = RESEARCH / "actor_law_oracle_v1"
PROCESS = ROOT / "LOCAL_PROCESS.json"
THREAD_ENV = {name: "1" for name in ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT",
              "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launcher-freeze-commit", required=True)
    parser.add_argument("--science-freeze-commit", required=True)
    parser.add_argument("--assets", type=Path, required=True)
    args = parser.parse_args()
    launcher_freeze, science_freeze = args.launcher_freeze_commit, args.science_freeze_commit
    if any(len(s) != 40 or any(c not in "0123456789abcdef" for c in s)
           for s in (launcher_freeze, science_freeze)):
        raise ValueError("A complete published launcher freeze is required")
    if sys.platform != "linux":
        raise RuntimeError("This exact LP resource launcher requires Linux")
    existing = [p.name for p in ROOT.iterdir() if p.name != "execute_local.py"]
    if existing or (ORACLE / "actual_local_v1").exists():
        raise RuntimeError("Recover the original attempt; no automatic or manual relaunch here")
    started = time.monotonic()
    record = {"schema": "hepta.ndu.actor-law-oracle.local-process.v1",
              "task_id": "actor-law-oracle-local-first-" + science_freeze,
              "scientific_freeze_commit": science_freeze, "launcher_freeze_commit": launcher_freeze,
              "launcher_sha256": digest(Path(__file__).read_bytes()),
              "started_utc": datetime.now(timezone.utc).isoformat(), "state": "preflight",
              "execution_site": "current local workspace", "cloud_execution_claimed": False,
              "scientific_timeout_seconds": 300, "outer_alarm_seconds": 330,
              "thread_environment": THREAD_ENV, "cgroup_quota_modified": False,
              "runtime": {"python": platform.python_version(), "platform": platform.platform()},
              "training_updates": 0, "production_adoption": False, "scientific_launches": 0}
    with PROCESS.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    child, bound_paths, source = None, {}, {}
    observation_count, observed_thread_max, observed_affinities = 0, 0, set()
    stdout_path, stderr_path = ROOT / "STDOUT.log", ROOT / "STDERR.log"

    def outer_alarm(signum, frame):
        raise TimeoutError("330-second outer launcher alarm; preserve this attempt identity")

    def child_limits():
        resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
        resource.setrlimit(resource.RLIMIT_CPU, (300, 301))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        actual = {"pid": os.getpid(), "process_group": os.getpgrp(),
                  "address_space_limit_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
                  "cpu_seconds_limit": list(resource.getrlimit(resource.RLIMIT_CPU)),
                  "core_dump_limit": list(resource.getrlimit(resource.RLIMIT_CORE)),
                  "cpu_affinity": sorted(os.sched_getaffinity(0)),
                  "threads_before_exec": len(list(Path("/proc/self/task").iterdir())),
                  "cgroup_quota_modified": False}
        with (ROOT / "CHILD_LIMITS.json").open("x") as stream:
            json.dump(actual, stream, indent=2)
            stream.write("\n")

    signal.signal(signal.SIGALRM, outer_alarm)
    signal.alarm(330)
    try:
        repo = Path(subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], text=True).strip())
        launcher_relative = Path(__file__).resolve().relative_to(repo).as_posix()
        if Path(__file__).read_bytes() != subprocess.check_output(
                ["git", "-C", str(repo), "show", launcher_freeze + ":" + launcher_relative]):
            raise ValueError("Launcher differs from its published freeze")
        protocol_path = ORACLE / "PROTOCOL.json"
        protocol_raw = protocol_path.read_bytes()
        if protocol_raw != subprocess.check_output(
                ["git", "-C", str(repo), "show", science_freeze + ":" + protocol_path.relative_to(repo).as_posix()]):
            raise ValueError("Scientific protocol differs from the fixed freeze")
        protocol = json.loads(protocol_raw)
        names = protocol["source_files"]
        for name in names:
            path = (ORACLE / name).resolve()
            raw = path.read_bytes()
            if raw != subprocess.check_output(
                    ["git", "-C", str(repo), "show", science_freeze + ":" + path.relative_to(repo).as_posix()]):
                raise ValueError("Frozen scientific source/input mismatch: " + name)
            source[name], bound_paths[name] = digest(raw), path
        contract_path = repo / protocol["asset_contract"]["path"]
        contract_raw = contract_path.read_bytes()
        if (contract_raw != subprocess.check_output(["git", "-C", str(repo), "show",
                science_freeze + ":" + contract_path.relative_to(repo).as_posix()])
                or digest(contract_raw) != protocol["asset_contract"]["sha256"]):
            raise ValueError("Asset contract differs from freeze")
        source["asset_contract"], bound_paths["asset_contract"] = digest(contract_raw), contract_path
        contract = json.loads(contract_raw)
        for name in protocol["assets"]:
            path = args.assets / name
            raw = path.read_bytes()
            expected = contract["assets"][name]
            if len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]:
                raise ValueError("Pinned training input mismatch: " + name)
            source["assets/" + name], bound_paths["assets/" + name] = digest(raw), path
        for name, spec in protocol["upstream"].items():
            raw = subprocess.check_output(["git", "-C", str(repo), "show",
                    protocol["upstream_commit"] + ":" + spec["path"]])
            if len(raw) != spec["bytes"] or digest(raw) != spec["sha256"]:
                raise ValueError("Previously published mapping identity: " + name)
        save_json(ROOT / "SOURCE_BINDING.json", {"scientific_freeze_commit": science_freeze,
                  "launcher_freeze_commit": launcher_freeze, "launcher_sha256": record["launcher_sha256"],
                  "verified_before_execution": True, "source_input_sha256": source})
        inherited = {}
        for name in ("cpu.max", "memory.max", "cpuset.cpus.effective"):
            path = Path("/sys/fs/cgroup") / name
            inherited[name] = path.read_text().strip() if path.exists() else "unavailable"
        record["inherited_cgroup_files_at_mount_root"] = inherited
        argv = [sys.executable, "-B", str(ORACLE / "run_oracle.py"), "--freeze-commit", science_freeze,
                "--assets", str(args.assets.resolve())]
        record.update(state="launch_intent", argv=argv)
        save_json(PROCESS, record)
        env = dict(os.environ, **THREAD_ENV, PYTHONDONTWRITEBYTECODE="1")
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr, \
                (ROOT / "RESOURCE_OBSERVATIONS.jsonl").open("x") as observations:
            launch_started = time.monotonic()
            child = subprocess.Popen(argv, cwd=ORACLE, env=env, stdout=stdout, stderr=stderr,
                                     start_new_session=True, preexec_fn=child_limits)
            record.update(state="running", pid=child.pid, scientific_launches=1,
                          child_started_utc=datetime.now(timezone.utc).isoformat())
            save_json(PROCESS, record)
            while True:
                sample = {"elapsed_seconds": time.monotonic() - launch_started, "pid": child.pid}
                try:
                    status = {}
                    for line in (Path("/proc") / str(child.pid) / "status").read_text().splitlines():
                        key, _, value = line.partition(":")
                        if key in ("Threads", "VmSize", "VmPeak", "VmRSS", "VmHWM", "Cpus_allowed_list"):
                            status[key] = value.strip()
                    affinity = tuple(sorted(os.sched_getaffinity(child.pid)))
                    sample.update(proc_status=status, cpu_affinity=list(affinity))
                    observed_thread_max = max(observed_thread_max, int(status.get("Threads", "0")))
                    observed_affinities.add(affinity)
                except (FileNotFoundError, ProcessLookupError, PermissionError) as error:
                    sample["observation_unavailable"] = type(error).__name__
                observations.write(json.dumps(sample, separators=(",", ":")) + "\n")
                observations.flush()
                observation_count += 1
                remaining = launch_started + 300 - time.monotonic()
                if remaining <= 0:
                    if child.poll() is None:
                        os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=5)
                    record.update(state="scientific_timed_out", exit_code=child.returncode)
                    break
                try:
                    child.wait(timeout=min(0.1, remaining))
                    record.update(state="completed", exit_code=child.returncode)
                    break
                except subprocess.TimeoutExpired:
                    pass
            record["scientific_child_wall_seconds"] = time.monotonic() - launch_started
    except Exception:
        record.update(state="outer_timed_out" if isinstance(sys.exc_info()[1], TimeoutError) else "failed",
                      error=traceback.format_exc())
        if child is None and (ROOT / "CHILD_LIMITS.json").exists():
            record["launch_outcome_unknown"] = True
    finally:
        signal.alarm(0)
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=5)
                record["cleanup_exit_code"] = child.returncode
            except Exception:
                record["cleanup_error"] = traceback.format_exc()
        record.update(wall_seconds=time.monotonic() - started,
                      resource_observation_count=observation_count,
                      maximum_observed_threads=observed_thread_max,
                      observed_cpu_affinities=[list(a) for a in sorted(observed_affinities)],
                      thread_peak_claim="maximum of periodic observations; not a continuous peak proof",
                      all_launcher_children_maxrss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        try:
            record["source_after_unchanged"] = bool(source) and source == {
                name: digest(path.read_bytes()) for name, path in bound_paths.items()}
            record["launcher_after_unchanged"] = digest(Path(__file__).read_bytes()) == record["launcher_sha256"]
            artifacts = {}
            paths = [*sorted((ORACLE / "actual_local_v1").glob("*.json")),
                     stdout_path, stderr_path, ROOT / "CHILD_LIMITS.json",
                     ROOT / "SOURCE_BINDING.json", ROOT / "RESOURCE_OBSERVATIONS.jsonl"]
            for path in paths:
                if path.exists():
                    raw = path.read_bytes()
                    artifacts[str(path.relative_to(RESEARCH))] = {"bytes": len(raw), "sha256": digest(raw)}
            record["artifacts"] = artifacts
        except Exception:
            record["collection_error"] = traceback.format_exc()
        record["launcher_success"] = (record["state"] == "completed" and record.get("exit_code") == 0
                                      and record.get("source_after_unchanged") is True
                                      and record.get("launcher_after_unchanged") is True
                                      and "collection_error" not in record)
        save_json(PROCESS, record)
    print(json.dumps(record, ensure_ascii=False, allow_nan=False))
    if not record["launcher_success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
