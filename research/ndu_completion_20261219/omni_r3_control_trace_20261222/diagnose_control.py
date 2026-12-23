"""Read-only original-provision reconcile with a sanitized exception trace."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import sys
import time

DISPATCH = Path("/home/qian-qi/.hepta-colab-releases/artifact-observation-dispatch-v336r1/release_dispatcher.py")
DISPATCH_SHA = "17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264"
ROUTING = Path("/home/qian-qi/.config/hepta-colab/release-map.json")
ROUTING_SHA = "a827b61cfd05f32e22048748db6ff47412a7376f530cea4e096fd0d8f43e90fd"
CONTROL = Path("/home/qian-qi/.hepta-colab-releases/private-owned-encoder-control-v1")
MANAGER_SHA = "1d7154e7efc6c751945e911ec458d2b972b4291be9280e489b278fe9696a3ae1"
ARGV = ["sunfo", "manage", "reconcile", "--key", "ndu-omni-fulltext-282018167c22-v3"]
BASE = Path("/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-v3/control_trace_candidate")
OUTPUT = BASE / "actual_v1"
OBSERVED = {str(CONTROL / "account_launcher.py"), str(CONTROL / "manage_colab.py")}


def require(ok, text):
    if not ok:
        raise RuntimeError(text)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize,
            "fixed_isolated_no_bytecode_flags")
    require(sys.pycache_prefix == "/dev/null", "original_dispatch_pycache_contract")
    require(digest(DISPATCH) == DISPATCH_SHA and digest(ROUTING) == ROUTING_SHA and
            digest(CONTROL / "manage_colab.py") == MANAGER_SHA, "fixed_control_sources")
    require(not OUTPUT.exists(), "fresh_diagnostic_output")
    OUTPUT.mkdir(mode=0o700)
    spec = importlib.util.spec_from_file_location("_ndu_original_dispatch", DISPATCH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    # The original dispatcher checks account scope, full closure, interpreter and argv.
    plan = module.make_plan(ARGV)
    require(plan.reason == "current_manage_control" and
            plan.release == "private-owned-encoder-control-v1", "original_control_routing")
    require(plan.command[1:5] == ("-I", "-B", "-X", "pycache_prefix=/dev/null") and
            plan.command[5] == str(CONTROL / "account_launcher.py") and
            list(plan.command[6:]) == ARGV, "exact_original_readonly_command")
    require(os.path.samefile(plan.command[0], sys.executable), "same_verified_sdk_interpreter")
    environment = plan.environment()
    os.environ.clear()
    os.environ.update(environment)
    events, io_errors = [], []
    journal = (OUTPUT / "EXCEPTIONS.private.jsonl").open("x", encoding="utf-8")

    def trace(frame, event, arg):
        if frame.f_code.co_filename not in OBSERVED:
            return None
        if event == "exception":
            kind = arg[0]
            row = {"file": Path(frame.f_code.co_filename).name,
                   "function": frame.f_code.co_name, "line": frame.f_lineno,
                   "exception_module": kind.__module__, "exception_type": kind.__name__}
            # No exception message, values, locals, URLs, tokens, headers or SDK payloads.
            if len(events) < 256:
                events.append(row)
                try:
                    journal.write(json.dumps(row, sort_keys=True) + "\n")
                    journal.flush()
                    os.fsync(journal.fileno())
                except BaseException as exc:
                    io_errors.append(type(exc).__name__)
            else:
                io_errors.append("event_limit")
        return trace

    start, saved_argv, saved_trace = time.monotonic(), sys.argv[:], sys.gettrace()
    stdout, stderr, underlying = io.StringIO(), io.StringIO(), None
    unexpected = None
    try:
        sys.argv = list(plan.command[5:])
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            sys.settrace(trace)
            try:
                runpy.run_path(plan.command[5], run_name="__main__")
                underlying = 0
            except SystemExit as exc:
                underlying = exc.code if type(exc.code) is int else (0 if exc.code is None else 1)
            except BaseException as exc:
                unexpected = type(exc).__name__
    finally:
        sys.settrace(saved_trace)
        sys.argv = saved_argv
        try:
            journal.close()
        except BaseException as exc:
            io_errors.append(type(exc).__name__)
    require(len(stdout.getvalue().encode()) <= 1048576 and len(stderr.getvalue().encode()) <= 1048576,
            "bounded_original_cli_streams")
    after = module.make_plan(ARGV)
    unchanged = (after.command == plan.command and digest(DISPATCH) == DISPATCH_SHA and
                 digest(ROUTING) == ROUTING_SHA and digest(CONTROL / "manage_colab.py") == MANAGER_SHA)
    result = {"schema": "hepta.omni.control-sanitized-trace.v1",
              "underlying_cli_exit": underlying, "unexpected_exception_type": unexpected,
              "elapsed_seconds": time.monotonic() - start, "events": events,
              "io_errors": io_errors, "original_control_source_unchanged": unchanged,
              "mode": "read-only reconcile through verified original account launcher",
              "allocation_calls": 0, "release_calls": 0, "science_calls": 0,
              "instrumented_diagnostic_not_uninstrumented_cli": True}
    for name, text in (("STDOUT.private.txt", stdout.getvalue()), ("STDERR.private.txt", stderr.getvalue()),
                       ("RESULT.private.json", json.dumps(result, sort_keys=True) + "\n")):
        with (OUTPUT / name).open("x", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
    print(json.dumps(result, sort_keys=True))
    return 0 if unchanged and underlying is not None and unexpected is None and not io_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
