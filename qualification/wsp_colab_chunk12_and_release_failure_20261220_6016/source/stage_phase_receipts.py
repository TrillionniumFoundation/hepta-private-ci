"""Bound, local, observational receipts for NEW private-input submissions only.

This module has no provider, ledger, authentication, allocation, release or
scientific execution authority. A missing/corrupt log is UNKNOWN observation,
never permission to retry. Capture failures cannot change the wrapped outcome.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

SCHEMA = "hepta-colab-stage-receipts-v1"
MAX_BYTES = 256 << 10
MAX_RECORDS = 128
HEX = re.compile(r"[a-f0-9]{64}\Z")
UUID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\Z")
CALL_PHASES = frozenset({
    "provider_open", "claim_absence_check", "prepare_execute",
    "prepare_disconnect", "claim_verify", "local_archive_verify",
    "archive_upload", "upload_claim_verify", "archive_absence_check",
    "archive_put", "archive_readback_verify", "science_wrapper_execute",
    "provider_disconnect",
})
OBSERVATIONS = frozenset({
    "local_dispatch_claimed", "child_process_created_observed",
    "terminal_receipt_verified", "refresh_error_observed",
})
TERMINAL = frozenset({"succeeded", "failed", "cancelled", "timed_out"})


class ReceiptError(ValueError):
    pass


def need(value):
    if not value:
        raise ReceiptError("invalid_bound_observation")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def error_type(exc):
    """Deliberately never reads str(exc), repr(exc), arguments or traceback."""
    cls = type(exc)
    clean = lambda x: x if isinstance(x, str) and re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_.]{0,127}", x) else "REDACTED"
    return {"module": clean(cls.__module__), "class": clean(cls.__name__)}


def policy(adapter_path):
    return {"schema": SCHEMA,
            "adapter_source_sha256": digest(Path(adapter_path).read_bytes()),
            "sink_source_sha256": digest(Path(__file__).read_bytes())}


def _binding(job, capture):
    # Reconstruct the exact new submission request. Adding a marker to an old
    # private_input_json cannot manufacture capture eligibility for old jobs.
    private = job["private_input"]["contract"]
    request = {"profile_hash": job["profile_hash"], "code": job["code"],
               "artifacts": job["artifacts"], "wall_seconds": job["wall_seconds"],
               "runner_sha256": job["runner_sha256"], "adapter_schema": 2,
               "private_inputs": private, "phase_capture": capture}
    need(digest(canonical(request)) == job["payload_sha256"])
    need(UUID.fullmatch(job["job_id"]) is not None)
    hashes = {"payload_sha256": job["payload_sha256"],
              "profile_sha256": job["profile_hash"],
              "code_sha256": job["code_sha256"],
              "runner_sha256": job["runner_sha256"],
              "private_protocol_sha256": private["protocol_sha256"],
              "private_contract_sha256": digest(canonical(private))}
    need(all(isinstance(v, str) and HEX.fullmatch(v) for v in hashes.values()))
    need(digest(job["code"].encode("utf-8")) == job["code_sha256"])
    identity = {k: job[k] for k in ("job_id", "endpoint", "kernel_id", "session_id")}
    need(all(isinstance(v, str) and 0 < len(v.encode()) <= 1024
             for v in identity.values()))
    return {"identity": identity, **hashes, "capture_policy": capture}


def _detail(phase, transition, value):
    need(isinstance(value, dict))
    if transition == "RAISE" or phase == "refresh_error_observed":
        need(set(value) == {"error"} and isinstance(value["error"], dict)
             and set(value["error"]) == {"module", "class"})
        need(all(isinstance(x, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", x)
                 for x in value["error"].values()))
    elif phase in CALL_PHASES:
        need(not value)
    elif phase == "local_dispatch_claimed":
        need(value == {"submit_attempts": 1} and type(value["submit_attempts"]) is int)
    else:
        common = {"status_bytes", "status_sha256"}
        fields = {"cloud_pid", "cloud_process_group"} if phase == "child_process_created_observed" else {
            "state", "manifest_bytes", "manifest_sha256"}
        need(set(value) == common | fields)
        need(type(value["status_bytes"]) is int and 0 < value["status_bytes"] <= 65536
             and isinstance(value["status_sha256"], str) and HEX.fullmatch(value["status_sha256"]))
        if phase == "child_process_created_observed":
            need(type(value["cloud_pid"]) is int and value["cloud_pid"] > 0
                 and type(value["cloud_process_group"]) is int
                 and value["cloud_process_group"] == value["cloud_pid"])
        else:
            need(value["state"] in TERMINAL and type(value["manifest_bytes"]) is int
                 and 0 < value["manifest_bytes"] <= 65536
                 and isinstance(value["manifest_sha256"], str)
                 and HEX.fullmatch(value["manifest_sha256"]))


def _event(phase, transition, enter, details):
    need((phase in CALL_PHASES and transition in {"ENTER", "RETURN", "RAISE"})
         or (phase in OBSERVATIONS and transition == "OBSERVED"))
    need((transition in {"RETURN", "RAISE"} and isinstance(enter, str) and HEX.fullmatch(enter))
         or (transition in {"ENTER", "OBSERVED"} and enter is None))
    _detail(phase, transition, details)


def _unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result)
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False))


def decode_prefix(raw, binding):
    """All-or-error verifier; never repairs, truncates or fills a broken tail."""
    need(len(raw) <= MAX_BYTES and (not raw or raw.endswith(b"\n")))
    rows, previous, entered, finished = [], "0" * 64, {}, set()
    for line in raw.splitlines():
        need(len(rows) < MAX_RECORDS)
        row = _unique(line)
        need(isinstance(row, dict) and set(row) == {
            "schema", "binding", "sequence", "phase", "transition", "enter_sha256",
            "details", "observed_wall_ns", "observed_monotonic_ns",
            "previous_sha256", "record_sha256"})
        need(row["schema"] == SCHEMA and row["binding"] == binding
             and type(row["sequence"]) is int and row["sequence"] == len(rows) + 1
             and row["previous_sha256"] == previous)
        need(all(type(row[k]) is int and row[k] >= 0
                 for k in ("observed_wall_ns", "observed_monotonic_ns")))
        _event(row["phase"], row["transition"], row["enter_sha256"], row["details"])
        claimed = row["record_sha256"]
        unsigned = {k: v for k, v in row.items() if k != "record_sha256"}
        need(isinstance(claimed, str) and HEX.fullmatch(claimed)
             and digest(canonical(unsigned)) == claimed and canonical(row) == line)
        if row["transition"] == "ENTER":
            entered[claimed] = row["phase"]
        elif row["transition"] in {"RETURN", "RAISE"}:
            need(entered.get(row["enter_sha256"]) == row["phase"]
                 and row["enter_sha256"] not in finished)
            finished.add(row["enter_sha256"])
        rows.append(row)
        previous = claimed
    return rows


class Journal:
    def __init__(self, state_root, binding):
        self.root = Path(state_root)
        self.binding = binding
        self.path = self.root / (binding["identity"]["job_id"] + ".stage-receipts-v1.jsonl")

    def emit(self, phase, transition, details, *, enter=None):
        _event(phase, transition, enter, details)
        need(self.root.is_absolute() and ".." not in self.root.parts)
        for path in (self.root, *self.root.parents):
            need(not path.is_symlink())
        info = self.root.stat()
        need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
             and not info.st_mode & 0o077)
        # O_NONBLOCK avoids a substituted FIFO; flock is intentionally
        # nonblocking. Recording contention/failure is observational only.
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                 and info.st_uid == os.geteuid() and not info.st_mode & 0o077
                 and info.st_size <= MAX_BYTES)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            raw = bytearray()
            while len(raw) <= MAX_BYTES:
                part = os.read(fd, min(65536, MAX_BYTES + 1 - len(raw)))
                if not part:
                    break
                raw.extend(part)
            rows = decode_prefix(bytes(raw), self.binding)
            if transition == "OBSERVED":
                for row in rows:
                    if row["phase"] == phase and row["transition"] == transition and row["details"] == details:
                        return row["record_sha256"]  # retain first identical observation
            need(len(rows) < MAX_RECORDS)
            if enter is not None:
                entries = [r for r in rows if r["record_sha256"] == enter]
                need(len(entries) == 1 and entries[0]["transition"] == "ENTER"
                     and entries[0]["phase"] == phase
                     and not any(r["enter_sha256"] == enter for r in rows))
            row = {"schema": SCHEMA, "binding": self.binding, "sequence": len(rows) + 1,
                   "phase": phase, "transition": transition, "enter_sha256": enter,
                   "details": details, "observed_wall_ns": time.time_ns(),
                   "observed_monotonic_ns": time.monotonic_ns(),
                   "previous_sha256": rows[-1]["record_sha256"] if rows else "0" * 64}
            row["record_sha256"] = digest(canonical(row))
            encoded = canonical(row) + b"\n"
            need(len(raw) + len(encoded) <= MAX_BYTES)
            os.lseek(fd, 0, os.SEEK_END)
            offset = 0
            while offset < len(encoded):
                count = os.write(fd, encoded[offset:])
                need(count > 0)
                offset += count
            os.fsync(fd)
            parent = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
            return row["record_sha256"]
        finally:
            os.close(fd)


class NullRecorder:
    def call(self, phase, operation):
        return operation()

    def observe(self, phase, details):
        return None

    def validated_status(self, raw, receipt, manifest_raw):
        return None


NULL = NullRecorder()
_CURRENT = ContextVar("hepta_stage_phase_recorder", default=NULL)


@contextmanager
def bind(recorder):
    token = _CURRENT.set(recorder)
    try:
        yield
    finally:
        _CURRENT.reset(token)


def invoke(phase, operation):
    return _CURRENT.get().call(phase, operation)


def _warn(job_id, exc):
    # This typed warning is not a receipt and has no outcome authority. No
    # exception message/URL/profile/private input is ever rendered here.
    try:
        sys.stderr.write(canonical({"schema": SCHEMA, "job_id": job_id,
                                   "observation_capture_disabled": True,
                                   "error": error_type(exc)}).decode() + "\n")
        sys.stderr.flush()
    except BaseException:
        pass


class Recorder(NullRecorder):
    def __init__(self, journal):
        self.journal = journal
        self.disabled = False

    def _emit(self, phase, transition, details, *, enter=None):
        if self.disabled:
            return None
        try:
            return self.journal.emit(phase, transition, details, enter=enter)
        except BaseException as exc:
            self.disabled = True
            _warn(self.journal.binding["identity"]["job_id"], exc)
            return None

    def call(self, phase, operation):
        entered = self._emit(phase, "ENTER", {})
        try:
            value = operation()
        except BaseException as exc:
            if entered is not None:
                self._emit(phase, "RAISE", {"error": error_type(exc)}, enter=entered)
            raise
        if entered is not None:
            self._emit(phase, "RETURN", {}, enter=entered)
        return value

    def observe(self, phase, details):
        return self._emit(phase, "OBSERVED", details)

    def validated_status(self, raw, receipt, manifest_raw):
        # Caller invokes ONLY after the pre-existing complete receipt checks
        # and Ledger.reconcile. No new read, Popen or permission is introduced.
        if self.disabled:
            return
        try:
            need(receipt.get("phase_capture") == self.journal.binding["capture_policy"])
            common = {"status_bytes": len(raw), "status_sha256": digest(raw)}
            pid, pgid = receipt.get("cloud_pid"), receipt.get("cloud_process_group")
            if (receipt.get("execution_started") is True and type(pid) is int
                    and pid > 0 and type(pgid) is int and pgid == pid):
                self.observe("child_process_created_observed", common | {
                    "cloud_pid": pid, "cloud_process_group": pgid})
            if receipt.get("state") in TERMINAL and manifest_raw is not None:
                self.observe("terminal_receipt_verified", common | {
                    "state": receipt["state"], "manifest_bytes": len(manifest_raw),
                    "manifest_sha256": digest(manifest_raw)})
        except BaseException as exc:
            self.disabled = True
            _warn(self.journal.binding["identity"]["job_id"], exc)


def for_job(job, state_root, adapter_path):
    private = job.get("private_input")
    if not private or "phase_capture" not in private:
        return NULL  # old jobs: zero log creation and zero backfill
    try:
        capture = private["phase_capture"]
        need(capture == policy(adapter_path))
        return Recorder(Journal(state_root, _binding(job, capture)))
    except BaseException as exc:
        # Even a malformed future marker never rewrites the original ledger.
        candidate = job.get("job_id")
        _warn(candidate if isinstance(candidate, str) and UUID.fullmatch(candidate) else "REDACTED", exc)
        return NULL
