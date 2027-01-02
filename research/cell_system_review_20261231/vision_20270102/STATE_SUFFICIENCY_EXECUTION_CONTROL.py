import datetime
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

payload = json.load(sys.stdin)
source = payload["source"].encode("utf-8")
if hashlib.sha256(source).hexdigest() != payload["source_sha256"]:
    raise ValueError("source identity")
root = Path(tempfile.mkdtemp(prefix="hepta-cell-state-sufficiency-"))
script = root / "state_sufficiency_exact.py"
script.write_bytes(source)
before = resource.getrusage(resource.RUSAGE_CHILDREN)
started = datetime.datetime.now(datetime.timezone.utc).isoformat()
clock = time.monotonic_ns()
run = subprocess.run([sys.executable, str(script)], cwd=root, capture_output=True, timeout=60, check=False)
elapsed = time.monotonic_ns() - clock
after = resource.getrusage(resource.RUSAGE_CHILDREN)
(root / "STATE_SUFFICIENCY_RESULT.json").write_bytes(run.stdout)
(root / "STDERR.txt").write_bytes(run.stderr)
if script.read_bytes() != source:
    raise ValueError("source changed")
if run.returncode or run.stderr:
    raise ValueError("reference failed: " + run.stderr.decode("utf-8", "replace"))
if hashlib.sha256(run.stdout).hexdigest() != payload["expected_stdout_sha256"]:
    raise ValueError("local and remote result differ")
result = json.loads(run.stdout)
summary = {
    "schema": "hepta.cell-state-sufficiency.execution.v1",
    "started_utc": started,
    "python_version": sys.version.split()[0],
    "source_sha256": payload["source_sha256"],
    "source_bytes_unchanged": True,
    "returncode": run.returncode,
    "stderr_bytes": len(run.stderr),
    "stdout_bytes": len(run.stdout),
    "stdout_sha256": hashlib.sha256(run.stdout).hexdigest(),
    "local_result_byte_equal": True,
    "child_wall_ns": elapsed,
    "child_user_cpu_seconds": after.ru_utime - before.ru_utime,
    "child_system_cpu_seconds": after.ru_stime - before.ru_stime,
    "child_maxrss_kib": after.ru_maxrss,
    "abstraction_summary": {k: v for k, v in result["abstraction"].items() if k != "records"},
    "agent_episodes": 0, "model_updates": 0, "production_adoptions": 0,
}
(root / "EXECUTION_SUMMARY.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
print(json.dumps({"execution": summary, "retained_directory": str(root)}, sort_keys=True, indent=2))
