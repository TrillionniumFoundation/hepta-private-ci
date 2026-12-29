"""Explicit future-launch fence; historical execution remains unknown.

Embedded by the registered runtime only.  The original PRIVATE_DIRECTORY_CODE
must already be loaded.  This module never executes a workload, sends a signal,
rewrites request.json, or edits a controller/cloud job ledger.
"""

import fcntl
import hashlib
import json
import os
import re
import stat
import time


RETIREMENT_SCHEMA = "hepta.remote-launch-retirement.v1"
RETIREMENT_RESULT_SCHEMA = "hepta.process-retire-unobserved-result.v1"
RETIREMENT_HELPER_SHA256 = "b4a01e3fb1f7f24b174948d804dab7857e339900d36f29436e1023750166c2ec"
RETIREMENT_CURRENT_SCHEMA = "hepta.remote-launch-retirement.v2"
RETIREMENT_CURRENT_RESULT_SCHEMA = "hepta.process-retire-unobserved-result.v2"
RETIREMENT_CURRENT_PROFILE = "hepta.launch-retirement-qualified-helpers.v2"
RETIREMENT_CURRENT_HELPER_SHA256 = "e7553bc03e50bef586c6d21e3a67640312b768f1cda9f6224decdf5ee64ca167"
RETIREMENT_CURRENT_CLOSURE_SHA256 = "b0687ba1388094a5e90977dd5d189d7ce7f4acd765da25aa3effb8358f15b79c"
RETIREMENT_MAX_BYTES = 8192
_RETIREMENT_BINDING_KEYS = ("job_id", "job_dir", "unit", "request_digest")
_RETIREMENT_RECORD_KEYS = frozenset({
    "schema", "backend", "job_id", "job_dir", "unit", "request_digest",
    "host_alias", "created_unix_ms", "original_launch_state",
    "old_start_helper_sha256", "directory_identity", "launch_lock_identity",
    "historical_execution_outcome", "original_request_must_not_be_replayed",
    "current_process_quiescence_verified", "business_effects_reverted",
})
# These are qualified fence consumers, not an inferred historical JobRecord
# producer. A v1 fence retains its original schema, fields and exact bytes.
_RETIREMENT_CURRENT_QUALIFICATION = {
    "retirement_profile": RETIREMENT_CURRENT_PROFILE,
    "qualified_current_start_helper_sha256": RETIREMENT_CURRENT_HELPER_SHA256,
    "qualified_legacy_start_helper_sha256": RETIREMENT_HELPER_SHA256,
    "qualified_current_start_closure_sha256": RETIREMENT_CURRENT_CLOSURE_SHA256,
}
# The prior qualified v2 consumer is accepted only on an existing immutable
# fence. Current management requests cannot mint new fences under this tuple.
_RETIREMENT_PREVIOUS_QUALIFICATION = {
    "retirement_profile": "hepta.launch-retirement-qualified-helpers.v2",
    "qualified_current_start_helper_sha256": "56faef6410ed49b4a9b96af6ef7617b17627c0f1f7cd1929bce72dfd8706e40e",
    "qualified_legacy_start_helper_sha256": RETIREMENT_HELPER_SHA256,
    "qualified_current_start_closure_sha256": "b4101151e5e7a6ddba79cfd8e87746d79cc47c010a0c3b28e06edb46b4adb63e",
}
_RETIREMENT_CURRENT_RECORD_KEYS = (
    _RETIREMENT_RECORD_KEYS - {"old_start_helper_sha256"}
) | frozenset(_RETIREMENT_CURRENT_QUALIFICATION)


def _retirement_qualification(value, retained=False):
    if value.get("retirement_profile") == RETIREMENT_CURRENT_PROFILE:
        qualification = {key: value.get(key) for key in _RETIREMENT_CURRENT_QUALIFICATION}
        if qualification == _RETIREMENT_CURRENT_QUALIFICATION:
            return dict(qualification)
        if retained and qualification == _RETIREMENT_PREVIOUS_QUALIFICATION:
            return dict(qualification)
        _retirement_fail("RETIREMENT_CURRENT_QUALIFICATION_REQUIRED")
    if value.get("old_start_helper_sha256") == RETIREMENT_HELPER_SHA256:
        return {"old_start_helper_sha256": RETIREMENT_HELPER_SHA256}
    _retirement_fail("RETIREMENT_QUALIFIED_HELPER_REQUIRED")


def _retirement_fail(code):
    raise RuntimeError(code)


def _retirement_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                _retirement_fail("RETIREMENT_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def _retirement_encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _retirement_identity(info):
    return {"device": info.st_dev, "inode": info.st_ino, "uid": info.st_uid}


def _retirement_stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _retirement_validate_query(query, management=False):
    if not isinstance(query, dict):
        _retirement_fail("RETIREMENT_QUERY_NOT_OBJECT")
    job_id = query.get("job_id")
    digest = query.get("request_digest")
    raw = query.get("job_dir")
    if (not isinstance(job_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", job_id)
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not isinstance(raw, str) or not raw.startswith("/")
            or raw.split("/")[-2:] != ["jobs", job_id]
            or any(part in (".", "..") for part in raw.split("/"))
            or query.get("unit") != "hepta-runtime-job-" + job_id):
        _retirement_fail("RETIREMENT_ORIGINAL_BINDING_INVALID")
    if management:
        qualification = _retirement_qualification(query)
        expected = set(_RETIREMENT_BINDING_KEYS) | {
            "host_alias", "original_launch_state",
            "acknowledge_historical_unknown",
        } | set(qualification)
        if (set(query) != expected
                or query.get("acknowledge_historical_unknown") is not True
                or query.get("original_launch_state") != "launch_unknown"
                or not isinstance(query.get("host_alias"), str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", query["host_alias"])):
            _retirement_fail("RETIREMENT_EXPLICIT_SCOPE_REQUIRED")


def _retirement_open_job(raw):
    """Create only the final job component; missing ancestors fail closed."""
    pins_before = len(_hepta_directory_pins)
    parts = [part for part in raw.split("/") if part]
    try:
        return private_job_directory(raw)
    except FileNotFoundError as error:
        # PRIVATE_DIRECTORY_CODE opens one root plus every successful component.
        # This count proves the missing component is exactly the original job.
        if (error.filename != parts[-1]
                or len(_hepta_directory_pins) - pins_before != len(parts)):
            raise
        parent = _hepta_directory_pins[-1]
        try:
            os.mkdir(parts[-1], 0o700, dir_fd=parent)
        except FileExistsError:
            pass
        else:
            os.fsync(parent)
        fd = os.open(parts[-1], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                     | os.O_CLOEXEC, dir_fd=parent)
        _hepta_directory_pins.append(fd)
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            _retirement_fail("RETIREMENT_UNSAFE_JOB_DIRECTORY")
        os.fchdir(fd)
        return pathlib.Path(".")


def _retirement_open_lock(create, exclusive):
    flags = os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    flags |= (os.O_RDWR | os.O_CREAT) if create else os.O_RDONLY
    fd = os.open("launch.lock", flags, 0o600, dir_fd=_hepta_directory_pins[-1])
    try:
        info = os.fstat(fd)
        current = os.stat("launch.lock", dir_fd=_hepta_directory_pins[-1],
                          follow_symlinks=False)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600
                or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino)):
            _retirement_fail("RETIREMENT_UNSAFE_LAUNCH_LOCK")
        fcntl.flock(fd, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        _retirement_validate_live_lock(fd)
        return fd
    except BaseException:
        os.close(fd)
        raise


def _retirement_validate_job_entry(raw):
    # Pinning the leaf directory alone does not prove that the original jobs
    # parent still names it. The original START can create this directory and
    # lose its connection before syncing its parent entry.
    parent_fd, job_fd = _hepta_directory_pins[-2:]
    leaf = raw.split("/")[-1]
    pinned = os.fstat(job_fd)
    current = os.stat(leaf, dir_fd=parent_fd, follow_symlinks=False)
    if (not stat.S_ISDIR(current.st_mode)
            or current.st_uid != os.geteuid()
            or stat.S_IMODE(current.st_mode) != 0o700
            or (current.st_dev, current.st_ino) != (pinned.st_dev, pinned.st_ino)):
        _retirement_fail("RETIREMENT_JOB_ENTRY_REPLACED")


def _retirement_sync_job_entry(raw):
    # This is an explicit management write, including for an already existing
    # directory, a concurrent mkdir winner, and immutable-fence reconciliation.
    # Read-only status/read never call this routine or claim a durable ACK.
    _retirement_validate_job_entry(raw)
    os.fsync(_hepta_directory_pins[-2])
    _retirement_validate_job_entry(raw)


def _retirement_validate_live_lock(fd):
    info = os.fstat(fd)
    current = os.stat("launch.lock", dir_fd=_hepta_directory_pins[-1],
                      follow_symlinks=False)
    if (not stat.S_ISREG(current.st_mode) or current.st_nlink != 1
            or current.st_uid != os.geteuid() or stat.S_IMODE(current.st_mode) != 0o600
            or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino)):
        _retirement_fail("RETIREMENT_LAUNCH_LOCK_REPLACED")


def _retirement_require_only_fence_namespace():
    # Stop at the first foreign name. Never walk or read workload artifacts.
    with os.scandir(_hepta_directory_pins[-1]) as entries:
        for entry in entries:
            if entry.name not in {"launch.lock", "launch.json"}:
                _retirement_fail("RETIREMENT_PRIOR_ARTIFACT_REFUSED")


def _retirement_read_fence(query, lock_fd):
    fd = private_open_job_file("launch.json")
    if fd is None:
        return None
    try:
        before = os.fstat(fd)
        if stat.S_IMODE(before.st_mode) != 0o600 or before.st_size > RETIREMENT_MAX_BYTES:
            _retirement_fail("RETIREMENT_FENCE_MODE_OR_SIZE")
        raw = os.read(fd, RETIREMENT_MAX_BYTES + 1)
        after = os.fstat(fd)
        current = os.stat("launch.json", dir_fd=_hepta_directory_pins[-1],
                          follow_symlinks=False)
        if (len(raw) != before.st_size or len(raw) > RETIREMENT_MAX_BYTES
                or _retirement_stamp(before) != _retirement_stamp(after)
                or _retirement_stamp(after) != _retirement_stamp(current)):
            _retirement_fail("RETIREMENT_FENCE_CHANGED")
        fence = _retirement_json(raw)
        if not isinstance(fence, dict):
            _retirement_fail("RETIREMENT_FENCE_SCHEMA")
        if fence.get("schema") == RETIREMENT_SCHEMA:
            keys = _RETIREMENT_RECORD_KEYS
        elif fence.get("schema") == RETIREMENT_CURRENT_SCHEMA:
            keys = _RETIREMENT_CURRENT_RECORD_KEYS
        else:
            _retirement_fail("RETIREMENT_FENCE_SCHEMA")
        if set(fence) != keys:
            _retirement_fail("RETIREMENT_FENCE_SCHEMA")
        _retirement_qualification(fence, retained=True)
        if any(fence.get(key) != query.get(key) for key in _RETIREMENT_BINDING_KEYS):
            _retirement_fail("RETIREMENT_FENCE_IDENTITY")
        if (fence["backend"] != "retired_unobserved"
                or fence["original_launch_state"] != "launch_unknown"
                or fence["historical_execution_outcome"] != "unknown"
                or fence["original_request_must_not_be_replayed"] is not True
                or fence["current_process_quiescence_verified"] is not False
                or fence["business_effects_reverted"] is not False
                or type(fence["created_unix_ms"]) is not int
                or not 0 < fence["created_unix_ms"] < 2**63
                or not isinstance(fence["host_alias"], str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", fence["host_alias"])
                or ("host_alias" in query and fence["host_alias"] != query["host_alias"])):
            _retirement_fail("RETIREMENT_FENCE_CLAIM_OR_SCOPE")
        for name, info in (("directory_identity", os.fstat(_hepta_directory_pins[-1])),
                           ("launch_lock_identity", os.fstat(lock_fd))):
            identity = fence[name]
            if (not isinstance(identity, dict) or set(identity) != {"device", "inode", "uid"}
                    or any(type(v) is not int or v < 0 for v in identity.values())
                    or identity != _retirement_identity(info)):
                _retirement_fail("RETIREMENT_FENCE_FILESYSTEM_IDENTITY")
        if _retirement_encode(fence) != raw:
            _retirement_fail("RETIREMENT_FENCE_NONCANONICAL")
        return fence, raw, fd
    except BaseException:
        os.close(fd)
        raise


def _retirement_projection(fence, raw, reused, durable):
    return {
        "schema": (RETIREMENT_RESULT_SCHEMA if fence["schema"] == RETIREMENT_SCHEMA
                   else RETIREMENT_CURRENT_RESULT_SCHEMA),
        **{key: fence[key] for key in _RETIREMENT_BINDING_KEYS},
        "state": "retired_unobserved",
        "historical_execution_outcome": "unknown",
        "future_original_launch_fenced": True,
        "current_process_quiescence_verified": False,
        "business_effects_reverted": False,
        "original_request_must_not_be_replayed": True,
        "retirement_publication_confirmed": durable,
        "reused_retirement": reused,
        "fence_sha256": hashlib.sha256(raw).hexdigest(),
        "fence_bytes": len(raw),
        "created_unix_ms": fence["created_unix_ms"],
        **_retirement_qualification(fence, retained=True),
        "directory_identity": fence["directory_identity"],
        "launch_lock_identity": fence["launch_lock_identity"],
        "retirement_observed_unix_ms": int(time.time() * 1000),
    }


def retire_unobserved(query):
    _retirement_validate_query(query, management=True)
    os.umask(0o077)
    _retirement_open_job(query["job_dir"])
    _retirement_require_only_fence_namespace()
    lock_fd = _retirement_open_lock(create=True, exclusive=True)
    retained_fd = None
    try:
        _retirement_validate_live_lock(lock_fd)
        _retirement_require_only_fence_namespace()
        retained = _retirement_read_fence(query, lock_fd)
        reused = retained is not None
        if retained is None:
            qualification = _retirement_qualification(query)
            fence = {
                "schema": (RETIREMENT_CURRENT_SCHEMA
                           if "retirement_profile" in qualification else RETIREMENT_SCHEMA),
                "backend": "retired_unobserved",
                **{key: query[key] for key in _RETIREMENT_BINDING_KEYS},
                "host_alias": query["host_alias"],
                "created_unix_ms": int(time.time() * 1000),
                "original_launch_state": "launch_unknown",
                **qualification,
                "directory_identity": _retirement_identity(os.fstat(_hepta_directory_pins[-1])),
                "launch_lock_identity": _retirement_identity(os.fstat(lock_fd)),
                "historical_execution_outcome": "unknown",
                "original_request_must_not_be_replayed": True,
                "current_process_quiescence_verified": False,
                "business_effects_reverted": False,
            }
            raw = _retirement_encode(fence)
            if len(raw) > RETIREMENT_MAX_BYTES:
                _retirement_fail("RETIREMENT_FENCE_TOO_LARGE")
            # launch.json is already a refusal artifact in the exact old START.
            # Even a crash leaving a partial O_EXCL file fences a late START;
            # an incomplete file NEVER becomes a positive retirement receipt.
            fd = os.open("launch.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL
                         | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600,
                         dir_fd=_hepta_directory_pins[-1])
            try:
                view = memoryview(raw)
                while view:
                    written = os.write(fd, view)
                    if written <= 0:
                        _retirement_fail("RETIREMENT_SHORT_WRITE")
                    view = view[written:]
                os.fsync(fd)
            finally:
                os.close(fd)
            os.fsync(_hepta_directory_pins[-1])
            retained = _retirement_read_fence(query, lock_fd)
        fence, raw, retained_fd = retained
        # Explicit idempotent management re-observes and re-syncs the SAME
        # immutable fence. A read-only status never claims this durability step.
        os.fsync(retained_fd)
        os.fsync(lock_fd)
        os.fsync(_hepta_directory_pins[-1])
        _retirement_sync_job_entry(query["job_dir"])
        _retirement_validate_live_lock(lock_fd)
        _retirement_require_only_fence_namespace()
        checked = _retirement_read_fence(query, lock_fd)
        try:
            if checked[1] != raw:
                _retirement_fail("RETIREMENT_POST_SYNC_BYTES_CHANGED")
        finally:
            os.close(checked[2])
        _retirement_validate_job_entry(query["job_dir"])
        return _retirement_projection(fence, raw, reused, True)
    finally:
        if retained_fd is not None:
            os.close(retained_fd)
        os.close(lock_fd)


def observe_retirement(query, kind):
    """Read current fence identity; never infer historical success/durability."""
    if kind not in {"status", "read"}:
        return None
    _retirement_validate_query(query)
    lock_fd = _retirement_open_lock(create=False, exclusive=False)
    retained_fd = None
    try:
        _retirement_validate_live_lock(lock_fd)
        _retirement_require_only_fence_namespace()
        retained = _retirement_read_fence(query, lock_fd)
        if retained is None:
            return None
        fence, raw, retained_fd = retained
        result = _retirement_projection(fence, raw, True, False)
        result.update({"status_authoritative": True, "authority_scope": "current_fence_only",
                       "outcome": "historical_unknown", "automatic_retry": False,
                       "output_complete": False, "historical_output_available": False})
        if kind == "read":
            if any(query.get(key, 0) not in (None, 0) for key in ("stdout_offset", "stderr_offset")):
                _retirement_fail("RETIREMENT_NO_HISTORICAL_LOG_CURSOR")
            for key in ("stdout", "stderr"):
                result[key] = {"offset": 0, "next_offset": 0, "size": 0, "eof": True,
                               "text": "", "bytes_hex": ""}
        return result
    finally:
        if retained_fd is not None:
            os.close(retained_fd)
        os.close(lock_fd)
