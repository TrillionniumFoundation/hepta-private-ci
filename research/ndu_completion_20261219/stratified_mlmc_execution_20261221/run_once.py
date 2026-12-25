"""Own one saved-law analysis child. Upstream actual tool exit is still required."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
NAMES = ("run_once.py", "outer_common.py", "EXECUTION_PROTOCOL_ZH.md")
ROOTS = ("original_run", "original_execution", "original_source", "cost_run", "cost_source", "receipts")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "Ordinary bootstrap file")
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    for key in (*ROOTS, "source", "owner", "output", "publication_receipt"):
        parser.add_argument("--" + key.replace("_", "-"), required=True, type=Path)
    for key in ("science_freeze_sha256", "execution_freeze_sha256", "publication", "publication_receipt_sha256"):
        parser.add_argument("--" + key.replace("_", "-"), required=True)
    args = parser.parse_args()
    need(Path(__file__).absolute() == HERE / "run_once.py" and not Path(__file__).is_symlink(), "Actual entry")
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize, "I/S/B with assertions")
    need(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "Publication metadata format")
    need({p.name for p in HERE.iterdir()} == set(NAMES) | {"SOURCE_FREEZE.json"}, "Closed bootstrap directory")
    need(identity(HERE / "SOURCE_FREEZE.json")["sha256"] == args.execution_freeze_sha256, "Outer freeze identity")
    outer_freeze = json.loads((HERE / "SOURCE_FREEZE.json").read_bytes())
    need({n: identity(HERE / n) for n in NAMES} == outer_freeze["sources"], "All outer bytes before local helper import")
    common = load("stratified_outer_common", HERE / "outer_common.py")
    output = args.output.absolute()
    protected = (HERE, args.source.absolute(), args.owner.absolute().parent, *(getattr(args, n).absolute() for n in ROOTS))
    need(output == output.resolve() and all(output != p and p not in output.parents and output not in p.parents for p in protected),
         "Fresh output separate from all retained roots")
    space = os.statvfs(output.parent)
    need(space.f_bavail * space.f_frsize >= common.LIMITS["required_free_bytes"], "Actual output free-space gate")
    output.mkdir(mode=0o700)
    journal = (output / "ownership_events.jsonl").open("x", encoding="utf-8")
    started, errors, io_errors, events, streams = time.monotonic(), [], [], [], []
    owner = before = after = child_exit = cleanup = validated = freeze = bindings = None
    timed_out = kernel_terminal = command = None

    def emit(event):
        record = {"index": len(events) + 1, **event}
        events.append(record)
        try:
            journal.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except Exception as exc:
            io_errors.append({"stage": "event", "type": type(exc).__name__, "detail": str(exc)})

    def failure(stage, exc):
        errors.append({"stage": stage, "type": type(exc).__name__, "detail": str(exc), "traceback": traceback.format_exc()})
        emit({"event": "execution_failure", "stage": stage, "type": type(exc).__name__, "detail": str(exc)})

    try:
        freeze, bindings, before = common.verify(args, outer_freeze)
        flags = freeze["runtime"]["required_flags"]
        need(flags == ["-I", "-S", "-B", "-X", "pycache_prefix=" + freeze["runtime"]["pycache_prefix"]], "Fixed actual child flags")
        command = [sys.executable, *flags, str(args.source.absolute() / "compare_stratified.py")]
        for key in ROOTS:
            command.extend(["--" + key.replace("_", "-"), str(getattr(args, key).absolute())])
        command.extend(["--output", str(output / "science"), "--freeze-sha256", args.science_freeze_sha256,
                        "--publication", args.publication, "--publication-receipt", str(args.publication_receipt.absolute())])
        common.put(output / "START.json", {"publication": args.publication, "command": command,
                   "science_freeze_sha256": args.science_freeze_sha256, "execution_freeze_sha256": args.execution_freeze_sha256,
                   "publication_receipt": before["frozen"]["publication_receipt"], "actual_output": str(output),
                   "input_roots": freeze["root_paths"], "limits": common.LIMITS,
                   "output_free_bytes_at_prelaunch": space.f_bavail * space.f_frsize,
                   "time_unix_ns": time.time_ns(), "external_supervisor_proof_required": True})
        ownership = load("stratified_owned_process", args.owner.absolute())
        owner = ownership.Owner(emit)
        owner.prepare()
        need(not io_errors, "Durable prelaunch journal")
        stdout = (output / "stdout.log").open("xb"); streams.append(stdout)
        stderr = (output / "stderr.log").open("xb"); streams.append(stderr)
        owner.launch(command, stdout, stderr)
        need(not io_errors, "Durable launch journal")
        timed_out = owner.wait_leader(common.LIMITS["child_wait_seconds"])
        if timed_out:
            errors.append({"stage": "wait", "type": "Timeout", "detail": "Owned child exceeded 660-second wait"})
    except BaseException as exc:
        failure("execute", exc)
    finally:
        if owner is not None and owner.process is not None:
            if not owner.group_attempted and not owner.reaped:
                try:
                    owner.terminate_group_once()
                except BaseException as exc:
                    failure("terminate_owned_group", exc)
            if not owner.reaped:
                try:
                    child_exit = owner.reap_leader()
                except BaseException as exc:
                    failure("actual_popen_wait", exc)
            if owner.reaped:
                try:
                    cleanup = owner.drain_adopted()
                except BaseException as exc:
                    failure("drain_own_adopted", exc)
        for stream in streams:
            try:
                stream.flush(); os.fsync(stream.fileno())
            except Exception as exc:
                io_errors.append({"stage": "child_stream_sync", "type": type(exc).__name__, "detail": str(exc)})
            try:
                stream.close()
            except Exception as exc:
                io_errors.append({"stage": "child_stream_close", "type": type(exc).__name__, "detail": str(exc)})
    try:
        if before is not None:
            _, _, after = common.verify(args, outer_freeze)
            need(before["frozen"] == after["frozen"], "Complete source/runtime/input before/after")
        observed = [e["info"] for e in events if e["event"] == "leader_observed_unreaped" and e.get("info") is not None]
        kernel_terminal = observed[-1] if observed else None
        need(child_exit == 0 and timed_out is False and kernel_terminal is not None
             and kernel_terminal["si_pid"] == owner.process.pid
             and kernel_terminal["si_code"] == os.CLD_EXITED and kernel_terminal["si_status"] == 0, "Real kernel terminal plus actual wait zero")
        need(cleanup is not None and cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD"
             and cleanup["observed"] == [], "Owned child set empty")
        validated = common.check_output(output / "science", args, bindings)
    except BaseException as exc:
        failure("closure_validation", exc)
    emit({"event": "execution_closed", "actual_child_exit": child_exit, "timed_out": timed_out,
          "cleanup": cleanup, "validation_complete": validated is not None,
          "errors_before_close": len(errors), "io_errors_before_close": len(io_errors)})
    try:
        journal.flush(); os.fsync(journal.fileno())
    except Exception as exc:
        io_errors.append({"stage": "journal_final_sync", "type": type(exc).__name__, "detail": str(exc)})
    try:
        journal.close()
    except Exception as exc:
        io_errors.append({"stage": "journal_close", "type": type(exc).__name__, "detail": str(exc)})
    passed = not errors and not io_errors and validated is not None
    common.put(output / "CHILD_WAIT.json", {"actual_popen_wait_exit": child_exit, "kernel_terminal": kernel_terminal,
               "timed_out": timed_out, "descendant_cleanup": cleanup,
               "actual_processes_started": int(owner is not None and owner.process is not None)})
    common.put(output / "RESULT.json", {"schema": "hepta.mlmc-stratified.execution.v1", "passed": passed,
               "intended_exit_code": 0 if passed else 1, "actual_outer_exit_requires_external_receipt": True,
               "publication": args.publication, "science_freeze_sha256": args.science_freeze_sha256,
               "execution_freeze_sha256": args.execution_freeze_sha256, "actual_child_exit": child_exit,
               "timed_out": timed_out, "descendant_cleanup": cleanup, "events": events,
               "kernel_terminal": kernel_terminal, "errors": errors, "io_errors": io_errors,
               "identity_before": before, "identity_after": after, "scientific_output": validated,
               "wall_seconds": time.monotonic() - started, "automatic_retry": False})
    files = {str(p.relative_to(output)): common.identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
    common.put(output / "MANIFEST.json", {"output_complete": passed, "files": files})
    print(json.dumps({"passed": passed, "actual_child_exit": child_exit, "timed_out": timed_out}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
