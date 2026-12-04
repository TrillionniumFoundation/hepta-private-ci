"""One bounded independent certificate audit; retains terminal failure."""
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
    with (root / "STARTED.json").open("x") as stream:
        json.dump({"plan_sha256": plan_sha, "unix_ns": time.time_ns()}, stream)
    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (plan["memory_bytes"], plan["memory_bytes"]))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    start = time.perf_counter()
    try:
        r = subprocess.run([sys.executable, str(root / "audit.py"), str(root), plan_sha], capture_output=True,
                           timeout=plan["cpu_wall_cap_seconds"], preexec_fn=limits)
        code, stdout, stderr = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as problem:
        code, stdout, stderr = -999, problem.stdout or b"", problem.stderr or b""
    unchanged = all(hashlib.sha256((root / n).read_bytes()).hexdigest() == s for n, s in plan["sources"].items())
    receipt = {"exit_code": code, "plan_sha256": plan_sha, "wall_seconds": time.perf_counter() - start,
               "all_sources_unchanged_after": unchanged, "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
               "stderr_sha256": hashlib.sha256(stderr).hexdigest()}
    (root / "stdout.txt").write_bytes(stdout)
    (root / "stderr.txt").write_bytes(stderr)
    (root / "EXECUTION_RECEIPT.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, indent=2)); print(stdout.decode()); print(stderr.decode(), file=sys.stderr)
    assert code == 0 and unchanged


if __name__ == "__main__":
    main()
