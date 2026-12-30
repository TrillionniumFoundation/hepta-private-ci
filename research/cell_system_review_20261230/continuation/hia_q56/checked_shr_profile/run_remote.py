"""Run isolated source preparation and independent proof in fresh processes."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


def main() -> None:
    here = Path(__file__).resolve().parent
    run = here.parent
    stages = [
        ("prepare_isolated", ["--output", str(run / "checkout")]),
        ("prepare_cases", ["--checkout", str(run / "checkout"), "--inputs", str(run / "inputs"),
                           "--output", str(run / "cases")]),
        ("prove", ["--checkout", str(run / "checkout"), "--cases", str(run / "cases"),
                   "--output", str(run / "proofs")]),
    ]
    results = []
    for name, arguments in stages:
        result = subprocess.run([sys.executable, "-I", "-B", str(here / (name + ".py")), *arguments],
                                capture_output=True, timeout=800)
        (run / (name + ".stdout.txt")).write_bytes(result.stdout)
        (run / (name + ".stderr.txt")).write_bytes(result.stderr)
        results.append({"stage": name, "exit_code": result.returncode,
                        "stdout_sha256": sha256(result.stdout).hexdigest(),
                        "stderr_sha256": sha256(result.stderr).hexdigest()})
        print(json.dumps(results[-1]), flush=True)
        if result.stdout:
            print(result.stdout.decode(), end="", flush=True)
        if result.stderr:
            print(result.stderr.decode(), end="", file=sys.stderr, flush=True)
        if result.returncode:
            break
    complete = len(results) == 3 and results[-1]["exit_code"] == 0
    report = {"schema": "hepta.hia.u64-shr-research-run.v1", "stages": results,
              "complete": complete, "native_candidate_calls": 0,
              "installed_or_selected": False, "production_qualified": False}
    (run / "RUN_RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    raise SystemExit(0 if complete else 1)


if __name__ == "__main__":
    main()
