"""Optional v2 collection of unchanged v1 native child modes; plan by default."""
from pathlib import Path
import argparse
import importlib.util
import json
import platform
import signal
import sys
from collector import Collector


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute-v1-cases", action="store_true")
    parser.add_argument("--output")
    args = parser.parse_args()
    if not args.execute_v1_cases:
        print(json.dumps({"mode": "plan_only", "native_children_started": 0,
                          "scope": "Optional collection adapter; existing v1 results remain unchanged"}))
        return 0
    if not args.output or platform.machine() != "x86_64" or sys.platform != "linux":
        raise ValueError("Explicit new output directory and Linux x86_64 required")
    parent = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location("frozen_verify_wide_v1", parent / "verify_wide.py")
    frozen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frozen)
    freeze, binding, library = frozen.verify_inputs()
    c = Collector(args.output)
    command = [sys.executable, str(parent / "verify_wide.py")]
    def check_positive(stdout, stderr):
        result = json.loads(stdout.read_bytes())
        return {"passed": result.get("count") == freeze["positive_cases"] and result.get("all_passed") is True,
                "count": result.get("count")}
    positive = c.run("positive", command + ["--mode", "positive"],
                     preexec_fn=frozen.child_limits, validate=check_positive)
    if positive["passed"]:
        for index, _ in enumerate(frozen.load_json(parent / "trap_cases.json")):
            c.run("trap_%02d" % index, command + ["--mode", "trap", "--trap-index", str(index)],
                  expected_returncodes=(-signal.SIGABRT,), preexec_fn=frozen.child_limits)
    result = c.finish("New subprocess evidence only; binary provenance requires the separate original binding chain")
    return 0 if result["all_expected_outcomes"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
