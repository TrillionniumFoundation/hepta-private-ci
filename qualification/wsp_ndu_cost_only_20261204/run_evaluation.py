"""Single bounded local CPU evaluation, with a durable local execution receipt."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def main():
    root = Path(sys.argv[1]).resolve()
    raw = (root / "PLAN.json").read_bytes()
    plan_sha = hashlib.sha256(raw).hexdigest()
    assert plan_sha == sys.argv[2]
    plan = json.loads(raw)
    with (root / "EVALUATION_STARTED.json").open("x") as f:
        json.dump({"plan_sha256": plan_sha, "unix_ns": time.time_ns()}, f)
    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (plan["limits"]["memory_bytes"], plan["limits"]["memory_bytes"]))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    before = time.perf_counter()
    try:
        run = subprocess.run([sys.executable, str(root / "evaluate.py"), str(root), plan_sha],
                             capture_output=True, timeout=plan["limits"]["evaluation_seconds"], preexec_fn=limits)
        code, stdout, stderr = run.returncode, run.stdout, run.stderr
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr = -999, error.stdout or b"", error.stderr or b""
    receipt = {"plan_sha256": plan_sha, "exit_code": code, "wall_seconds": time.perf_counter() - before,
               "stdout_sha256": hashlib.sha256(stdout).hexdigest(), "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
               "environment": "current cloud executor, single CPU, no model/encoder/training"}
    (root / "evaluation.stdout").write_bytes(stdout)
    (root / "evaluation.stderr").write_bytes(stderr)
    (root / "EVALUATION_EXECUTION.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, indent=2))
    print(stdout.decode())
    print(stderr.decode(), file=sys.stderr)
    if code:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
