"""Create-only, incremental subprocess evidence; storage errors fail closed.

This is a collection layer. It does not authenticate a binary or prove a kernel.
Raw streams are child file descriptors, so timeout handling need not recover a
buffer from TimeoutExpired. No promise is made when storage itself fails.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import signal
import subprocess
import time
import traceback


class EvidenceStorageError(RuntimeError):
    pass


def write_bytes(path, data):
    path = Path(path)
    try:
        with path.open("xb", buffering=0) as handle:
            view = memoryview(data)
            while view:
                count = handle.write(view)
                if not count:
                    raise OSError("zero-length write")
                view = view[count:]
            os.fsync(handle.fileno())
    except OSError as exc:
        raise EvidenceStorageError(f"write/fsync failed: {path}: {exc}") from exc


def write_json(path, value):
    write_bytes(path, (json.dumps(value, sort_keys=True, indent=2,
                                  allow_nan=False) + "\n").encode("utf-8"))


def file_identity(path):
    path = Path(path)
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            hasher.update(block)
    return {"path": path.name, "bytes": path.stat().st_size,
            "sha256": hasher.hexdigest()}


class Collector:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=False)
        self.journal = self.directory / "journal.jsonl"
        write_bytes(self.journal, b"")
        self.records = []
        self.pending = set()
        self.storage_failed = False

    def event(self, value):
        data = (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()
        try:
            with self.journal.open("ab", buffering=0) as handle:
                view = memoryview(data)
                while view:
                    count = handle.write(view)
                    if not count:
                        raise OSError("zero-length journal write")
                    view = view[count:]
                os.fsync(handle.fileno())
        except OSError as exc:
            self.storage_failed = True
            raise EvidenceStorageError(f"journal append/fsync failed: {exc}") from exc

    @staticmethod
    def stop_owned(proc):
        """Only this Popen's still-running process/session; never relaunch."""
        outcome = {"attempted": False, "terminal_observed": proc.poll() is not None}
        if outcome["terminal_observed"]:
            return outcome
        outcome["attempted"] = True
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
        except ProcessLookupError:
            pass
        except OSError as exc:
            outcome["kill_error"] = repr(exc)
        try:
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            pass
        outcome["terminal_observed"] = proc.poll() is not None
        return outcome

    def run(self, case_id, argv, *, expected_returncodes=(0,), timeout=10.0,
            preexec_fn=None, validate=None):
        if not re.fullmatch(r"[a-zA-Z0-9_]+", case_id):
            raise ValueError("Unsafe case ID")
        if timeout <= 0:
            raise ValueError("Timeout must be positive")
        if self.storage_failed:
            raise EvidenceStorageError("Previous evidence storage failed")
        case = self.directory / case_id
        try:
            case.mkdir(exist_ok=False)
        except OSError as exc:
            self.storage_failed = True
            raise EvidenceStorageError(f"case directory creation failed: {exc}") from exc
        self.pending.add(case_id)
        started = time.monotonic()
        intent = {"case_id": case_id, "argv": [str(v) for v in argv],
                  "expected_returncodes": list(expected_returncodes),
                  "timeout_seconds": timeout, "started_unix_ns": time.time_ns(),
                  "automatic_retry": False}
        proc = None
        handles = []
        timed_out = False
        control_error = None
        fatal = None
        storage_error = None
        termination = None
        try:
            write_json(case / "intent.json", intent)
            self.event({"event": "intent", "case_id": case_id})
            try:
                handles = [(case / "stdout.bin").open("xb", buffering=0)]
                handles.append((case / "stderr.bin").open("xb", buffering=0))
            except OSError as exc:
                raise EvidenceStorageError(f"raw stream open failed: {exc}") from exc
            try:
                proc = subprocess.Popen(intent["argv"], stdout=handles[0],
                                        stderr=handles[1], shell=False,
                                        start_new_session=(os.name == "posix"),
                                        preexec_fn=preexec_fn)
                write_json(case / "started.json", {"pid": proc.pid,
                           "observed_unix_ns": time.time_ns()})
                self.event({"event": "started", "case_id": case_id, "pid": proc.pid})
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                termination = self.stop_owned(proc)
            except EvidenceStorageError:
                if proc is not None:
                    termination = self.stop_owned(proc)
                raise
            except BaseException as exc:
                control_error = {"type": type(exc).__name__, "message": str(exc)}
                if proc is not None:
                    termination = self.stop_owned(proc)
                write_bytes(case / "controller_exception.txt", traceback.format_exc().encode())
                if not isinstance(exc, Exception):
                    fatal = exc
        except EvidenceStorageError as exc:
            self.storage_failed = True
            storage_error = exc
        finally:
            for handle in handles:
                try:
                    handle.flush()
                    os.fsync(handle.fileno())
                except OSError as exc:
                    self.storage_failed = True
                    if storage_error is None:
                        storage_error = EvidenceStorageError(f"raw stream fsync failed: {exc}")
                finally:
                    handle.close()
        if storage_error is not None:
            # Incomplete/partial files may exist. Never manufacture a final result.
            raise storage_error
        returncode = proc.poll() if proc is not None else None
        terminal = proc is not None and returncode is not None
        partial = timed_out or control_error is not None or not terminal
        passed = terminal and not partial and returncode in expected_returncodes
        validation = None
        try:
            if passed and validate is not None:
                try:
                    validation = validate(case / "stdout.bin", case / "stderr.bin")
                    if not isinstance(validation, dict) or type(validation.get("passed")) is not bool:
                        raise ValueError("Validator must return a dict with bool passed")
                    passed = validation["passed"]
                except Exception as exc:
                    passed = False
                    validation = {"passed": False, "exception_type": type(exc).__name__,
                                  "exception_message": str(exc)}
                    write_bytes(case / "validation_exception.txt", traceback.format_exc().encode())
            record = {**intent, "returncode": returncode, "terminal_observed": terminal,
                      "timed_out": timed_out, "partial_output": partial,
                      "control_error": control_error, "termination": termination,
                      "validation": validation, "passed": bool(passed),
                      "elapsed_seconds": time.monotonic() - started,
                      "stdout": file_identity(case / "stdout.bin"),
                      "stderr": file_identity(case / "stderr.bin")}
            write_json(case / "result.json", record)
            self.event({"event": "result", "case_id": case_id,
                        "result_sha256": file_identity(case / "result.json")["sha256"],
                        "passed": bool(passed)})
        except (EvidenceStorageError, OSError) as exc:
            self.storage_failed = True
            raise EvidenceStorageError(f"result persistence/readback failed: {exc}") from exc
        self.records.append(record)
        self.pending.remove(case_id)
        if fatal is not None:
            raise fatal
        return record

    def finish(self, scope):
        if self.pending or self.storage_failed:
            raise EvidenceStorageError("Cannot finalize incomplete evidence or storage failure")
        result = {"schema": "pft-subprocess-collector-v2", "scope": scope,
                  "cases": self.records, "case_count": len(self.records),
                  "all_expected_outcomes": all(v["passed"] for v in self.records),
                  "journal": file_identity(self.journal), "automatic_retry": False}
        write_json(self.directory / "campaign.json", result)
        return result
