"""SOURCE ONLY: runtime verification before and after the fixed finite checker."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys
import time
import traceback


def main():
    parser = argparse.ArgumentParser()
    for name in ("stage", "output", "report"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    stage = args.stage.resolve(strict=True)
    started, gate, before = time.monotonic(), None, None
    result = {"passed": False, "checker_exit": None, "checker_entered": False}
    previous_argv = sys.argv[:]
    try:
        raw = (stage / "SOURCE_FREEZE.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
            raise ValueError("fixed_freeze_before_child_helper")
        frozen = json.loads(raw)
        path = stage / "execution/runtime_gate.py"
        data = path.read_bytes()
        if {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != frozen["files"]["execution/runtime_gate.py"]:
            raise ValueError("fixed_runtime_helper_before_import")
        spec = importlib.util.spec_from_file_location("r8_runtime_gate", path)
        gate = importlib.util.module_from_spec(spec); sys.modules[spec.name] = gate
        spec.loader.exec_module(gate)
        gate.DEADLINE = started + 59
        before = gate.stage_identity(stage, frozen["files"], frozen=True)
        allowed = {str(stage / n) for n in gate.NAMES if n.endswith(".py")}
        cache = args.output.parent / "child_cache"
        gate.need(args.report == args.output.parent / "CHILD_RUNTIME.json" and
                  not args.report.exists() and not args.output.exists() and
                  not args.output.is_relative_to(stage), "new_child_paths")
        result["runtime_before"] = gate.verify_runtime(frozen["runtime"], cache, allowed)
        result["source_before"] = before
        checker = stage / "regression/check_module_diagnostics.py"
        sys.argv = [str(checker), "--source", str(stage / "source"), "--output", str(args.output)]
        result["checker_entered"] = True
        try:
            runpy.run_path(str(checker), run_name="__main__")
        except SystemExit as exc:
            if type(exc.code) is not int:
                raise ValueError("integer_checker_exit")
            result["checker_exit"] = exc.code
        else:
            raise ValueError("checker_must_explicitly_exit")
        result["passed"] = result["checker_exit"] == 0
    except BaseException as exc:
        result.update(passed=False, failure_type=type(exc).__name__, failure=str(exc), traceback=traceback.format_exc())
    finally:
        sys.argv = previous_argv
        try:
            if gate is None or before is None:
                raise ValueError("child_source_gate_not_closed")
            gate.need(gate.identity(stage / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha256, "freeze_unchanged")
            result["source_after"] = gate.stage_identity(stage, frozen["files"], frozen=True)
            gate.need(result["source_after"] == before, "child_sources_unchanged")
            result["runtime_after"] = gate.verify_runtime(frozen["runtime"], cache, allowed)
        except BaseException:
            result.update(passed=False, final_error=traceback.format_exc())
        result["elapsed_seconds"] = time.monotonic() - started
        raw = (json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
        with args.report.open("xb") as stream:
            stream.write(raw); stream.flush()
            import os
            os.fsync(stream.fileno())
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
