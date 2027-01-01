"""Bounded, create-only execution of the frozen synthetic reference checks."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time


def save(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def main():
    root = Path(__file__).resolve().parent
    evidence = root / "execution_r0"
    evidence.mkdir()
    sources = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
               for name in ("reference.py", "qualify.py", "run_once.py")}
    plan = {
        "schema": "hepta.rsi-sequence-gate.local-qualification-intent.r0",
        "sources": sources, "python": platform.python_version(),
        "python_binary_sha256": hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
        "expected_checks": 46, "automatic_retry": False,
        "wall_timeout_seconds": 15, "cpu_soft_seconds": 10, "cpu_hard_seconds": 11,
        "address_space_bytes": 268435456, "single_file_bytes": 1048576,
        "agent_task_count": 0, "native_HIA_calls": 0,
    }
    save(evidence / "INTENT.json", plan)

    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
        resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))

    start = time.monotonic()
    code = None
    problem = None
    with (evidence / "stdout.json").open("xb") as out, (evidence / "stderr.txt").open("xb") as err:
        try:
            process = subprocess.run([sys.executable, "-B", str(root / "qualify.py")],
                cwd=root, stdout=out, stderr=err, timeout=15, preexec_fn=limits, check=False)
            code = process.returncode
        except subprocess.TimeoutExpired:
            problem = "original child exceeded fixed wall timeout"
        out.flush()
        err.flush()
        os.fsync(out.fileno())
        os.fsync(err.fileno())
    unchanged = all(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
                    for name, digest in sources.items())
    result = None
    if code == 0:
        result = json.loads((evidence / "stdout.json").read_bytes())
    accepted = (code == 0 and unchanged and result is not None
                and result["checks"] == 46 and len(set(result["passed"])) == 46
                and result["new_agent_tasks"] == 0 and result["HIA_native_calls"] == 0)
    receipt = {
        "schema": "hepta.rsi-sequence-gate.local-terminal.r0",
        "child_exit_code": code, "accepted": accepted, "error": problem,
        "sources_unchanged": unchanged, "elapsed_seconds": time.monotonic() - start,
        "stdout_sha256": hashlib.sha256((evidence / "stdout.json").read_bytes()).hexdigest(),
        "stderr_sha256": hashlib.sha256((evidence / "stderr.txt").read_bytes()).hexdigest(),
        "new_agent_tasks": 0, "native_HIA_calls": 0,
    }
    save(evidence / "TERMINAL.json", receipt)
    print(json.dumps(receipt, ensure_ascii=False))
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
