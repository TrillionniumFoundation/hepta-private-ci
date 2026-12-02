"""Waited single child owner: bounded CPU/wall, retained prefix and exact cost."""
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
protocol_path = root / "RECOVERY_PROTOCOL.json"
protocol = json.loads(protocol_path.read_text())
import hashlib
protocol_sha = hashlib.sha256(protocol_path.read_bytes()).hexdigest()
out = root / "actual_v1"
cost_path = root / "RECOVERY_EXTERNAL_COST.json"
assert not out.exists() and not cost_path.exists()
with (root / "RECOVERY_LAUNCH_CLAIM.json").open("x") as f:
    json.dump({"protocol_sha256": protocol_sha, "kind": "one bounded recovery child, not a new science run"}, f)
env = os.environ.copy()
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[name] = "1"
def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["budget"]["cpu_seconds"], protocol["budget"]["cpu_seconds"]))
before = resource.getrusage(resource.RUSAGE_CHILDREN)
owner_before = time.process_time()
started = time.monotonic()
with (root / "RECOVERY_STDOUT.raw").open("xb") as stdout, (root / "RECOVERY_STDERR.raw").open("xb") as stderr:
    child = subprocess.Popen([sys.executable, str(root / "full16_recovery.py"),
        "--protocol", str(protocol_path), "--protocol-sha256", protocol_sha, "--output", str(out)],
        cwd=str(root), env=env, stdout=stdout, stderr=stderr,
        start_new_session=True, preexec_fn=limits)
    timed_out = False
    try:
        rc = child.wait(timeout=protocol["budget"]["wall_seconds"])
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(child.pid, signal.SIGKILL)
        rc = child.wait()
after = resource.getrusage(resource.RUSAGE_CHILDREN)
result = {"schema": "hepta-recovery-external-cost-v1", "pid": child.pid,
    "waited_reaped": True, "exit_code": rc, "wall_timeout": timed_out,
    "child_user_cpu_seconds": after.ru_utime-before.ru_utime,
    "child_system_cpu_seconds": after.ru_stime-before.ru_stime,
    "child_total_cpu_seconds": after.ru_utime-before.ru_utime+after.ru_stime-before.ru_stime,
    "wall_seconds": time.monotonic()-started, "child_max_rss_kib": after.ru_maxrss,
    "owner_cpu_seconds": time.process_time()-owner_before,
    "old_experiment_cpu_seconds_separate": 18.398197,
    "cost_kind": "artifact recovery only; not a new scientific discovery"}
cost_path.write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
print(json.dumps(result), flush=True)
sys.exit(0 if rc == 0 else 1)
