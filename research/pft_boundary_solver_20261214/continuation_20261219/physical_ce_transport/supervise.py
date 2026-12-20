"""One original, bounded ROG/Colab transport execution; never retry unknown work."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import subprocess
import sys
import time
import types
import uuid

MODULE_STARTED = time.monotonic()
MODULE_CPU = time.process_time()
PENDING_SIGNAL = None
PENDING_SIGNAL_COUNT = 0
HERE = Path(__file__).resolve().parent
SCIENCE_SHA = "2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4"
SCIENCE_FILES = {"PROTOCOL.json", "build_colab_task.py", "coordinator.py",
                 "owner_worker.py", "prepare_problem.py", "wire.py"}
TRANSPORT_FILES = {"supervise.py", "verified_entry.py", "PROTOCOL.json"}
IDENTITY_FIELDS = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")
BINDING_FIELDS = ("profile_hash", "endpoint", "kernel_id", "session_id")
THREADS = {k: "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}
BOOTSTRAP = ("import hashlib,pathlib,sys;"
             "p=sys.argv[1];b=pathlib.Path(p).read_bytes();h=sys.argv[2];"
             "\nif hashlib.sha256(b).hexdigest()!=h: raise SystemExit('entry_source_changed')\n"
             "sys.argv=[p,*sys.argv[3:]];"
             "exec(compile(b,p,'exec'),{'__name__':'__main__','__file__':p})")


class Stopped(RuntimeError):
    pass


def need(condition, code):
    if not condition:
        raise Stopped(code)


def request_stop(signum, _frame):
    global PENDING_SIGNAL, PENDING_SIGNAL_COUNT
    if PENDING_SIGNAL is None:
        PENDING_SIGNAL = signum
    PENDING_SIGNAL_COUNT += 1


def require_running():
    need(PENDING_SIGNAL is None, "supervisor_signal_requested_" + str(PENDING_SIGNAL))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def runtime_canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()


def unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "duplicate_json_key")
        value[key] = item
    return value


def parse_json(raw):
    def bad_constant(_):
        raise Stopped("nonfinite_json_number")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                       parse_constant=bad_constant)
    need(isinstance(value, dict), "json_object_required")
    return value


def pin(value):
    need(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "invalid_sha256")
    return value


def safe_path(path):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts
         and not any(p.is_symlink() for p in (path, *path.parents)), "unsafe_path")
    return path


def regular_bytes(path, limit):
    path = safe_path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "file_extent_or_type")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(fd)
        current = path.stat()
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        need(len(raw) <= limit and identity(before) == identity(after) == identity(current),
             "file_changed_during_read")
        return raw
    finally:
        os.close(fd)


def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, raw):
    path = safe_path(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(path.parent)


def file_record(path, limit):
    raw = regular_bytes(path, limit)
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def verify_manifest(root, expected, name, files, schema):
    raw = regular_bytes(root / name, 32768)
    need(sha(raw) == pin(expected), "source_manifest_hash_mismatch")
    manifest = parse_json(raw)
    need(manifest.get("schema") == schema and set(manifest.get("files", {})) == files,
         "source_manifest_schema_mismatch")
    for filename, expected_file in manifest["files"].items():
        need(sha(regular_bytes(root / filename, 262144)) == pin(expected_file),
             "source_bytes_changed")
    return manifest


def bootstrap_argv(python, script, expected, args):
    return [str(python), "-I", "-B", "-X", "pycache_prefix=/dev/null",
            "-c", BOOTSTRAP, str(script), pin(expected), *map(str, args)]


def verify_absence(observed, key, previous_binding=None):
    need(observed.get("idempotency_key") == key
         and observed.get("found") is False
         and observed.get("ledger_present") is True
         and observed.get("absence_verified") is True and observed.get("job") is None,
         "fresh_key_absence_not_verified")
    binding = {k: observed.get(k) for k in BINDING_FIELDS}
    pin(binding["profile_hash"])
    need(all(isinstance(binding[k], str) and binding[k] for k in BINDING_FIELDS),
         "provision_binding_missing")
    if previous_binding is not None:
        need(binding == previous_binding, "provision_binding_changed")
    return binding


def expected_payload(binding, code, runner_sha):
    return sha(runtime_canonical({"profile_hash": binding["profile_hash"],
        "code": code.decode("utf-8"), "artifacts": ["OWNER_RESPONSE.json"],
        "wall_seconds": 120, "runner_sha256": runner_sha, "adapter_schema": 1}))


def verify_submit(observed, binding, code, runner_sha):
    need(observed.get("state") == "queued" and type(observed.get("submit_attempts")) is int
         and observed["submit_attempts"] == 0 and observed.get("cloud_receipt") is None
         and observed.get("cloud_execution_stopped") is False
         and observed.get("error_code") is None and observed.get("cancel_requested_at") is None,
         "submit_not_new_queued_job")
    need(all(observed.get(k) == binding[k] for k in ("endpoint", "kernel_id", "session_id")),
         "submit_provision_identity_mismatch")
    job_id = observed.get("job_id")
    need(isinstance(job_id, str) and str(uuid.UUID(job_id)) == job_id, "invalid_job_id")
    remote = observed.get("remote_dir")
    need(isinstance(remote, str) and remote.startswith("/")
         and ".." not in Path(remote).parts and Path(remote).name == job_id, "invalid_remote_job_directory")
    need(observed.get("code_sha256") == sha(code)
         and observed.get("payload_sha256") == expected_payload(binding, code, runner_sha),
         "submit_source_or_payload_mismatch")
    return {k: observed[k] for k in (*IDENTITY_FIELDS, "code_sha256", "remote_dir")}


def verify_success(observed, submitted, response_limit=16384):
    need(observed.get("state") == "succeeded" and observed.get("cloud_observation") == "fresh"
         and observed.get("refresh_error") is None and observed.get("error_code") is None
         and type(observed.get("submit_attempts")) is int and observed["submit_attempts"] == 1
         and observed.get("cloud_execution_stopped") is True
         and observed.get("cancel_requested_at") is None, "cloud_success_not_proven")
    need(all(observed.get(k) == v for k, v in submitted.items()), "run_identity_mismatch")
    receipt = observed.get("cloud_receipt")
    need(isinstance(receipt, dict)
         and all(receipt.get(k) == submitted[k] for k in IDENTITY_FIELDS),
         "cloud_receipt_identity_mismatch")
    need(receipt.get("state") == "succeeded" and receipt.get("execution_started") is True
         and type(receipt.get("exit_code")) is int and receipt["exit_code"] == 0
         and receipt.get("cloud_execution_stopped") is True
         and receipt.get("cloud_process_group_alive") is False
         and type(receipt.get("cloud_pid")) is int and receipt["cloud_pid"] > 0
         and receipt.get("cloud_process_group") == receipt["cloud_pid"],
         "cloud_zero_exit_and_stop_not_proven")
    times = [receipt.get(k) for k in ("started_at", "finished_at")]
    need(all(type(x) in (float, int) and math.isfinite(x) for x in times)
         and times[1] >= times[0], "cloud_clock_receipt_invalid")
    entries = observed.get("artifacts")
    need(isinstance(entries, dict) and set(entries) == {"stdout", "stderr", "OWNER_RESPONSE.json"},
         "cloud_artifact_set_mismatch")
    for name, item in entries.items():
        need(isinstance(item, dict), "cloud_artifact_entry_invalid")
        suffix = {"stdout": "/stdout.bin", "stderr": "/stderr.bin"}.get(name, "/work/" + name)
        need(item.get("remote_path") == submitted["remote_dir"] + suffix, "cloud_artifact_path_mismatch")
        limit = response_limit if name == "OWNER_RESPONSE.json" else 1048576
        need(type(item.get("size")) is int and 0 <= item["size"] <= limit, "cloud_artifact_extent")
        pin(item.get("sha256"))
    need(entries["OWNER_RESPONSE.json"]["size"] > 0, "empty_owner_response")
    manifest = {**{k: submitted[k] for k in IDENTITY_FIELDS}, "entries": entries, "errors": []}
    raw = runtime_canonical(manifest)
    need(receipt.get("artifact_manifest_sha256") == sha(raw)
         and receipt.get("artifact_manifest_size") == len(raw), "cloud_manifest_binding_mismatch")
    return entries["OWNER_RESPONSE.json"]


def verify_fetch(observed, submitted, entry, destination, raw):
    need(observed.get("verified") is True and observed.get("job_id") == submitted["job_id"]
         and observed.get("artifact") == "OWNER_RESPONSE.json"
         and observed.get("path") == str(destination)
         and observed.get("sha256") == entry["sha256"]
         and observed.get("size") == entry["size"]
         and len(raw) == entry["size"] and sha(raw) == entry["sha256"],
         "fetched_owner_response_mismatch")


def colab_resource_wrapper(base, source_limit=262144):
    prefix = ("import resource as _transport_resource\n"
              "_transport_resource.setrlimit(_transport_resource.RLIMIT_AS,(1073741824,1073741824))\n"
              "_transport_resource.setrlimit(_transport_resource.RLIMIT_CPU,(120,120))\n")
    raw = prefix.encode() + base
    need(len(raw) <= source_limit, "wrapped_colab_source_exceeds_cap")
    return raw


class Ledger:
    def __init__(self, root, started):
        self.root, self.started, self.sequence, self.previous = root, started, 0, None
        self.path = root / "LEDGER.jsonl"
        write_new(self.path, b"")
        (root / "events").mkdir(mode=0o700)

    def event(self, kind, data):
        event = {"schema": "pft.physical-ce.transport-event.v1", "sequence": self.sequence,
            "previous_sha256": self.previous, "kind": kind,
            "elapsed_wall_seconds": time.monotonic() - self.started,
            "supervisor_cpu_seconds": time.process_time() - MODULE_CPU, "data": data}
        raw = canonical(event)
        write_new(self.root / "events" / ("%05d_%s.json" % (self.sequence, kind)), raw)
        with self.path.open("ab") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.previous, self.sequence = sha(raw), self.sequence + 1
        return {"sequence": event["sequence"], "sha256": self.previous}


def group_observation_while_leader_held(pid):
    """Observe only a group whose leader has not been reaped by this parent."""
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return {"running": False, "method": "group_absent", "members": []}
    except PermissionError:
        return {"running": None, "method": "group_permission_unavailable", "members": []}
    try:
        if int(Path("/proc/self").resolve().name) != os.getpid():
            return {"running": None, "method": "proc_namespace_unverified", "members": []}
        members, incomplete, running, count = [], False, False, 0
        for item in Path("/proc").iterdir():
            if not item.name.isdigit():
                continue
            count += 1
            if count > 65536:
                incomplete = True
                break
            try:
                with (item / "stat").open("r") as stream:
                    raw = stream.read(8193)
                if len(raw) > 8192:
                    incomplete = True
                    continue
                fields = raw.rsplit(")", 1)[1].split()
                if int(fields[2]) == pid:
                    state = fields[0]
                    if len(members) < 128:
                        members.append({"pid": int(item.name), "state": state})
                    # The retained leader is normally a zombie at this point.
                    # Zombies/dead entries cannot continue owner computation.
                    running = running or state not in ("Z", "X")
            except (FileNotFoundError, ProcessLookupError):
                continue
            except (OSError, ValueError, IndexError):
                incomplete = True
        return {"running": True if running else None if incomplete else False,
                "method": "proc_scan_while_leader_unreaped", "members": members,
                "scan_complete": not incomplete}
    except (OSError, ValueError):
        return {"running": None, "method": "proc_observation_unavailable", "members": []}


def peek_child_exit(pid):
    """WNOWAIT reserves the leader PID until the final wait4 below."""
    observed = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    return observed is not None and observed.si_pid == pid


def finish_owned_child(proc, leader_held):
    """Clean the original group before reaping; pending signals never raise here."""
    result = {"leader_held": leader_held, "leader_reaped": False, "returncode": None,
              "usage": None, "signals_sent": [], "errors": [],
              "group_before_reap": {"running": None, "method": "not_observed", "members": []},
              "local_process_group_stopped": False}
    exited = False

    def observe():
        nonlocal exited
        if not result["leader_held"]:
            return
        try:
            exited = peek_child_exit(proc.pid)
        except ChildProcessError:
            # Never use this numeric PGID again if another reaper consumed it.
            result["leader_held"] = False
            result["errors"].append("leader_no_longer_waitable")
            return
        except OSError as exc:
            result["errors"].append("waitid_" + type(exc).__name__)
            return
        result["group_before_reap"] = group_observation_while_leader_held(proc.pid)

    observe()
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if not result["leader_held"] or (exited and result["group_before_reap"]["running"] is False):
            break
        # leader_held remains true for every nonzero signal; no wait/poll has
        # reaped it. Its PID cannot have become another process group's ID.
        try:
            os.killpg(proc.pid, sig)
            result["signals_sent"].append(sig)
        except ProcessLookupError:
            pass
        except OSError as exc:
            result["errors"].append("killpg_" + type(exc).__name__)
        grace = time.monotonic() + 2
        while time.monotonic() < grace:
            observe()
            if not result["leader_held"] or (exited and result["group_before_reap"]["running"] is False):
                break
            time.sleep(0.03)
    observe()
    stopped_before_reap = (result["leader_held"] and exited
                           and result["group_before_reap"]["running"] is False)
    if result["leader_held"] and exited:
        try:
            waited, status, usage = os.wait4(proc.pid, os.WNOHANG)
            if waited == proc.pid:
                result.update(leader_held=False, leader_reaped=True,
                              returncode=os.waitstatus_to_exitcode(status), usage=usage)
                proc.returncode = result["returncode"]
            else:
                result["errors"].append("exited_leader_not_reaped")
        except ChildProcessError:
            result["leader_held"] = False
            result["errors"].append("leader_reaped_elsewhere")
        except OSError as exc:
            result["errors"].append("wait4_" + type(exc).__name__)
    # No killpg or numeric-PGID observation is performed after the final wait4.
    result["local_process_group_stopped"] = bool(stopped_before_reap and result["leader_reaped"])
    return result


