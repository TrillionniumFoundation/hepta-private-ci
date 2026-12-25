"""One metadata regression with the frozen Owner and actual child wait."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback


def require(ok, code):
    if not ok:
        raise ValueError(code)


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), "ordinary_identity_file")
    raw = p.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "inputs", "checker", "parser-wheel", "receipt", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "checker-sha256", "collector-sha256", "receipt-sha256", "publication"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
            not sys.flags.optimize, "isolated_unoptimized_no_site_no_write_pyc")
    require(not args.output.exists() and not args.output.is_symlink(), "new_owned_result")
    require(Path(sys.pycache_prefix or "") == args.output / "parent_cache", "new_parent_cache_path")
    args.output.mkdir()
    (args.output / "parent_cache").mkdir()
    started = time.monotonic()
    events, io_errors, cleanup_errors = [], [], []
    journal = (args.output / "events.jsonl").open("xb")
    streams, owner, verify = [], None, None
    result = {"schema": "hepta.omni.r6.regression-owned.v1", "passed": False, "timed_out": None,
              "actual_child_exit": None, "planned_cases": 27, "planned_accepted": 10,
              "planned_rejected": 17, "model_calls": 0, "GPU_allocations": 0,
              "publication": args.publication, "source_freeze_sha256": args.freeze_sha256}
    def emit(row):
        events.append(row)
        try:
            raw = (json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
            require(journal.tell() + len(raw) <= 1 << 20, "bounded_owner_journal")
            journal.write(raw); journal.flush(); os.fsync(journal.fileno())
        except BaseException as exc:
            io_errors.append(repr(exc))
    try:
        require(identity(__file__)["sha256"] == args.collector_sha256, "fixed_collector_bytes")
        require(identity(args.checker)["sha256"] == args.checker_sha256, "fixed_checker_bytes")
        require(identity(args.source / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha256, "fixed_freeze")
        freeze = json.loads((args.source / "SOURCE_FREEZE.json").read_bytes())
        require(len(freeze["sources"]) == 21 and len(freeze["inputs"]) == 30, "all_frozen_members")
        require({p.name for p in args.source.iterdir()} == set(freeze["sources"]) | {"SOURCE_FREEZE.json"},
                "closed_source_before_import")
        for name, row in freeze["sources"].items():
            require(identity(args.source / name) == row, "source_bytes_before_import:" + name)
        sys.path.insert(0, str(args.source))
        from full_common import verify
        from launch import publication_gate
        result["identity_before"] = verify(args.source, args.inputs, args.freeze_sha256)
        result["publication_receipt"] = publication_gate(args.source, args.receipt,
            args.receipt_sha256, args.publication)
        owner_path = args.inputs / "runtime/ownership.py"
        require(identity(owner_path) == {"bytes": 7343,
                "sha256": "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"}, "fixed_owner")
        require(identity(args.parser_wheel) == {"bytes": 140049,
                "sha256": "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2"},
                "fixed_parser_wheel")
        spec = importlib.util.spec_from_file_location("r6_fixed_owner", owner_path)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        owner = module.Owner(emit)
        owner.prepare(); require(not io_errors, "owner_prepare_journal")
        child = args.output / "child"
        command = [sys.executable, "-I", "-S", "-B", "-X", "pycache_prefix=" + str(child / "pycache"),
                   str(args.checker), "--source", str(args.source), "--output", str(child),
                   "--parser-wheel", str(args.parser_wheel), "--freeze-sha256", args.freeze_sha256,
                   "--checker-sha256", args.checker_sha256]
        save(args.output / "CHILD_REQUEST.json", {"argv": command, "owner_wait_seconds": 70})
        streams = [(args.output / name).open("xb") for name in ("stdout.bin", "stderr.bin")]
        owner.launch(command, *streams); require(not io_errors, "owner_launch_journal")
        result["timed_out"] = owner.wait_leader(70)
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        if owner is not None and owner.process is not None:
            for name, action in (("group", owner.terminate_group_once), ("wait", owner.reap_leader),
                                 ("adopted", owner.drain_adopted)):
                try:
                    value = action()
                    if name == "wait": result["actual_child_exit"] = value
                    if name == "adopted": result["descendant_cleanup"] = value
                except BaseException as exc:
                    cleanup_errors.append({"action": name, "error": repr(exc)})
        for f in streams:
            try: f.flush(); os.fsync(f.fileno()); f.close()
            except BaseException as exc: io_errors.append(repr(exc))
        try:
            require(verify is not None, "source_gate_reached")
            result["identity_after"] = verify(args.source, args.inputs, args.freeze_sha256)
            require(result.get("identity_before") == result["identity_after"], "unchanged_scope")
            require(identity(args.checker)["sha256"] == args.checker_sha256 and
                    identity(__file__)["sha256"] == args.collector_sha256, "unchanged_checker_and_collector")
            require(not any((args.output / "parent_cache").rglob("*")), "parent_cache_remains_empty")
            saved = json.loads((args.output / "child/RESULT.json").read_bytes())
            result["child_result_identity"] = identity(args.output / "child/RESULT.json")
            require(saved["passed"] is True and saved["actual_cases"] == 27 and
                    saved["actual_accepted"] == 10 and saved["actual_rejected"] == 17 and
                    saved["torch_imported"] is False, "all_fixed_observed_cases")
            result["observed_cases"] = {k: saved[k] for k in ("actual_cases", "actual_accepted", "actual_rejected")}
        except BaseException as exc:
            cleanup_errors.append({"action": "saved_result_or_identity", "error": repr(exc)})
        emit({"event": "collector_finishing", "actual_child_exit": result["actual_child_exit"]})
        try: journal.flush(); os.fsync(journal.fileno()); journal.close()
        except BaseException as exc: io_errors.append(repr(exc))
        result.update(events=events, io_errors=io_errors, cleanup_errors=cleanup_errors,
                      elapsed_seconds=time.monotonic() - started)
        done = result.get("descendant_cleanup", {})
        result["output_complete"] = (result["actual_child_exit"] is not None and done.get("complete") is True
                                     and done.get("final_waitid") == "ECHILD" and not io_errors)
        result["passed"] = (result["output_complete"] and result["actual_child_exit"] == 0 and
                            result["timed_out"] is False and done.get("observed") == [] and
                            not cleanup_errors and "error" not in result)
        save(args.output / "RESULT.json", result)
        members = {}
        for f in sorted(args.output.rglob("*")):
            require(not f.is_symlink(), "ordinary_saved_output")
            if f.is_file(): members[str(f.relative_to(args.output))] = identity(f)
        save(args.output / "MANIFEST.json", {"output_complete": result["output_complete"], "files": members})
    print(json.dumps({k: result.get(k) for k in
          ("passed", "actual_child_exit", "timed_out", "observed_cases", "output_complete")}), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
