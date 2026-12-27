#!/usr/bin/env python3
"""One original keyed Colab release, with bounded passive exception metadata.

This is a real release continuation, not a read-only probe.  It uses the
original dispatcher's complete source/interpreter verification and then the
selected original account launcher in the same fresh isolated SDK interpreter.
The launcher configures the original account before importing the manager.
No manager method, exception handler, ownership gate, journal, SQL statement,
Router effect, or provider mutation method is replaced or patched.

Root runs this file once with the original SDK Python and:
    -I -B -X pycache_prefix=/dev/null
Use the original Router release-call timeout of 150 seconds around this process;
Root's enclosing H may allow 240 seconds for capture and finalization.  Do not retry.
After a released receipt, use the original Router collect to reconcile custody.
"""
from __future__ import annotations

from collections import deque
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import runpy
import sqlite3
import stat
import sys
import time

CONTROL = Path("/home/qian-qi/.hepta-colab-releases/readiness-diagnostics-control-29c21622-v2")
SDK = Path("/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/bin/python")
CONTROL_LABEL = "readiness-diagnostics-control-29c21622-v2"
TASK = "ndu-20261227-d6cb-scanfit3b-v1"
KEY = "hc-5eaceb5171c4ffe464e66a7f06ffaaf9b021b1b0"
EXPECTED_ENDPOINT = "m-s-use1d6-1mcryybqwi97x"
ARGS = ("qiqian", "manage", "release", "--key", KEY)
PINS = {
    "release_dispatcher.py": (31582, "17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264"),
    "account_launcher.py": (10561, "6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b"),
    "manage_colab.py": (68749, "fc8976def311ee9a5cbee4b8ba6522ccd3d8a4715fdb40e8c5dcf372ba341053"),
    "hepta_colab.py": (65895, "88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c"),
}
TOKEN = re.compile(r"[A-Za-z0-9_.<>]{1,128}\Z")
CODE = re.compile(r"[A-Z][A-Z0-9_]{0,127}\Z")
STREAM_CAP = 131072
EXCEPTION_CAP = 128
MILESTONE_LINES = {
    "account_launcher.py": {124, 188, 199, 201, 202},
    "manage_colab.py": {
        76, 79, 82, 83, 84, 94, 95, 159, 178, 180,
        796, 797, 799, 801, 827, 831, 835, 839, 859,
        1004, 1005, 1011, 1025, 1036, 1037, 1038, 1039,
        1041, 1043, 1070, 1071, 1076, 1078,
        1086, 1087, 1088, 1090, 1091, 1093, 1095,
        1194, 1206, 1231, 1232, 1234, 1236, 1237, 1242, 1246,
    },
    "hepta_colab.py": {158, 161, 165, 166, 187, 188, 190, 191, 192, 196, 198, 199, 200, 204},
}
SAFE_RECEIPT_FIELDS = (
    "status", "error_code", "key", "phase", "endpoint", "owned_runtime",
    "owned_kernel", "kernel_id", "runtime_submit_attempts",
    "kernel_submit_attempts", "release_submit_attempts", "created_at", "updated_at",
)
FILE_NAMES = {str(CONTROL / name): name for name in PINS}


class ObserverError(Exception):
    def __init__(self, code):
        self.code = code


def need(condition, code):
    if not condition:
        raise ObserverError(code)


def safe_exception(exc):
    cls = type(exc)
    out = {
        "class": cls.__name__ if type(cls.__name__) is str and TOKEN.fullmatch(cls.__name__) else "unclassified",
        "module": cls.__module__ if type(cls.__module__) is str and TOKEN.fullmatch(cls.__module__) else "unclassified",
    }
    # Never render exception text, args, locals, HTTP bodies, URLs, or credentials.
    try:
        code = getattr(exc, "code", None)
        if type(code) is str and CODE.fullmatch(code):
            out["safe_code"] = code
        if isinstance(exc, OSError) and type(exc.errno) is int:
            out["errno"] = exc.errno
        if isinstance(exc, sqlite3.Error):
            number = getattr(exc, "sqlite_errorcode", None)
            name = getattr(exc, "sqlite_errorname", None)
            if type(number) is int:
                out["sqlite_errorcode"] = number
            if type(name) is str and CODE.fullmatch(name):
                out["sqlite_errorname"] = name
    except BaseException:
        out["optional_metadata_unavailable"] = True
    return out


def source_pins():
    found = {}
    for name, (size, digest) in PINS.items():
        path = CONTROL / name
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_size == size, "SOURCE_SIZE_OR_TYPE")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                data = stream.read(size + 1)
            after = os.fstat(fd)
            identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
            need(identity(before) == identity(after), "SOURCE_CHANGED_DURING_READ")
            need(len(data) == size and hashlib.sha256(data).hexdigest() == digest, "SOURCE_PIN")
            found[name] = {"bytes": size, "sha256": digest}
        finally:
            os.close(fd)
    return found


class BoundedText:
    def __init__(self):
        self.data = bytearray()
        self.total = 0
        self.digest = hashlib.sha256()

    def write(self, text):
        raw = text.encode("utf-8", "backslashreplace")
        self.total += len(raw)
        self.digest.update(raw)
        self.data.extend(raw[:max(0, STREAM_CAP - len(self.data))])
        return len(text)

    def flush(self):
        pass

    def summary(self):
        return {"bytes": self.total, "sha256": self.digest.hexdigest(),
                "retained_bytes": len(self.data), "complete": self.total == len(self.data)}


class PassiveObserver:
    def __init__(self):
        self.events = deque(maxlen=EXCEPTION_CAP)
        self.event_count = 0
        self.lines = set()
        self.callback_failures = 0

    def trace(self, frame, event, arg):
        name = FILE_NAMES.get(frame.f_code.co_filename)
        if name is None:
            return None
        try:
            if event == "line" and frame.f_lineno in MILESTONE_LINES.get(name, ()):
                self.lines.add((name, frame.f_lineno, frame.f_code.co_name))
            if event == "exception":
                self.event_count += 1
                self.events.append({
                    "sequence": self.event_count, "source": name,
                    "line": frame.f_lineno, "function": frame.f_code.co_name,
                    **safe_exception(arg[1]),
                })
        except BaseException:
            # Observer failures are counted and do not replace original execution.
            self.callback_failures += 1
        return self.trace

    def result(self):
        return {
            "exception_event_count": self.event_count,
            "exception_tail": list(self.events),
            "dropped_earlier_events": max(0, self.event_count - len(self.events)),
            "line_entries": [
                {"source": source, "line": line, "function": function}
                for source, line, function in sorted(self.lines)
            ],
            "line_entries_mean_started_not_completed": True,
            "callback_failures": self.callback_failures,
        }


def main():
    started = time.monotonic()
    observer = PassiveObserver()
    stdout, stderr = BoundedText(), BoundedText()
    out = {
        "schema": "hepta.colab.original-key-release-observer.v1",
        "task_id": TASK, "provision_key": KEY, "expected_endpoint": EXPECTED_ENDPOINT,
        "normal_cli_args": list(ARGS), "original_launcher_invocations": 0,
        "original_exit_code": None, "original_result": None,
        "observer_complete": False, "release_observed": False,
        "raw_exception_text_output": False, "credential_material_output": False,
        "router_database_or_effect_edits": 0,
        "direct_unassign_calls_by_observer": 0,
        "scientific_executions": 0,
    }
    rc = 2
    original_trace = sys.gettrace()
    original_argv = sys.argv[:]
    try:
        need(len(sys.argv) == 1, "FIXED_NO_ARGUMENTS_INTERFACE")
        need(original_trace is None, "PREEXISTING_TRACE")
        need(sys.flags.isolated == 1 and sys.dont_write_bytecode, "ISOLATED_SDK_REQUIRED")
        need(sys._xoptions.get("pycache_prefix") == "/dev/null", "PYCACHE_PREFIX_REQUIRED")
        need(Path(sys.prefix) == SDK.parent.parent and os.path.samefile(sys.executable, SDK),
             "ORIGINAL_SDK_REQUIRED")
        out["source_before"] = source_pins()
        spec = importlib.util.spec_from_file_location(
            "_original_colab_release_dispatcher", CONTROL / "release_dispatcher.py")
        dispatcher = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = dispatcher
        spec.loader.exec_module(dispatcher)
        plan = dispatcher.make_plan(ARGS)
        expected = (str(SDK), "-I", "-B", "-X", "pycache_prefix=/dev/null",
                    str(CONTROL / "account_launcher.py"), *ARGS)
        need(plan.command == expected and plan.release == CONTROL_LABEL
             and plan.reason == "current_manage_control", "ORIGINAL_CONTROL_PLAN_REQUIRED")
        out["dispatcher"] = {"release": plan.release, "reason": plan.reason,
                             "complete_original_source_and_interpreter_check": True}
        # Match the original dispatcher environment; do not import manager/auth
        # ahead of account_launcher.configure.
        environment = plan.environment()
        os.environ.clear()
        os.environ.update(environment)
        sys.argv = list(plan.command[5:])
        with redirect_stdout(stdout), redirect_stderr(stderr):
            sys.settrace(observer.trace)
            try:
                out["original_launcher_invocations"] = 1
                runpy.run_path(plan.command[5], run_name="__main__")
                rc = 0
            except SystemExit as exc:
                rc = 0 if exc.code is None else int(exc.code) if isinstance(exc.code, int) else 1
            except KeyboardInterrupt as exc:
                out["uncaught_original_exception"] = safe_exception(exc)
                rc = 130
            except BaseException as exc:
                out["uncaught_original_exception"] = safe_exception(exc)
                rc = 1
            finally:
                sys.settrace(None)
        out["original_exit_code"] = rc
        out["source_after"] = source_pins()
        need(out["source_after"] == out["source_before"], "SOURCE_AFTER_MISMATCH")
        need(stdout.total == len(stdout.data), "ORIGINAL_STDOUT_EXCEEDS_OBSERVER_CAP")
        try:
            value = json.loads(bytes(stdout.data))
        except (ValueError, UnicodeError) as exc:
            out["stdout_parse_exception"] = safe_exception(exc)
            value = None
        if isinstance(value, dict):
            projected = {}
            for field in SAFE_RECEIPT_FIELDS:
                v = value.get(field)
                if field in value and (v is None or type(v) in (str, int, bool)):
                    projected[field] = v
            out["original_result"] = projected
            out["original_result_projection_only"] = True
            out["release_observed"] = (
                rc == 0 and value.get("key") == KEY
                and value.get("endpoint") == EXPECTED_ENDPOINT
                and value.get("phase") == "released"
                and value.get("owned_runtime") is True
                and value.get("release_submit_attempts") == 1
            )
        out["observer_complete"] = observer.callback_failures == 0
    except BaseException as exc:
        out["observer_error"] = safe_exception(exc)
        rc = 2
    finally:
        sys.settrace(original_trace)
        sys.argv = original_argv
        out["stdout"] = stdout.summary()
        out["stderr"] = stderr.summary()
        out["observation"] = observer.result()
        out["elapsed_seconds"] = time.monotonic() - started
    # Only fixed public receipt fields and safe trace metadata leave this wrapper.
    # Original raw stderr and potentially non-JSON stdout are never rendered.
    raw = json.dumps(out, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    need(len(raw.encode("utf-8")) <= 131072, "OBSERVER_OUTPUT_BOUND")
    print(raw)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
