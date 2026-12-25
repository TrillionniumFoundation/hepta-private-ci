"""Single finite qualification; real child wait and original streams are retained."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

BASE = Path("/workspace/scratch/282018167c22/ndu_continuation_20261222_ec2b")
SOURCE = BASE / "hierarchical_completion"
OUTPUT = BASE / "hierarchical_completion_execution_v1"
PYTHON = Path("/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12")
PUBLICATION = "4800c58068afa627d314ea9e01f722b918acec3f"
FREEZE_SHA = "9373f6505bd3b01e2b3fb222d8b2acb1549f68012fba82c581705cfd45c624a0"

def identity(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("ordinary file required")
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def save(name, value):
    with (OUTPUT / name).open("x") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")

def main():
    before = {p.name: identity(p) for p in SOURCE.iterdir()}
    assert before["SOURCE_FREEZE.json"]["sha256"] == FREEZE_SHA
    freeze = json.loads((SOURCE / "SOURCE_FREEZE.json").read_text())
    assert set(before) == set(freeze["files"]) | {"SOURCE_FREEZE.json"}
    assert all(before[n] == v for n, v in freeze["files"].items())
    assert identity(PYTHON) == freeze["python"]["binary"] and sys.version == freeze["python"]["version"]
    OUTPUT.mkdir(exist_ok=False)
    command = [str(PYTHON), "-I", "-S", "-B", str(SOURCE / "check_hierarchical.py"),
               "--output", str(OUTPUT / "science"), "--publication", PUBLICATION,
               "--freeze-sha256", FREEZE_SHA]
    save("ADMISSION.json", {"command": command, "publication": PUBLICATION, "source": before,
         "python": identity(PYTHON), "python_version": sys.version, "child_timeout_seconds": 60,
         "termination_grace_seconds": 5, "attempts": 1, "model_calls": 0, "optimizer_updates": 0})
    start, timed_out = time.perf_counter_ns(), False
    with (OUTPUT / "STDOUT.log").open("xb") as stdout, (OUTPUT / "STDERR.log").open("xb") as stderr:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 cwd=OUTPUT, start_new_session=True)
        try:
            code = child.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(child.pid, signal.SIGTERM)
            try:
                code = child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                code = child.wait(timeout=5)
    elapsed = time.perf_counter_ns() - start
    observed, final_echild = [], False
    while True:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            final_echild = True
            break
        observed.append({"pid": pid, "status": status})
        if pid == 0:
            break
    after = {p.name: identity(p) for p in SOURCE.iterdir()}
    result_path = OUTPUT / "science/RESULT.json"
    result = json.loads(result_path.read_text()) if result_path.is_file() else None
    passed = (code == 0 and not timed_out and before == after and final_echild and not observed
              and identity(PYTHON) == freeze["python"]["binary"] and result is not None and result["passed"])
    receipt = {"passed": passed, "actual_child_returncode": code, "timed_out": timed_out,
               "child_elapsed_ns": elapsed, "source_unchanged": before == after,
               "python_unchanged": identity(PYTHON) == freeze["python"]["binary"],
               "final_echild": final_echild, "observed_children": observed, "science": result,
               "stdout": identity(OUTPUT / "STDOUT.log"), "stderr": identity(OUTPUT / "STDERR.log")}
    save("EXECUTION.json", receipt)
    save("ARTIFACTS.json", {str(p.relative_to(OUTPUT)): identity(p)
                           for p in sorted(OUTPUT.rglob("*")) if p.is_file()})
    print(json.dumps({"passed": passed, "actual_child_returncode": code, "child_elapsed_ns": elapsed,
                      "counts": result.get("counts") if result else None}), flush=True)
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
