"""SOURCE ONLY: create one identity freeze; never import or run the checker."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback


def main():
    parser = argparse.ArgumentParser()
    for name in ("stage", "plan", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    stage, output = args.stage.absolute(), args.output.absolute()
    if output.exists() or output.is_symlink() or output.is_relative_to(stage):
        raise ValueError("new_metadata_output")
    if sys.pycache_prefix != str(output / "cache"):
        raise ValueError("new_metadata_cache_prefix")
    output.mkdir(); (output / "cache").mkdir()
    started = time.monotonic()
    result, gate = {"passed": False, "candidate_imported": False, "fixture_calls": 0}, None
    try:
        raw = args.plan.read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.plan_sha256:
            raise ValueError("fixed_source_plan")
        plan = json.loads(raw)
        path = stage / "execution/runtime_gate.py"
        data = path.read_bytes()
        if {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != plan["files"]["execution/runtime_gate.py"]:
            raise ValueError("runtime_helper_before_import")
        spec = importlib.util.spec_from_file_location("r8_runtime_gate", path)
        gate = importlib.util.module_from_spec(spec); sys.modules[spec.name] = gate
        spec.loader.exec_module(gate)
        gate.DEADLINE = started + 60
        before = gate.stage_identity(stage, plan["files"], frozen=False)
        allowed = {str(stage / n) for n in gate.NAMES if n.endswith(".py")}
        runtime = gate.capture_runtime(output / "cache", allowed)
        after_runtime = gate.verify_runtime(runtime, output / "cache", allowed)
        after = gate.stage_identity(stage, plan["files"], frozen=False)
        gate.need(before == after, "metadata source unchanged")
        frozen = {"schema": "hepta.omni.r8.diagnostics.freeze.v1", "files": before, "runtime": runtime,
                  "plan_identity": {"bytes": len(raw), "sha256": args.plan_sha256},
                  "parent_publication": "44204128046093579d807f25f9e99a7b19596fc2",
                  "counts": {"cases": 12, "observe_calls": 14, "accepted_cases": 2, "rejected_or_fault_cases": 10},
                  "limits": {"child_wait_seconds": 60, "leader_reap_seconds": 5,
                             "adopted_drain_seconds": 5, "supervisor_seconds": 120}}
        gate.write(stage / "SOURCE_FREEZE.json", frozen)
        gate.stage_identity(stage, before, frozen=True)
        result.update(passed=True, source_before=before, source_after=after,
                      runtime_files=len(runtime["files"]), runtime_links=runtime["stdlib_links"],
                      runtime_after=after_runtime, freeze=gate.identity(stage / "SOURCE_FREEZE.json"))
    except BaseException as exc:
        result.update(failure_type=type(exc).__name__, failure=str(exc), traceback=traceback.format_exc())
    finally:
        result["elapsed_seconds"] = time.monotonic() - started
        with (output / "RESULT.json").open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")
            stream.flush()
            import os
            os.fsync(stream.fileno())
    print(json.dumps({"passed": result["passed"], "fixture_calls": 0, "freeze": result.get("freeze")}), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
