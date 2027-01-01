"""One bounded local child for the immutable eight synthetic Provider groups.

SOURCE_ONLY authoring. This owner never imports the candidate, torch, or a model.
The caller must separately authorize this exact source and qualified interpreter.
"""
import argparse
import ctypes
import hashlib
from importlib import metadata
import json
import math
import os
from pathlib import Path
import platform
import re
import resource
import selectors
import signal
import stat
import sys
import time

FREEZE_PIN = (6501, "c069a971a15209ad1f85ec3a71976d66bdbe75d0bf04b125882d58499b9e3555")
READBACK_PIN = (9747, "a62f466c278592b3869e817ae173bd1663eeaad61bd753ef65ace4df1d5f2d9f")
PACKAGE_SHA = "7ab1562baaaf307ba7fe6407259543e922a20a5ed13590cba8f1ff2c533faafc"
CONTROL_SHA = "1f88bbe27d35596f73b10430d706e319304609af894963be602a0a60128e8da0"
GROUPS = (
    "request_budget_identity_types_and_separate_positions",
    "durable_completed_budget_merge_without_model_replay",
    "fixed_read_identity_and_no_symlink",
    "raw_f32_artifact_complete_bytes_and_descriptor",
    "one_body_full_head_candidate_then_parent",
    "partial_forward_and_unexpected_state_restore",
    "strict_copy_unique_head_alias_only",
    "real_session_artifact_evidence_within_request_context",
)
WALL = 65.0
CLEANUP = 5.0
STDOUT_CAP = STDERR_CAP = 262144
OUTPUT_TOTAL_CAP = 24 << 20
OUTPUT_FILE_CAP = 8 << 20
MAX_OUTPUT_ENTRIES = 256


class Rejected(Exception):
    pass


def require(condition, code):
    if not condition:
        raise Rejected(code)


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def decode(raw):
    def invalid(value):
        raise Rejected("NONFINITE_JSON")
    def finite_float(value):
        v = float(value)
        require(math.isfinite(v), "NONFINITE_JSON")
        return v
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid, parse_float=finite_float)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_path(value):
    p = Path(value)
    require(p.is_absolute() and p.resolve(strict=True) == p, "ABSOLUTE_NO_SYMLINK_PATH")
    return p


def fixed_read(path, size, digest, io):
    require(type(size) is int and 0 <= size <= (64 << 20), "READ_SIZE")
    require(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest), "READ_SHA")
    p = exact_path(path)
    io["opens_attempted"] += 1
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    io["opens_returned"] += 1
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size == size, "FILE_SIZE_OR_TYPE")
        io["reads_attempted"] += 1
        raw = stream.read(size + 1)
        io["reads_returned"] += 1
        io["bytes_returned"] += len(raw)
        after = os.fstat(stream.fileno())
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(identity(before) == identity(after), "READ_FILE_CHANGED")
    require(len(raw) == size and sha(raw) == digest, "FILE_PIN")
    io["identities_validated"] += 1
    return raw, {"bytes": size, "sha256": digest, "device": before.st_dev,
                 "inode": before.st_ino, "mtime_ns": before.st_mtime_ns,
                 "ctime_ns": before.st_ctime_ns}


def fresh_io():
    return {k: 0 for k in ("opens_attempted", "opens_returned", "reads_attempted",
                          "reads_returned", "bytes_returned", "identities_validated")}


def source_snapshot(root, io):
    raw, freeze_stat = fixed_read(root / "SOURCE_FREEZE_V1.json", *FREEZE_PIN, io)
    freeze = decode(raw)
    require(freeze["schema"] == "hepta.research.pythia-field-source-freeze.v1"
            and freeze["status"] == "SOURCE_ONLY"
            and freeze["prepared_worker_package_sha256"] == PACKAGE_SHA,
            "WRONG_FROZEN_SOURCE")
    require(type(freeze["files"]) is list and len(freeze["files"]) == 33
            and freeze["total_bound_bytes"] == 380571, "FROZEN_ROSTER")
    records = {"SOURCE_FREEZE_V1.json": freeze_stat}
    for item in freeze["files"]:
        require(type(item) is dict and set(item) == {"path", "bytes", "sha256"}, "SOURCE_MEMBER")
        name = item["path"]
        p = Path(name)
        require(type(name) is str and not p.is_absolute()
                and ".." not in p.parts and "." not in p.parts
                and p.as_posix() == name and name not in records, "SOURCE_RELATIVE_PATH")
        _, records[name] = fixed_read(root / name, item["bytes"], item["sha256"], io)
    _, records["GIT_READBACK_V1.json"] = fixed_read(root / "GIT_READBACK_V1.json", *READBACK_PIN, io)
    require(len(records) == 35 and records["controls/test_pythia_field_boundaries.py"]["sha256"]
            == CONTROL_SHA, "SOURCE_CONTROL_PIN")
    return records


def retain(path, raw):
    with path.open("xb") as stream:
        require(stream.write(raw) == len(raw), "SHORT_OWNER_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes": len(raw), "sha256": sha(raw)}


def lower_limit(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
    soft = min(soft, hard, soft if old_soft == resource.RLIM_INFINITY else old_soft)
    resource.setrlimit(kind, (soft, hard))


def child_exec(python, command, out, write_out, write_err, close_fds, env, expected_parent):
    # Only the one forked child reaches this function.
    try:
        os.setsid()
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        require(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0 and os.getppid() == expected_parent,
                "PARENT_DEATH_GUARD")
        os.dup2(write_out, 1)
        os.dup2(write_err, 2)
        nullfd = os.open(os.devnull, os.O_RDONLY)
        os.dup2(nullfd, 0)
        if nullfd > 2:
            os.close(nullfd)
        for fd in set(close_fds + [write_out, write_err]):
            if fd > 2:
                os.close(fd)
        os.chdir(out)
        lower_limit(resource.RLIMIT_CPU, 30, 35)
        lower_limit(resource.RLIMIT_AS, 8 << 30, 8 << 30)
        lower_limit(resource.RLIMIT_FSIZE, OUTPUT_FILE_CAP, OUTPUT_FILE_CAP)
        lower_limit(resource.RLIMIT_CORE, 0, 0)
        lower_limit(resource.RLIMIT_NOFILE, 128, 128)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        nice = os.nice(0)
        if nice < 15:
            os.nice(15 - nice)
        os.execve(python, command, env)
    except BaseException as error:
        try:
            os.write(2, encoded({"event": "child_preexec_failed",
                                "type": type(error).__name__, "message": str(error)[:1024]}))
        finally:
            os._exit(125)


class Capture:
    def __init__(self, path, limit):
        self.path, self.limit = path, limit
        self.stream = path.open("xb")
        self.returned = self.retained = 0
        self.eof = self.truncated = False
        self.write_error = None

    def add(self, raw):
        self.returned += len(raw)
        permitted = raw[:max(0, self.limit - self.retained)]
        if permitted:
            n = self.stream.write(permitted)
            self.retained += n
            require(n == len(permitted), "SHORT_LOG_WRITE")
        if len(permitted) != len(raw):
            self.truncated = True
            raise Rejected("STREAM_BYTE_CAP")

    def finish(self):
        try:
            self.stream.flush()
            os.fsync(self.stream.fileno())
        except BaseException as error:
            self.write_error = type(error).__name__
        finally:
            try:
                self.stream.close()
            except BaseException as error:
                self.write_error = type(error).__name__
        return {"path": self.path.name, "bytes_returned_by_pipe_reads": self.returned,
                "bytes_retained": self.retained, "eof_observed": self.eof,
                "truncated": self.truncated, "write_error": self.write_error,
                "complete": self.eof and not self.truncated and self.write_error is None
                            and self.returned == self.retained}


def pump(selector, captures, timeout):
    for key, _ in selector.select(timeout):
        fd, name = key.fd, key.data
        raw = os.read(fd, 65536)
        if raw:
            captures[name].add(raw)
        else:
            captures[name].eof = True
            selector.unregister(fd)
            os.close(fd)


def usage_record(status, usage):
    return {"wait_status": status, "exit_code": os.waitstatus_to_exitcode(status),
            "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
            "cpu_seconds": usage.ru_utime + usage.ru_stime,
            "maxrss_kib": usage.ru_maxrss, "maxrss_scope": "Linux direct-child wait4 ru_maxrss",
            "minor_faults": usage.ru_minflt, "major_faults": usage.ru_majflt,
            "voluntary_context_switches": usage.ru_nvcsw,
            "involuntary_context_switches": usage.ru_nivcsw}


def run_child(python, command, out, result):
    caps = {}
    selector = selectors.DefaultSelector()
    pipes = []
    pid = None
    observed_exit = None
    problem = None
    start = time.monotonic()
    dispatch = result["dispatch"]
    child_report = result["child"]
    try:
        caps["stdout"] = Capture(out / "stdout.raw", STDOUT_CAP)
        caps["stderr"] = Capture(out / "stderr.raw", STDERR_CAP)
        out_r, out_w = os.pipe()
        pipes.extend([out_r, out_w])
        err_r, err_w = os.pipe()
        pipes.extend([err_r, err_w])
        for fd, name in ((out_r, "stdout"), (err_r, "stderr")):
            os.set_blocking(fd, False)
            selector.register(fd, selectors.EVENT_READ, name)
        env = dict(os.environ)
        env.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   GOTO_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1",
                   PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1")
        expected_parent = os.getpid()
        dispatch["fork_attempted"] = 1
        pid = os.fork()
        if pid == 0:
            child_exec(python, command, out, out_w, err_w, [out_r, err_r], env, expected_parent)
            os._exit(125)
        dispatch.update(fork_returned=1, pid=pid, one_child_created=True)
        os.close(out_w)
        os.close(err_w)
        pipes.remove(out_w)
        pipes.remove(err_w)
        deadline = start + WALL
        while True:
            now = time.monotonic()
            if now > deadline:
                raise Rejected("WALL_DEADLINE")
            observed = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            observed_at = time.monotonic()
            require(observed_at <= deadline, "LATE_EXIT_OBSERVATION")
            if observed is not None:
                if observed_exit is None:
                    observed_exit = {"si_code": observed.si_code, "si_status": observed.si_status,
                                     "first_observed_seconds": observed_at - start}
                    child_report["exit_observation"] = observed_exit
                if not selector.get_map():
                    break
            pump(selector, caps, min(0.05, max(0.0, deadline - time.monotonic())))
    except BaseException as error:
        problem = error
        child_report["supervision_error"] = {"type": type(error).__name__, "message": str(error)[:2048]}
    finally:
        # Keep the child unreaped until cleanup: WNOWAIT reserves its PID, so a
        # signal to its original group cannot target a reused PID/group identity.
        cleanup_start = time.monotonic()
        cleanup_deadline = cleanup_start + CLEANUP
        if pid is not None and pid > 0:
            if problem is not None or observed_exit is None or selector.get_map():
                child_report["kill_attempted"] = True
                try:
                    os.killpg(pid, signal.SIGKILL)
                    child_report["kill_group_returned"] = True
                except ProcessLookupError:
                    try:
                        os.kill(pid, signal.SIGKILL)
                        child_report["kill_pid_returned"] = True
                    except ProcessLookupError:
                        child_report["kill_target_already_gone"] = True
                except BaseException as error:
                    child_report["kill_error"] = type(error).__name__
            reaped = False
            while time.monotonic() < cleanup_deadline:
                try:
                    if not reaped:
                        got, status, usage = os.wait4(pid, os.WNOHANG)
                        if got == pid:
                            reaped = True
                            child_report["terminal"] = usage_record(status, usage)
                            child_report["whole_child_cost_available"] = True
                            child_report["wait4_observed_seconds"] = time.monotonic() - start
                            child_report["wait4_late_for_success"] = child_report["wait4_observed_seconds"] > WALL
                except BaseException as error:
                    child_report.setdefault("cleanup_errors", []).append(
                        {"phase": "wait4", "type": type(error).__name__})
                    break
                if not selector.get_map() and reaped:
                    break
                try:
                    pump(selector, caps, min(0.05, max(0.0, cleanup_deadline - time.monotonic())))
                except BaseException as error:
                    child_report.setdefault("cleanup_errors", []).append(
                        {"phase": "drain", "type": type(error).__name__})
                    # A cap/write failure does not grant another cleanup window.
                    for key in list(selector.get_map().values()):
                        try:
                            selector.unregister(key.fd)
                            os.close(key.fd)
                        except OSError:
                            pass
                    if reaped:
                        break
            child_report["reaped"] = reaped
            if not reaped:
                child_report["terminal_state"] = "UNKNOWN"
            else:
                child_report["terminal_state"] = "REAPED"
        elif dispatch["fork_attempted"]:
            # No known handle: never invent 0 child execution or complete cost.
            child_report["terminal_state"] = "UNKNOWN_NO_CHILD_HANDLE"
        else:
            child_report["terminal_state"] = "NOT_DISPATCHED"
        for key in list(selector.get_map().values()):
            try:
                selector.unregister(key.fd)
                os.close(key.fd)
            except OSError:
                pass
        selector.close()
        # Registered read ends may already be closed. Remaining parent write
        # ends are still ours only if fork/registration failed.
        for fd in pipes:
            try:
                os.close(fd)
            except OSError:
                pass
        result["streams"] = {name: cap.finish() for name, cap in caps.items()}
        child_report["observed_wall_seconds_through_cleanup"] = time.monotonic() - start
        child_report["cleanup_seconds"] = time.monotonic() - cleanup_start
    return problem


def inventory(directory):
    result, total, seen = [], 0, 0
    todo = [directory]
    while todo:
        parent = todo.pop()
        for entry in sorted(os.scandir(parent), key=lambda e: e.name):
            seen += 1
            require(seen <= MAX_OUTPUT_ENTRIES, "OUTPUT_ENTRY_CAP")
            path = Path(entry.path)
            relative = path.relative_to(directory).as_posix()
            st = entry.stat(follow_symlinks=False)
            if stat.S_ISDIR(st.st_mode):
                todo.append(path)
            elif stat.S_ISLNK(st.st_mode):
                target = os.readlink(path)
                require(relative == "link.bin" and Path(target) == directory / "bound.bin",
                        "UNEXPECTED_OUTPUT_SYMLINK")
                result.append({"path": relative, "type": "synthetic_symlink", "target": target})
            elif stat.S_ISREG(st.st_mode):
                require(st.st_size <= OUTPUT_FILE_CAP, "OUTPUT_FILE_CAP")
                total += st.st_size
                require(total <= OUTPUT_TOTAL_CAP, "OUTPUT_TOTAL_CAP")
                raw = bounded_output_read(path, st.st_size)
                require(len(raw) == st.st_size, "OUTPUT_CHANGED")
                result.append({"path": relative, "type": "file", "bytes": len(raw), "sha256": sha(raw)})
            else:
                raise Rejected("OUTPUT_TYPE")
    return {"complete": True, "entries_seen": seen, "file_bytes": total, "members": result}


def bounded_output_read(path, limit):
    p = exact_path(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "OUTPUT_TYPE_OR_SIZE")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        require(identity(before) == identity(after) and len(raw) == before.st_size,
                "OUTPUT_CHANGED")
    require(len(raw) <= limit, "OUTPUT_READ_CAP")
    return raw


def environment_snapshot(profile):
    expected = profile["software"]
    require(sys.implementation.name == "cpython" and platform.python_version() == expected["python"]
            and platform.machine() == expected["machine"] and sys.byteorder == "little",
            "OWNER_EXACT_ENVIRONMENT")
    observed = {name: metadata.version(name) for name in sorted(expected["packages"])}
    require(observed == expected["packages"], "OWNER_EXACT_PACKAGES")
    return {"python": platform.python_version(), "python_full": sys.version,
            "implementation": sys.implementation.name, "machine": platform.machine(),
            "byteorder": sys.byteorder, "packages": observed,
            "scope": "stdlib distribution metadata only; full wheel files belong to the separately pinned supply receipt"}


def validate_controls(raw, result, source_before, profile):
    value = decode(raw)
    require(type(value) is dict and value.get("schema") == "hepta.pythia-field.boundary-controls.v1"
            and value.get("status") == "completed", "CONTROL_STATUS")
    groups = value.get("groups")
    require(type(groups) is list and len(groups) == 8
            and [g.get("name") for g in groups] == list(GROUPS)
            and all(g.get("passed") is True for g in groups), "EIGHT_GROUPS")
    zeros = ("pretrained_model_loads", "actual_gate_queries", "real_checkpoint_reads",
             "tokenization_calls", "training_calls")
    require(all(type(value.get(k)) is int and value[k] == 0 for k in zeros), "FORBIDDEN_WORK")
    require(type(value.get("synthetic_body_invocations")) is int
            and value["synthetic_body_invocations"] == 4
            and type(value.get("session_stub_forwards")) is int
            and value["session_stub_forwards"] == 1, "FIXED_SYNTHETIC_COUNTS")
    package = {}
    prefix = "prepared/workers/weight/"
    for path, record in source_before.items():
        if path.startswith(prefix) and path.endswith(".py"):
            package[path[len(prefix):]] = record["sha256"]
    require(len(package) == 18 and sha(json.dumps(package, sort_keys=True,
            separators=(",", ":")).encode()) == PACKAGE_SHA, "OWNER_PACKAGE_MAP")
    require(value.get("source_before") == value.get("source_after") == package
            and value.get("control_source_before") == value.get("control_source_after") == CONTROL_SHA,
            "CONTROL_SOURCE_PREPOST")
    environment = {k: profile["software"][k] for k in ("python", "machine", "packages")}
    require(value.get("environment") == environment, "CONTROL_ENVIRONMENT")
    require(value.get("runtime", {}).get("torch") == environment["packages"]["torch"]
            and value["runtime"].get("threads") == 1
            and value["runtime"].get("fixture_scope") == "TEST_ONLY", "CONTROL_RUNTIME")
    require(value.get("whole_child_cpu_seconds") is None
            and value.get("whole_child_rss_bytes") is None, "INNER_COST_SCOPE")
    return {"groups": [{"name": g["name"], "passed": g["passed"]} for g in groups],
            "synthetic_body_invocations": 4, "session_stub_forwards": 1,
            "pretrained_model_loads": 0, "actual_gate_queries": 0,
            "tokenization_calls": 0, "real_checkpoint_reads": 0, "training_calls": 0,
            "environment": environment, "inner_cpu_cutoff_seconds": value["cpu_seconds_before_serialization"],
            "inner_wall_cutoff_seconds": value["elapsed_seconds_before_serialization"],
            "group_results_not_recomputed_by_owner": True}


def main(args):
    started, cpu_started = time.monotonic(), time.process_time()
    result = {
        "schema": "hepta.pythia-field.controls-owner.v1", "status": "entered",
        "source_tree": "7f89ba18868823880b93212753cb3ba079bcba95",
        "dispatch": {"fork_attempted": 0, "fork_returned": 0, "pid": None,
                     "one_child_created": False},
        "child": {"terminal": None, "terminal_state": "NOT_DISPATCHED", "reaped": False,
                  "whole_child_cost_available": False, "kill_attempted": False},
        "streams": {}, "io": fresh_io(), "errors": [],
        "no_model_scope": {"actual_checkpoint_reads": 0, "pretrained_model_loads": 0,
                          "actual_gate_queries": 0, "H_calls": 0, "ref_changes": 0,
                          "note": "Exactly the frozen synthetic body and InterfaceDouble controls are permitted."},
        "resources": {"one_child": 1, "CPU_soft_seconds": 30, "CPU_hard_seconds": 35,
                      "AS_bytes": 8 << 30, "one_CPU": True, "nice_minimum": 15,
                      "child_alarm_seconds": 60, "wall_seconds": WALL,
                      "shared_cleanup_deadline_seconds": CLEANUP,
                      "stdout_cap_bytes": STDOUT_CAP, "stderr_cap_bytes": STDERR_CAP,
                      "child_output_total_post_admission_bytes": OUTPUT_TOTAL_CAP,
                      "child_output_entry_cap": MAX_OUTPUT_ENTRIES},
        "owner_runtime": {"python": sys.version, "implementation": sys.implementation.name,
                          "platform": sys.platform, "pid": os.getpid()},
        "inventory": {"complete": False},
    }
    root = python = out = owner_path = profile = None
    own_size = None
    before = None
    primary = None
    try:
        require(sys.platform == "linux" and hasattr(os, "fork") and hasattr(os, "wait4")
                and hasattr(os, "waitid") and hasattr(os, "WNOWAIT"), "LINUX_OWNER_REQUIRED")
        root = exact_path(args.source_root)
        python = exact_path(args.python)
        require(Path(sys.executable).resolve(strict=True) == python, "OWNER_CHILD_SAME_INTERPRETER")
        owner_path = exact_path(Path(__file__).resolve())
        target = Path(args.out)
        require(target.is_absolute() and target.resolve(strict=False) == target
                and target.parent.resolve(strict=True) == target.parent, "OUTPUT_PARENT")
        require(not target.exists() and not target.is_symlink()
                and target != root and root not in target.parents and target not in root.parents,
                "CREATE_ONLY_SEPARATE_OUTPUT")
        target.mkdir(mode=0o700)
        out = target
        result["paths"] = {"source_root": str(root), "output": str(out),
                           "python": str(python), "owner": str(owner_path)}
        own_size = owner_path.stat().st_size
        require(0 < own_size <= 65536, "OWNER_SOURCE_CAP")
        _, result["owner_source_before"] = fixed_read(owner_path, own_size, args.owner_sha256, result["io"])
        _, result["executable_before"] = fixed_read(python, args.python_bytes, args.python_sha256, result["io"])
        before = source_snapshot(root, result["io"])
        result["source_before"] = before
        profile_raw, _ = fixed_read(root / "prepared/workers/weight/weight_runtime/PYTHIA_FIELD_PROFILE_V1.json",
                                   21824, "a4bab45de3e252b5e841002dfd3f9500f54d3f07b1154e85a96dfb04427b65df",
                                   result["io"])
        profile = decode(profile_raw)
        result["environment_before"] = environment_snapshot(profile)
        command = [str(python), "-I", "-B", str(root / "controls/test_pythia_field_boundaries.py"),
                   "--worker-root", str(root / "prepared/workers/weight"), "--out", str(out / "controls")]
        result["command"] = command
        result["status"] = "dispatching"
        problem = run_child(str(python), command, out, result)
        if problem is not None:
            raise problem
        require(result["child"]["reaped"] and result["child"]["terminal"]["exit_code"] == 0
                and result["child"].get("wait4_late_for_success") is False
                and not result["child"].get("cleanup_errors")
                and not result["child"].get("kill_attempted"), "CHILD_TERMINAL_OR_LATE")
        require(set(result["streams"]) == {"stdout", "stderr"}
                and all(v["complete"] for v in result["streams"].values()), "INCOMPLETE_STREAMS")
        stdout = bounded_output_read(out / "stdout.raw", STDOUT_CAP)
        stderr = bounded_output_read(out / "stderr.raw", STDERR_CAP)
        control_raw = bounded_output_read(out / "controls/CONTROLS.json", STDOUT_CAP)
        require(stdout == control_raw, "STDOUT_CONTROL_FILE_DIFFERENCE")
        result["validated_control_summary"] = validate_controls(stdout, result, before, profile)
        result["control_json"] = {"path": "controls/CONTROLS.json", "bytes": len(control_raw),
                                  "sha256": sha(control_raw)}
        result["streams"]["stdout"]["identity"] = {"bytes": len(stdout), "sha256": sha(stdout)}
        result["streams"]["stderr"]["identity"] = {"bytes": len(stderr), "sha256": sha(stderr)}
        result["status"] = "candidate_success_pending_postchecks"
    except BaseException as error:
        primary = error
        result["status"] = "failed"
        result["errors"].append({"phase": "main", "type": type(error).__name__, "message": str(error)[:2048]})
    finally:
        # This same owner performs post-read checks, never another control call.
        for name, path, pin in (
                ("owner_source_after", owner_path, (own_size, args.owner_sha256)
                    if owner_path is not None and own_size is not None else None),
                ("executable_after", python, (args.python_bytes, args.python_sha256)
                    if python is not None else None)):
            if pin is not None:
                try:
                    _, result[name] = fixed_read(path, *pin, result["io"])
                    require(result[name] == result[name.replace("_after", "_before")], "PREPOST_IDENTITY")
                except BaseException as error:
                    result["errors"].append({"phase": name, "type": type(error).__name__, "message": str(error)[:1024]})
        if profile is not None:
            try:
                result["environment_after"] = environment_snapshot(profile)
                require(result["environment_after"] == result["environment_before"], "ENVIRONMENT_PREPOST_CHANGED")
            except BaseException as error:
                result["errors"].append({"phase": "environment_after", "type": type(error).__name__,
                                         "message": str(error)[:1024]})
        if before is not None:
            try:
                result["source_after"] = source_snapshot(root, result["io"])
                require(result["source_after"] == before, "SOURCE_PREPOST_CHANGED")
            except BaseException as error:
                result["errors"].append({"phase": "source_after", "type": type(error).__name__,
                                         "message": str(error)[:1024]})
        if out is not None:
            for name in ("stdout", "stderr"):
                path = out / (name + ".raw")
                if path.is_file():
                    try:
                        raw = bounded_output_read(path, STDOUT_CAP if name == "stdout" else STDERR_CAP)
                        result["streams"].setdefault(name, {})["identity"] = {"bytes": len(raw), "sha256": sha(raw)}
                    except BaseException as error:
                        result["errors"].append({"phase": name + "_retention", "type": type(error).__name__})
            controls = out / "controls"
            if controls.is_dir():
                try:
                    result["inventory"] = inventory(controls)
                except BaseException as error:
                    result["inventory"] = {"complete": False, "error": type(error).__name__,
                                           "message": str(error)[:1024]}
                    result["errors"].append({"phase": "inventory", "type": type(error).__name__})
        result["source_prepost_complete"] = (before is not None and result.get("source_after") == before)
        if (result["status"] == "candidate_success_pending_postchecks" and not result["errors"]
                and result["inventory"]["complete"] and result["source_prepost_complete"]):
            result["status"] = "completed"
        else:
            result["status"] = "failed"
        result["owner_cpu_seconds_before_serialization"] = time.process_time() - cpu_started
        result["owner_wall_seconds_before_serialization"] = time.monotonic() - started
        result["owner_cost_scope"] = "Parent CPU only; excludes final serialization/fsync/exit. Child wait4 is separate."
        result["no_retry"] = True
        raw = encoded(result)
        if len(raw) > 131072:
            # Do not silently truncate the authoritative record.
            raise Rejected("OWNER_RESULT_CAP")
        report_pin = retain(out / "OWNER_RESULT_V1.json", raw) if out is not None else None
        summary = {"status": result["status"], "report": report_pin,
                   "output": str(out) if out is not None else None,
                   "dispatch": result["dispatch"], "child": result["child"],
                   "streams": result["streams"],
                   "errors": result["errors"], "source_prepost_complete": result["source_prepost_complete"],
                   "synthetic_scope_only": True}
        summary_raw = encoded(summary)
        require(len(summary_raw) <= 16384, "OWNER_STDOUT_CAP")
        sys.stdout.buffer.write(summary_raw)
        sys.stdout.buffer.flush()
    return 0 if result["status"] == "completed" and primary is None else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--python-bytes", type=int, required=True)
    parser.add_argument("--python-sha256", required=True)
    parser.add_argument("--owner-sha256", required=True)
    raise SystemExit(main(parser.parse_args()))
