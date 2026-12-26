"""Original bounded command owner with Linux subreaper/group-reap completion."""
from hashlib import sha256
from pathlib import Path
import errno
import ctypes
import sys
import threading
import os
import selectors
import signal
import subprocess
import time

from byte_inputs import check_time, require, write_json, write_new

DISK_INTERVAL_NS = 10_000_000_000

SUBREAPER_GRACE_SECONDS = 5.0
SUBREAPER_POLL_SECONDS = 0.01
SUBREAPER_WAIT_CAP = 1024
SUBREAPER_REAP_CAP = 128
_SUBREAPER_LOCK = threading.Lock()


class _LinuxSubreaper:
    """One serialized owner; wait only its session leader's original PGID."""
    def __init__(self):
        self.libc = self.prctl = None
        self.locked = self.enabled = False
        self.record = {"schema": "hepta.owner.linux-subreaper.v1",
            "owner_pid": os.getpid(), "prior_flag": None, "restored_flag": None,
            "enabled_before_spawn": False, "restored": False, "prctl": [],
            "waitpid_scope": "negative_original_Popen_pid_after_direct_wait",
            "scope_excludes_processes_that_leave_original_process_group": True,
            "grace_seconds": SUBREAPER_GRACE_SECONDS,
            "poll_seconds": SUBREAPER_POLL_SECONDS,
            "wait_calls_per_phase_cap": SUBREAPER_WAIT_CAP,
            "reaped_per_phase_cap": SUBREAPER_REAP_CAP, "phases": {}}

    def _call(self, option, value):
        require(len(self.record["prctl"]) < 8, "subreaper_prctl_call_cap")
        row = {"option": option, "returned": None, "errno": None}
        self.record["prctl"].append(row)
        ctypes.set_errno(0)
        result = self.prctl(option, value, 0, 0, 0)
        row["returned"], row["errno"] = result, ctypes.get_errno()
        if result != 0:
            raise OSError(row["errno"], "owned_subreaper_prctl")
        return row

    def _get(self):
        value = ctypes.c_int(-1)
        row = self._call(37, ctypes.addressof(value))  # PR_GET_CHILD_SUBREAPER
        row["observed_flag"] = value.value
        require(value.value in (0, 1), "subreaper_boolean_flag")
        return value.value

    def enter(self, deadline):
        check_time(deadline)
        require(sys.platform == "linux" and
                ctypes.sizeof(ctypes.c_ulong) == ctypes.sizeof(ctypes.c_void_p),
                "linux_subreaper_abi")
        require(threading.current_thread() is threading.main_thread() and
                threading.active_count() == 1 and
                signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
                "single_thread_owner_default_SIGCHLD")
        require(_SUBREAPER_LOCK.acquire(blocking=False), "one_subreaper_owner_at_a_time")
        self.locked = True
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.prctl = self.libc.prctl
        self.prctl.restype = ctypes.c_int
        self.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
        self.record["prior_flag"] = self._get()
        if self.record["prior_flag"] == 0:
            self._call(36, 1)  # PR_SET_CHILD_SUBREAPER
        require(self._get() == 1, "subreaper_enabled_before_Popen")
        self.enabled = self.record["enabled_before_spawn"] = True

    def settle(self, pid, limit, phase, pulse=None):
        require(self.enabled and type(pid) is int and pid > 1 and
                pid != os.getpgrp() and phase in ("natural", "cleanup") and
                phase not in self.record["phases"], "owned_group_wait_scope")
        row = {"started_ns": time.monotonic_ns(), "finished_ns": None,
            "deadline": limit, "wait_calls": 0, "group_probes": 0,
            "ECHILD_observations": 0, "zero_returns": 0, "sleep_calls": 0,
            "reaped": [], "complete": False, "deadline_reached": False, "first_error": None}
        self.record["phases"][phase] = row
        try:
            # One final nonblocking round remains possible after pipe cleanup used the grace.
            while True:
                require(row["wait_calls"] < SUBREAPER_WAIT_CAP and
                        len(row["reaped"]) < SUBREAPER_REAP_CAP,
                        "bounded_owned_group_wait")
                if pulse is not None:
                    pulse()
                row["wait_calls"] += 1
                try:
                    child_pid, status = os.waitpid(-pid, os.WNOHANG)
                except ChildProcessError:
                    child_pid = 0
                    row["ECHILD_observations"] += 1
                else:
                    if child_pid:
                        item = {"pid": child_pid, "raw_wait_status": status,
                            "exited": os.WIFEXITED(status), "signaled": os.WIFSIGNALED(status)}
                        row["reaped"].append(item)
                        require(child_pid != pid and (item["exited"] or item["signaled"]),
                                "direct_child_already_waited_and_terminal_descendant")
                        item["exit_code"] = os.waitstatus_to_exitcode(status)
                    else:
                        row["zero_returns"] += 1
                row["group_probes"] += 1
                if group_absent(pid):
                    row["complete"] = True
                    return True
                remaining = limit - time.monotonic()
                if remaining <= 0:
                    row["deadline_reached"] = True
                    return False
                if not child_pid:
                    row["sleep_calls"] += 1
                    time.sleep(min(SUBREAPER_POLL_SECONDS, remaining))
        except BaseException as exc:
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            row["finished_ns"] = time.monotonic_ns()

    def leave(self):
        try:
            previous = self.record["prior_flag"]
            if previous is not None:
                if self._get() != previous:
                    self._call(36, previous)
                self.record["restored_flag"] = self._get()
                require(self.record["restored_flag"] == previous, "subreaper_prior_flag_restored")
            self.record["restored"] = True
        finally:
            if self.locked:
                self.locked = False
                _SUBREAPER_LOCK.release()


def group_absent(pid):
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    return False


def owned_bytes(root):
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        require(not any((Path(directory) / name).is_symlink() for name in dirs), "owned_directory_symlink")
        for name in files:
            path = Path(directory) / name
            try:
                st = path.lstat()
            except FileNotFoundError:
                continue
            require(not path.is_symlink(), "owned_file_symlink")
            total += st.st_size
    return total


def run(command, cwd, env, logroot, name, deadline, stdout_limit,
        stdin=b"", sink=None, disk_root=None, disk_limit=3 * 1024 ** 3,
        stderr_limit=8 * 1024 ** 2, disk_measure=None):
    check_time(deadline)
    logroot = Path(logroot)
    write_json(logroot / (name + ".argv.json"), {"argv": command, "cwd": str(cwd),
        "stdin_bytes": len(stdin), "stdin_sha256": sha256(stdin).hexdigest(),
        "environment_values_not_published": True})
    input_path = logroot / (name + ".stdin.bin")
    write_new(input_path, stdin)
    counts = {"stdout": 0, "stderr": 0}
    kept = dict(counts)
    hashes = {k: sha256() for k in counts}
    eof = {k: False for k in counts}
    limits = {"stdout": stdout_limit, "stderr": stderr_limit}
    logs, outputs = {}, {}
    first = cleanup = None
    child = None
    subreaper = _LinuxSubreaper()
    started = time.monotonic_ns()
    selector = selectors.DefaultSelector()
    last_disk_sample = getattr(disk_measure, "last_completed_ns", None)
    carried_source = getattr(disk_measure, "last_completed_source", None)
    free_check = getattr(disk_measure, "check_free", None)
    free_attempts_before = getattr(disk_measure, "free_attempted", None)
    disk_peak_sampled = 0
    disk_sampling = {"interval_ns": DISK_INTERVAL_NS, "clock": "monotonic_ns",
        "interval_origin": "completion_of_same_meter_full_sample",
        "carried_completed_ns": last_disk_sample, "carried_source": carried_source,
        "attempted": 0, "returned": 0, "accepted": 0, "wall_ns": 0,
        "minimum_start_gap_ns": None, "last": None,
        "skipped_calls_are_not_disk_measurements": True}
    waited = echild = absent = False

    def consume(key, chunk, deliver):
        nonlocal first
        counts[key] += len(chunk)
        hashes[key].update(chunk)
        remaining = limits[key] - kept[key]
        if key == "stdout" and sink is not None:
            if deliver and counts[key] <= limits[key]:
                sink.feed(chunk)
            kept[key] = 0
        else:
            prefix = chunk[:max(0, remaining)]
            logs[key].write(prefix)
            kept[key] += len(prefix)
        require(counts[key] <= limits[key], key + "_byte_limit")

    def drain_once(timeout, deliver):
        for item, _ in selector.select(timeout):
            chunk = os.read(item.fd, 65536)
            key = item.data
            if chunk:
                consume(key, chunk, deliver)
            else:
                eof[key] = True
                selector.unregister(item.fileobj)
                item.fileobj.close()

    try:
        require(free_check is None or callable(free_check), "optional_free_space_check_callable")
        require((last_disk_sample is None and carried_source is None) or
                (type(last_disk_sample) is int and 0 <= last_disk_sample <= time.monotonic_ns() and
                 type(carried_source) is dict and carried_source.get("complete") is True and
                 carried_source.get("completed_ns") == last_disk_sample and
                 carried_source.get("root") == str(disk_root)), "completed_disk_clock_identity")
        for key in counts:
            if key != "stdout" or sink is None:
                logs[key] = (logroot / (name + "." + key + ".bin")).open("xb")
        if free_check is not None:
            free_check(deadline, "owner_before_spawn", force=True)
        subreaper.enter(deadline)
        with input_path.open("rb") as input_stream:
            child = subprocess.Popen(command, cwd=str(cwd), env=env, stdin=input_stream,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        for key, stream in (("stdout", child.stdout), ("stderr", child.stderr)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, key)
        while selector.get_map() or child.poll() is None:
            check_time(deadline)
            if free_check is not None:
                free_check(deadline, "owner_poll")
            now = time.monotonic()
            sample_start = time.monotonic_ns()
            if disk_root is not None and (last_disk_sample is None or
                    sample_start - last_disk_sample >= DISK_INTERVAL_NS):
                gap = None if last_disk_sample is None else sample_start - last_disk_sample
                if gap is not None:
                    prior_gap = disk_sampling["minimum_start_gap_ns"]
                    disk_sampling["minimum_start_gap_ns"] = gap if prior_gap is None else min(gap, prior_gap)
                sample = {"started_ns": sample_start, "finished_ns": None,
                    "deadline": deadline, "bytes": None, "first_error": None}
                disk_sampling["attempted"] += 1
                disk_sampling["last"] = sample
                try:
                    size = owned_bytes(disk_root) if disk_measure is None else disk_measure.sample(
                        disk_root, deadline=deadline, strict=False)
                    disk_sampling["returned"] += 1
                    sample["bytes"] = size
                    disk_peak_sampled = max(disk_peak_sampled, size)
                    require(size <= disk_limit, "owned_disk_sample_limit")
                    disk_sampling["accepted"] += 1
                except BaseException as exc:
                    sample["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
                    raise
                finally:
                    last_disk_sample = time.monotonic_ns()
                    sample["finished_ns"] = last_disk_sample
                    disk_sampling["wall_ns"] += last_disk_sample - sample_start
            now = time.monotonic()
            check_time(deadline)
            drain_once(min(0.1, max(0.0, deadline - now)), True)
        child.wait(timeout=max(0.001, deadline - time.monotonic()))
        waited = True
        require(child.returncode == 0, "child_exit_nonzero")
        require(all(eof.values()), "child_both_eof")
        natural_deadline = min(deadline, time.monotonic() + SUBREAPER_GRACE_SECONDS)
        pulse = None if free_check is None else lambda: free_check(deadline, "owner_group_wait")
        require(subreaper.settle(child.pid, natural_deadline, "natural", pulse),
                "child_group_not_empty")
        if sink is not None:
            sink.finish()
        if free_check is not None:
            free_check(deadline, "owner_after_success", force=True)
        check_time(deadline)
    except BaseException as exc:
        first = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if child is not None:
            try:
                if not group_absent(child.pid):
                    os.killpg(child.pid, signal.SIGKILL)
                close_deadline = time.monotonic() + 5
                while selector.get_map() and time.monotonic() < close_deadline:
                    try:
                        drain_once(min(0.1, max(0.0, close_deadline - time.monotonic())), False)
                    except BaseException as exc:
                        if cleanup is None:
                            cleanup = {"type": type(exc).__name__, "message": str(exc)}
                if not waited:
                    child.wait(timeout=max(0.001, close_deadline - time.monotonic()))
                    waited = True
                try:
                    os.waitpid(child.pid, os.WNOHANG)
                except ChildProcessError:
                    echild = True
                absent = subreaper.settle(child.pid, close_deadline, "cleanup")
                require(absent, "child_group_cleanup_incomplete")
            except BaseException as exc:
                cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        try:
            subreaper.leave()
        except BaseException as exc:
            cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        for item in list(selector.get_map().values()):
            try:
                item.fileobj.close()
            except BaseException as exc:
                cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        try:
            selector.close()
        except BaseException as exc:
            cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        if sink is not None:
            try:
                sink.close()
            except BaseException as exc:
                cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        for key, stream in logs.items():
            try:
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
            except BaseException as exc:
                cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        report = {"schema": "ndu.owner.cargo-build-command.v3", "argv": command,
            "returncode": None if child is None else child.returncode,
            "started": child is not None, "wait_returned": waited, "waitpid_ECHILD": echild,
            "process_group_absent": absent, "eof": eof, "observed_bytes": counts,
            "observed_sha256": {k: v.hexdigest() for k, v in hashes.items()},
            "retained_log_bytes": kept, "stdout_is_materialized_blob_stream": sink is not None,
            "first_error": first, "cleanup_error": cleanup,
            "elapsed_ns_before_receipt": time.monotonic_ns() - started,
            "owned_disk_peak_sampled_bytes": disk_peak_sampled if disk_sampling["returned"] else None,
            "disk_sampling": disk_sampling,
            "free_space_sampling": {"enabled": free_check is not None,
                "meter_attempts_before": free_attempts_before,
                "meter_attempts_after": getattr(disk_measure, "free_attempted", None)},
            "owner_successor": "hepta.native35.linux-subreaper.v1",
            "owner_parent_sha256": "ff34751cdaea344b186b7df44b94710aa2dbce6ac16ee36c59aa3b46b28cfb0d",
            "linux_subreaper": subreaper.record,
            "latest_complete_disk_sample_source": getattr(disk_measure, "last_completed_source", None),
            "disk_measurement": None if disk_measure is None else disk_measure.report(),
            "original_owner_sha256": "205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391",
            "passed": child is not None and child.returncode == 0 and all(eof.values())
                      and waited and echild and absent and first is None and cleanup is None
                      and subreaper.enabled and subreaper.record["restored"]
                      and subreaper.record["phases"].get("natural", {}).get("complete") is True}
        try:
            write_json(logroot / (name + ".receipt.json"), report)
        except BaseException as exc:
            import json
            raise RuntimeError(json.dumps({"first_error": first, "command_report": report,
                "receipt_write_error": {"type": type(exc).__name__, "message": str(exc)}})) from exc
    require(report["passed"], "owned_command_failed:" + name)
    check_time(deadline)
    if sink is None:
        outputs["stdout"] = (logroot / (name + ".stdout.bin")).read_bytes()
    outputs["receipt"] = report
    return outputs
