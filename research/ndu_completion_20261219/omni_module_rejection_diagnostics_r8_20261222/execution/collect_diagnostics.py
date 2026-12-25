"""SOURCE ONLY: one fixed diagnostic child and the original owned lifecycle."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

NAMES = ("PROTOCOL_ZH.md", "source/loaded_closure.py", "source/worker.py",
         "source/official_wheels.py", "source/torch_overlay.py",
         "regression/check_module_diagnostics.py", "regression/PROTOCOL_ZH.md",
         "execution/runtime_gate.py", "execution/prepare_identity.py", "execution/run_child.py",
         "execution/collect_diagnostics.py", "execution/EXECUTION_PROTOCOL_ZH.md",
         "runtime/ownership.py")
COUNTS = {"cases": 12, "observe_calls": 14, "accepted_cases": 2, "rejected_or_fault_cases": 10}
LIMITS = {"child_wait_seconds": 60, "leader_reap_seconds": 5, "adopted_drain_seconds": 5, "supervisor_seconds": 120}
CASES = ("trusted", "virtual", "unowned", "missing", "symlink", "trusted_mismatch", "bytecode",
         "snapshot_io", "rejection_io", "close_failure", "budget", "unicode")


def need(ok, code):
    if not ok:
        raise ValueError(code)


def identity(path):
    need(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, "ordinary single-link input/output")
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def closed_files(root):
    files = {}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink() and (path.is_file() or path.is_dir()), "ordinary closed tree")
        if path.is_file():
            files[str(path.relative_to(root))] = identity(path)
    return files


def before_import(args):
    stage = args.stage
    need(stage == stage.resolve() and Path(__file__).resolve() == stage / "execution/collect_diagnostics.py",
         "actual fixed entry")
    need(identity(stage / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha256, "freeze before import")
    frozen = json.loads((stage / "SOURCE_FREEZE.json").read_bytes())
    need(frozen["schema"] == "hepta.omni.r8.diagnostics.freeze.v1" and frozen["counts"] == COUNTS and
         frozen["limits"] == LIMITS and set(frozen["files"]) == set(NAMES), "frozen finite contract")
    actual = closed_files(stage)
    need(set(actual) == set(NAMES) | {"SOURCE_FREEZE.json"} and
         {n: actual[n] for n in NAMES} == frozen["files"], "closed sources before first helper import")
    need(identity(args.receipt)["sha256"] == args.receipt_sha256, "actual publication receipt")
    receipt = json.loads(args.receipt.read_bytes())
    need(receipt["schema"] == "hepta.omni.r8.diagnostics.publication.v1" and
         receipt["repository"] == "TrillionniumFoundation/hepta-private-ci" and
         receipt["source_publication"] == args.publication and len(args.publication) == 40 and
         all(c in "0123456789abcdef" for c in args.publication), "fixed publication")
    need(receipt["actual_ls_remote"] == {"exit_code": 0, "observed_commit": args.publication} and
         set(receipt["files"]) == set(actual), "actual ref and complete readback")
    for name, row in receipt["files"].items():
        raw = (stage / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        need(all(row[k] == actual[name][k] for k in ("bytes", "sha256")) and
             row["git_blob_sha"] == blob and row["content_equal"] is True and row["git_blob_equal"] is True,
             "actual published bytes:" + name)
    return frozen, actual


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def check_child(output, frozen):
    child = output / "child"
    members = closed_files(child)
    need(len(members) <= 256 and sum(row["bytes"] for row in members.values()) <= 16 << 20, "finite output bound")
    manifest = json.loads((child / "MANIFEST.json").read_bytes())
    need(manifest["files"] == {n: row for n, row in members.items() if n != "MANIFEST.json"}, "complete child manifest")
    saved = json.loads((child / "RESULT.json").read_bytes())
    need(saved["passed"] is True and {name: saved[name] for name in COUNTS} == COUNTS, "actual finite counts")
    need([row["case"] for row in saved["records"]] == list(CASES), "all fixed cases in order")
    attempts = [attempt for row in saved["records"] for attempt in row["attempts"]]
    need(len(attempts) == 14 and sum(row["accepted"] for row in attempts) == 2, "actual observations")
    need(saved["model_calls"] == saved["GPU_allocations"] == 0 and saved["active_attempt"] is None, "closed finite scope")
    expected = {n.removeprefix("source/"): row for n, row in frozen["files"].items() if n.startswith("source/")}
    need(saved["source_before"] == saved["source_after"] == expected, "checker exact four identities")
    runtime = json.loads((output / "CHILD_RUNTIME.json").read_bytes())
    need(runtime["passed"] is True and runtime["checker_entered"] is True and runtime["checker_exit"] == 0,
         "child entry and exit")
    need(runtime["source_before"] == runtime["source_after"] == frozen["files"] and
         runtime["runtime_before"]["files"] == runtime["runtime_after"]["files"] == frozen["runtime"]["files"],
         "child source and runtime unchanged")
    return {"counts": COUNTS, "checks": saved["checks"], "manifest": members["MANIFEST.json"],
            "result": members["RESULT.json"], "runtime": identity(output / "CHILD_RUNTIME.json")}


def main():
    parser = argparse.ArgumentParser()
    for name in ("stage", "receipt", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "receipt-sha256", "publication"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    args.stage, args.output, args.receipt = args.stage.absolute(), args.output.absolute(), args.receipt.absolute()
    need(not args.output.exists() and not args.output.is_symlink() and
         not args.output.is_relative_to(args.stage) and not args.stage.is_relative_to(args.output), "new owned output")
    need(sys.pycache_prefix == str(args.output / "parent_cache"), "new parent cache prefix")
    args.output.mkdir(); (args.output / "parent_cache").mkdir(); (args.output / "child_cache").mkdir()
    started, events, io_errors, cleanup_errors = time.monotonic(), [], [], []
    streams, owner, gate, frozen, before = [], None, None, None, None
    result = {"schema": "hepta.omni.r8.diagnostic-owned.v1", "passed": False, "actual_child_exit": None,
              "timed_out": None, "planned": COUNTS, "publication": args.publication,
              "freeze_sha256": args.freeze_sha256, "actual_outer_exit_zero_required": True}
    journal = (args.output / "events.jsonl").open("xb")
    def emit(row):
        events.append(row)
        try:
            raw = (json.dumps(row, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
            need(journal.tell() + len(raw) <= 1 << 20, "owner journal bound")
            journal.write(raw); journal.flush(); os.fsync(journal.fileno())
        except BaseException as exc:
            io_errors.append({"stage": "journal", "type": type(exc).__name__, "message": str(exc)})
    old_term = signal.getsignal(signal.SIGTERM)
    def terminated(signum, frame):
        raise RuntimeError("outer_termination_requested")
    signal.signal(signal.SIGTERM, terminated)
    try:
        frozen, before = before_import(args)
        gate = load("r8_runtime_gate", args.stage / "execution/runtime_gate.py")
        gate.DEADLINE = started + 40
        gate.need(tuple(gate.NAMES) == NAMES, "same declared source set")
        gate.stage_identity(args.stage, frozen["files"], frozen=True)
        allowed = {str(args.stage / n) for n in NAMES if n.endswith(".py")}
        result["source_before"] = before
        result["runtime_before"] = gate.verify_runtime(frozen["runtime"], args.output / "parent_cache", allowed)
        owner = load("r8_fixed_owner", args.stage / "runtime/ownership.py").Owner(emit)
        owner.prepare()
        need(not io_errors and time.monotonic() < started + 40, "admit child with cleanup reserve")
        command = [sys.executable, "-I", "-S", "-B", "-X", "pycache_prefix=" + str(args.output / "child_cache"),
                   str(args.stage / "execution/run_child.py"), "--stage", str(args.stage),
                   "--output", str(args.output / "child"), "--report", str(args.output / "CHILD_RUNTIME.json"),
                   "--freeze-sha256", args.freeze_sha256]
        save(args.output / "CHILD_REQUEST.json", {"argv": command, "limits": LIMITS})
        streams = [(args.output / name).open("xb") for name in ("stdout.bin", "stderr.bin")]
        need(time.monotonic() < started + 40, "launch within reserved window")
        owner.launch(command, *streams)
        need(not io_errors, "owner launch journal")
        result["timed_out"] = owner.wait_leader(60)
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
        for stream in streams:
            for name, action in (("flush", stream.flush), ("fsync", lambda s=stream: os.fsync(s.fileno())),
                                 ("close", stream.close)):
                try: action()
                except BaseException as exc: io_errors.append({"stage": "stream_" + name, "error": repr(exc)})
        try:
            need(gate is not None and before is not None, "initial gate reached")
            gate.DEADLINE = started + 115
            result["source_after"] = closed_files(args.stage)
            need(result["source_after"] == before, "all source/freeze bytes unchanged")
            gate.stage_identity(args.stage, frozen["files"], frozen=True)
            result["runtime_after"] = gate.verify_runtime(frozen["runtime"], args.output / "parent_cache", allowed)
            need(result["runtime_after"]["files"] == result["runtime_before"]["files"], "runtime bytes unchanged")
            need(all((args.output / name).stat().st_size <= 1 << 20 for name in ("stdout.bin", "stderr.bin")),
                 "completed stream size bound")
            result["observed"] = check_child(args.output, frozen)
        except BaseException as exc:
            cleanup_errors.append({"action": "saved_output_or_identity", "error": repr(exc)})
        emit({"event": "collector_finishing", "actual_child_exit": result["actual_child_exit"]})
        for name, action in (("flush", journal.flush), ("fsync", lambda: os.fsync(journal.fileno())),
                             ("close", journal.close)):
            try: action()
            except BaseException as exc: io_errors.append({"stage": "journal_" + name, "error": repr(exc)})
        signal.signal(signal.SIGTERM, old_term)
        done = result.get("descendant_cleanup", {})
        complete = (result["actual_child_exit"] is not None and done.get("complete") is True and
                    done.get("final_waitid") == "ECHILD" and not io_errors)
        result.update(output_complete=complete, events=events, io_errors=io_errors, cleanup_errors=cleanup_errors,
                      elapsed_seconds=time.monotonic() - started)
        result["passed"] = (complete and result["actual_child_exit"] == 0 and result["timed_out"] is False and
                            done.get("observed") == [] and not cleanup_errors and "error" not in result)
        save(args.output / "RESULT.json", result)
        save(args.output / "MANIFEST.json", {"output_complete": complete, "files": closed_files(args.output)})
    print(json.dumps({k: result.get(k) for k in ("passed", "actual_child_exit", "timed_out", "output_complete", "observed")},
                     sort_keys=True), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
