"""Outer timing includes interpreter startup, imports and all study work."""
from pathlib import Path
import argparse
import json
import resource
import subprocess
import sys
import time

import typed_policy as p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["prepare", "evaluate"])
    parser.add_argument("output", type=Path)
    parser.add_argument("logs", type=Path)
    args = parser.parse_args()
    args.logs.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, str(Path(__file__).parent / "run_study.py"), args.phase, str(args.output)]
    p.save_new(args.logs / "COMMAND.json", {"argv": command, "protocol_sha256": p.sha(Path(__file__).parent / "PROTOCOL.json")})
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter_ns()
    with (args.logs / "stdout.log").open("xb") as stdout, (args.logs / "stderr.log").open("xb") as stderr:
        result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
    wall = time.perf_counter_ns() - started
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"returncode": result.returncode, "whole_child_wall_ns": wall,
               "whole_child_cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
               "includes_interpreter_imports_model_and_environment": True,
               "stderr_sha256": p.sha(args.logs / "stderr.log"),
               "stdout_sha256": p.sha(args.logs / "stdout.log")}
    p.save_new(args.logs / "EXECUTION.json", receipt)
    print(json.dumps(receipt))
    if result.returncode:
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
