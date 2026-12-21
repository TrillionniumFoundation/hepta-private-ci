"""Own one fixed critic child; only the caller's real terminal closes this outer."""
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
NAMES = ("collect.py", "outer_common.py", "EXECUTION_PROTOCOL.md")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "ordinary bootstrap file")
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
    for key in ("science", "owner", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    for key in ("science-freeze-sha256", "execution-freeze-sha256", "publication"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    need(Path(__file__).absolute() == HERE / "collect.py" and not Path(__file__).is_symlink(), "actual fixed entry")
    need(sys.flags.isolated == 1 and sys.flags.no_site == 1
         and sys.dont_write_bytecode and not sys.flags.optimize, "I/S/B and assertions")
    need(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "publication")
    need({p.name for p in HERE.iterdir()} == set(NAMES) | {"SOURCE_FREEZE.json"}, "closed bootstrap directory")
    need(identity(HERE / "SOURCE_FREEZE.json")["sha256"] == args.execution_freeze_sha256, "outer freeze digest")
    outer_freeze = json.loads((HERE / "SOURCE_FREEZE.json").read_text())
    need({n: identity(HERE / n) for n in NAMES} == outer_freeze["sources"], "all outer source bytes")
    common = load("critic_outer_common", HERE / "outer_common.py")
    output, fixed = args.output.absolute(), HERE.parent
    need(output == output.resolve() and output != fixed and fixed not in output.parents
         and output not in fixed.parents, "fresh output outside protected fixed tree")
    output.mkdir(parents=True, exist_ok=False)
    journal = (output / "ownership_events.jsonl").open("x", encoding="utf-8")
    started, errors, io_errors, event_count = time.monotonic(), [], [], 0
    owner = before = after = child_exit = cleanup = validated = freeze = bindings = None
    timed_out, streams, command = None, [], None

    def emit(event):
        nonlocal event_count
        event_count += 1
        try:
            journal.write(json.dumps({"index": event_count, **event}, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except Exception as exc:
            io_errors.append({"stage": "event", "type": type(exc).__name__, "detail": str(exc)})
            # Never interrupt owned cleanup merely because durable journaling failed.

    def failure(where, exc):
        errors.append({"stage": where, "type": type(exc).__name__, "detail": str(exc),
                       "traceback": traceback.format_exc()})
        emit({"event": "execution_failure", "stage": where, "type": type(exc).__name__, "detail": str(exc)})

    try:
        freeze, bindings, before = common.verify(args, outer_freeze)
        flags = freeze["runtime"]["required_flags"]
        need(flags == ["-I", "-S", "-B", "-X", "pycache_prefix=" + freeze["runtime"]["pycache_prefix"]],
             "fixed child flags")
        command = [sys.executable, *flags, str(args.science.absolute() / "check_critic.py"),
                   "--freeze-sha256", args.science_freeze_sha256, "--publication", args.publication,
                   "--output", str(output / "science")]
        common.put(output / "START.json", {"publication": args.publication, "command": command,
                   "science_freeze_sha256": args.science_freeze_sha256,
                   "execution_freeze_sha256": args.execution_freeze_sha256,
                   "limits": common.LIMITS, "resource_limits_scope": "Required H request; actual tool receipt is external.",
                   "time_unix_ns": time.time_ns()})
        ownership = load("critic_owned_process", args.owner.absolute())
        owner = ownership.Owner(emit)
        owner.prepare()
        need(not io_errors, "durable prelaunch journal")
        stdout = (output / "stdout.log").open("xb")
        streams.append(stdout)
        stderr = (output / "stderr.log").open("xb")
        streams.append(stderr)
        owner.launch(command, stdout, stderr)
        need(not io_errors, "durable launch journal")
        timed_out = owner.wait_leader(180)
        if timed_out:
            errors.append({"stage": "wait", "type": "Timeout", "detail": "owned child exceeded 180-second wait"})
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
                    failure("drain_own_adopted_children", exc)
        for stream in streams:
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except Exception as exc:
                io_errors.append({"stage": "child_stream_sync", "type": type(exc).__name__, "detail": str(exc)})
            try:
                stream.close()
            except Exception as exc:
                io_errors.append({"stage": "child_stream_close", "type": type(exc).__name__, "detail": str(exc)})
    try:
        if before is not None:
            _, _, after = common.verify(args, outer_freeze)
            need(before["frozen"] == after["frozen"], "outer full before/after identities")
        need(child_exit == 0 and timed_out is False, "real child wait zero without timeout")
        need(cleanup is not None and cleanup["complete"] is True
             and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == [], "own child set empty")
        validated = common.check_output(output / "science", args, freeze, bindings)
    except BaseException as exc:
        failure("closure_validation", exc)
    emit({"event": "execution_closed", "child_exit_code": child_exit, "timed_out": timed_out,
          "cleanup": cleanup, "validation_complete": validated is not None,
          "errors_before_close": len(errors), "io_errors_before_close": len(io_errors)})
    try:
        journal.flush()
        os.fsync(journal.fileno())
    except Exception as exc:
        io_errors.append({"stage": "journal_final_sync", "type": type(exc).__name__, "detail": str(exc)})
    try:
        journal.close()
    except Exception as exc:
        io_errors.append({"stage": "journal_close", "type": type(exc).__name__, "detail": str(exc)})
    passed = not errors and not io_errors and validated is not None
    common.put(output / "DRIVER_WAIT.json", {"actual_popen_wait_exit_code": child_exit,
               "timed_out": timed_out, "descendant_cleanup": cleanup,
               "owner_created": owner is not None, "child_created": owner is not None and owner.process is not None})
    result = {"schema": "hepta.ndu.recursive-critic-owned-outer.v1", "passed": passed,
              "intended_exit_code": 0 if passed else 1, "publication": args.publication,
              "science_freeze_sha256": args.science_freeze_sha256,
              "execution_freeze_sha256": args.execution_freeze_sha256,
              "actual_child_exit_code": child_exit, "timed_out": timed_out,
              "descendant_cleanup": cleanup, "events": event_count,
              "errors": errors, "io_errors": io_errors, "identity_before": before, "identity_after": after,
              "scientific_result": validated, "main_wall_seconds": time.monotonic() - started,
              "scope": "Real owned child wait and bounded cleanup. Upstream H terminal/complete streams are separately required."}
    common.put(output / "OUTER_RESULT.json", result)
    if passed:
        common.put(output / "EXIT_RECEIPT.json", {"schema": "hepta.ndu.recursive-critic-child-exit.v1",
                   "actual_child_exit_code": 0, "timed_out": False, "final_waitid": "ECHILD",
                   "outer_result": common.identity(output / "OUTER_RESULT.json"),
                   "inner_result": validated["files"]["RESULT.json"],
                   "scope": "Does not substitute for the caller's actual outer exit or H terminal."})
    files = {str(p.relative_to(output)): common.identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
    common.put(output / "MANIFEST.json", {"files": files})
    print(json.dumps({"passed": passed, "actual_child_exit_code": child_exit}, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
