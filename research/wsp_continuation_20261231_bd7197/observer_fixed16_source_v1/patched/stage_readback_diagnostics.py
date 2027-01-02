"""Bounded archive-readback observation; no recovery or execution authority.

This optional module records only metadata from the already requested readback.
It never creates a provider, repeats an HTTP call, changes a response, retries,
changes phase-v1 records, or interprets a diagnostic as a terminal outcome.
"""
from contextvars import ContextVar
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

import stage_upload_diagnostics as typed_errors

SCHEMA = "hepta-colab-private-readback-observation-v1"
PUBLIC_SCHEMA = "hepta-colab-readback-observation-summary-v1"
MAX_EVENTS = 48
MAX_PRIVATE_BYTES = 32768
MAX_PUBLIC_BYTES = 4096
HEX = re.compile(r"[0-9a-f]{64}\Z")
_CURRENT = ContextVar("hepta_archive_readback_observer", default=None)
PHASES = frozenset({
    "temporary_directory_create", "temporary_directory_scope",
    "download_to_local", "contents_request", "local_stat", "local_read",
})
PUBLIC_MODULES = frozenset({
    "builtins", "json.decoder", "requests.exceptions", "urllib3.exceptions",
    "hepta_colab",
})


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _need(value, code):
    if not value:
        raise ValueError(code)


def _reason(exc):
    fields = typed_errors.numeric_fields(exc)
    number = fields.get("errno")
    if type(number) is int:
        return {
            errno.ENOSPC: "OS_ENOSPC", errno.EACCES: "OS_EACCES",
            errno.EPERM: "OS_EPERM", errno.EIO: "OS_EIO",
            errno.ENOENT: "OS_ENOENT", errno.EMFILE: "OS_EMFILE",
            errno.ENFILE: "OS_ENFILE",
        }.get(number, "OS_OTHER_ERRNO")
    status = fields.get("http_status")
    if status == 404:
        return "HTTP_NOT_FOUND"
    if type(status) is int and not 200 <= status < 300:
        return "HTTP_NON_SUCCESS"
    if isinstance(exc, OSError):
        return "OS_ERROR_WITHOUT_ERRNO"
    if isinstance(exc, json.JSONDecodeError):
        return "JSON_DECODE_ERROR"
    return "OTHER_TYPED_EXCEPTION"


def _public_error(exc):
    kind = typed_errors.exception_type(exc)
    if kind["module"] not in PUBLIC_MODULES:
        kind = {"module": "REDACTED", "class": "REDACTED"}
    return dict(kind, **typed_errors.numeric_fields(exc), reason=_reason(exc))


def _event(state, phase, transition, exc=None, status=None):
    try:
        if type(state) is not dict or phase not in PHASES:
            return
        if len(state["events"]) >= MAX_EVENTS:
            state["events_truncated"] = True
            return
        item = {"sequence": len(state["events"]) + 1, "phase": phase,
                "transition": transition, "monotonic_ns": time.monotonic_ns()}
        if exc is not None:
            item["error"] = _public_error(exc)
            if state["first_error_phase"] is None:
                state["first_error_phase"] = phase
        if status is not None:
            if type(status) is not int or not 100 <= status <= 599:
                return
            item["http_status"] = status
        state["events"].append(item)
    except BaseException:
        # Observation is best effort and never replaces the original exception.
        pass


class _Operation:
    def __init__(self, phase, remote_path):
        self.state = None
        self.phase = phase
        try:
            current = _CURRENT.get()
            if (type(current) is dict and phase in PHASES
                    and type(remote_path) is str
                    and remote_path == current["remote_request_path"]):
                self.state = current
        except BaseException:
            pass

    def __enter__(self):
        _event(self.state, self.phase, "ENTER")
        return None

    def __exit__(self, exc_type, exc, traceback):
        _event(self.state, self.phase, "RAISE" if exc is not None else "RETURN", exc)
        return False


def operation(phase, remote_path):
    return _Operation(phase, remote_path)


def http_status(method, remote_path, status):
    try:
        state = _CURRENT.get()
        if (type(state) is dict and method == "GET"
                and type(remote_path) is str
                and remote_path == state["remote_request_path"]):
            _event(state, "contents_request", "HTTP_STATUS", status=status)
    except BaseException:
        pass


def _make_state(recorder, payload, destination, put_returns, chunk_bytes):
    journal = recorder.journal
    binding = journal.binding
    _need(type(binding) is dict and type(payload) is dict, "readback_binding_type")
    identity = {key: payload[key] for key in
                ("job_id", "endpoint", "kernel_id", "session_id")}
    _need(binding["identity"] == identity
          and binding["payload_sha256"] == payload["payload_sha256"]
          and binding["code_sha256"] == payload["code_sha256"]
          and binding["capture_policy"] == payload["phase_capture"]
          and binding["private_contract_sha256"]
          == _sha(_canonical(payload["private_inputs"])), "readback_binding_mismatch")
    job_id = identity["job_id"]
    _need(type(job_id) is str and typed_errors.UUID.fullmatch(job_id),
          "readback_job_id")
    # This observer is deliberately limited to the existing private-inputs-v1
    # namespace; any other namespace is left uninstrumented, not authorized.
    expected_path = "/content/hepta_jobs/" + job_id + ".private-inputs-v1/inputs.zip"
    _need(type(destination) is str and destination == expected_path,
          "readback_bound_destination")
    archive = payload["private_inputs"]["archive"]
    _need(type(archive) is dict and type(archive["bytes"]) is int
          and 0 < archive["bytes"] <= 1 << 30
          and type(archive["sha256"]) is str and HEX.fullmatch(archive["sha256"]),
          "readback_archive")
    _need(type(chunk_bytes) is int and chunk_bytes == 1 << 18
          and type(put_returns) is int
          and put_returns == (archive["bytes"] + chunk_bytes - 1) // chunk_bytes,
          "readback_put_returns")
    for key in ("payload_sha256", "code_sha256"):
        _need(type(payload[key]) is str and HEX.fullmatch(payload[key]),
              "readback_input_digest")
    root = Path(journal.root)
    _need(root.is_absolute() and ".." not in root.parts, "readback_state_path")
    return {
        "root": root, "job_id": job_id,
        "identity_sha256": _sha(_canonical(identity)),
        "code_sha256": payload["code_sha256"],
        "payload_sha256": payload["payload_sha256"],
        "private_contract_sha256": binding["private_contract_sha256"],
        "remote_request_path": destination, "method": "GET",
        "archive": {"bytes": archive["bytes"], "sha256": archive["sha256"]},
        "put_calls_returned": put_returns, "chunk_bytes": chunk_bytes,
        "events": [], "events_truncated": False, "first_error_phase": None,
        "started_monotonic_ns": time.monotonic_ns(),
    }


def _write_record(state, record):
    root = state["root"]
    for entry in (root, *root.parents):
        _need(not entry.is_symlink(), "readback_state_symlink")
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        observed = os.fstat(directory)
        _need(stat.S_ISDIR(observed.st_mode) and observed.st_uid == os.geteuid()
              and not observed.st_mode & 0o077, "readback_state_permissions")
        body = _canonical(record) + b"\n"
        _need(len(body) <= MAX_PRIVATE_BYTES, "readback_observation_size")
        name = state["job_id"] + ".private-readback-observation-v1.json"
        fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                     | os.O_NONBLOCK | os.O_WRONLY, 0o600, dir_fd=directory)
        try:
            observed = os.fstat(fd)
            _need(stat.S_ISREG(observed.st_mode) and observed.st_nlink == 1
                  and observed.st_uid == os.geteuid()
                  and not observed.st_mode & 0o077, "readback_output_identity")
            view = memoryview(body)
            while view:
                count = os.write(fd, view)
                _need(type(count) is int and count > 0, "readback_short_write")
                view = view[count:]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.fsync(directory)
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=directory)
        try:
            observed = os.fstat(fd)
            _need(stat.S_ISREG(observed.st_mode) and observed.st_nlink == 1
                  and observed.st_uid == os.geteuid()
                  and not observed.st_mode & 0o077
                  and observed.st_size == len(body), "readback_output_read_identity")
            parts, total = [], 0
            while total <= MAX_PRIVATE_BYTES:
                part = os.read(fd, min(65536, MAX_PRIVATE_BYTES + 1 - total))
                if not part:
                    break
                parts.append(part)
                total += len(part)
            _need(b"".join(parts) == body, "readback_output_readback")
        finally:
            os.close(fd)
        return {"retained": True, "bytes": len(body), "sha256": _sha(body)}
    finally:
        os.close(directory)


def _finish(state, original_exc):
    returned = original_exc is None
    record = {
        "schema": SCHEMA,
        "job_id": state["job_id"],
        "binding": {key: state[key] for key in
                    ("identity_sha256", "code_sha256", "payload_sha256",
                     "private_contract_sha256")},
        "operation": "archive_readback_verify",
        "method": "GET",
        "remote_request_path": state["remote_request_path"],
        "archive": state["archive"],
        "put_calls_returned": state["put_calls_returned"],
        "chunk_bytes": state["chunk_bytes"],
        "events": state["events"],
        "events_truncated": state["events_truncated"],
        "first_error_phase": state["first_error_phase"],
        "readback_callback_returned": returned,
        "started_monotonic_ns": state["started_monotonic_ns"],
        "finished_monotonic_ns": time.monotonic_ns(),
        "original_error": (None if returned
                           else typed_errors.exception_graph(original_exc)),
        "remote_effect_outcome": "unknown",
        "original_job_terminal_inferred": False,
        "retry_authorized": False, "release_authorized": False,
        "resume_authorized": False, "scientific_dispatch_authorized": False,
        "response_body_retained": False, "headers_retained": False,
        "exception_text_retained": False, "query_or_credentials_retained": False,
    }
    retention = {"retained": False}
    observation_error = None
    try:
        retention = _write_record(state, record)
    except BaseException as exc:
        observation_error = _public_error(exc)
    # Only a fixed public whitelist is serialized. Never serialize record,
    # binding identity, remote path, request args, response, or exception text.
    summary = {
        "schema": PUBLIC_SCHEMA, "job_id": state["job_id"],
        "operation": "archive_readback_verify", "method": "GET",
        "input_archive_bytes": state["archive"]["bytes"],
        "input_archive_sha256": state["archive"]["sha256"],
        "code_sha256": state["code_sha256"],
        "payload_sha256": state["payload_sha256"],
        "put_calls_returned": state["put_calls_returned"],
        "readback_callback_returned": returned,
        "first_error_phase": state["first_error_phase"],
        "events_truncated": state["events_truncated"],
        "http_statuses_observed": [
            event["http_status"] for event in state["events"]
            if event["transition"] == "HTTP_STATUS"
        ],
        "original_error": None if returned else _public_error(original_exc),
        "private_observation": retention,
        "observation_error": observation_error,
        "remote_effect_outcome": "unknown", "terminal_transition": False,
        "retry_authorized": False, "release_authorized": False,
        "resume_authorized": False, "scientific_dispatch_authorized": False,
    }
    try:
        body = _canonical(summary) + b"\n"
        if len(body) <= MAX_PUBLIC_BYTES:
            # One bounded best-effort write. A short write is not retried and
            # is never represented as durable custody or a complete record.
            os.write(2, body)
    except BaseException:
        pass


class _Capture:
    def __init__(self, recorder, payload, destination, put_returns, chunk_bytes):
        self.args = recorder, payload, destination, put_returns, chunk_bytes
        self.state = None
        self.token = None

    def __enter__(self):
        try:
            if _CURRENT.get() is not None:
                return None
            self.state = _make_state(*self.args)
            self.token = _CURRENT.set(self.state)
        except BaseException:
            self.state = None
        return None

    def __exit__(self, exc_type, exc, traceback):
        try:
            if self.token is not None:
                _CURRENT.reset(self.token)
        except BaseException:
            pass
        try:
            if self.state is not None:
                _finish(self.state, exc)
        except BaseException:
            pass
        return False


def capture(recorder, payload, destination, *, put_returns, chunk_bytes):
    """Observe this already-bound readback; never swallow its exception."""
    return _Capture(recorder, payload, destination, put_returns, chunk_bytes)
