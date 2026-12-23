"""Run the published qualification once; retain actual wait, streams and identities."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import fractions
import dataclasses

BASE = Path("/workspace/scratch/282018167c22")
SOURCE = BASE / "ndu_continuation_20261222_ec2b/grid_bias/source"
ROOT = BASE / "ndu_continuation_20261222_ec2b/grid_bias/execution_v1"
PYTHON = Path("/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12")
COMMIT = "5a47e15b9a73f517aa242cd3f47b3aa2d928e83e"

def identity(p):
    b = p.read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}

def save(name, value):
    with (ROOT / name).open("x", encoding="utf-8") as f:
        f.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")

def main():
    ROOT.mkdir(exist_ok=False)
    before = {p.name: identity(p) for p in SOURCE.iterdir()}
    assert before["SOURCE_FREEZE.json"]["sha256"] == "ff2ec2c3354fd165f033b8edb319779b9f0bc6dc270a84742a1f7e92db40e402"
    freeze = json.loads((SOURCE / "SOURCE_FREEZE.json").read_text())
    assert set(before) == set(freeze["sources"]) | {"SOURCE_FREEZE.json"}
    assert all(before[n] == v for n, v in freeze["sources"].items())
    py = identity(PYTHON)
    assert py["sha256"] == "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"
    dependencies = {m.__file__: identity(Path(m.__file__)) for m in
                    (fractions, dataclasses, json, subprocess) if Path(m.__file__).is_file()}
    command = [str(PYTHON), "-I", "-S", "-B", str(SOURCE / "check_grid.py"),
               "--output", str(ROOT / "science"), "--publication", COMMIT]
    save("ADMISSION.json", {"publication": COMMIT, "command": command, "source": before,
         "python": py, "python_version": sys.version, "dependencies": dependencies,
         "science_timeout_seconds": 60, "termination_grace_seconds": 5, "attempts": 1})
    start, timed_out = time.perf_counter_ns(), False
    with (ROOT / "STDOUT.log").open("xb") as stdout, (ROOT / "STDERR.log").open("xb") as stderr:
        p = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout,
                             stderr=stderr, cwd=ROOT, start_new_session=True)
        try:
            code = p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(p.pid, signal.SIGTERM)
            try:
                code = p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                code = p.wait(timeout=5)
    elapsed = time.perf_counter_ns() - start
    after = {p.name: identity(p) for p in SOURCE.iterdir()}
    same_deps = all(identity(Path(n)) == v for n, v in dependencies.items())
    result_path = ROOT / "science/RESULT.json"
    result = json.loads(result_path.read_text()) if result_path.is_file() else None
    passed = (code == 0 and not timed_out and before == after and same_deps
              and py == identity(PYTHON) and result is not None and result["passed"])
    receipt = {"passed": passed, "actual_os_returncode": code, "timed_out": timed_out,
        "elapsed_ns": elapsed, "publication": COMMIT, "source_unchanged": before == after,
        "dependencies_unchanged": same_deps, "python_unchanged": py == identity(PYTHON),
        "stdout": identity(ROOT / "STDOUT.log"), "stderr": identity(ROOT / "STDERR.log"),
        "science_result": result, "execution_count": 1}
    save("EXECUTION.json", receipt)
    save("ARTIFACTS.json", {str(p.relative_to(ROOT)): identity(p) for p in sorted(ROOT.rglob("*"))
                           if p.is_file()})
    print(json.dumps({"passed": passed, "actual_os_returncode": code, "elapsed_ns": elapsed,
                      "actual": result["actual"] if result else None}))
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())

