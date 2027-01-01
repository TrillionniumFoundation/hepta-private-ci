#!/usr/bin/env python3
"""Bounded, durable Colab/Kaggle routing through account-isolated adapters.

This controller never copies credentials, aggregates account quotas, repeats an
uncertain cloud effect, or changes a request's provider/account after planning.
All provider APIs are invoked through the installed account launchers.
"""
from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
import time
import uuid
import colab_private_protocol as colab_private
import colab_private_cpu600 as colab_private600
import colab_private_owned_encoder as colab_owned
import resource_profiles as resources

VERSION = "0.1.11-private-owned-encoder-v1"
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
PROVIDERS = ("kaggle", "colab")
RETIRED_REMOTE_ABSENT = "RETIRED_REMOTE_ABSENT"
TERMINAL = {"COLLECTED", "CLEANED_NOT_EXECUTED", "REJECTED", "EXPIRED", RETIRED_REMOTE_ABSENT, "CLOSED_CPU600_PRE_SCIENCE", "CLOSED_CPU600_PRE_SCIENCE_CURRENT_V2"}
COLAB_TERMINAL = {"succeeded", "failed", "cancelled", "timed_out"}
COLAB_RELEASE_AUTH_LOCKED = {"AUTH_KEYRING_LOCKED", "COLAB_AUTH_KEYRING_LOCKED"}
COLAB_READY_PHASES = {"runtime_ready", "kernel_ready", "bound"}
KAGGLE_TERMINAL = {"COMPLETE", "ERROR", "CANCEL_ACKNOWLEDGED"}
MAX_SOURCE = 2 * 1024 * 1024
INPUT_REFERENCE_KINDS = ("dataset", "kernel", "model", "competition")
INPUT_ATTESTATION = "hepta-input-attestation.json"
MAX_PRIVATE_INPUT_BYTES = 64 * 1024 * 1024


class RouterError(Exception):
    def __init__(self, code, details=None):
        super().__init__(code)
        self.code = code
        self.details = details or {}


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def private_dir(path):
    path = Path(path).absolute()
    if path.resolve() != path:
        raise RouterError("STATE_SYMLINK_REJECTED")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.stat()
    if info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise RouterError("STATE_DIRECTORY_NOT_PRIVATE")
    return path


def atomic_write(path, data):
    path = Path(path)
    parent = private_dir(path.parent)
    temp = parent / (".write-" + uuid.uuid4().hex)
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temp.unlink(missing_ok=True)


@contextmanager
def locked(path, timeout=15):
    path = Path(path)
    private_dir(path.parent)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or info.st_nlink != 1 or info.st_mode & 0o077:
            raise RouterError("LOCK_FILE_UNSAFE")
        until = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= until:
                    raise RouterError("ACCOUNT_OR_REQUEST_BUSY")
                time.sleep(0.05)
        yield
    finally:
        os.close(fd)


def duration(value):
    if isinstance(value, bool):
        raise RouterError("QUOTA_SCHEMA_INVALID")
    if isinstance(value, str) and re.fullmatch(r"\d+(?:\.\d+)?s", value):
        result = float(value[:-1])
    elif isinstance(value, (int, float)):
        result = float(value)
    else:
        raise RouterError("QUOTA_SCHEMA_INVALID")
    if not math.isfinite(result) or result < 0:
        raise RouterError("QUOTA_SCHEMA_INVALID")
    return result


def artifact_name(value):
    p = Path(value)
    if (not value or p.is_absolute() or any(x in (".", "..") for x in p.parts)
            or "\\" in value or "\x00" in value or len(value.encode()) > 512 or value != p.as_posix()):
        raise RouterError("INVALID_ARTIFACT_NAME")
    return value


def account_identity(provider, account):
    if provider == "colab":
        verified = account.get("status") == "authorized"
        identifier = account.get("account_email")
    else:
        verified = account.get("authenticated") is True
        identifier = account.get("username")
    if not verified or not isinstance(identifier, str) or not identifier.strip():
        raise RouterError("AUTHENTICATED_IDENTITY_UNVERIFIED")
    return digest((provider + ":" + identifier.strip().casefold()).encode())


def input_references(values, kind):
    """Freeze bounded references as argv values, never URLs or shell fragments."""
    if not isinstance(values, (list, tuple)) or len(values) > 50:
        raise RouterError("INVALID_INPUT_REFERENCE", {"kind": kind})
    result = []
    for value in values:
        if (not isinstance(value, str) or not value
                or len(value.encode("utf-8")) > 512
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:@+-]*", value)
                or "://" in value or value in result):
            raise RouterError("INVALID_INPUT_REFERENCE", {"kind": kind})
        result.append(value)
    return result


def read_private_manifest(path, request_id):
    """Read a complete declaration; the adapter independently snapshots all bytes."""
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise RouterError("PRIVATE_INPUT_MANIFEST_PATH_UNSAFE")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise RouterError("PRIVATE_INPUT_MANIFEST_NOT_PRIVATE")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(128 * 1024 + 1)
    finally:
        os.close(fd)
    if len(raw) > 128 * 1024:
        raise RouterError("PRIVATE_INPUT_MANIFEST_TOO_LARGE")
    value = json.loads(raw)
    if (not isinstance(value, dict) or set(value) !=
            {"schema", "owning_task", "is_private", "license_name", "total_bytes", "files"}
            or value.get("schema") != "hepta-private-input-manifest-v1"
            or value.get("owning_task") != request_id or value.get("is_private") is not True):
        raise RouterError("PRIVATE_INPUT_MANIFEST_INVALID")
    if not isinstance(value["license_name"], str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value["license_name"]):
        raise RouterError("PRIVATE_INPUT_LICENSE_REQUIRED")
    files = value["files"]
    if not isinstance(files, list) or not 1 <= len(files) <= 32:
        raise RouterError("PRIVATE_INPUT_FILE_COUNT_INVALID")
    total, names, public_files = 0, set(), []
    for row in files:
        if not isinstance(row, dict) or set(row) != {"name", "path", "bytes", "sha256"}:
            raise RouterError("PRIVATE_INPUT_FILE_INVALID")
        name = row["name"]
        if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", name)
                or name in names or name == INPUT_ATTESTATION):
            raise RouterError("PRIVATE_INPUT_FILE_INVALID")
        names.add(name)
        if type(row["bytes"]) is not int or not 0 < row["bytes"] <= MAX_PRIVATE_INPUT_BYTES:
            raise RouterError("PRIVATE_INPUT_FILE_INVALID")
        if not isinstance(row["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", row["sha256"]):
            raise RouterError("PRIVATE_INPUT_FILE_INVALID")
        if not isinstance(row["path"], str) or not Path(row["path"]).is_absolute():
            raise RouterError("PRIVATE_INPUT_FILE_INVALID")
        total += row["bytes"]
        public_files.append({k: row[k] for k in ("name", "bytes", "sha256")})
    if type(value["total_bytes"]) is not int or value["total_bytes"] != total or total > MAX_PRIVATE_INPUT_BYTES:
        raise RouterError("PRIVATE_INPUT_TOTAL_BYTES_INVALID")
    return raw, public_files, total


def private_input_ready(record, receipt):
    expected_files = record["intent"]["private_input_files"]
    ref = receipt.get("dataset_ref", "")
    if not isinstance(ref, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}/hepta-input-[a-f0-9]{24}", ref):
        return False
    owner = ref.split("/")[0]
    return (receipt.get("schema") == "hepta-private-input-receipt-v1"
            and receipt.get("request_id") == record["provider_request_id"] + "-inputs"
            and receipt.get("task_id") == record["request_id"]
            and receipt.get("task_intent_sha256") == record["digest"]
            and receipt.get("manifest_sha256") == record["intent"]["private_input_manifest_sha256"]
            and receipt.get("account_identity_sha256") == record["account_identity_sha256"]
            and digest(("kaggle:" + owner.casefold()).encode()) == record["account_identity_sha256"]
            and receipt.get("state") == "READY_FOR_MOUNT" and receipt.get("is_private") is True
            and receipt.get("remote_effect_unknown") is False
            and receipt.get("mount_verification_required") is True
            and type(receipt.get("dataset_version")) is int and receipt["dataset_version"] == 1
            and type(receipt.get("dataset_id")) is int and receipt["dataset_id"] > 0
            and receipt.get("files") == expected_files
            and receipt.get("total_bytes") == record["intent"]["private_input_total_bytes"])


def private_input_guard(record, payload, dataset_ref):
    """Verify complete mounted bytes, then run the original source privately."""
    import textwrap
    declaration = {"schema": "hepta-input-attestation-v1", "request_id": record["request_id"],
                   "intent_sha256": record["digest"], "manifest_sha256": record["intent"]["private_input_manifest_sha256"],
                   "dataset_ref": dataset_ref, "files": record["intent"]["private_input_files"]}
    encoded_source = base64.b64encode(payload).decode("ascii")
    encoded_declaration = base64.b64encode(canonical(declaration)).decode("ascii")
    code = textwrap.dedent(f"""\
        import base64 as _b, hashlib as _h, json as _j, pathlib as _p, runpy as _r
        import os as _o, stat as _st, sys as _s, tempfile as _t
        _d = _j.loads(_b.b64decode({encoded_declaration!r}))
        def _open_directory(_path):
            _fd = _o.open("/", _o.O_RDONLY | _o.O_DIRECTORY | _o.O_NOFOLLOW)
            try:
                for _part in _path.parts[1:]:
                    _next = _o.open(_part, _o.O_RDONLY | _o.O_DIRECTORY | _o.O_NOFOLLOW, dir_fd=_fd)
                    _o.close(_fd)
                    _fd = _next
                return _fd
            except BaseException:
                _o.close(_fd)
                raise
        _owner, _slug = _d["dataset_ref"].split("/")
        _base = _p.Path("/kaggle/input")
        _candidates = (_base / _slug, _base / _owner / _slug,
                       _base / "datasets" / _owner / _slug)
        _roots = []
        try:
            for _candidate in _candidates:
                try:
                    _fd = _open_directory(_candidate)
                except FileNotFoundError:
                    continue
                except OSError:
                    raise RuntimeError("HEPTA_INPUT_PATH_MISMATCH") from None
                _roots.append((_candidate, _fd))
            if len(_roots) != 1:
                raise RuntimeError("HEPTA_INPUT_MOUNT_AMBIGUOUS" if _roots else "HEPTA_INPUT_MOUNT_MISSING")
            _root, _root_fd = _roots[0]
            for _entry in _d["files"]:
                _file = _root / _entry["name"]
                if _file.is_symlink() or _file.resolve().parent != _root.resolve():
                    raise RuntimeError("HEPTA_INPUT_PATH_MISMATCH")
                _sha, _size = _h.sha256(), 0
                _fd = _o.open(_entry["name"], _o.O_RDONLY | _o.O_NOFOLLOW | _o.O_NONBLOCK, dir_fd=_root_fd)
                with _o.fdopen(_fd, "rb") as _f:
                    _before = _o.fstat(_f.fileno())
                    if not _st.S_ISREG(_before.st_mode):
                        raise RuntimeError("HEPTA_INPUT_NOT_REGULAR")
                    for _chunk in iter(lambda: _f.read(1024 * 1024), b""):
                        _sha.update(_chunk)
                        _size += len(_chunk)
                        if _size > _entry["bytes"]:
                            raise RuntimeError("HEPTA_INPUT_SIZE_MISMATCH")
                    _after = _o.fstat(_f.fileno())
                    if any(getattr(_before, _key) != getattr(_after, _key)
                           for _key in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")):
                        raise RuntimeError("HEPTA_INPUT_CHANGED")
                if _size != _entry["bytes"] or _sha.hexdigest() != _entry["sha256"]:
                    raise RuntimeError("HEPTA_INPUT_HASH_MISMATCH")
        finally:
            for _candidate, _fd in _roots:
                _o.close(_fd)
        _d["all_file_bytes_verified"] = True
        _d["before_task_execution"] = True
        with open({INPUT_ATTESTATION!r}, "x", encoding="utf8") as _f:
            _j.dump(_d, _f, sort_keys=True)
            _f.write("\\n")
        _o.environ["HEPTA_PRIVATE_INPUT_ROOT"] = str(_root)
        _o.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"] = str(_p.Path({INPUT_ATTESTATION!r}).resolve())
        _source = _b.b64decode({encoded_source!r}, validate=True)
        if _h.sha256(_source).hexdigest() != {digest(payload)!r}:
            raise RuntimeError("HEPTA_TASK_SOURCE_MISMATCH")
        with _t.TemporaryDirectory(prefix="hepta-task-source-") as _tmp:
            _path = _p.Path(_tmp) / "train.py"
            _path.write_bytes(_source)
            _o.chmod(_path, 0o600)
            _s.argv = [str(_path)]
            _r.run_path(str(_path), run_name="__main__")
        """).encode()
    if len(code) > MAX_SOURCE:
        raise RouterError("WRAPPED_SOURCE_LIMIT_EXCEEDED")
    return code


def kaggle_submit_args(record, execution_path):
    """The only network/input policy for submission is the frozen intent."""
    intent = record["intent"]
    model = "cpu" if intent["accelerator"] == "cpu" else "NvidiaTeslaT4"
    args = ["batch", "submit", "--request-id", record["provider_request_id"],
            "--source", execution_path, "--timeout", str(intent["timeout"]),
            "--accelerator", model]
    if intent.get("kaggle_internet") is True:
        args.append("--internet")
    for kind in INPUT_REFERENCE_KINDS:
        for reference in input_references(intent.get("kaggle_" + kind + "_sources", []), kind):
            args.extend(["--" + kind + "-source", reference])
    if intent.get("private_input_manifest_sha256") and not record.get("private_input_receipt"):
        raise RouterError("PRIVATE_INPUT_RECEIPT_UNVERIFIED")
    if record.get("private_input_receipt"):
        if not private_input_ready(record, record["private_input_receipt"]):
            raise RouterError("PRIVATE_INPUT_RECEIPT_UNVERIFIED")
        args.extend(["--dataset-source", record["private_input_receipt"]["dataset_ref"]])
    return args


def private_protocol_module(declaration):
    if not isinstance(declaration, dict):
        raise RouterError("COLAB_PRIVATE_DECLARATION_REQUIRED")
    if declaration.get("schema") == colab_private.SCHEMA:
        return colab_private
    if declaration.get("schema") == colab_private600.SCHEMA:
        return colab_private600
    if declaration.get("schema") == colab_owned.SCHEMA:
        return colab_owned
    raise RouterError("COLAB_PRIVATE_PROTOCOL_UNSUPPORTED")


def colab_task_wall(protocol):
    return colab_owned.TASK_WALL_SECONDS if protocol is colab_owned else protocol.PROCESS_PROFILE['wall_seconds']


def colab_private_plan(intent, raw, request_id):
    protocol = (colab_owned if intent.get('colab_resource_profile') == resources.PRIVATE_OWNED_ENCODER
                else colab_private600 if intent.get('colab_resource_profile') == resources.PRIVATE_CPU600
                else colab_private)
    if (intent.get('requested_provider') != 'colab' or intent.get('accelerator') != 'cpu'
            or intent.get('timeout') != colab_task_wall(protocol) or raw is None):
        raise RouterError('COLAB_PRIVATE_EXPLICIT_CPU_PROFILE_REQUIRED')
    try:
        return protocol.plan_contract(raw, request_id)
    except (ValueError, OSError, KeyError, TypeError):
        raise RouterError('COLAB_PRIVATE_MANIFEST_OR_BYTES_REJECTED') from None



def colab_resource_request(selector, provider, private_manifest, private_protocol,
                           private600_protocol=False, owned_encoder_protocol=False):
    try:
        return resources.validate_router_request(selector, provider, private_manifest, private_protocol,
                                                 private600_protocol, owned_encoder_protocol)
    except resources.ResourceProfileError as exc:
        raise RouterError(exc.code) from None


def colab_resource_contract(intent, provider=None):
    try:
        return resources.router_contract(intent, provider=provider)
    except resources.ResourceProfileError as exc:
        raise RouterError(exc.code) from None


def verify_colab_resource_receipt(record, receipt, stage):
    if record["provider"] != "colab":
        return
    try:
        resources.verify_router_receipt(record["intent"], receipt, stage=stage)
    except resources.ResourceProfileError as exc:
        raise RouterError(exc.code) from None


def colab_allocation_arguments(intent):
    try:
        return resources.allocation_arguments(intent)
    except resources.ResourceProfileError as exc:
        raise RouterError(exc.code) from None

def validate_provider_intent(provider, intent, payload):
    colab_resource_contract(intent, provider)
    if type(intent.get("kaggle_internet", False)) is not bool:
        raise RouterError("INVALID_INTERNET_SETTING")
    refs = {kind: input_references(intent.get("kaggle_" + kind + "_sources", []), kind)
            for kind in INPUT_REFERENCE_KINDS}
    private_protocol = intent.get('colab_private_input_protocol')
    if private_protocol is not None:
        protocol = private_protocol_module(private_protocol)
        expected_fields = {'schema', 'archive', 'process_profile', 'protocol_sha256'}
        if protocol is colab_owned:
            expected_fields.add('preparation')
            if (private_protocol.get('preparation') != colab_owned.PREPARATION_CONTRACT
                    or digest(payload) != colab_owned.SCIENCE_SOURCE_SHA256
                    or {r['name'] for r in intent.get('private_input_files', [])} != colab_owned.OWNED_INPUT_NAMES
                    or not set(colab_owned.PREPARATION_ARTIFACTS) <= set(intent['artifacts'])):
                raise RouterError('OWNED_ENCODER_RECIPE_SOURCE_ARTIFACTS_REQUIRED')
        if (provider != 'colab' or intent.get('requested_provider') != 'colab'
                or intent.get('accelerator') != 'cpu'
                or intent.get('timeout') != colab_task_wall(protocol)
                or not intent.get('private_input_manifest_sha256')
                or not isinstance(private_protocol, dict) or set(private_protocol) != expected_fields
                or private_protocol.get('schema') != protocol.SCHEMA
                or private_protocol.get('process_profile') != protocol.PROCESS_PROFILE
                or private_protocol.get('protocol_sha256') != digest(Path(protocol.__file__).read_bytes())
                or protocol.RESOURCE_ATTESTATION not in intent['artifacts']):
            raise RouterError('COLAB_PRIVATE_VERSIONED_CONTRACT_REQUIRED')
        if ((protocol is colab_owned) != (intent.get('colab_resource_profile') == resources.PRIVATE_OWNED_ENCODER)
                or (protocol is colab_private600) != (intent.get('colab_resource_profile') == resources.PRIVATE_CPU600)):
            raise RouterError('COLAB_PRIVATE_PROFILE_PROTOCOL_PAIR_REQUIRED')
        if intent.get('kaggle_internet') or any(refs.values()):
            raise RouterError('COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED')
    elif provider == "colab" and (intent.get("kaggle_internet") or any(refs.values()) or intent.get("private_input_manifest_sha256")):
        raise RouterError("COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED")
    try:
        payload.decode("utf-8")
    except UnicodeError:
        raise RouterError("SOURCE_MUST_BE_UTF8") from None
    if provider == "colab":
        if len(payload) > 262144:
            raise RouterError("COLAB_SOURCE_LIMIT_EXCEEDED")
        wall_cap = 1560 if intent.get('colab_resource_profile') == resources.PRIVATE_OWNED_ENCODER else 600
        if not 1 <= intent["timeout"] <= wall_cap:
            raise RouterError("COLAB_PROFILE_WALL_LIMIT_EXCEEDED")
        if len(intent["artifacts"]) > 32 or set(intent["artifacts"]) & {"stdout", "stderr"}:
            raise RouterError("COLAB_ARTIFACT_CONTRACT_INVALID")


EVIDENCE_BODY_LIMIT = 65536
EVIDENCE_EVENT_LIMIT = 32
EVIDENCE_STAGES = frozenset({"SDK_PARAMETERS", "ASSIGNMENT_GET", "ASSIGNMENT_POST",
                             "ASSIGNMENT_RESULT", "OWNERSHIP_VERIFY"})
EVIDENCE_PHASES = frozenset({"begin", "parameters_ready", "dispatch_intent", "response",
                             "exception", "complete", "evidence_write_failed"})
EVIDENCE_BODY_STATES = frozenset({"hashed", "omitted_over_limit", "not_cached", "unavailable"})
EVIDENCE_HEX = re.compile(r"^[0-9a-f]{64}$")
EVIDENCE_CLASS = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]{0,159}$")
EVIDENCE_TIME = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?\+00:00$")


def public_allocation_evidence(value):
    """Strict projection: journal additions cannot expose messages or HTTP data."""
    if not isinstance(value, dict) or type(value.get("schema")) is not int or value["schema"] != 1:
        return None
    result = {"schema": 1}
    for key in ("program_sha256", "sdk_client_sha256"):
        item = value.get(key)
        if item is not None and (not isinstance(item, str) or not EVIDENCE_HEX.fullmatch(item)):
            return None
        result[key] = item
    result["persistence_failed"] = value.get("persistence_failed") is True

    def project(item):
        if not isinstance(item, dict):
            return None
        stage, phase = item.get("stage"), item.get("phase")
        if not isinstance(stage, str) or not isinstance(phase, str) or stage not in EVIDENCE_STAGES or phase not in EVIDENCE_PHASES:
            return None
        at = item.get("at")
        if not isinstance(at, str) or not EVIDENCE_TIME.fullmatch(at):
            return None
        out = {"stage": item["stage"], "phase": item["phase"], "at": at}
        if type(item.get("seq")) is int and 1 <= item["seq"] <= EVIDENCE_EVENT_LIMIT:
            out["seq"] = item["seq"]
        cls = item.get("exception_class")
        if isinstance(cls, str) and EVIDENCE_CLASS.fullmatch(cls):
            out["exception_class"] = cls
        if type(item.get("http_status")) is int and 100 <= item["http_status"] <= 599:
            out["http_status"] = item["http_status"]
        count = item.get("response_body_bytes")
        if type(count) is int and 0 <= count <= 2**63 - 1:
            out["response_body_bytes"] = count
        body_state = item.get("response_body_state")
        if isinstance(body_state, str) and body_state in EVIDENCE_BODY_STATES:
            out["response_body_state"] = body_state
        body_sha = item.get("response_body_sha256")
        if (body_state == "hashed" and type(count) is int and 0 <= count <= EVIDENCE_BODY_LIMIT
                and isinstance(body_sha, str) and EVIDENCE_HEX.fullmatch(body_sha)):
            out["response_body_sha256"] = body_sha
        return out

    events = value.get("events")
    if not isinstance(events, list) or len(events) > EVIDENCE_EVENT_LIMIT:
        return None
    result["events"] = [project(item) for item in events]
    if any(item is None for item in result["events"]):
        return None
    for key in ("first_failure", "persistence_error"):
        item = value.get(key)
        if item is not None:
            projected = project(item)
            if projected is None:
                return None
            result[key] = projected
    return result


def allocation_adapter_output(value):
    if not isinstance(value, dict) or type(value.get("schema")) is not int or value["schema"] != 1:
        return None
    rc = value.get("returncode")
    if type(rc) is not int or not -65535 <= rc <= 65535:
        return None
    result = {"schema": 1, "returncode": rc}
    for name in ("stdout", "stderr"):
        item = value.get(name)
        if not isinstance(item, dict) or type(item.get("bytes")) is not int or not 0 <= item["bytes"] <= 2**63 - 1:
            return None
        count, digest_value = item["bytes"], item.get("sha256")
        if count <= EVIDENCE_BODY_LIMIT:
            if not isinstance(digest_value, str) or not EVIDENCE_HEX.fullmatch(digest_value):
                return None
            result[name] = {"bytes": count, "sha256": digest_value, "hash_status": "full"}
        else:
            result[name] = {"bytes": count, "sha256": None, "hash_status": "omitted_over_limit"}
    return result


def captured_allocation_output(result):
    value = {"schema": 1, "returncode": result.returncode}
    for name in ("stdout", "stderr"):
        raw = getattr(result, name)
        value[name] = {"bytes": len(raw), "sha256": digest(raw) if len(raw) <= EVIDENCE_BODY_LIMIT else None}
    return allocation_adapter_output(value)


def safe_receipt(data):
    """Persist identity/status evidence, never full account credentials/URLs."""
    allowed = {"schema", "request_id", "input_digest", "submission_state", "remote_submission_state",
               "remote_effect_unknown", "remote_state", "notebook_ref", "notebook_version", "kernel_id",
               "kernel_session_id", "identity_verified", "last_error", "event_count", "job_id", "state",
               "payload_sha256", "code_sha256", "endpoint", "session_id", "submit_attempts", "error_code",
               "cloud_execution_stopped", "phase", "key", "owned_runtime", "owned_kernel", "profile_hash",
               "runtime_submit_attempts", "release_submit_attempts", "kernel_submit_attempts", "updated_at", "actual_spec",
               "refusal_http_status", "refusal_source", "remote_submission_replayed", "reconciled",
               "local_only_cancel", "cleanup_reason", "never_dispatched", "cleanup_evidence",
               "allocation_reconciliation", "allocation_absence_observations",
               "task_id", "task_intent_sha256", "manifest_sha256", "account_identity_sha256",
               "dataset_ref", "dataset_id", "dataset_version", "is_private", "files", "total_bytes",
               "mount_verification_required", "observations", "private_inputs", "remote_dir"}
    out = {k: v for k, v in data.items() if k in allowed}
    out.update(resources.safe_receipt_fields(data))
    first_failure = public_allocation_first_failure(data.get("allocation_first_failure"))
    if first_failure is not None:
        out["allocation_first_failure"] = first_failure
    reconcile_failure = public_reconcile_failure(data.get("failure_diagnostic"))
    if reconcile_failure is not None:
        out["failure_diagnostic"] = reconcile_failure
    if isinstance(out.get("last_error"), dict):
        out["last_error"] = {k: v for k, v in out["last_error"].items() if k in ("code", "type")}
    evidence = public_allocation_evidence(data.get("allocation_evidence"))
    if evidence is not None:
        out["allocation_evidence"] = evidence
        adapter_output = allocation_adapter_output(data.get("adapter_output"))
        if adapter_output is not None:
            out["adapter_output"] = adapter_output
    return out


def current_colab_absence_retirement_v2(record, receipt):
    """Validate the retained v2 proof; no provider operation or ownership grant.

    The original authenticated adapter validates its full private journal. This
    second check binds its public proof to the router request and preserves the
    explicitly unknown historical allocation. It does not assert future absence.
    """
    if type(record) is not dict or type(receipt) is not dict:
        return False

    def stamp(value):
        if type(value) is not str:
            raise ValueError()
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError()
        return result.astimezone(timezone.utc)

    try:
        if (record.get("provider") != "colab"
                or record.get("adapter_job_id")
                or set(record["effects"]) != {"allocate"}
                or receipt.get("phase") != "allocation_absent"
                or receipt.get("key") != record["provision_key"]
                or record["provider_request_id"] != record["provision_key"]
                or receipt.get("owned_runtime") is not False
                or receipt.get("owned_kernel") is not False
                or any(receipt.get(k) is not None for k in
                       ("endpoint", "kernel_id", "server_session_id", "profile_path", "profile_hash"))
                or any(type(receipt.get(k, default)) is not int or receipt.get(k, default) != expected
                       for k, default, expected in (("runtime_submit_attempts", None, 1),
                                                  ("kernel_submit_attempts", None, 0),
                                                  ("release_submit_attempts", 0, 0)))):
            return False
        proof = receipt["allocation_reconciliation"]
        keys = {"schema", "reason", "original_phase", "original_error_code", "scope_sha256",
                "at", "historical_allocation_outcome", "current_allocation_absence_verified",
                "original_request_must_not_be_replayed", "atomic_provider_snapshot",
                "future_allocation_impossibility_proven", "age_gate_role"}
        if (type(proof) is not dict or set(proof) != keys
                or proof["schema"] != "colab-current-absence-retirement-v2"
                or proof["reason"] != "two_scoped_typed_absence_and_empty_account_inventory_observations"
                or proof["original_phase"] != "allocation_unknown"
                or proof["historical_allocation_outcome"] != "unknown"
                or proof["current_allocation_absence_verified"] is not True
                or proof["original_request_must_not_be_replayed"] is not True
                or proof["atomic_provider_snapshot"] is not False
                or proof["future_allocation_impossibility_proven"] is not False
                or proof["age_gate_role"] != "stability_only"):
            return False
        saved = receipt["allocation_absence_observations"]
        if (type(saved) is not dict or set(saved) != {"scope_sha256", "observations"}
                or type(saved["observations"]) is not list or len(saved["observations"]) != 2):
            return False
        first, second = saved["observations"]
        scope = first["scope"]
        scope_keys = {"key", "notebook_hash", "requested_spec",
                      "account_identity_sha256", "resource_contract_sha256"}
        requested = record["intent"]["accelerator"]
        expected_spec = ({"variant": "GPU", "accelerator": "T4", "shape": "STANDARD"}
                         if requested == "T4" else
                         {"variant": "DEFAULT", "accelerator": "NONE", "shape": "STANDARD"}
                         if requested == "cpu" else None)
        if (type(scope) is not dict or set(scope) != scope_keys
                or scope["key"] != record["provision_key"]
                or scope["account_identity_sha256"] != record["account_identity_sha256"]
                or not re.fullmatch(r"[0-9a-f]{64}", scope["account_identity_sha256"])
                or type(scope["notebook_hash"]) is not str
                or str(uuid.UUID(scope["notebook_hash"])) != scope["notebook_hash"]
                or expected_spec is None or scope["requested_spec"] != expected_spec
                or type(scope["resource_contract_sha256"]) is not str
                or not re.fullmatch(r"[0-9a-f]{64}", scope["resource_contract_sha256"])):
            return False
        bound_sha = digest(canonical(scope))
        if saved["scope_sha256"] != bound_sha or proof["scope_sha256"] != bound_sha:
            return False
        checked = stamp(proof["at"])
        # The router's durable effect intent precedes the one adapter POST.
        if not 300 <= (checked - stamp(record["effects"]["allocate"]["at"])).total_seconds() <= 366*86400:
            return False
        observation_keys = {"schema", "scope", "scope_sha256", "read_started_at", "observed_at",
                            "response_type", "notebook_identity_verified",
                            "variant_accelerator_identity_verified", "request_spec_bound",
                            "shape_echo_available", "account_identity_verified",
                            "provider_read_count", "assignment_list_count", "consumption_assignment_count"}
        times = []
        for observation, age in ((first, 600), (second, 60)):
            if (type(observation) is not dict or set(observation) != observation_keys
                    or observation["schema"] != "colab-current-allocation-absence-v2"
                    or canonical(observation["scope"]) != canonical(scope)
                    or observation["scope_sha256"] != bound_sha
                    or observation["response_type"] != "GetAssignmentResponse"
                    or any(observation[k] is not True for k in
                           ("notebook_identity_verified", "variant_accelerator_identity_verified",
                            "request_spec_bound", "account_identity_verified"))
                    or observation["shape_echo_available"] is not False
                    or any(type(observation[k]) is not int or observation[k] != expected
                           for k, expected in (("provider_read_count", 3),
                                               ("assignment_list_count", 0), ("consumption_assignment_count", 0)))):
                return False
            started, observed = stamp(observation["read_started_at"]), stamp(observation["observed_at"])
            if not 0 <= (observed-started).total_seconds() <= 60:
                return False
            if not 0 <= (checked-observed).total_seconds() <= age:
                return False
            times.append((started, observed))
        if (not 2 <= (times[1][1]-times[0][1]).total_seconds() <= 600
                or times[1][0] < times[0][1]):
            return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def task_owned_colab_allocation(record, receipt):
    """Only the original provisioner's one confirmed allocation grants custody."""
    return (receipt.get("phase") in COLAB_READY_PHASES
            and receipt.get("key") == record["provision_key"]
            and receipt.get("owned_runtime") is True
            and type(receipt.get("runtime_submit_attempts")) is int
            and receipt["runtime_submit_attempts"] == 1
            and isinstance(receipt.get("endpoint"), str) and bool(receipt["endpoint"]))



KAGGLE_MANIFEST_NAME = "hepta-execution-manifest.json"
KAGGLE_ENVELOPE_PROTOCOL = "kaggle-execution-manifest-v1"

def kaggle_execution_source(payload, provider_request_id, artifacts):
    # The original source is retained byte-for-byte. Its private temporary
    # execution file is outside Kaggle's output root, with the same __file__
    # bytes, argv and __main__ semantics as a normal standalone script.
    import base64
    values = repr((base64.b64encode(payload).decode(), provider_request_id, list(artifacts)))
    return ("""import base64, hashlib, json, os, pathlib, runpy, stat, sys, tempfile
_hepta_encoded, _hepta_request, _hepta_expected = """ + values + """
_hepta_root = pathlib.Path.cwd().resolve()
_hepta_manifest = _hepta_root / 'hepta-execution-manifest.json'
if _hepta_manifest.exists() or _hepta_manifest.is_symlink():
    raise RuntimeError('HEPTA_RESERVED_MANIFEST_EXISTS')
with tempfile.TemporaryDirectory(prefix='hepta-source-') as _hepta_tmp:
    _hepta_source = pathlib.Path(_hepta_tmp) / 'train.py'
    _hepta_source.write_bytes(base64.b64decode(_hepta_encoded, validate=True))
    os.chmod(_hepta_source, 0o600)
    sys.argv = [str(_hepta_source)]
    try:
        runpy.run_path(str(_hepta_source), run_name='__main__')
    except SystemExit as _hepta_exit:
        if _hepta_exit.code not in (None, 0):
            raise
if pathlib.Path.cwd().resolve() != _hepta_root:
    raise RuntimeError('HEPTA_OUTPUT_CWD_CHANGED')
if _hepta_manifest.exists() or _hepta_manifest.is_symlink():
    raise RuntimeError('HEPTA_RESERVED_MANIFEST_EXISTS')
_hepta_files = []
for _hepta_dir, _hepta_dirs, _hepta_names in os.walk(_hepta_root, followlinks=False):
    for _hepta_name in _hepta_dirs:
        if pathlib.Path(_hepta_dir, _hepta_name).is_symlink():
            raise RuntimeError('HEPTA_OUTPUT_SYMLINK')
    for _hepta_name in _hepta_names:
        _hepta_path = pathlib.Path(_hepta_dir, _hepta_name)
        _hepta_st = _hepta_path.lstat()
        if not stat.S_ISREG(_hepta_st.st_mode):
            raise RuntimeError('HEPTA_OUTPUT_NOT_REGULAR')
        _hepta_rel = _hepta_path.relative_to(_hepta_root).as_posix()
        if _hepta_rel in ('hepta-execution-manifest.json', '.hepta-download-receipt.json'):
            raise RuntimeError('HEPTA_RESERVED_OUTPUT')
        _hepta_hash = hashlib.sha256()
        with _hepta_path.open('rb') as _hepta_stream:
            while _hepta_chunk := _hepta_stream.read(1048576):
                _hepta_hash.update(_hepta_chunk)
        _hepta_after = _hepta_path.stat()
        if any(getattr(_hepta_after, k) != getattr(_hepta_st, k) for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")):
            raise RuntimeError('HEPTA_OUTPUT_CHANGED')
        _hepta_files.append({'path': _hepta_rel, 'bytes': _hepta_st.st_size,
                             'sha256': _hepta_hash.hexdigest()})
if not set(_hepta_expected).issubset({_hepta_f['path'] for _hepta_f in _hepta_files}):
    raise RuntimeError('HEPTA_EXPECTED_OUTPUT_MISSING')
_hepta_body = json.dumps({'schema': 'hepta-artifact-manifest-v1',
    'request_id': _hepta_request, 'files': sorted(_hepta_files, key=lambda f: f['path'])},
    sort_keys=True, separators=(',', ':')).encode() + bytes([10])
_hepta_fd = os.open(_hepta_manifest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
with os.fdopen(_hepta_fd, 'wb') as _hepta_out:
    _hepta_out.write(_hepta_body)
    _hepta_out.flush()
    os.fsync(_hepta_out.fileno())
""").encode()

def add_kaggle_artifact_envelope(record, directory):
    if record['provider'] != 'kaggle' or record.get('adoption'):
        return
    if KAGGLE_MANIFEST_NAME in record['intent']['artifacts']:
        raise RouterError('RESERVED_ARTIFACT_NAME')
    payload = Path(record['source']).read_bytes()
    if record['intent'].get('private_input_manifest_sha256'):
        receipt = record.get('private_input_receipt')
        if receipt is None:
            record['execution_source_pending_private_inputs'] = True
            return
        if not private_input_ready(record, receipt):
            raise RouterError('PRIVATE_INPUT_RECEIPT_UNVERIFIED')
        guarded = private_input_guard(record, payload, receipt['dataset_ref'])
        body = kaggle_execution_source(guarded, record['provider_request_id'], record['intent']['artifacts'])
        if len(body) > MAX_SOURCE:
            raise RouterError('EXECUTION_SOURCE_TOO_LARGE')
        target = directory / 'execution-private-inputs.py'
        if target.exists():
            if target.is_symlink() or target.read_bytes() != body:
                raise RouterError('EXECUTION_SOURCE_CHANGED')
        else:
            atomic_write(target, body)
        record['execution_source'] = {'path': str(target), 'sha256': digest(body),
            'original_sha256': digest(payload), 'protocol': KAGGLE_ENVELOPE_PROTOCOL,
            'manifest_name': KAGGLE_MANIFEST_NAME,
            'private_input_manifest_sha256': record['intent']['private_input_manifest_sha256'],
            'private_input_dataset_ref': receipt['dataset_ref']}
        record.pop('execution_source_pending_private_inputs', None)
        return
    body = kaggle_execution_source(payload, record['provider_request_id'], record['intent']['artifacts'])
    if len(body) > MAX_SOURCE:
        raise RouterError('EXECUTION_SOURCE_TOO_LARGE')
    target = directory / 'execution.py'
    atomic_write(target, body)
    record['execution_source'] = {'path': str(target), 'sha256': digest(body),
        'original_sha256': digest(payload), 'protocol': KAGGLE_ENVELOPE_PROTOCOL,
        'manifest_name': KAGGLE_MANIFEST_NAME}

def verified_execution_path(record, payload):
    if record['provider'] == 'colab' and record['intent'].get('colab_private_input_protocol'):
        validate_provider_intent('colab', record['intent'], payload)
        if record.get('execution_source'):
            raise RouterError('COLAB_PRIVATE_UNEXPECTED_EXECUTION_WRAPPER')
        return record['source']
    if record['intent'].get('private_input_manifest_sha256'):
        envelope = record.get('execution_source')
        if envelope is None:
            if (record.get('execution_source_pending_private_inputs') is True
                    and 'submit' not in record.get('effects', {})):
                return record['source']  # Preparation only; never passed to submit.
            raise RouterError('PRIVATE_INPUT_EXECUTION_SOURCE_MISSING')
        receipt = record.get('private_input_receipt')
        if not private_input_ready(record, receipt or {}):
            raise RouterError('PRIVATE_INPUT_RECEIPT_UNVERIFIED')
        guarded = private_input_guard(record, payload, receipt['dataset_ref'])
        expected = kaggle_execution_source(guarded, record['provider_request_id'], record['intent']['artifacts'])
        path = Path(record['source']).parent / 'execution-private-inputs.py'
        descriptor = {'path': str(path), 'sha256': digest(expected), 'original_sha256': digest(payload),
            'protocol': KAGGLE_ENVELOPE_PROTOCOL, 'manifest_name': KAGGLE_MANIFEST_NAME,
            'private_input_manifest_sha256': record['intent']['private_input_manifest_sha256'],
            'private_input_dataset_ref': receipt['dataset_ref']}
        if (record['provider'] != 'kaggle' or envelope != descriptor or path.is_symlink()
                or path.read_bytes() != expected or len(expected) > MAX_SOURCE):
            raise RouterError('EXECUTION_SOURCE_CHANGED')
        return str(path)
    envelope = record.get('execution_source')
    if not envelope:
        return record['source']
    expected = kaggle_execution_source(payload, record['provider_request_id'], record['intent']['artifacts'])
    path = Path(record['source']).parent / 'execution.py'
    if (record['provider'] != 'kaggle' or envelope.get('protocol') != KAGGLE_ENVELOPE_PROTOCOL
            or envelope.get('original_sha256') != digest(payload)
            or envelope.get('manifest_name') != KAGGLE_MANIFEST_NAME
            or envelope.get('path') != str(path) or path.is_symlink()
            or envelope.get('sha256') != digest(expected) or path.read_bytes() != expected):
        raise RouterError('EXECUTION_SOURCE_CHANGED')
    return str(path)


def private_input_lease_fd(lockpath):
    """Return only the already-owned global account flock description.

    This does not create a second lock or relax the original Store/coordinator
    lease. A separate descriptor must be excluded, while the inherited
    descriptor must reaffirm the same exclusive flock without blocking.
    """
    lockpath = Path(lockpath)
    if lockpath.resolve() != lockpath:
        raise RouterError("INPUT_ACCOUNT_LOCK_UNSAFE")
    probe = os.open(lockpath, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        target = os.fstat(probe)
        if (not stat.S_ISREG(target.st_mode) or target.st_uid != os.geteuid()
                or target.st_nlink != 1 or target.st_mode & 0o077):
            raise RouterError("INPUT_ACCOUNT_LOCK_UNSAFE")
        try:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            fcntl.flock(probe, fcntl.LOCK_UN)
            raise RouterError("INPUT_ACCOUNT_LEASE_NOT_HELD")
        names = list(Path("/proc/self/fd").iterdir())
        if len(names) > 4096:
            raise RouterError("INPUT_ACCOUNT_FD_BOUND_EXCEEDED")
        for candidate in names:
            if not candidate.name.isdigit():
                continue
            fd = int(candidate.name)
            if fd < 3 or fd == probe:
                continue
            try:
                current = os.fstat(fd)
            except OSError:
                continue
            if (current.st_dev, current.st_ino) != (target.st_dev, target.st_ino):
                continue
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            return fd
        raise RouterError("INPUT_ACCOUNT_LEASE_NOT_OWNED")
    finally:
        os.close(probe)


def private_input_lease_context(record, home, directory):
    if (record["provider"] != "kaggle" or record.get("adoption")
            or not record["intent"].get("private_input_manifest_sha256")
            or "submit" in record.get("effects", {})):
        raise RouterError("INPUT_ROUTER_CONTEXT_SCOPE_INVALID")
    path = Path(home) / ".config/hepta-kaggle/accounts.json"
    if path.resolve() != path:
        raise RouterError("INPUT_ROUTER_ACCOUNT_CONFIG_UNVERIFIED")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_nlink != 1 or info.st_mode & 0o077 or not 0 < info.st_size <= 131072):
            raise RouterError("INPUT_ROUTER_ACCOUNT_CONFIG_UNVERIFIED")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(131073)
        final = os.fstat(fd)
        if len(raw) != info.st_size or any(getattr(info, k) != getattr(final, k) for k in
                ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")):
            raise RouterError("INPUT_ROUTER_ACCOUNT_CONFIG_UNVERIFIED")
        entry = json.loads(raw)["accounts"][record["account"]]
        binding = {k: entry[k] for k in ("username", "batch_state_dir", "credentials_file")}
        if (any(not isinstance(v, str) or not v for v in binding.values())
                or not Path(binding["batch_state_dir"]).is_absolute()
                or not Path(binding["credentials_file"]).is_absolute()
                or digest(("kaggle:" + binding["username"].casefold()).encode()) != record["account_identity_sha256"]):
            raise RouterError("INPUT_ROUTER_ACCOUNT_CONFIG_UNVERIFIED")
    except (ValueError, TypeError, KeyError):
        raise RouterError("INPUT_ROUTER_ACCOUNT_CONFIG_UNVERIFIED") from None
    finally:
        os.close(fd)
    context = {"schema": "hepta-router-private-input-lease-v1",
               "task_id": record["request_id"], "provider_request_id": record["provider_request_id"],
               "input_request_id": record["provider_request_id"] + "-inputs", "provider": "kaggle",
               "account_alias": record["account"], "account_identity_sha256": record["account_identity_sha256"],
               "intent_sha256": record["digest"], "manifest_sha256": record["intent"]["private_input_manifest_sha256"],
               "account_binding_sha256": digest(canonical(binding))}
    payload = canonical(context)
    destination = Path(directory) / "private-input-lease.json"
    if destination.exists():
        if destination.is_symlink() or destination.read_bytes() != payload:
            raise RouterError("INPUT_ROUTER_CONTEXT_CHANGED")
    else:
        atomic_write(destination, payload)
    return destination, digest(payload)


def inventory_capacity_evidence(inventory):
    """Compare two current readouts; this is not an atomic allocation proof."""
    evidence = {"schema": "hepta.inventory.capacity.v1", "status": "unverified",
                "list_count": None, "reported_count": None,
                "atomic_snapshot": False, "allocation_guarantee": False}
    if type(inventory) is not dict:
        return dict(evidence, reason="INVENTORY_SCHEMA_INVALID")
    assignments = inventory.get("assignments")
    consumption = inventory.get("consumption")
    if type(assignments) is not dict or assignments.get("status") != "available":
        return dict(evidence, reason="ASSIGNMENTS_UNAVAILABLE")
    runtimes = assignments.get("runtimes")
    if type(runtimes) is not list or any(type(row) is not dict for row in runtimes):
        return dict(evidence, reason="ASSIGNMENTS_SCHEMA_INVALID")
    evidence["list_count"] = len(runtimes)
    if type(consumption) is not dict or consumption.get("status") != "available":
        return dict(evidence, reason="CONSUMPTION_UNAVAILABLE")
    count = consumption.get("assignments_count")
    if type(count) is not int or count < 0:
        return dict(evidence, reason="CONSUMPTION_COUNT_INVALID")
    evidence["reported_count"] = count
    if count != len(runtimes):
        return dict(evidence, status="contradictory", reason="ASSIGNMENT_COUNT_CONFLICT")
    return dict(evidence, status="consistent", reason="TWO_READOUTS_AGREE")


def public_allocation_first_failure(value):
    """Allow only bounded stage/type facts, never exception text or repr."""
    if type(value) is not dict or set(value) != {"schema", "stage", "kind"}:
        return None
    if value.get("schema") != "hepta.allocation.first-failure.v1":
        return None
    stages = {"sdk_assign", "endpoint_identity", "ownership_record", "inventory_confirmation"}
    kinds = {"TimeoutError", "ConnectionError", "ConnectionAbortedError",
             "ConnectionRefusedError", "ConnectionResetError", "BrokenPipeError",
             "FileNotFoundError", "PermissionError", "OSError", "ValueError",
             "TypeError", "RuntimeError", "BootstrapError", "AllocationRefused",
             "other_exception"}
    if type(value.get("stage")) is not str or value["stage"] not in stages:
        return None
    if type(value.get("kind")) is not str or value["kind"] not in kinds:
        return None
    return dict(value)


def public_reconcile_failure(value):
    """Strict bounded normal-reconcile diagnostics, never evidence of absence."""
    stages = {"backend_construction", "journal_construction", "manager_construction",
        "journal_lock_entry", "record_validation", "reconcile", "allocation_observation",
        "preflight_failure_save", "journal_lock_exit", "backend_close"}
    kinds = {"TimeoutError", "ConnectionError", "ConnectionAbortedError",
        "ConnectionRefusedError", "ConnectionResetError", "BrokenPipeError",
        "FileNotFoundError", "PermissionError", "OSError", "ValueError", "TypeError",
        "RuntimeError", "ImportError", "ModuleNotFoundError", "KeyboardInterrupt", "SystemExit",
        "BootstrapError", "AuthFailure", "AuthRequired", "IntegrityError", "ResourceProfileError",
        "ContractError", "ContinuationError", "other_exception"}
    def item(row):
        return (type(row) is dict and set(row) == {"stage", "kind"}
            and type(row["stage"]) is str and row["stage"] in stages
            and type(row["kind"]) is str and row["kind"] in kinds)
    if (type(value) is not dict or set(value) != {"schema", "stage", "kind", "secondary"}
            or value["schema"] != "hepta.colab.reconcile-failure.v1"
            or not item({"stage": value["stage"], "kind": value["kind"]})
            or type(value["secondary"]) is not list or len(value["secondary"]) > 3
            or any(not item(row) or row["stage"] not in
                {"preflight_failure_save", "journal_lock_exit", "backend_close"}
                for row in value["secondary"])):
        return None
    return {"schema": value["schema"], "stage": value["stage"], "kind": value["kind"],
            "secondary": [dict(row) for row in value["secondary"]]}


def public_readiness_failure(value, provider):
    """Project only the reviewed diagnostic schema; it grants no readiness."""
    if type(value) is not dict or type(provider) is not str or provider not in {"colab", "kaggle"}:
        return None
    common = {"schema", "provider", "stage", "kind"}
    optional = {"safe_code"} if provider == "colab" else {"rpc_action", "remote_effect_unknown", "errno"}
    if set(value) - common - optional or not common <= set(value):
        return None
    if value.get("schema") != "hepta.readiness.failure.v1" or value.get("provider") != provider:
        return None
    stages = {"backend_construction", "inventory", "readiness"} if provider == "colab" else {"open", "read", "decode"}
    kinds = {"network_timeout", "network_connection", "tls_failure", "tls_certificate",
             "dependency_missing", "interrupted", "cached_authorization", "account_identity",
             "dns_failure", "os_error", "json_decode", "url_error", "unclassified"}
    if (type(value.get("stage")) is not str or type(value.get("kind")) is not str
            or value["stage"] not in stages or value["kind"] not in kinds):
        return None
    if provider == "colab":
        allowed = {"AUTH_KEYRING_PLATFORM_UNVERIFIED", "AUTH_KEYRING_BACKEND_UNVERIFIED",
                   "AUTH_KEYRING_PROBE_TIMEOUT", "AUTH_KEYRING_UNAVAILABLE", "AUTH_KEYRING_LOCKED",
                   "AUTH_USER_INTERACTION_REQUIRED", "AUTH_REFRESH_TOKEN_REQUIRED",
                   "AUTH_VALID_CACHED_CREDENTIALS_REQUIRED", "account_identity_non_success_response",
                   "account_identity_response_too_large", "account_identity_request_failed",
                   "account_identity_unavailable"}
        if "safe_code" in value and (type(value["safe_code"]) is not str or value["safe_code"] not in allowed):
            return None
    else:
        if type(value.get("rpc_action")) is not str or value["rpc_action"] not in {"refresh", "introspect", "quota"}:
            return None
        if type(value.get("remote_effect_unknown")) is not bool:
            return None
        if "errno" in value and (type(value["errno"]) is not int or value["errno"] not in {
                -5, -4, -3, -2, -1, 1, 2, 5, 9, 13, 22, 32, 60, 101, 104, 110, 111, 113}):
            return None
    return dict(value)


def public_provider_failure_diagnostic(value, provider):
    """Keep both reviewed diagnostic contracts without granting readiness.

    A tagged v1 diagnostic is validated only against its strict schema. The
    older Kaggle RPC projection accepts only typed facts from a fixed allowlist;
    response text, URLs and credentials are never copied.
    """
    if type(value) is not dict:
        return None
    if "schema" in value:
        return public_readiness_failure(value, provider)
    if provider != "kaggle":
        return None
    result = {}
    for field in ("http_status", "api_error_code"):
        item = value.get(field)
        if type(item) is int and 100 <= item <= 599:
            result[field] = item
    actions = {"quota", "list", "get", "submit", "status", "output", "files",
               "cancel", "introspect", "refresh"}
    statuses = {"OK", "CANCELLED", "UNKNOWN", "INVALID_ARGUMENT", "DEADLINE_EXCEEDED",
                "NOT_FOUND", "ALREADY_EXISTS", "PERMISSION_DENIED", "UNAUTHENTICATED",
                "RESOURCE_EXHAUSTED", "FAILED_PRECONDITION", "ABORTED", "OUT_OF_RANGE",
                "UNIMPLEMENTED", "INTERNAL", "UNAVAILABLE", "DATA_LOSS"}
    for field, allowed in (("rpc_action", actions), ("api_error_status", statuses)):
        item = value.get(field)
        if type(item) is str and item in allowed:
            result[field] = item
    if type(value.get("remote_effect_unknown")) is bool:
        result["remote_effect_unknown"] = value["remote_effect_unknown"]
    return result or None


class Launcher:
    def __init__(self, home):
        self.home = Path(home)

    def call(self, provider, account, args, timeout=90, *, lease_fd=None):
        inherited = ()
        if lease_fd is not None:
            if (provider != "kaggle" or args[:2] not in (["batch", "input-prepare"], ["batch", "input-advance"], ["batch", "input-observe"])
                    or type(lease_fd) is not int or lease_fd < 3):
                raise RouterError("INPUT_ROUTER_LEASE_FORWARDING_INVALID")
            inherited = (lease_fd,)
        argv = [str(self.home / ".local/bin" / ("hepta-" + provider + "-account")), account, *args]
        try:
            result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    timeout=timeout, check=False, stdin=subprocess.DEVNULL, pass_fds=inherited)
        except subprocess.TimeoutExpired:
            raise RouterError("PROVIDER_OBSERVATION_TIMEOUT") from None
        except OSError:
            raise RouterError("PROVIDER_LAUNCH_FAILED") from None
        if len(result.stdout) > 4 * 1024 * 1024:
            raise RouterError("PROVIDER_RESPONSE_TOO_LARGE")
        try:
            data = json.loads(result.stdout)
        except (ValueError, UnicodeError):
            raise RouterError("PROVIDER_RESPONSE_INVALID", {"returncode": result.returncode}) from None
        if not isinstance(data, dict):
            raise RouterError("PROVIDER_RESPONSE_INVALID")
        if provider == "kaggle":
            if data.get("ok") is not True:
                error = data.get("error")
                if type(error) is not dict:
                    raise RouterError("PROVIDER_RESPONSE_INVALID")
                raw_details = error.get("details")
                if type(raw_details) is not dict:
                    raw_details = {}
                details = {}
                cursor = raw_details.get("next_cursor")
                if error.get("code") == "LOG_REPLACED" and isinstance(cursor, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}:\d+", cursor):
                    details["next_cursor"] = cursor
                if args[:2] in (["batch", "quota"], ["batch", "readiness"]):
                    diagnostic = public_provider_failure_diagnostic(
                        raw_details.get("failure_diagnostic", raw_details), "kaggle")
                    if diagnostic is not None:
                        details["readiness_failure"] = diagnostic
                raise RouterError(error.get("code", "PROVIDER_FAILED"), details)
            data = data.get("result")
        elif data.get("status") in ("blocked", "authorization_required") and not data.get("allocation_blockers"):
            details = {}
            if args[:2] in (["manage", "inventory"], ["manage", "readiness"]):
                diagnostic = public_readiness_failure(data.get("failure_diagnostic"), "colab")
                if diagnostic is not None:
                    details["readiness_failure"] = diagnostic
            if args[:2] == ["manage", "reconcile"]:
                diagnostic = public_reconcile_failure(data.get("failure_diagnostic"))
                if diagnostic is not None:
                    details["reconcile_failure"] = diagnostic
            raise RouterError(data.get("error_code", "PROVIDER_BLOCKED"), details)
        elif provider == "colab" and data.get("error"):
            code = data.get("code")
            safe_code = code.upper() if isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", code) else "ADAPTER_OPERATION_FAILED"
            raise RouterError("COLAB_" + safe_code)
        if not isinstance(data, dict):
            raise RouterError("PROVIDER_RESPONSE_INVALID")
        # Only tagged new allocation receipts receive stream digests; legacy
        # records are not given manufactured historical process evidence.
        if provider == "colab" and public_allocation_evidence(data.get("allocation_evidence")) is not None:
            data = dict(data)
            data["adapter_output"] = captured_allocation_output(result)
        # Some provider terminal failures deliberately exit nonzero. Evidence in
        # their structured receipt, rather than process exit alone, is decisive.
        return data


class Store:
    def __init__(self, root):
        self.root = private_dir(root)
        self.locks = private_dir(self.root / "locks")
        self.jobs = private_dir(self.root / "jobs")
        self.database = self.root / "router.sqlite3"
        if self.database.is_symlink():
            raise RouterError("STATE_SYMLINK_REJECTED")
        with self.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS jobs (request_id TEXT PRIMARY KEY, digest TEXT NOT NULL, "
                       "provider TEXT NOT NULL, account TEXT NOT NULL, state TEXT NOT NULL, "
                       "lease_until REAL NOT NULL, data TEXT NOT NULL)")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.database, timeout=15)
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=FULL")
            db.row_factory = sqlite3.Row
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def get(self, request_id):
        with self.connection() as db:
            row = db.execute("SELECT data FROM jobs WHERE request_id=?", (request_id,)).fetchone()
            if row is None and db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='operator_retired_requests'"
            ).fetchone() and db.execute(
                "SELECT 1 FROM operator_retired_requests WHERE request_id=?", (request_id,)
            ).fetchone():
                raise RouterError("REQUEST_RETIRED_BY_OPERATOR")
        if row is None:
            raise RouterError("REQUEST_NOT_FOUND")
        return json.loads(row[0])

    def save(self, record, event=None):
        record["updated_at"] = now()
        if event:
            record.setdefault("events", []).append({"at": now(), **event})
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT provider,account,digest,state,lease_until FROM jobs WHERE request_id=?", (record["request_id"],)).fetchone()
            if old is None or (old["provider"], old["account"], old["digest"]) != (record["provider"], record["account"], record["digest"]):
                raise RouterError("IMMUTABLE_BINDING_CONFLICT")
            if old["state"] in TERMINAL and record["state"] != old["state"]:
                raise RouterError("TERMINAL_JOB_CANNOT_BE_REVIVED")
            if old["state"] == "PLANNED" and record.get("effects") and old["lease_until"] <= time.time():
                raise RouterError("PLAN_LEASE_EXPIRED_BEFORE_EFFECT")
            db.execute("UPDATE jobs SET state=?,lease_until=?,data=? WHERE request_id=?",
                       (record["state"], record["lease_until"], canonical(record).decode(), record["request_id"]))

    def claim_execution(self, record):
        """Claim the original request before auth or any provider effect."""
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE request_id=?", (record["request_id"],)).fetchone()
            if row is None or (row["provider"], row["account"], row["digest"]) != (record["provider"], record["account"], record["digest"]):
                raise RouterError("IMMUTABLE_BINDING_CONFLICT")
            current = json.loads(row["data"])
            if row["state"] != "PLANNED":
                return current
            if current.get("effects"):
                raise RouterError("PLANNED_JOB_HAS_EFFECTS")
            expired = row["lease_until"] <= time.time()
            current["state"] = "EXPIRED" if expired else "PREPARING"
            current["updated_at"] = now()
            current.setdefault("events", []).append({"at": now(), "event": "unexecuted_plan_expired" if expired else "execution_claimed"})
            db.execute("UPDATE jobs SET state=?,data=? WHERE request_id=?", (current["state"], canonical(current).decode(), current["request_id"]))
        return current

    def job_dir(self, request_id):
        return private_dir(self.jobs / digest(request_id.encode()))

    def request_lock(self, request_id):
        return locked(self.locks / ("request-" + digest(request_id.encode()) + ".lock"), timeout=1)

    def account_lock(self, provider, account, *, timeout=120):
        return locked(self.locks / ("account-" + digest((provider + ":" + account).encode()) + ".lock"), timeout=timeout)


class Router:
    def __init__(self, home=None, state=None, launcher=None):
        self.home = Path(home or Path.home()).absolute()
        self.store = Store(state or self.home / ".local/state/hepta-compute")
        self.launcher = launcher or Launcher(self.home)

    def accounts(self, provider=None, account=None):
        result = []
        for name in PROVIDERS:
            if provider and name != provider:
                continue
            path = self.home / ".config" / ("hepta-" + name) / "accounts.json"
            try:
                data = json.loads(path.read_text())
            except (OSError, ValueError):
                raise RouterError("ACCOUNT_CONFIGURATION_UNAVAILABLE", {"provider": name}) from None
            entries = data.get("accounts")
            if not isinstance(entries, dict):
                raise RouterError("ACCOUNT_CONFIGURATION_INVALID", {"provider": name})
            default = data.get("default_account")
            ordered = sorted(entries, key=lambda key: (key != default, key != "qiqian", key))
            for alias in ordered:
                if account and account != alias:
                    continue
                if not SAFE_ID.fullmatch(alias):
                    raise RouterError("INVALID_ACCOUNT_ALIAS")
                result.append((name, alias))
        if not result:
            raise RouterError("ACCOUNT_NOT_CONFIGURED")
        return result

    def probe(self, provider, account, accelerator, wall_seconds, request_id):
        result = {"provider": provider, "account": account, "observed_at": now(), "authenticated": False,
                  "ready": False, "blockers": [], "resource": {"accelerator": accelerator}}
        try:
            with self.store.account_lock(provider, account, timeout=0):
                # Detect a live mutation, but do not hold the lock during read-only probes.
                pass
            if provider == "colab":
                inv = self.launcher.call(provider, account, ["manage", "inventory"])
                capacity = inventory_capacity_evidence(inv)
                result["capacity_observation"] = capacity
                if capacity["status"] != "consistent":
                    result["blockers"].append("INVENTORY_CAPACITY_CONFLICT" if capacity["status"] == "contradictory"
                                              else "INVENTORY_CAPACITY_UNVERIFIED")
                result["authenticated"] = inv.get("account", {}).get("status") == "authorized"
                result["account_identity_sha256"] = account_identity(provider, inv.get("account", {}))
                eligibility = inv.get("eligibility", {})
                assignments = inv.get("assignments", {})
                kind = "DEFAULT" if accelerator == "cpu" else "GPU"
                model = "NONE" if accelerator == "cpu" else accelerator
                eligible = eligibility.get("status") == "available" and any(
                    x.get("variant") == kind and x.get("accelerator") == model and x.get("shape") == "STANDARD"
                    and x.get("eligible") is True for x in eligibility.get("runtime_specs", []))
                result["resource"].update(eligible=eligible, eligibility_evidence="public_runtime_specs_eligible_true" if eligible else None)
                if not eligible:
                    result["blockers"].append("RESOURCE_NOT_ELIGIBLE")
                result["active_runtime_count"] = len(assignments.get("runtimes", [])) if assignments.get("status") == "available" else None
                if assignments.get("status") != "available":
                    result["blockers"].append("ASSIGNMENTS_UNKNOWN")
                elif result["active_runtime_count"]:
                    result["blockers"].append("EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING")
                readiness = self.launcher.call(provider, account, ["manage", "readiness"])
                result["profile_binding_ready"] = readiness.get("job_profile_supported") is True
                result["allocation_blockers"] = [
                    {k: item.get(k) for k in ("key", "phase", "error_code") if item.get(k) is not None}
                    for item in readiness.get("allocation_blockers", [])]
                if readiness.get("can_create") is not True:
                    result["blockers"].append("ALLOCATION_ADAPTER_NOT_READY")
                if not result["profile_binding_ready"]:
                    result["blockers"].append("JOB_PROFILE_BINDING_UNAVAILABLE")
            else:
                quota = self.launcher.call(provider, account, ["batch", "quota"])
                result["authenticated"] = quota.get("account", {}).get("authenticated") is True
                result["account_identity_sha256"] = account_identity(provider, quota.get("account", {}))
                raw = quota.get("raw_quota", {})
                gpu = raw.get("gpuQuota", raw.get("gpu_quota"))
                if not isinstance(gpu, dict):
                    raise RouterError("QUOTA_SCHEMA_INVALID")
                remaining = max(0.0, duration(gpu.get("totalTimeAllowed", 0)) - duration(gpu.get("timeUsed", "0s")) - duration(gpu.get("timeReserved", "0s")))
                result["resource"].update(remaining_seconds=remaining, eligible=accelerator == "cpu" or remaining >= wall_seconds)
                if accelerator != "cpu" and remaining < wall_seconds:
                    result["blockers"].append("INSUFFICIENT_ACCOUNT_QUOTA")
                readiness = self.launcher.call(provider, account, ["batch", "readiness", "--request-id", request_id])
                result["submission_ready"] = readiness.get("ready") is True
                result["notebook_scope_ready"] = readiness.get("inventory_verified", readiness.get("ready")) is True
                result["submission_route"] = readiness.get("creation_protocol", "owned_inventory_legacy")
                if not result["submission_ready"]:
                    error = readiness.get("error")
                    if error is None:
                        error = {}
                    if type(error) is not dict:
                        raise RouterError("PROVIDER_RESPONSE_INVALID")
                    result["blockers"].append(error.get("code", "NOTEBOOK_PREFLIGHT_FAILED"))
                    raw_details = error.get("details")
                    if type(raw_details) is dict:
                        diagnostic = public_provider_failure_diagnostic(
                            raw_details.get("failure_diagnostic", raw_details), provider)
                        if diagnostic is not None:
                            result["failure_diagnostic"] = diagnostic
            if not result["authenticated"]:
                result["blockers"].append("AUTHORIZATION_UNVERIFIED")
            result["ready"] = not result["blockers"]
        except RouterError as exc:
            result["blockers"].append(exc.code)
            diagnostic = public_provider_failure_diagnostic(exc.details.get("readiness_failure"), provider)
            if diagnostic is not None:
                result["failure_diagnostic"] = diagnostic
        result["completed_at"] = now()
        return result

    def cpu600_stage_close(self, command, request_id, expected_plan=None):
        if command in ("plan-close-private-stage-cpu600-current-v2",
                       "close-private-stage-cpu600-current-v2",
                       "inspect-close-private-stage-cpu600-current-v2"):
            from cpu600_stage_current_router_v2 import operate
        else:
            from cpu600_stage_router_v1 import operate
        return operate(self, command, request_id, expected_plan)

    def retire_private_stage_absent(self, request_id):
        """Retire the original reservation using the versioned absence proof."""
        from stage_absence_router import retire
        return retire(self, request_id)

    def retire_absent_locked(self, record, max_bytes=1024 ** 3):
        """Caller holds the original request and account locks."""
        if "cpu600_stage_close_current_v2" in record:
            from cpu600_stage_current_contract_v2 import retained_normal
            retained_normal(record)
            return False
        if "cpu600_stage_close_v1" in record:
            from cpu600_stage_contract_v1 import retained_normal
            retained_normal(record)
            return False
        from reservation_retirement import age_seconds, evidence_for

        try:
            evidence = evidence_for(self, record, max_bytes)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise RouterError("RETIREMENT_EVIDENCE_UNVERIFIED") from None
        if evidence is None:
            return False
        if not 0 <= age_seconds(evidence["observed_at"]) <= 60:
            raise RouterError("RETIREMENT_EVIDENCE_STALE")
        record["reservation_retirement"] = {
            "schema": "hepta-compute-reservation-retirement-v1",
            "prior_state": record["state"], "at": now(), "evidence": evidence,
            "remote_mutation_performed": False, "original_request_must_not_be_replayed": True,
        }
        record["state"] = RETIRED_REMOTE_ABSENT
        record.pop("release_blocker", None)
        record["lease_until"] = 0
        self.store.save(record, {"event": "reservation_retired_remote_absent"})
        return True

    def try_retire_absent_locked(self, record, max_bytes=1024 ** 3):
        try:
            return self.retire_absent_locked(record, max_bytes=max_bytes)
        except RouterError:
            # Inconclusive absence does not replace ordinary observation.
            return False

    def reconcile_reservation(self, request_id):
        with self.store.request_lock(request_id):
            record = self.store.get(request_id)
            if record["state"] in TERMINAL:
                return False
            with self.store.account_lock(record["provider"], record["account"]):
                return self.retire_absent_locked(record)

    def evaluate(self, *, provider=None, account=None, accelerator="T4", wall_seconds=120, request_id=None):
        if not 1 <= wall_seconds <= 43200:
            raise RouterError("INVALID_TIMEOUT")
        pairs = self.accounts(provider, account)
        key = request_id or ("assessment-" + uuid.uuid4().hex)
        started = time.monotonic()
        observations = []
        with ThreadPoolExecutor(max_workers=min(6, len(pairs))) as pool:
            futures = [pool.submit(self.probe, p, a, accelerator, wall_seconds, key)
                       for p, a in pairs]
            for future in as_completed(futures):
                observations.append(future.result())
        order = {pair: i for i, pair in enumerate(pairs)}
        observations.sort(key=lambda x: order[(x["provider"], x["account"])])
        return {"schema": "hepta-compute-evaluation-v1", "observed_at": now(),
                "elapsed_seconds": round(time.monotonic() - started, 3), "candidates": observations,
                "quota_is_allocation_guarantee": False, "automatic_account_rotation": False}

    def plan(self, request_id, source, *, provider=None, account=None, accelerator="T4", wall_seconds=120, artifacts=(),
             internet=False, dataset_sources=(), kernel_sources=(), model_sources=(), competition_sources=(),
             private_input_manifest=None, colab_private_inputs_v1=False, colab_resource_profile=None, colab_private_inputs_cpu600_v1=False, colab_private_owned_encoder_v1=False):
        resource_fields = colab_resource_request(colab_resource_profile, provider,
                                                private_input_manifest, colab_private_inputs_v1,
                                                     colab_private_inputs_cpu600_v1, colab_private_owned_encoder_v1)
        if not SAFE_ID.fullmatch(request_id):
            raise RouterError("INVALID_REQUEST_ID")
        source = Path(source)
        if not source.is_absolute() or source.is_symlink():
            raise RouterError("SOURCE_MUST_BE_ABSOLUTE_REGULAR_FILE")
        with source.open("rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise RouterError("SOURCE_MUST_BE_ABSOLUTE_REGULAR_FILE")
            payload = stream.read(MAX_SOURCE + 1)
        if not payload or len(payload) > MAX_SOURCE:
            raise RouterError("INVALID_SOURCE_SIZE")
        if type(wall_seconds) is not int or not 1 <= wall_seconds <= 43200:
            raise RouterError("INVALID_TIMEOUT")
        names = sorted(set(artifact_name(value) for value in artifacts))
        input_manifest_bytes = None
        if private_input_manifest is not None:
            if INPUT_ATTESTATION in names:
                raise RouterError("PRIVATE_INPUT_ATTESTATION_NAME_RESERVED")
            input_manifest_bytes, input_files, input_total = read_private_manifest(private_input_manifest, request_id)
            names = sorted(names + [INPUT_ATTESTATION])
        intent = {"source_sha256": digest(payload), "timeout": wall_seconds, "accelerator": accelerator,
                  "requested_provider": provider, "requested_account": account, "artifacts": names,
                  "kaggle_internet": internet, "kaggle_private": True}
        intent.update(resource_fields)
        # Omit empty new fields so old default intents retain their exact digest.
        for kind, values in zip(INPUT_REFERENCE_KINDS, (dataset_sources, kernel_sources, model_sources, competition_sources)):
            references = input_references(values, kind)
            if references:
                intent["kaggle_" + kind + "_sources"] = references
        if input_manifest_bytes is not None:
            intent.update(private_input_manifest_sha256=digest(input_manifest_bytes),
                          private_input_files=input_files, private_input_total_bytes=input_total)
        if colab_private_inputs_v1 or colab_private_inputs_cpu600_v1 or colab_private_owned_encoder_v1:
            if colab_private.RESOURCE_ATTESTATION in names:
                raise RouterError('PRIVATE_RESOURCE_ATTESTATION_NAME_RESERVED')
            intent['colab_private_input_protocol'] = colab_private_plan(intent, input_manifest_bytes, request_id)
            extra = list(colab_owned.PREPARATION_ARTIFACTS) if colab_private_owned_encoder_v1 else []
            if set(extra).intersection(names):
                raise RouterError('OWNED_PREPARATION_ARTIFACT_NAME_RESERVED')
            names = sorted(names + [colab_private.RESOURCE_ATTESTATION] + extra)
            intent['artifacts'] = names
        validate_provider_intent(provider or "kaggle", intent, payload)
        fingerprint = digest(canonical(intent))
        if input_manifest_bytes is not None and not (colab_private_inputs_v1 or colab_private_inputs_cpu600_v1 or colab_private_owned_encoder_v1):
            # Check the complete wrapper budget before any upload is possible.
            if len(intent.get("kaggle_dataset_sources", [])) >= 50:
                raise RouterError("PRIVATE_INPUT_REFERENCE_LIMIT")
            guarded = private_input_guard({"request_id": request_id, "digest": fingerprint, "intent": intent},
                                          payload, "a" * 80 + "/hepta-input-" + "0" * 24)
            if len(kaggle_execution_source(guarded, "hc-" + "0" * 40, names)) > MAX_SOURCE:
                raise RouterError("EXECUTION_SOURCE_TOO_LARGE")
        with self.store.request_lock(request_id):
            try:
                existing = self.store.get(request_id)
            except RouterError as exc:
                if exc.code != "REQUEST_NOT_FOUND":
                    raise
            else:
                if existing["digest"] != fingerprint:
                    raise RouterError("REQUEST_INTENT_CONFLICT")
                return existing
            provider_key = "hc-" + digest(request_id.encode())[:40]
            evaluation = self.evaluate(provider=provider, account=account, accelerator=accelerator,
                                       wall_seconds=wall_seconds, request_id=provider_key)
            for candidate in evaluation["candidates"]:
                try:
                    validate_provider_intent(candidate["provider"], intent, payload)
                except RouterError as exc:
                    candidate["blockers"].append(exc.code)
                    candidate["ready"] = False
            candidates = [x for x in evaluation["candidates"] if x["ready"]]
            if not candidates:
                raise RouterError("NO_READY_ACCOUNT", {"evaluation": evaluation})
            directory = self.store.job_dir(request_id)
            frozen = directory / "source.py"
            atomic_write(frozen, payload)
            if input_manifest_bytes is not None:
                atomic_write(directory / "private-input-manifest.json", input_manifest_bytes)
            with self.store.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                selected = candidates[0]
                record = {"schema": "hepta-compute-job-v1", "router_version": VERSION, "request_id": request_id,
                          "provider_request_id": provider_key, "provision_key": provider_key, "digest": fingerprint,
                          "provider": selected["provider"], "account": selected["account"], "intent": intent,
                          "account_identity_sha256": selected["account_identity_sha256"],
                          "execution_configuration": {"network": ("enabled" if internet else "disabled") if selected["provider"] == "kaggle" else "provider_default",
                              "visibility": "private_notebook" if selected["provider"] == "kaggle" else "authenticated_account_runtime"},
                          "source": str(frozen), "state": "PLANNED", "created_at": now(), "updated_at": now(),
                          "lease_until": time.time() + 900, "evaluation": evaluation, "effects": {}, "receipts": {},
                          "events": [{"at": now(), "event": "planned"}]}
                if input_manifest_bytes is not None:
                    record["private_input_manifest"] = str(directory / "private-input-manifest.json")
                add_kaggle_artifact_envelope(record, directory)
                db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?)", (request_id, fingerprint, record["provider"],
                           record["account"], record["state"], record["lease_until"], canonical(record).decode()))
            return record

    def call(self, record, args, timeout=90):
        if args[:2] in (["batch", "input-prepare"], ["batch", "input-advance"], ["batch", "input-observe"]):
            flags = {"--router-lease-context", "--router-lease-context-sha256", "--router-lease-fd"}
            if any(arg.split("=", 1)[0] in flags for arg in args):
                raise RouterError("INPUT_ROUTER_LEASE_OVERRIDE_DENIED")
            lockpath = self.store.locks / ("account-" + digest((record["provider"] + ":" + record["account"]).encode()) + ".lock")
            fd = private_input_lease_fd(lockpath)
            context, context_sha = private_input_lease_context(record, self.home, self.store.job_dir(record["request_id"]))
            extended = [*args, "--router-lease-context", str(context),
                        "--router-lease-context-sha256", context_sha, "--router-lease-fd", str(fd)]
            return self.launcher.call(record["provider"], record["account"], extended, timeout=timeout, lease_fd=fd)
        return self.launcher.call(record["provider"], record["account"], args, timeout=timeout)

    def colab_args(self, record, verb, *args):
        return ["--provision-key", record["provision_key"], "run", verb, *args]

    def require_colab_ownership(self, record, receipt=None):
        if receipt is None:
            receipt = record["receipts"].get("provision_observation", record["receipts"].get("allocate", {}))
        if task_owned_colab_allocation(record, receipt):
            record.pop("reservation_disposition", None)
            return True
        code = ("COLAB_RUNTIME_NOT_TASK_OWNED" if receipt.get("owned_runtime") is False
                else "COLAB_RUNTIME_OWNERSHIP_UNCONFIRMED")
        previous = record["receipts"].get("allocate", {})
        # Manager.create may select an assignment that appeared after planning.
        # Its original-key zero-attempt receipt proves no cloud dispatch only
        # while this router has never started a later effect. Legacy/uncertain
        # binds, contradictory receipts and missing evidence retain custody.
        unused = (receipt.get("key") == record["provision_key"]
                  and receipt.get("phase") == "runtime_ready"
                  and receipt.get("owned_runtime") is False
                  and receipt.get("owned_kernel") is False
                  and type(receipt.get("runtime_submit_attempts")) is int
                  and receipt["runtime_submit_attempts"] == 0
                  and type(receipt.get("kernel_submit_attempts")) is int
                  and receipt["kernel_submit_attempts"] == 0
                  and not receipt.get("kernel_id") and not receipt.get("profile_hash")
                  and not record.get("adapter_job_id")
                  and set(record["effects"]) == {"allocate"}
                  and previous.get("owned_runtime") is not True
                  and previous.get("runtime_submit_attempts", 0) in (None, 0))
        record["receipts"]["ownership_observation"] = safe_receipt(receipt)
        record["last_error"] = code
        record["lease_until"] = 0
        record["state"] = "REJECTED" if unused else "RECONCILIATION_REQUIRED"
        record["effects"]["allocate"]["status"] = "rejected" if unused else "unknown"
        record["reservation_disposition"] = "released_not_dispatched" if unused else "retained_ownership_unconfirmed"
        if unused:
            record["receipts"]["allocate"] = safe_receipt(receipt)
            record["outcome"] = {"provider_terminal_state": "not_dispatched", "compute_succeeded": False,
                                 "error_code": code, "resource_released": False}
        self.store.save(record, {"event": "colab_runtime_ownership_refused", "error_code": code,
                                 "reservation_released": unused})
        return False

    def effect(self, record, stage, args, timeout=90):
        old = record["effects"].get(stage)
        if old:
            if old["status"] == "confirmed":
                return record["receipts"][stage]
            raise RouterError("REMOTE_EFFECT_REQUIRES_RECONCILIATION", {"stage": stage})
        record["effects"][stage] = {"status": "started", "at": now()}
        record["state"] = "EFFECT_PENDING"
        record["lease_until"] = 0
        self.store.save(record, {"event": "effect_intent_persisted", "stage": stage})
        try:
            output = self.call(record, args, timeout=timeout)
            if stage == "release" and output.get("key") != record["provision_key"]:
                raise RouterError("COLAB_RELEASE_RECEIPT_SCOPE_MISMATCH")
            if stage in {"allocate", "bind", "submit_local", "run"}:
                try:
                    verify_colab_resource_receipt(record, output, stage)
                except RouterError:
                    record["receipts"][stage] = safe_receipt(output)
                    raise
        except RouterError as exc:
            record["effects"][stage].update(status="unknown", error_code=exc.code)
            record["state"] = "RECONCILIATION_REQUIRED"
            self.store.save(record, {"event": "effect_response_unconfirmed", "stage": stage, "error_code": exc.code})
            raise
        receipt = safe_receipt(output)
        confirmed = True
        if stage == "allocate":
            confirmed = task_owned_colab_allocation(record, output)
        elif stage == "bind":
            confirmed = output.get("phase") == "bound"
        elif stage == "release":
            confirmed = output.get("phase") == "released"
        elif stage == "run":
            confirmed = output.get("state") in COLAB_TERMINAL | {"running", "submitted"}
        elif stage == "input_upload":
            confirmed = private_input_ready(record, output)
        elif stage == "submit":
            confirmed = output.get("remote_effect_unknown") is False
        elif stage == "close_unstarted":
            confirmed = (output.get("phase") == "released" and output.get("never_dispatched") is True
                         and output.get("cleanup_reason") == "unstarted_compute")
        elif stage == "cancel_unstarted":
            confirmed = output.get("local_only_cancel") is True and output.get("submit_attempts") == 0
        record["effects"][stage]["status"] = "confirmed" if confirmed else "unknown"
        record["receipts"][stage] = receipt
        if stage == "allocate" and "allocation_evidence" in receipt:
            # Later assignment observations may replace the current receipt;
            # the actual first returned allocation failure stays immutable.
            record["receipts"].setdefault("allocation_origin", receipt)
        self.store.save(record, {"event": "effect_response_received", "stage": stage})
        return output

    def observe_locked(self, record, prefer_retained_colab=False):
        if record["provider"] == "colab" and record.get("outputs") and "release" in record["effects"]:
            directory = self.verify_retained_outputs(record, 1024 ** 3)
            return self.release_after_colab_collection(record, directory, observe_only=True)
        reconciling_provision = False
        try:
            if record["provider"] == "kaggle":
                if "input_upload" in record["effects"] and "submit" not in record["effects"]:
                    receipt = self.call(record, ["batch", "input-observe", "--request-id", record["provider_request_id"] + "-inputs"])
                    record["receipts"]["input_upload"] = safe_receipt(receipt)
                    ready = private_input_ready(record, receipt)
                    record["effects"]["input_upload"]["status"] = "confirmed" if ready else "unknown"
                    record["state"] = "INPUTS_READY" if ready else "RECONCILIATION_REQUIRED"
                    self.store.save(record, {"event": "original_input_owner_observed", "ready_for_mount": ready})
                    return record
                recovering = record["effects"].get("submit", {}).get("status") in ("started", "unknown")
                args = ["batch", "resume" if recovering else "status", "--request-id", record["provider_request_id"]]
                receipt = self.call(record, args)
                if not recovering and (receipt.get("submission_state") in ("UNKNOWN", "SUBMITTING") or receipt.get("remote_effect_unknown") is True):
                    receipt = self.call(record, ["batch", "resume", "--request-id", record["provider_request_id"]])
                record["receipts"]["observation"] = safe_receipt(receipt)
                if (receipt.get("identity_verified") is True and receipt.get("remote_effect_unknown") is False
                        and "submit" in record["effects"]):
                    record["effects"]["submit"]["status"] = "confirmed"
                if receipt.get("remote_submission_state") == "NOT_SENT" and receipt.get("remote_effect_unknown") is False:
                    record["state"] = "REJECTED"
                elif receipt.get("remote_state") in KAGGLE_TERMINAL and receipt.get("identity_verified") is True:
                    record["state"] = "REMOTE_TERMINAL"
                    record["outcome"] = {"provider_terminal_state": receipt["remote_state"],
                        "compute_succeeded": receipt["remote_state"] == "COMPLETE",
                        "accelerator_requested": record["intent"]["accelerator"],
                        "accelerator_execution_verification": "requires_task_specific_artifact"}
                elif receipt.get("submission_state") == "ACCEPTED" and receipt.get("remote_effect_unknown") is False:
                    record["state"] = "RUNNING"
                else:
                    record["state"] = "RECONCILIATION_REQUIRED"
            else:
                job_id = record.get("adapter_job_id")
                if job_id:
                    args = self.colab_args(record, "status", "--job-id", job_id)
                    receipt = self.call(record, [*args, "--local"]) if prefer_retained_colab else {}
                    if (receipt.get("state") not in COLAB_TERMINAL
                            or receipt.get("cloud_execution_stopped") is not True):
                        receipt = self.call(record, args)
                    record["receipts"]["observation"] = safe_receipt(receipt)
                    verify_colab_resource_receipt(record, receipt, "observe")
                    manifest = receipt.get("artifacts") or {}
                    record["artifact_manifest"] = {name: {k: item.get(k) for k in ("size", "sha256")}
                        for name, item in manifest.items() if isinstance(item, dict)
                        and name in set(record["intent"]["artifacts"]) | {"stdout", "stderr"}}
                    if receipt.get("state") in COLAB_TERMINAL and receipt.get("cloud_execution_stopped") is True:
                        record["state"] = "REMOTE_TERMINAL"
                        record["outcome"] = {"provider_terminal_state": receipt["state"],
                            "compute_succeeded": receipt["state"] == "succeeded",
                            "accelerator_requested": record["intent"]["accelerator"],
                            "accelerator_execution_verification": "requires_task_specific_artifact"}
                    elif receipt.get("state") in ("running", "submitted"):
                        record["state"] = "RUNNING"
                    else:
                        record["state"] = "RECONCILIATION_REQUIRED"
                elif "allocate" in record["effects"]:
                    reconciling_provision = True
                    receipt = self.call(record, ["manage", "reconcile", "--key", record["provision_key"]])
                    record["receipts"].pop("provision_observation_failure", None)
                    record["receipts"]["provision_observation"] = safe_receipt(receipt)
                    verify_colab_resource_receipt(record, receipt, "allocate")
                    if receipt.get("phase") in COLAB_READY_PHASES:
                        if not self.require_colab_ownership(record, receipt):
                            return record
                        record["effects"]["allocate"]["status"] = "confirmed"
                        record["receipts"]["allocate"] = safe_receipt(receipt)
                    else:
                        record["effects"]["allocate"]["status"] = "unknown"
                    if receipt.get("phase") == "bound" and "bind" in record["effects"]:
                        record["effects"]["bind"]["status"] = "confirmed"
                        record["receipts"]["bind"] = safe_receipt(receipt)
                        if "submit_local" in record["effects"] and not record.get("adapter_job_id"):
                            lookup = self.inspect_submit_key(record)
                            if lookup.get("found") is True:
                                job = lookup["job"]
                                record["effects"]["submit_local"]["status"] = "confirmed"
                                record["receipts"]["submit_local"] = safe_receipt(job)
                                if job.get("submit_attempts", 0) != 0:
                                    record["effects"]["run"] = {"status": "confirmed", "at": now(), "recovered_from_original_ledger": True}
                                    record["receipts"]["run"] = safe_receipt(job)
                    # Runtime existence alone does not prove that a compute job
                    # ran, nor authorize retrying the next uncertain effect.
                    record["state"] = "RECONCILIATION_REQUIRED"
                    if (receipt.get("phase") == "allocation_refused" and receipt.get("owned_runtime") is False
                            and receipt.get("refusal_http_status") == 412
                            and receipt.get("refusal_source") == "official_sdk_http_412"):
                        record["effects"]["allocate"]["status"] = "rejected"
                        record["receipts"]["allocate"] = safe_receipt(receipt)
                        record["state"] = "REJECTED"
                        record["outcome"] = {"provider_terminal_state": "allocation_refused", "compute_succeeded": False,
                                             "error_code": "ALLOCATION_REFUSED_PRECONDITION"}
                    if (receipt.get("phase") == "allocation_absent"
                            and not record.get("adapter_job_id")
                            and set(record["effects"]) == {"allocate"}
                            and receipt.get("owned_runtime") is False
                            and receipt.get("owned_kernel", False) is False
                            and receipt.get("kernel_submit_attempts", 0) == 0
                            and ((receipt.get("allocation_reconciliation", {}).get("schema") == "colab-unobserved-retirement-v1"
                                  and receipt["allocation_reconciliation"].get("current_allocation_absence_verified") is True
                                  and receipt["allocation_reconciliation"].get("original_request_must_not_be_replayed") is True)
                                 or current_colab_absence_retirement_v2(record, receipt))):
                        # Retire only this original allocation-only request.
                        # Preserve the unknown historical POST receipt honestly.
                        record["state"] = "REJECTED"
                        record["lease_until"] = 0
                        record["outcome"] = {"provider_terminal_state":"allocation_absent",
                            "compute_succeeded":False, "error_code":"ALLOCATION_ABSENCE_RECONCILED",
                            "historical_allocation_outcome":"unknown", "original_request_must_not_be_replayed":True}
            record.pop("observation_error", None)
        except RouterError as exc:
            record["observation_error"] = exc.code
            if reconciling_provision:
                details = exc.details if type(exc.details) is dict else {}
                diagnostic = public_reconcile_failure(details.get("reconcile_failure"))
                record["receipts"].pop("provision_observation_failure", None)
                if diagnostic is not None:
                    failure = safe_receipt({"error_code": exc.code, "failure_diagnostic": diagnostic})
                    record["receipts"]["provision_observation_failure"] = failure
                    record["receipts"].setdefault("provision_observation_first_failure", failure)
                # Keep the last accepted observation original. This failed return
                # supplies no new accepted Router observation or terminal authority;
                # it does not prove how far the Manager itself completed.
            record["state"] = "RECONCILIATION_REQUIRED"
        self.store.save(record, {"event": "observed_original_binding"})
        return record

    def inspect_submit_key(self, record):
        lookup = self.call(record, self.colab_args(record, "inspect-key", "--key", record["provider_request_id"]))
        if lookup.get("idempotency_key") != record["provider_request_id"]:
            raise RouterError("LOCAL_SUBMIT_KEY_IDENTITY_MISMATCH")
        expected_profile = record["receipts"].get("bind", {}).get("profile_hash")
        if expected_profile and lookup.get("profile_hash") != expected_profile:
            raise RouterError("LOCAL_SUBMIT_PROFILE_IDENTITY_MISMATCH")
        evidence = {key: lookup.get(key) for key in ("found", "idempotency_key", "profile_hash", "ledger_present", "absence_verified")}
        if lookup.get("found") is True:
            job, intent = lookup.get("job", {}), lookup.get("request", {})
            verify_colab_resource_receipt(record, job, "lookup")
            verify_colab_resource_receipt(record, intent, "lookup")
            payload = Path(record["source"]).read_bytes()
            code_hash = (digest(payload) if record['intent'].get('colab_private_input_protocol') else
                digest(payload.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n").encode()))
            if record['intent'].get('colab_private_input_protocol'):
                if (not colab_private.router_contract_matches(record, intent.get('private_inputs'))
                        or not colab_private.router_contract_matches(record, job.get('private_inputs'))):
                    raise RouterError('LOCAL_SUBMIT_PRIVATE_INPUT_IDENTITY_MISMATCH')
                record['private_input_execution'] = {key: job[key] for key in
                    ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id', 'remote_dir', 'code_sha256')}
                record['private_input_execution']['private_inputs'] = job['private_inputs']
            if (intent.get("code_sha256") != code_hash or job.get("code_sha256") != code_hash
                    or intent.get("wall_seconds") != record["intent"]["timeout"]
                    or intent.get("artifacts") != sorted(record["intent"]["artifacts"])
                    or intent.get("runner_matches_current") is not True):
                raise RouterError("LOCAL_SUBMIT_INTENT_MISMATCH")
            job_id = job.get("job_id")
            if not isinstance(job_id, str) or not SAFE_ID.fullmatch(job_id):
                raise RouterError("ADAPTER_JOB_ID_UNVERIFIED")
            if record.get("adapter_job_id") not in (None, job_id):
                raise RouterError("ADAPTER_JOB_IDENTITY_MISMATCH")
            record["adapter_job_id"] = job_id
            evidence["job"] = safe_receipt(job)
            evidence["request"] = {key: intent.get(key) for key in ("code_sha256", "wall_seconds", "artifacts", "runner_sha256", "runner_matches_current")}
            evidence["request"].update(resources.safe_receipt_fields(intent))
        elif lookup.get("found") is not False:
            raise RouterError("LOCAL_SUBMIT_LOOKUP_INVALID")
        record["submit_lookup"] = evidence
        self.store.save(record, {"event": "original_local_submit_key_observed"})
        return lookup

    def cleanup_unstarted(self, record, observe_only=False):
        if record["provider"] != "colab" or "allocate" not in record["effects"] or "run" in record["effects"]:
            raise RouterError("UNSTARTED_CLEANUP_NOT_AUTHORIZED")
        if "close_unstarted" in record["effects"]:
            closed = record["receipts"].get("close_unstarted", {})
            if (closed.get("phase") != "released" or closed.get("never_dispatched") is not True
                    or closed.get("cleanup_reason") != "unstarted_compute"):
                closed = self.call(record, ["manage", "reconcile", "--key", record["provision_key"]])
        else:
            if observe_only:
                return record
            if not self.require_colab_ownership(record):
                return record
            if "submit_local" in record["effects"]:
                lookup = self.inspect_submit_key(record)
                if lookup.get("found") is False:
                    if lookup.get("absence_verified") is not True:
                        raise RouterError("LOCAL_LEDGER_ABSENCE_UNVERIFIED")
                else:
                    job = lookup["job"]
                    if job.get("submit_attempts") != 0 or job.get("state") not in ("queued", "cancelled"):
                        raise RouterError("LOCAL_JOB_MAY_HAVE_DISPATCHED")
                    if job["state"] == "queued":
                        if "cancel_unstarted" in record["effects"]:
                            raise RouterError("LOCAL_CANCEL_REQUIRES_RECONCILIATION")
                        job = self.effect(record, "cancel_unstarted", self.colab_args(record, "cancel", "--job-id", record["adapter_job_id"]))
                    if job.get("local_only_cancel") is not True or job.get("submit_attempts") != 0 or job.get("state") != "cancelled":
                        raise RouterError("LOCAL_CANCELLATION_UNVERIFIED")
                    if "cancel_unstarted" in record["effects"]:
                        record["effects"]["cancel_unstarted"]["status"] = "confirmed"
                        record["receipts"]["cancel_unstarted"] = safe_receipt(job)
                        self.store.save(record, {"event": "local_unstarted_cancellation_confirmed"})
            closed = self.effect(record, "close_unstarted", ["manage", "close-unstarted", "--key", record["provision_key"]], timeout=150)
        record["receipts"]["close_unstarted"] = safe_receipt(closed)
        if (closed.get("phase") != "released" or closed.get("never_dispatched") is not True
                or closed.get("cleanup_reason") != "unstarted_compute"):
            record["state"] = "CLEANUP_PENDING"
            self.store.save(record, {"event": "unstarted_cleanup_unconfirmed"})
            return record
        record["effects"]["close_unstarted"]["status"] = "confirmed"
        record["state"] = "CLEANED_NOT_EXECUTED"
        record["lease_until"] = 0
        record["outcome"] = {"provider_terminal_state": "never_dispatched", "compute_succeeded": False,
                              "resource_released": True, "error_code": record.get("last_error", "COMPUTE_NOT_DISPATCHED")}
        directory = private_dir(self.store.job_dir(record["request_id"]) / "outputs")
        record["outputs"] = {"directory": str(directory), "files": [], "logs": {}, "not_created_reason": "computation_was_not_dispatched"}
        self.store.save(record, {"event": "owned_resource_cleaned_without_execution"})
        atomic_write(directory / "router-receipt.json", canonical(record) + b"\n")
        return record

    def execute(self, request_id):
        with self.store.request_lock(request_id):
            record = self.store.get(request_id)
            if "cpu600_stage_close_current_v2" in record:
                from cpu600_stage_current_contract_v2 import retained_normal
                return retained_normal(record)
            if "cpu600_stage_close_v1" in record:
                from cpu600_stage_contract_v1 import retained_normal
                return retained_normal(record)
            if record["state"] in TERMINAL:
                return record
            with self.store.account_lock(record["provider"], record["account"]):
                if "close_unstarted" in record["effects"]:
                    return self.cleanup_unstarted(record, observe_only=True)
                if "cancel_unstarted" in record["effects"]:
                    return self.observe_locked(record)
                if record["state"] not in ("PLANNED", "PREPARING"):
                    record = self.observe_locked(record)
                    if record["state"] in TERMINAL:
                        return record
                    local_job = record["receipts"].get("observation", record["receipts"].get("submit_local", {}))
                    if (record["provider"] == "colab" and local_job.get("state") == "cancelled"
                            and local_job.get("submit_attempts") == 0 and local_job.get("local_only_cancel") is True
                            and "run" not in record["effects"]):
                        record["state"] = "LOCAL_CANCELLED"
                        self.store.save(record, {"event": "cancelled_local_job_not_dispatched"})
                        return record
                    # Advance only a stage which has never started, following
                    # confirmed earlier stages. Never replay an unknown effect.
                    private_input_progress = (record["provider"] == "kaggle"
                        and record["intent"].get("private_input_manifest_sha256") and "submit" not in record["effects"])
                    if not private_input_progress and (record["provider"] != "colab" or "run" in record["effects"]
                            or record["state"] == "REMOTE_TERMINAL"
                            or any(x["status"] != "confirmed" for x in record["effects"].values())):
                        return record
                if record["state"] == "PLANNED":
                    record = self.store.claim_execution(record)
                    if record["state"] != "PREPARING":
                        return record
                try:
                    if digest(canonical(record["intent"])) != record["digest"]:
                        raise RouterError("INTENT_SNAPSHOT_CHANGED")
                    data = Path(record["source"]).read_bytes()
                    if digest(data) != record["intent"]["source_sha256"]:
                        raise RouterError("SOURCE_SNAPSHOT_CHANGED")
                    validate_provider_intent(record["provider"], record["intent"], data)
                    if record["intent"].get("private_input_manifest_sha256"):
                        raw, declared_files, declared_total = read_private_manifest(record["private_input_manifest"], request_id)
                        if (digest(raw) != record["intent"]["private_input_manifest_sha256"]
                                or declared_files != record["intent"]["private_input_files"]
                                or declared_total != record["intent"]["private_input_total_bytes"]):
                            raise RouterError("PRIVATE_INPUT_MANIFEST_CHANGED")
                        if record['intent'].get('colab_private_input_protocol'):
                            observed = colab_private_plan(record['intent'], raw, request_id)
                            if observed != record['intent']['colab_private_input_protocol']:
                                raise RouterError('COLAB_PRIVATE_SOURCE_BYTES_CHANGED')
                            context = self.store.job_dir(request_id) / 'colab-private-context.json'
                            body = colab_private.canonical(colab_private.router_contract(record))
                            if context.exists():
                                if colab_private.regular_bytes(context, 32768, owner_private=True) != body:
                                    raise RouterError('COLAB_PRIVATE_CONTEXT_CHANGED')
                            else:
                                colab_private.create_file(context, body)
                    execution_path = verified_execution_path(record, data)
                    account = self.call(record, ["manage" if record["provider"] == "colab" else "batch", "account"])
                    if account_identity(record["provider"], account) != record["account_identity_sha256"]:
                        raise RouterError("ACCOUNT_IDENTITY_CHANGED")
                    if record["provider"] == 'kaggle' and record["intent"].get("private_input_manifest_sha256"):
                        self.call(record, ["batch", "input-prepare", "--request-id", record["provider_request_id"] + "-inputs",
                            "--task-id", request_id, "--task-intent-sha256", record["digest"],
                            "--manifest", record["private_input_manifest"], "--expected-manifest-sha256",
                            record["intent"]["private_input_manifest_sha256"], "--expected-account-identity-sha256",
                            record["account_identity_sha256"]], timeout=180)
                except (RouterError, OSError) as exc:
                    code = exc.code if isinstance(exc, RouterError) else "SOURCE_SNAPSHOT_UNAVAILABLE"
                    if not record["effects"] and record["state"] == "PREPARING":
                        record["state"] = "PLANNED" if record["lease_until"] > time.time() else "EXPIRED"
                        record["last_error"] = code
                        self.store.save(record, {"event": "pre_effect_preparation_failed", "error_code": code})
                    raise RouterError(code) from None
                intent = record["intent"]
                try:
                    if record["provider"] == "kaggle":
                        if intent.get("private_input_manifest_sha256"):
                            args = ["batch", "input-advance", "--request-id", record["provider_request_id"] + "-inputs"]
                            if "input_upload" not in record["effects"]:
                                input_receipt = self.effect(record, "input_upload", args, timeout=600)
                            else:
                                # This resumes the durable input owner, not a raw creation RPC.
                                input_receipt = self.call(record, args, timeout=600)
                            ready = private_input_ready(record, input_receipt)
                            record["receipts"]["input_upload"] = safe_receipt(input_receipt)
                            record["effects"]["input_upload"]["status"] = "confirmed" if ready else "unknown"
                            if not ready:
                                record["state"] = "RECONCILIATION_REQUIRED"
                                self.store.save(record, {"event": "private_inputs_not_admitted"})
                                return record
                            record["private_input_receipt"] = safe_receipt(input_receipt)
                            add_kaggle_artifact_envelope(record, self.store.job_dir(request_id))
                            execution_path = verified_execution_path(record, data)
                            self.store.save(record, {"event": "private_input_guard_and_output_manifest_frozen"})
                        self.effect(record, "submit", kaggle_submit_args(record, execution_path), timeout=180)
                    else:
                        model = "NONE" if intent["accelerator"] == "cpu" else intent["accelerator"]
                        allocation = self.effect(record, "allocate", ["manage", "create", "--key", record["provision_key"],
                            "--kind", "cpu" if model == "NONE" else "gpu", "--accelerator", model, "--shape", "standard",
                            *colab_allocation_arguments(intent)], timeout=150)
                        if allocation.get("phase") not in COLAB_READY_PHASES:
                            raise RouterError("ALLOCATION_NOT_CONFIRMED")
                        if not self.require_colab_ownership(record, allocation):
                            return record
                        bound = self.effect(record, "bind", ["--provision-key", record["provision_key"], "manage", "bind",
                                            "--key", record["provision_key"]], timeout=150)
                        if bound.get("phase") != "bound":
                            raise RouterError("PROFILE_BINDING_NOT_CONFIRMED")
                        args = self.colab_args(record, "submit", "--key", record["provider_request_id"], "--code-file",
                                               record["source"], "--wall-seconds", str(intent["timeout"]))
                        for name in intent["artifacts"]:
                            args.extend(["--artifact", name])
                        if intent.get('colab_private_input_protocol'):
                            args.extend(['--private-input-manifest', record['private_input_manifest'],
                                '--private-input-context', str(self.store.job_dir(request_id) / 'colab-private-context.json')])
                        submitted = self.effect(record, "submit_local", args)
                        job_id = submitted.get("job_id")
                        if not isinstance(job_id, str) or not SAFE_ID.fullmatch(job_id):
                            raise RouterError("ADAPTER_JOB_ID_UNVERIFIED")
                        if intent.get('colab_private_input_protocol'):
                            if not colab_private.router_contract_matches(record, submitted.get('private_inputs')):
                                raise RouterError('COLAB_PRIVATE_SUBMISSION_CONTRACT_MISMATCH')
                            record['private_input_execution'] = {key: submitted[key] for key in
                                ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id', 'remote_dir', 'code_sha256')}
                            record['private_input_execution']['private_inputs'] = submitted['private_inputs']
                        record["adapter_job_id"] = job_id
                        self.store.save(record, {"event": "adapter_job_bound"})
                        self.effect(record, "run", self.colab_args(record, "run", "--job-id", job_id),
                                    timeout=(1980 if intent.get('colab_resource_profile') == resources.PRIVATE_OWNED_ENCODER
                                             else 1020 if intent.get('colab_resource_profile') == resources.PRIVATE_CPU600
                                             else 480) if intent.get('colab_private_input_protocol')
                                    else intent['timeout'] + 120)
                except RouterError as exc:
                    record["last_error"] = exc.code
                    record["state"] = "RECONCILIATION_REQUIRED"
                    self.store.save(record, {"event": "execution_needs_observation", "error_code": exc.code})
                return self.observe_locked(record)

    def inspect(self, request_id):
        with self.store.request_lock(request_id):
            record = self.store.get(request_id)
            if "cpu600_stage_close_current_v2" in record:
                from cpu600_stage_current_contract_v2 import retained_normal
                return retained_normal(record)
            if "cpu600_stage_close_v1" in record:
                from cpu600_stage_contract_v1 import retained_normal
                return retained_normal(record)
            if record["state"] in TERMINAL or record["state"] in ("PLANNED", "PREPARING") and not record["effects"]:
                return record
            with self.store.account_lock(record["provider"], record["account"]):
                if self.try_retire_absent_locked(record):
                    return record
                if "close_unstarted" in record["effects"]:
                    return self.cleanup_unstarted(record, observe_only=True)
                return self.observe_locked(record)

    def kaggle_logs(self, record, directory, max_bytes):
        cursor, pages, chunks, replaced = None, [], [], 0
        while len(pages) < 1024:
            args = ["batch", "logs", "--request-id", record["provider_request_id"], "--limit", "65536"]
            if cursor:
                args.extend(["--cursor", cursor])
            try:
                page = self.call(record, args)
            except RouterError as exc:
                if exc.code == "LOG_REPLACED" and exc.details.get("next_cursor") and replaced < 2:
                    cursor, pages, chunks = exc.details["next_cursor"], [], []
                    replaced += 1
                    continue
                raise
            size = page.get("snapshot_bytes")
            text = page.get("text")
            following = page.get("next_cursor")
            if not isinstance(size, int) or size < 0 or size > max_bytes or not isinstance(text, str):
                raise RouterError("LOG_SIZE_OR_SCHEMA_INVALID")
            if not isinstance(following, str) or not re.fullmatch(r"\d+:\d+", following):
                raise RouterError("LOG_CURSOR_INVALID")
            if cursor and page.get("cursor") != cursor:
                raise RouterError("LOG_CURSOR_IDENTITY_CHANGED")
            pages.append(page)
            chunks.append(text.encode())
            if sum(map(len, chunks)) > max_bytes:
                raise RouterError("LOG_COLLECTION_LIMIT")
            if page.get("eof") is True:
                payload = b"".join(chunks)
                redacted = any(item.get("redacted") is True for item in pages)
                if not redacted and (len(payload) != size or digest(payload) != page.get("snapshot_sha256")):
                    raise RouterError("LOG_INTEGRITY_MISMATCH")
                atomic_write(directory / "stdout.log", payload)
                atomic_write(directory / "provider-log-pages.json", canonical(pages) + b"\n")
                return {"path": str(directory / "stdout.log"), "bytes": len(payload), "sha256": digest(payload),
                        "redacted": redacted, "provider_snapshot_sha256": page.get("snapshot_sha256"), "complete": True}
            if following == cursor:
                raise RouterError("LOG_CURSOR_STALLED")
            cursor = following
        raise RouterError("LOG_COLLECTION_LIMIT")

    def verify_retained_outputs(self, record, max_bytes):
        resource_contract = colab_resource_contract(record["intent"], record["provider"])
        outputs = record.get("outputs") or {}
        directory = self.store.job_dir(record["request_id"]) / "outputs"
        if outputs.get("directory") != str(directory):
            raise RouterError("RETAINED_OUTPUT_DIRECTORY_UNVERIFIED")
        total = 0
        entries = list(outputs.get("files", [])) + list(outputs.get("logs", {}).values())
        if not entries:
            raise RouterError("RETAINED_OUTPUTS_MISSING")
        for entry in entries:
            path = Path(entry.get("path", ""))
            if not path.is_absolute() or path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):
                raise RouterError("RETAINED_OUTPUT_PATH_UNSAFE")
            if path.stat().st_size != entry.get("bytes"):
                raise RouterError("RETAINED_OUTPUT_INTEGRITY_MISMATCH")
            if entry.get("bytes", -1) < 0 or entry["bytes"] > max_bytes:
                raise RouterError("ARTIFACT_COLLECTION_LIMIT")
            if (resource_contract is not None
                    and entry["bytes"] > resource_contract["limits"]["max_artifact_bytes"]):
                raise RouterError("PUBLIC_ARTIFACT_FILE_LIMIT")
            payload = path.read_bytes()
            if len(payload) != entry["bytes"] or digest(payload) != entry.get("sha256"):
                raise RouterError("RETAINED_OUTPUT_INTEGRITY_MISMATCH")
            if "name" in entry:
                total += len(payload)
        if total > max_bytes:
            raise RouterError("ARTIFACT_COLLECTION_LIMIT")
        receipt = record.get("receipts", {}).get("observation", {})
        if receipt.get("state") not in COLAB_TERMINAL or receipt.get("cloud_execution_stopped") is not True:
            raise RouterError("RETAINED_TERMINAL_EVIDENCE_UNVERIFIED")
        return directory

    def finish_collection(self, record, directory):
        if record['provider'] == 'colab' and record['intent'].get('colab_private_input_protocol'):
            protocol = private_protocol_module(record['intent']['colab_private_input_protocol'])
            if record.get('outcome', {}).get('compute_succeeded') is True:
                payload = record['private_input_execution']
                if not protocol.router_contract_matches(record, payload['private_inputs']):
                    raise RouterError('COLAB_PRIVATE_COLLECTION_BINDING')
                before_after = protocol.regular_bytes(directory / 'artifacts' / INPUT_ATTESTATION, 65536)
                observed = protocol.unique_json(before_after)
                expected = protocol.attestation(payload, Path(payload['remote_dir']) / 'inputs', after=True)
                if observed != expected:
                    raise RouterError('COLAB_PRIVATE_COLLECTION_ATTESTATION')
                resources = protocol.regular_bytes(directory / 'artifacts' / protocol.RESOURCE_ATTESTATION, 65536)
                protocol.verify_resource_receipt(protocol.unique_json(resources), payload)
                record['input_verification'] = {'state': 'all_private_bytes_verified_before_and_after_child',
                    'sha256': digest(before_after), 'resource_receipt_sha256': digest(resources),
                    'resource_scope': 'scientific-child-process', 'cgroup_enforced': False}
            else:
                record['input_verification'] = {'state': 'not_confirmed', 'compute_succeeded': False}
        elif record["intent"].get("private_input_manifest_sha256"):
            path = directory / "artifacts" / INPUT_ATTESTATION
            if record.get("outcome", {}).get("compute_succeeded") is True:
                if path.is_symlink() or not path.is_file() or path.stat().st_size > 128 * 1024:
                    raise RouterError("PRIVATE_INPUT_ATTESTATION_MISSING")
                attestation = json.loads(path.read_bytes())
                expected = {"schema": "hepta-input-attestation-v1", "request_id": record["request_id"],
                    "intent_sha256": record["digest"], "manifest_sha256": record["intent"]["private_input_manifest_sha256"],
                    "dataset_ref": record["private_input_receipt"]["dataset_ref"], "files": record["intent"]["private_input_files"],
                    "all_file_bytes_verified": True, "before_task_execution": True}
                if attestation != expected:
                    raise RouterError("PRIVATE_INPUT_ATTESTATION_MISMATCH")
                record["input_verification"] = {"state": "all_mounted_bytes_verified_before_task",
                    "sha256": digest(path.read_bytes()), "dataset_version_observed_before_submit": 1}
            else:
                record["input_verification"] = {"state": "not_confirmed", "compute_succeeded": False}
        record["state"] = "COLLECTED"
        record["lease_until"] = 0
        self.store.save(record, {"event": "complete_and_resources_reconciled"})
        atomic_write(directory / "router-receipt.json", canonical(record) + b"\n")
        return record

    def release_after_colab_collection(self, record, directory, *, observe_only=False):
        """Return verified outputs independently of the original runtime's release."""
        release = record["receipts"].get("release", {})
        release_effect = record["effects"].get("release")
        auth_blocked = (release_effect is not None
                        and release_effect.get("error_code") in COLAB_RELEASE_AUTH_LOCKED)
        key = record["provision_key"]
        try:
            if release.get("phase") != "released":
                if observe_only or (release_effect is not None and not auth_blocked):
                    release = self.call(record, ["manage", "reconcile", "--key", key])
                else:
                    if not self.require_colab_ownership(record):
                        return record
                    args = ["manage", "release", "--key", key]
                    if release_effect is None:
                        release = self.effect(record, "release", args, timeout=150)
                    else:
                        # The auth refusal happens before provider dispatch. Re-enter
                        # the original keyed manager: its journal reconciles rather
                        # than sending another unassign if one was already attempted.
                        try:
                            release = self.call(record, args, timeout=150)
                        except RouterError as exc:
                            release_effect.update(status="unknown", error_code=exc.code)
                            raise
                        release_effect.pop("error_code", None)
        except RouterError as exc:
            record["state"] = "RELEASE_PENDING"
            record["release_blocker"] = ("AUTH_KEYRING_LOCKED" if exc.code in COLAB_RELEASE_AUTH_LOCKED else exc.code)
            self.store.save(record, {"event": "verified_outputs_available_release_blocked"})
            return record

        if release.get("key") != key:
            record["state"] = "RELEASE_PENDING"
            record["release_blocker"] = "COLAB_RELEASE_RECEIPT_SCOPE_MISMATCH"
            record["receipts"].pop("release", None)
            if "release" in record["effects"]:
                record["effects"]["release"]["status"] = "unknown"
            self.store.save(record, {"event": "release_receipt_scope_mismatch"})
            return record

        record["receipts"]["release"] = safe_receipt(release)
        if release.get("phase") != "released":
            record["state"] = "RELEASE_PENDING"
            record["release_blocker"] = release.get("error_code") or "COLAB_RELEASE_UNCONFIRMED"
            self.store.save(record, {"event": "resource_release_unconfirmed"})
            return record
        record.pop("release_blocker", None)
        record["effects"]["release"]["status"] = "confirmed"
        return self.finish_collection(record, directory)

    def collect(self, request_id, max_bytes=64 * 1024 * 1024):
        if not 1 <= max_bytes <= 1024 * 1024 * 1024:
            raise RouterError("INVALID_COLLECTION_BYTE_LIMIT")
        with self.store.request_lock(request_id):
            record = self.store.get(request_id)
            if "cpu600_stage_close_current_v2" in record:
                from cpu600_stage_current_contract_v2 import retained_normal
                return retained_normal(record)
            if "cpu600_stage_close_v1" in record:
                from cpu600_stage_contract_v1 import retained_normal
                return retained_normal(record)
            resource_contract = colab_resource_contract(record["intent"], record["provider"])
            if record["state"] in TERMINAL:
                return record
            if record["state"] in ("PLANNED", "PREPARING") and not record["effects"]:
                raise RouterError("REQUEST_NOT_EXECUTED", {"job": record})
            with self.store.account_lock(record["provider"], record["account"]):
                if self.try_retire_absent_locked(record, max_bytes=max_bytes):
                    return record
                if "close_unstarted" in record["effects"]:
                    return self.cleanup_unstarted(record, observe_only=True)
                if record["provider"] == "colab" and record.get("outputs"):
                    directory = self.verify_retained_outputs(record, max_bytes)
                    return self.release_after_colab_collection(record, directory)
                record = self.observe_locked(record, prefer_retained_colab=True)
                if record["state"] != "REMOTE_TERMINAL":
                    if record["state"] == "REJECTED":
                        return record
                    if record["provider"] == "colab" and "allocate" in record["effects"] and "run" not in record["effects"]:
                        return self.cleanup_unstarted(record)
                    raise RouterError("REMOTE_COMPLETION_UNCONFIRMED", {"job": record})
                directory = private_dir(self.store.job_dir(request_id) / "outputs")
                artifact_directory = private_dir(directory / "artifacts")
                log_directory = private_dir(directory / "logs")
                files, logs, missing = [], {}, []
                if record["provider"] == "kaggle":
                    logs["stdout"] = self.kaggle_logs(record, log_directory, max_bytes)
                    if record["outcome"]["compute_succeeded"]:
                        artifact_args = ["batch", "artifacts", "--request-id", record["provider_request_id"],
                                         "--max-bytes", str(max_bytes)]
                        if record.get("execution_source"):
                            verified_execution_path(record, Path(record["source"]).read_bytes())
                            artifact_args += ["--manifest-name", KAGGLE_MANIFEST_NAME]
                        artifacts = self.call(record, artifact_args, timeout=180)
                        if record.get("execution_source") and (artifacts.get("remote_manifest_verified") is not True
                                or artifacts.get("remote_manifest_name") != KAGGLE_MANIFEST_NAME):
                            raise RouterError("EXECUTION_MANIFEST_UNVERIFIED")
                    else:
                        # The adapter intentionally allows artifact retrieval
                        # only for COMPLETE versions; retain failed-task logs.
                        artifacts = {"directory": str(directory), "files": []}
                    base = Path(artifacts.get("directory", ""))
                    if not base.is_absolute():
                        raise RouterError("ARTIFACT_DIRECTORY_UNVERIFIED")
                    total = 0
                    for entry in artifacts.get("files", []):
                        name = artifact_name(entry["path"])
                        path = base / name
                        if path.resolve().is_relative_to(base.resolve()) is False or path.is_symlink():
                            raise RouterError("ARTIFACT_PATH_UNSAFE")
                        payload = path.read_bytes()
                        total += len(payload)
                        if total > max_bytes:
                            raise RouterError("ARTIFACT_COLLECTION_LIMIT")
                        if len(payload) != entry["bytes"] or digest(payload) != entry["sha256"]:
                            raise RouterError("ARTIFACT_INTEGRITY_MISMATCH")
                        target = artifact_directory / name
                        atomic_write(target, payload)
                        files.append({"name": name, "path": str(target), "bytes": len(payload), "sha256": digest(payload)})
                    missing = sorted(set(record["intent"]["artifacts"]) - {x["name"] for x in files})
                    if missing and record["outcome"]["compute_succeeded"]:
                        raise RouterError("EXPECTED_ARTIFACT_MISSING", {"names": missing})
                else:
                    job_id = record["adapter_job_id"]
                    for stream in ("stdout", "stderr"):
                        chunks = []
                        offset = 0
                        for _ in range(1024):
                            chunk = self.call(record, self.colab_args(record, "read", "--job-id", job_id, "--stream", stream,
                                                                     "--offset", str(offset), "--limit", "16384"))
                            if chunk.get("verified") is not True:
                                raise RouterError("LOG_INTEGRITY_UNVERIFIED")
                            try:
                                raw = base64.b64decode(chunk.get("data_base64", ""), validate=True)
                            except (ValueError, TypeError):
                                raise RouterError("LOG_BYTES_INVALID") from None
                            if digest(raw) != chunk.get("sha256"):
                                raise RouterError("LOG_INTEGRITY_MISMATCH")
                            chunks.append(raw)
                            following = chunk.get("next_offset")
                            if following != offset + len(raw) or sum(map(len, chunks)) > max_bytes:
                                raise RouterError("LOG_CURSOR_OR_SIZE_INVALID")
                            if chunk.get("eof") is True:
                                break
                            if not isinstance(following, int) or following <= offset:
                                raise RouterError("LOG_CURSOR_STALLED")
                            offset = following
                        else:
                            raise RouterError("LOG_COLLECTION_LIMIT")
                        payload = b"".join(chunks)
                        atomic_write(log_directory / (stream + ".log"), payload)
                        logs[stream] = {"path": str(log_directory / (stream + ".log")), "bytes": len(payload),
                                        "sha256": digest(payload), "complete": True}
                    total = 0
                    for name in record["intent"]["artifacts"]:
                        entry = record.get("artifact_manifest", {}).get(name)
                        if entry is None and not record["outcome"]["compute_succeeded"]:
                            missing.append(name)
                            continue
                        if not isinstance(entry, dict) or not isinstance(entry.get("size"), int):
                            raise RouterError("ARTIFACT_MANIFEST_UNVERIFIED")
                        if (resource_contract is not None
                                and entry["size"] > resource_contract["limits"]["max_artifact_bytes"]):
                            raise RouterError("PUBLIC_ARTIFACT_FILE_LIMIT")
                        total += entry["size"]
                        if total > max_bytes or entry["size"] < 0:
                            raise RouterError("ARTIFACT_COLLECTION_LIMIT")
                        target = artifact_directory / name
                        private_dir(target.parent)
                        item = self.call(record, self.colab_args(record, "fetch", "--job-id", job_id, "--artifact", name,
                                                                "--destination", str(target)), timeout=150)
                        if item.get("verified") is not True or item.get("path") != str(target):
                            raise RouterError("ARTIFACT_INTEGRITY_UNVERIFIED")
                        payload = target.read_bytes()
                        if (len(payload) != item.get("size") or digest(payload) != item.get("sha256")
                                or len(payload) != entry["size"] or digest(payload) != entry.get("sha256")):
                            raise RouterError("ARTIFACT_INTEGRITY_MISMATCH")
                        actual_total = sum(x["bytes"] for x in files) + len(payload)
                        if actual_total > max_bytes:
                            raise RouterError("ARTIFACT_COLLECTION_LIMIT")
                        files.append({"name": name, "path": str(target), "bytes": len(payload), "sha256": digest(payload)})
                record["outputs"] = {"directory": str(directory), "files": files, "logs": logs,
                                     "missing_expected_artifacts": missing}
                self.store.save(record, {"event": "artifacts_verified_and_retained"})
                if record["provider"] == "colab":
                    if self.try_retire_absent_locked(record, max_bytes=max_bytes):
                        return record
                    return self.release_after_colab_collection(record, directory)
                return self.finish_collection(record, directory)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state-dir", type=Path, help="Private controller state (default ~/.local/state/hepta-compute)")
    p.add_argument("--version", action="version", version=VERSION)
    commands = p.add_subparsers(dest="command", required=True)
    for name in ("evaluate", "plan"):
        command = commands.add_parser(name)
        command.add_argument("--provider", choices=PROVIDERS)
        command.add_argument("--account")
        command.add_argument("--accelerator", choices=("T4", "cpu"), default="T4")
        command.add_argument("--timeout", type=int, default=120, help="Required bounded compute duration, in seconds")
        command.add_argument("--json", action="store_true", help="JSON is always emitted; retained for explicit machine use")
        if name == "plan":
            command.add_argument("--request-id", required=True)
            command.add_argument("--source", type=Path, required=True)
            command.add_argument("--artifact", action="append", default=[])
            command.add_argument("--private-input-manifest", type=Path, help="Complete task-owned private input manifest; never inline payload chunks")
            command.add_argument("--colab-resource-profile", choices=(resources.PUBLIC_ML, resources.PRIVATE_CPU600, resources.PRIVATE_OWNED_ENCODER),
                                 help="Closed public-ML, private CPU600 or independent owned-provider1560 resource contract")
            command.add_argument("--colab-private-inputs-v1", action="store_true",
                                 help="Explicit versioned CPU/60s private-file and child-process contract")
            command.add_argument("--colab-private-inputs-cpu600-v1", action="store_true",
                                 help="Independent private CPU600/16GiB-AS contract; requires its named resource profile")
            command.add_argument("--colab-private-owned-encoder-v1", action="store_true",
                                 help="Independent owned public-provider preparation900 + unchanged private science600; parent1560")
            command.add_argument("--internet", action="store_true", help="Explicit Kaggle internet access, frozen in the task intent")
            for kind in INPUT_REFERENCE_KINDS:
                command.add_argument("--" + kind + "-source", action="append", default=[])
    for name in ("plan-close-private-stage-cpu600", "close-private-stage-cpu600", "inspect-close-private-stage-cpu600",
                 "plan-close-private-stage-cpu600-current-v2", "close-private-stage-cpu600-current-v2",
                 "inspect-close-private-stage-cpu600-current-v2"):
        command = commands.add_parser(name)
        command.add_argument("--request-id", required=True)
        if name not in ("plan-close-private-stage-cpu600", "plan-close-private-stage-cpu600-current-v2"):
            command.add_argument("--expected-plan-sha256", required=True)
    for name in ("execute", "inspect", "collect", "retire-private-stage-absent"):
        command = commands.add_parser(name)
        command.add_argument("--request-id", required=True)
        if name == "collect":
            command.add_argument("--max-bytes", type=int, default=64 * 1024 * 1024)
    return p


def main(argv=None):
    os.umask(0o077)
    args = parser().parse_args(argv)
    try:
        router = Router(state=args.state_dir)
        if args.command in ("plan-close-private-stage-cpu600", "close-private-stage-cpu600", "inspect-close-private-stage-cpu600",
                 "plan-close-private-stage-cpu600-current-v2", "close-private-stage-cpu600-current-v2",
                 "inspect-close-private-stage-cpu600-current-v2"):
            out = router.cpu600_stage_close(args.command, args.request_id, getattr(args, "expected_plan_sha256", None))
        elif args.command == "evaluate":
            out = router.evaluate(provider=args.provider, account=args.account, accelerator=args.accelerator, wall_seconds=args.timeout)
        elif args.command == "plan":
            out = router.plan(args.request_id, args.source, provider=args.provider, account=args.account,
                              accelerator=args.accelerator, wall_seconds=args.timeout, artifacts=args.artifact,
                              internet=args.internet, dataset_sources=args.dataset_source, kernel_sources=args.kernel_source,
                              model_sources=args.model_source, competition_sources=args.competition_source,
                              private_input_manifest=args.private_input_manifest, colab_private_inputs_v1=args.colab_private_inputs_v1,
                              colab_resource_profile=args.colab_resource_profile,
                              colab_private_inputs_cpu600_v1=args.colab_private_inputs_cpu600_v1,
                               colab_private_owned_encoder_v1=args.colab_private_owned_encoder_v1)
        elif args.command == "execute":
            out = router.execute(args.request_id)
        elif args.command == "inspect":
            out = router.inspect(args.request_id)
        elif args.command == "retire-private-stage-absent":
            out = router.retire_private_stage_absent(args.request_id)
        else:
            out = router.collect(args.request_id, max_bytes=args.max_bytes)
        print(json.dumps({"ok": True, "result": out}, ensure_ascii=False))
        return 0
    except RouterError as exc:
        print(json.dumps({"ok": False, "error": {"code": exc.code, "details": exc.details}}, ensure_ascii=False))
        return 2
    except (OSError, ValueError, sqlite3.Error):
        print(json.dumps({"ok": False, "error": {"code": "LOCAL_STATE_OR_CONFIGURATION_FAILURE"}}))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
