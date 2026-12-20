"""Bind the frozen saved-record audit, then run exactly one bounded local child."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parents[1]
AUDIT = RESEARCH / "actor_records_v2"
FREEZE = "e44f174c361a94be7a988c047c8c46f9998e2250"
NAMES = ("archive_inputs.py", "audit_records.py", "CONTRACT.json", "PROTOCOL_ZH.md", "SOURCE_REVIEW_ZH.md")
OUTPUT = AUDIT / "actual_local_v2"


def main():
    if OUTPUT.exists() or (ROOT / "LOCAL_PROCESS.json").exists():
        raise RuntimeError("Observe the original local attempt; do not relaunch")
    repo = Path(subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], text=True).strip())
    source = {}
    for name in NAMES:
        path = AUDIT / name
        raw = path.read_bytes()
        if raw != subprocess.check_output(["git", "-C", str(repo), "show", FREEZE + ":" + path.relative_to(repo).as_posix()]):
            raise ValueError("Frozen Git source mismatch: " + name)
        source[name] = hashlib.sha256(raw).hexdigest()
    (ROOT / "SOURCE_BINDING.json").write_text(json.dumps({"freeze_commit": FREEZE, "verified_before_execution": True,
        "source_sha256": source, "launcher_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=2) + "\n")

    def set_limits():
        resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
        resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
        available = os.sched_getaffinity(0)
        os.sched_setaffinity(0, {min(available)})
        actual = {"address_space_limit_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
                  "cpu_seconds_limit": list(resource.getrlimit(resource.RLIMIT_CPU)),
                  "cpu_affinity": sorted(os.sched_getaffinity(0)), "cgroup_quota_claimed": False}
        (ROOT / "CHILD_LIMITS.json").write_text(json.dumps(actual, indent=2) + "\n")

    argv = [sys.executable, "-B", str(AUDIT / "audit_records.py"), "--frozen-commit", FREEZE,
            "--input-dir", str(AUDIT / "inputs"), "--output-dir", str(OUTPUT)]
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    started = time.monotonic()
    child = subprocess.Popen(argv, cwd=AUDIT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             start_new_session=True, preexec_fn=set_limits)
    record = {"schema": "hepta.ndu.actor-records.local-process.v2", "pid": child.pid, "argv": argv,
              "started_utc": datetime.now(timezone.utc).isoformat(), "state": "running", "outer_timeout_seconds": 75}
    (ROOT / "LOCAL_PROCESS.json").write_text(json.dumps(record, indent=2) + "\n")
    try:
        stdout, stderr = child.communicate(timeout=75)
        record.update(state="completed", exit_code=child.returncode)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        stdout, stderr = child.communicate()
        record.update(state="timed_out", exit_code=child.returncode)
    (ROOT / "STDOUT.log").write_bytes(stdout)
    (ROOT / "STDERR.log").write_bytes(stderr)
    record.update(wall_seconds=time.monotonic() - started, child_maxrss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                  source_after_unchanged=source == {name: hashlib.sha256((AUDIT / name).read_bytes()).hexdigest() for name in NAMES})
    (ROOT / "LOCAL_PROCESS.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record))
    if record["state"] != "completed" or record["exit_code"] != 0 or not record["source_after_unchanged"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
