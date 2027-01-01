# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Private Linux evidence for an already bound HIA Worker.

The supervisor captures its actual cgroup before the sole Worker spawn.
An observer checks that original unit, complete terminal bytes and cgroup.
This module does not start, signal, stop, release, recover or delete work.
The trusted boundary includes the pinned observer, supervisor, systemd,
kernel and host operator. This is not hostile same-UID containment.
"""
import ctypes
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import sys
import time

_ORIGIN_SCHEMA = "hepta.hia.worker-cgroup-origin.v1"
_ORIGIN_FIELDS = frozenset((
    "schema", "job_id", "launch_nonce", "unit", "request_digest",
    "subject_sha256", "invocation_id", "boot_id", "cgroup_path",
    "cgroup_device", "cgroup_inode", "cgroup_namespace",
    "supervisor_pid", "supervisor_uid", "supervisor_start_ticks",
))
_WITNESS_FIELDS = frozenset((
    "terminal_publication_protocol", "job_id", "launch_nonce", "exit_sha256",
))
_PROPERTIES = (
    "LoadState", "ActiveState", "SubState", "Result", "MainPID",
    "ExecMainPID", "InvocationID", "Description", "ControlGroup",
    "RemainAfterExit", "Restart", "KillMode", "ProtectControlGroups",
    "NoNewPrivileges", "Delegate",
)

class HiaCgroupObservationError(ValueError):
    """Missing or mismatched evidence leaves the original lease held."""

def _require(value, message):
    if not value:
        raise HiaCgroupObservationError(message)

def _remaining(deadline):
    _require(type(deadline) in (int, float) and math.isfinite(deadline),
             "original observation deadline is invalid")
    remaining = deadline - time.monotonic()
    _require(remaining > 0, "original observation deadline expired")
    return remaining

def _hex(value, length):
    return type(value) is str and re.fullmatch("[0-9a-f]{" + str(length) + "}", value) is not None

def _integer(value, minimum=0):
    return type(value) is int and minimum <= value <= (1 << 64) - 1

def _kernel_read(path, limit=16384):
    with open(path, "rb", buffering=0) as stream:
        raw = stream.read(limit + 1)
    _require(len(raw) <= limit, "kernel observation exceeds its fixed bound")
    return raw

def _boot_id():
    value = _kernel_read("/proc/sys/kernel/random/boot_id", 64).decode("ascii").strip()
    _require(re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value) is not None,
             "kernel boot identity is unavailable")
    return value

def _namespace():
    value = os.readlink("/proc/self/ns/cgroup")
    _require(re.fullmatch(r"cgroup:\[[0-9]+\]", value) is not None,
             "kernel cgroup namespace identity is unavailable")
    return value

def _path(value):
    _require(type(value) is str and value.startswith("/") and len(value) <= 4095
             and "\0" not in value and "\n" not in value and "\r" not in value
             and all(p not in ("", ".", "..") for p in value.split("/")[1:]),
             "cgroup path is not canonical")
    return value

def _unit(request):
    job_id = request.get("job_id")
    _require(type(job_id) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,96}", job_id) is not None,
             "original job identity is invalid")
    expected = "hepta-runtime-job-" + job_id
    _require(request.get("unit") in (expected, expected + ".service"),
             "unit is not the original job unit")
    return expected + ".service"

def _binding(request, owner, expected_digest, expected_subject):
    _require(type(request) is dict and type(owner) is dict, "original binding is missing")
    unit = _unit(request)
    nonce = request.get("launch_nonce")
    _require(_hex(nonce, 32) and owner.get("job_id") == request["job_id"]
             and owner.get("launch_nonce") == nonce, "original supervisor identity differs")
    _require(_hex(expected_digest, 64) and request.get("request_digest") == expected_digest,
             "original request digest differs")
    selection = request.get("hia_worker_release")
    _require(type(selection) is dict and _hex(expected_subject, 64)
             and selection.get("subject_sha256") == expected_subject,
             "original installed Worker subject differs")
    _require(_hex(owner.get("invocation_id"), 32)
             and _integer(owner.get("supervisor_pid"), 2)
             and owner["supervisor_pid"] <= 2147483647
             and _integer(owner.get("supervisor_uid"))
             and owner["supervisor_uid"] == os.geteuid(),
             "original supervisor incarnation is unavailable")
    identity = owner.get("supervisor_identity")
    _require(type(identity) is dict and identity.get("kind") == "proc_start_ticks"
             and type(identity.get("value")) is str
             and re.fullmatch(r"[0-9a-f-]{36}:[0-9]+", identity["value"]) is not None,
             "original supervisor start identity is unavailable")
    return unit

def _cgroup_fd(path):
    _path(path)
    fd = os.open("/sys/fs/cgroup", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        for part in path.split("/")[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
                            dir_fd=fd)
            os.close(fd)
            fd = child
        _require(stat.S_ISDIR(os.fstat(fd).st_mode), "original cgroup is not a directory")
        # Linux x86-64 statfs begins with long f_type. The oversized aligned
        # buffer does not depend on the remaining libc structure layout.
        buffer = (ctypes.c_long * 32)()
        libc = ctypes.CDLL(None, use_errno=True)
        libc.fstatfs.argtypes = (ctypes.c_int, ctypes.c_void_p)
        libc.fstatfs.restype = ctypes.c_int
        if libc.fstatfs(fd, ctypes.byref(buffer)) != 0:
            raise OSError(ctypes.get_errno(), "original cgroup filesystem observation failed")
        _require(buffer[0] == 0x63677270, "original path is not a kernel cgroup v2 filesystem")
        return fd
    except BaseException:
        os.close(fd)
        raise

def _events(fd, deadline):
    _remaining(deadline)
    stream = os.open("cgroup.events", os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=fd)
    try:
        raw = os.read(stream, 4097)
    finally:
        os.close(stream)
    _require(len(raw) <= 4096, "cgroup event snapshot exceeds its fixed bound")
    value = {}
    for line in raw.decode("ascii").splitlines():
        fields = line.split(" ")
        _require(len(fields) == 2 and fields[0] not in value
                 and re.fullmatch(r"[a-z_]+", fields[0]) is not None
                 and re.fullmatch(r"[0-9]+", fields[1]) is not None,
                 "kernel cgroup event snapshot is malformed")
        value[fields[0]] = fields[1]
    _require(value.get("populated") in ("0", "1"), "kernel populated observation is unavailable")
    _remaining(deadline)
    return raw, value

def capture_hia_worker_cgroup(request, owner, launch_backend, deadline):
    """Run in the original supervisor before Worker spawn; caller fsyncs result."""
    _remaining(deadline)
    _require(sys.platform == "linux" and os.uname().machine == "x86_64"
             and launch_backend == "systemd", "capture requires Linux x86-64 systemd")
    expected_digest = request.get("request_digest")
    selection = request.get("hia_worker_release")
    expected_subject = selection.get("subject_sha256") if type(selection) is dict else None
    unit = _binding(request, owner, expected_digest, expected_subject)
    _require(owner["supervisor_pid"] == os.getpid()
             and owner["invocation_id"] == os.environ.get("INVOCATION_ID"),
             "capture is not executing in the original supervisor")
    boot = _boot_id()
    ticks = _kernel_read("/proc/self/stat").rsplit(b")", 1)[1].split()[19].decode("ascii")
    _require(owner["supervisor_identity"]["value"] == boot + ":" + ticks,
             "actual supervisor start identity differs")
    rows = _kernel_read("/proc/self/cgroup").decode("ascii").splitlines()
    unified = [row[3:] for row in rows if row.startswith("0::")]
    _require(len(unified) == 1, "actual supervisor cgroup v2 membership is unavailable")
    path = _path(unified[0])
    _require(path.rsplit("/", 1)[-1] == unit, "supervisor is outside its original unit cgroup")
    fd = _cgroup_fd(path)
    try:
        info = os.fstat(fd)
        _, events = _events(fd, deadline)
        _require(events["populated"] == "1", "supervisor cgroup is unexpectedly empty")
        origin = {
            "schema": _ORIGIN_SCHEMA, "job_id": request["job_id"],
            "launch_nonce": request["launch_nonce"], "unit": unit,
            "request_digest": expected_digest, "subject_sha256": expected_subject,
            "invocation_id": owner["invocation_id"], "boot_id": boot,
            "cgroup_path": path, "cgroup_device": info.st_dev,
            "cgroup_inode": info.st_ino, "cgroup_namespace": _namespace(),
            "supervisor_pid": owner["supervisor_pid"],
            "supervisor_uid": owner["supervisor_uid"], "supervisor_start_ticks": ticks,
        }
        _require(frozenset(origin) == _ORIGIN_FIELDS, "incomplete original cgroup capture")
        _remaining(deadline)
        return origin
    finally:
        os.close(fd)

def _object(raw, maximum):
    _require(type(raw) is bytes and 0 < len(raw) <= maximum, "original evidence byte bound differs")
    def pairs(items):
        result = {}
        for key, value in items:
            _require(key not in result, "duplicate original evidence field")
            result[key] = value
        return result
    def reject_constant(value):
        raise HiaCgroupObservationError("non-finite original evidence constant")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=reject_constant)
    _require(type(value) is dict, "original evidence is not a complete object")
    return value

def _show(unit, deadline):
    remaining = _remaining(deadline)
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    env["XDG_RUNTIME_DIR"] = "/run/user/" + str(os.geteuid())
    env["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=" + env["XDG_RUNTIME_DIR"] + "/bus"
    result = subprocess.run(
        ["/usr/bin/systemctl", "--user", "show", unit, "--no-pager",
         "--property=" + ",".join(_PROPERTIES)],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=env, timeout=min(3.0, remaining), check=False)
    _remaining(deadline)
    _require(result.returncode == 0 and len(result.stdout) <= 16384
             and len(result.stderr) <= 4096, "original systemd observation is unavailable")
    props = {}
    for row in result.stdout.decode("utf-8").splitlines():
        fields = row.split("=", 1)
        _require(len(fields) == 2 and fields[0] not in props,
                 "systemd observation is not a complete unique property set")
        props[fields[0]] = fields[1]
    _require(frozenset(props) == frozenset(_PROPERTIES), "systemd property set differs")
    return props

def _check_unit(props, origin):
    expected = {
        "LoadState": "loaded", "ActiveState": "active", "SubState": "exited",
        "Result": "success", "MainPID": "0", "InvocationID": origin["invocation_id"],
        "ExecMainPID": str(origin["supervisor_pid"]),
        "Description": "Hepta Runtime job " + origin["job_id"] + " " + origin["launch_nonce"],
        "ControlGroup": origin["cgroup_path"], "RemainAfterExit": "yes",
        "Restart": "no", "KillMode": "control-group",
        "ProtectControlGroups": "yes", "NoNewPrivileges": "yes", "Delegate": "no",
    }
    _require(all(props.get(k) == value for k, value in expected.items()),
             "original retained unit incarnation or lifecycle policy differs")

def observe_hia_worker_quiescence(request, owner, origin_raw, exit_raw, witness_raw,
                                  expected_digest, expected_subject, deadline):
    """Read-only component; missing origin or live descendants refuse.

    Original bytes must come from the descriptor-relative private job reader,
    under its original request/owner binding. Expected digests come from the
    retained FrozenOwner and JobRecord, never MCP arguments. This first profile
    observes retained successful supervisor units; all other units stay held.
    """
    _remaining(deadline)
    _require(sys.platform == "linux" and os.uname().machine == "x86_64",
             "observation requires Linux x86-64")
    unit = _binding(request, owner, expected_digest, expected_subject)
    origin = _object(origin_raw, 16384)
    _require(frozenset(origin) == _ORIGIN_FIELDS and origin.get("schema") == _ORIGIN_SCHEMA,
             "closed original cgroup capture differs")
    for name, value in (
        ("job_id", request["job_id"]), ("launch_nonce", request["launch_nonce"]),
        ("unit", unit), ("request_digest", expected_digest), ("subject_sha256", expected_subject),
        ("invocation_id", owner["invocation_id"]), ("supervisor_pid", owner["supervisor_pid"]),
        ("supervisor_uid", owner["supervisor_uid"]),
    ):
        _require(type(origin.get(name)) is type(value) and origin[name] == value,
                 "original cgroup capture binding differs: " + name)
    _require(_integer(origin.get("cgroup_device")) and _integer(origin.get("cgroup_inode"), 1)
             and type(origin.get("supervisor_start_ticks")) is str
             and re.fullmatch(r"[0-9]+", origin["supervisor_start_ticks"]) is not None,
             "original cgroup physical identity is invalid")
    _require(origin.get("boot_id") == _boot_id() and origin.get("cgroup_namespace") == _namespace()
             and owner["supervisor_identity"]["value"] == origin["boot_id"] + ":" + origin["supervisor_start_ticks"],
             "original boot, namespace or supervisor lifetime differs")
    path = _path(origin.get("cgroup_path"))
    _require(path.rsplit("/", 1)[-1] == unit, "original cgroup is outside its named unit")
    terminal, witness = _object(exit_raw, 1 << 20), _object(witness_raw, 4096)
    _require(frozenset(witness) == _WITNESS_FIELDS, "terminal witness fields differ")
    for value in (terminal, witness):
        _require(type(value.get("terminal_publication_protocol")) is int
                 and value["terminal_publication_protocol"] == 1
                 and value.get("job_id") == request["job_id"]
                 and value.get("launch_nonce") == request["launch_nonce"],
                 "complete terminal publication identity differs")
    _require(witness["exit_sha256"] == hashlib.sha256(exit_raw).hexdigest(),
             "terminal witness does not bind complete original exit bytes")
    _require(type(terminal.get("exit_code")) is int and terminal["exit_code"] == 0
             and terminal.get("timed_out") is False and terminal.get("cancelled") is False
             and terminal.get("output_complete") is True and terminal.get("output_durable") is True
             and terminal.get("status_authoritative") is not False
             and terminal.get("effect_outcome") != "unknown",
             "original terminal outcome or durable publication is unconfirmed")
    before = _show(unit, deadline)
    _check_unit(before, origin)
    fd = _cgroup_fd(path)
    try:
        info = os.fstat(fd)
        _require((info.st_dev, info.st_ino) == (origin["cgroup_device"], origin["cgroup_inode"]),
                 "original physical cgroup was replaced")
        first_raw, first = _events(fd, deadline)
        _require(first["populated"] == "0", "original cgroup still has live descendants")
        after = _show(unit, deadline)
        _check_unit(after, origin)
        second_raw, second = _events(fd, deadline)
        _require(second["populated"] == "0", "original cgroup became populated during observation")
        current = _cgroup_fd(path)
        try:
            now = os.fstat(current)
            _require((now.st_dev, now.st_ino) == (info.st_dev, info.st_ino),
                     "original cgroup pathname changed during observation")
        finally:
            os.close(current)
        _require(_boot_id() == origin["boot_id"] and _namespace() == origin["cgroup_namespace"],
                 "kernel observation authority changed")
        _remaining(deadline)
        return {
            "schema": "hepta.hia.worker-cgroup-observation.v1", "job_id": origin["job_id"],
            "launch_nonce": origin["launch_nonce"], "unit": unit,
            "invocation_id": origin["invocation_id"], "request_digest": expected_digest,
            "subject_sha256": expected_subject,
            "origin_sha256": hashlib.sha256(origin_raw).hexdigest(),
            "exit_sha256": hashlib.sha256(exit_raw).hexdigest(),
            "witness_sha256": hashlib.sha256(witness_raw).hexdigest(),
            "original_cgroup": {
                "boot_id": origin["boot_id"], "namespace": origin["cgroup_namespace"],
                "path": path, "device": info.st_dev, "inode": info.st_ino,
            },
            "events_before": first_raw.decode("ascii"), "events_after": second_raw.decode("ascii"),
            "unit_before": before, "unit_after": after, "kernel_cgroup_empty": True,
            "observation_monotonic_ns": time.monotonic_ns(),
            "lease_release_authorized": False, "installed_release_deletion_authorized": False,
            "business_effect_success_claimed": False, "hostile_operator_containment_claimed": False,
        }
    finally:
        os.close(fd)
