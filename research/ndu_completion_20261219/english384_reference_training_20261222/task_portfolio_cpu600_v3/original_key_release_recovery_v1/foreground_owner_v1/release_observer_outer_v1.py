#!/usr/bin/env python3
"""One bounded foreground owner for the fixed original-key release observer.

This wrapper starts exactly one SDK child.  It waits 150 seconds, then uses the
same direct-child kill semantics as subprocess.run(timeout=150), with at most
five seconds to reap and five seconds to drain the existing capture threads.
H must independently enforce timeout_seconds=240 on this foreground owner and
its ordinary inherited process group.  No detached session/service is created.
It never repeats the release or calls Router collect, plan, or any provider API.
"""

import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

SDK = "/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/bin/python"
WORKDIR = "/home/qian-qi"
TASK = "ndu-20261227-d6cb-scanfit3b-v1"
KEY = "hc-5eaceb5171c4ffe464e66a7f06ffaaf9b021b1b0"
ENDPOINT = "m-s-use1d6-1mcryybqwi97x"
H_KEY = "ndu-colab-scanfit3b-release-observed-282018-v1"
OBSERVER_BYTES = 12318
OBSERVER_SHA256 = "d07f4f31396791c0350378d907021daeb9443825706e87a965c1535c5a906301"
CAPTURE_CAP = 262144
OUTPUT_CAP = 1048576
CHILD_SECONDS = 150
REAP_SECONDS = 5
DRAIN_SECONDS = 5


class OwnerError(Exception):
    def __init__(self, code):
        self.code = code


def need(condition, code):
    if not condition:
        raise OwnerError(code)


def safe_error(exc):
    value = {"class": str(type(exc).__name__)[:128],
             "module": str(type(exc).__module__)[:128]}
    if isinstance(exc, OwnerError):
        value["code"] = exc.code
    if isinstance(exc, OSError) and type(exc.errno) is int:
        value["errno"] = exc.errno
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "DUPLICATE_CHILD_JSON_KEY")
        result[key] = value
    return result


class Capture:
    def __init__(self, stream):
        self.stream = stream
        self.retained = bytearray()
        self.total = 0
        self.digest = hashlib.sha256()
        self.error = None
        self.finished = False
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        try:
            while True:
                block = self.stream.read(32768)
                if not block:
                    return
                with self.lock:
                    self.total += len(block)
                    self.digest.update(block)
                    room = max(0, CAPTURE_CAP - len(self.retained))
                    self.retained.extend(block[:room])
        except Exception as exc:
            with self.lock:
                self.error = type(exc).__name__
        finally:
            with self.lock:
                self.finished = True

    def result(self):
        with self.lock:
            retained = bytes(self.retained)
            return {
                "bytes": self.total, "sha256": self.digest.hexdigest(),
                "retained_prefix_base64": base64.b64encode(retained).decode("ascii"),
                "complete": self.finished and self.error is None
                            and self.total == len(retained),
                "reader_error": self.error,
            }


def finish_child(process, captures, result):
    """Stop/reap only this Popen child, then take coherent bounded snapshots."""
    if process is not None:
        try:
            if process.poll() is None:
                result["child_kill_attempts"] += 1
                try:
                    process.kill()
                    result["child_kill_returned"] = True
                except BaseException as exc:
                    result["child_kill_error"] = safe_error(exc)
                try:
                    process.wait(timeout=REAP_SECONDS)
                except BaseException as exc:
                    result["child_reap_error"] = safe_error(exc)
            result["child_returncode"] = process.returncode
            result["child_reaped"] = process.returncode is not None
        except BaseException as exc:
            result["child_cleanup_error"] = safe_error(exc)
    drain_until = time.monotonic() + DRAIN_SECONDS
    for capture in captures.values():
        capture.thread.join(timeout=max(0.0, drain_until - time.monotonic()))
    for name, capture in captures.items():
        value = capture.result()
        value["hash_scope"] = "full_stream" if value["complete"] else "observed_bytes_snapshot"
        result[name] = value
        with capture.lock:
            finished = capture.finished
        if finished:
            try:
                capture.stream.close()
            except BaseException as exc:
                result.setdefault("capture_close_errors", {})[name] = safe_error(exc)
    result["capture_complete"] = (
        set(captures) == {"stdout", "stderr"}
        and all(result[name]["complete"] for name in captures)
    )


def validate_child(result):
    need(result["child_reaped"] and result["capture_complete"], "CHILD_OR_CAPTURE_INCOMPLETE")
    row = result["stdout"]
    raw = base64.b64decode(row["retained_prefix_base64"], validate=True)
    need(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
         "CAPTURE_RECONSTRUCTION")
    need(len(raw) <= 131073, "OBSERVER_JSON_BOUND")
    value = json.loads(raw, object_pairs_hook=unique_object)
    need(type(value) is dict
         and value.get("schema") == "hepta.colab.original-key-release-observer.v1"
         and value.get("task_id") == TASK and value.get("provision_key") == KEY
         and value.get("expected_endpoint") == ENDPOINT,
         "OBSERVER_RESULT_SCOPE")
    need(value.get("normal_cli_args") == ["qiqian", "manage", "release", "--key", KEY],
         "OBSERVER_NORMAL_ARGUMENTS")
    attempts = value.get("original_launcher_invocations")
    need(type(attempts) is int and attempts in (0, 1), "OBSERVER_INVOCATION_COUNT")
    result["observer_scope_verified"] = True
    result["observer_payload_retained_in_stdout_capture"] = True
    result["observer_summary"] = {
        "observer_complete": value.get("observer_complete") is True,
        "original_launcher_invocations": attempts,
        "original_exit_code": value.get("original_exit_code")
            if type(value.get("original_exit_code")) is int else None,
        "callback_failures": (value.get("observation") or {}).get("callback_failures"),
    }
    receipt = value.get("original_result") or {}
    result["release_observed"] = (
        result["child_returncode"] == 0 and value.get("release_observed") is True
        and type(receipt) is dict and receipt.get("key") == KEY
        and receipt.get("endpoint") == ENDPOINT and receipt.get("phase") == "released"
        and receipt.get("owned_runtime") is True and receipt.get("release_submit_attempts") == 1
    )
    result["next_step"] = (
        "original_Router_collect_to_confirm_same_key_release"
        if result["release_observed"]
        else "retain_original_key_and_H_identity_then_read_original_journal_or_reconcile"
    )


def main():
    began = time.monotonic()
    result = {
        "schema": "hepta.colab.release-observer-foreground-owner.v1",
        "complete": False, "task_id": TASK, "provision_key": KEY,
        "declared_H_idempotency_key": H_KEY,
        "observer_expected_bytes": OBSERVER_BYTES,
        "observer_expected_sha256": OBSERVER_SHA256,
        "child_timeout_seconds": CHILD_SECONDS,
        "child_reap_seconds": REAP_SECONDS,
        "capture_drain_seconds": DRAIN_SECONDS,
        "required_H_timeout_seconds": 240,
        "stream_retained_cap_bytes": CAPTURE_CAP,
        "output_cap_bytes": OUTPUT_CAP,
        "source_verified_before_child": False,
        "child_start_attempts": 0, "child_pid": None,
        "child_wait_timed_out": False, "child_kill_attempts": 0,
        "child_kill_returned": False, "child_reaped": False,
        "child_returncode": None, "capture_complete": False,
        "observer_scope_verified": False, "release_observed": False,
        "automatic_retries": 0, "provider_calls_by_owner": 0,
        "Router_mutations_by_owner": 0, "detached_session_requested": False,
        "phase": "source_input",
        "next_step": "retain_original_key_and_H_identity_then_read_original_journal_or_reconcile",
    }
    process, captures = None, {}
    rc = 1
    try:
        need(len(sys.argv) == 1, "FIXED_NO_ARGUMENTS_INTERFACE")
        need(sys.flags.isolated == 1 and sys.dont_write_bytecode
             and sys._xoptions.get("pycache_prefix") == "/dev/null",
             "ISOLATED_OWNER_FLAGS_REQUIRED")
        need(Path(sys.prefix) == Path(SDK).parent.parent
             and os.path.samefile(sys.executable, SDK), "ORIGINAL_OWNER_SDK_REQUIRED")
        raw = sys.stdin.buffer.read(OBSERVER_BYTES + 1)
        result["observer_input_bytes"] = len(raw)
        result["observer_input_sha256"] = hashlib.sha256(raw).hexdigest()
        need(len(raw) == OBSERVER_BYTES
             and result["observer_input_sha256"] == OBSERVER_SHA256, "OBSERVER_INPUT_PIN")
        source = raw.decode("utf-8", "strict")
        result["source_verified_before_child"] = True
        command = [SDK, "-I", "-B", "-X", "pycache_prefix=/dev/null", "-c", source]
        result["phase"] = "child_start"
        result["child_start_attempts"] = 1
        process = subprocess.Popen(
            command, cwd=WORKDIR, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
            close_fds=True, start_new_session=False,
        )
        result["child_pid"] = process.pid
        captures["stdout"] = Capture(process.stdout)
        captures["stderr"] = Capture(process.stderr)
        result["phase"] = "child_wait"
        try:
            process.wait(timeout=CHILD_SECONDS)
        except subprocess.TimeoutExpired:
            result["child_wait_timed_out"] = True
        result["phase"] = "child_finish_and_capture"
    except BaseException as exc:
        result["first_error"] = safe_error(exc)
        result["failed_phase"] = result["phase"]
    finally:
        try:
            finish_child(process, captures, result)
        except BaseException as exc:
            result["finalization_error"] = safe_error(exc)

    try:
        need("first_error" not in result and "finalization_error" not in result,
             "OWNER_PHASE_FAILED")
        need(not result["child_wait_timed_out"], "ORIGINAL_CHILD_TIMEOUT")
        validate_child(result)
        result["complete"] = True
        rc = result["child_returncode"] if result["child_returncode"] >= 0 else 1
    except BaseException as exc:
        if "first_error" not in result:
            result["first_error"] = safe_error(exc)
        rc = 124 if result["child_wait_timed_out"] else 1
    result["phase"] = "finished"
    result["elapsed_seconds"] = time.monotonic() - began
    encoded = json.dumps(result, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    need(len(encoded) <= OUTPUT_CAP, "OWNER_OUTPUT_CAP")
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
