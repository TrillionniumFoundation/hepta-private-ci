"""Bounded Linux child commands with original stdout and wait4 observations."""
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import sys
import time
import traceback

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def failure(error):
    raw = "".join(traceback.format_exception(type(error),error,error.__traceback__)).encode()
    return {"error_type":type(error).__name__,"error":str(error)[:2000],
            "traceback_utf8_bytes":len(raw),"traceback_sha256":hashlib.sha256(raw).hexdigest(),
            "traceback_prefix":raw[:16384].decode("utf-8",errors="replace"),
            "traceback_complete":len(raw)<=16384}

def save_json(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())

class CommandOwner:
    def __init__(self, directory, environment, deadline):
        require(sys.platform == "linux", "actual Linux wait4 owner required")
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700)
        self.environment = dict(environment)
        self.deadline = deadline
        self.records = []

    def run(self, name, args, cwd, timeout=60, accepted=(0,), input_path=None):
        require(re.fullmatch(r"[a-z][a-z0-9-]{0,48}", name) is not None, "command label")
        require(0 < timeout <= 2100 and time.monotonic() < self.deadline, "command budget")
        prefix = f"{len(self.records):03d}-{name}"
        record = {"name": name, "argv": args, "cwd": str(cwd), "state": "INTENT",
                  "returncode": None, "wait4": "UNKNOWN", "scope": "child and descendants actually reaped by it"}
        save_json(self.directory / (prefix + ".intent.json"), record)
        self.records.append(record)
        started = time.monotonic_ns()
        until = min(self.deadline, time.monotonic() + timeout)
        process = None
        stdin = None
        usage = None
        leader_exit_seen = False
        leader_reaped = False
        group_cleanup_allowed = True
        selector = selectors.DefaultSelector()
        captured = bytearray()
        limit = 4 * 1024**2
        try:
            stdin = Path(input_path).open("rb") if input_path is not None else subprocess.DEVNULL
            process = subprocess.Popen(args, cwd=cwd, env=self.environment, stdin=stdin,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
            record.update(state="STARTED", pid=process.pid)
            save_json(self.directory / (prefix + ".started.json"), record)
            selector.register(process.stdout, selectors.EVENT_READ)
            with (self.directory / (prefix + ".log")).open("xb") as log:
                while True:
                    for key, _ in selector.select(0.05):
                        block = os.read(key.fileobj.fileno(), min(65536, limit + 1 - len(captured)))
                        if not block:
                            selector.unregister(key.fileobj)
                            key.fileobj.close()
                            continue
                        log.write(block)
                        log.flush()
                        captured.extend(block)
                        require(len(captured) <= limit, "command output bound")
                    if not leader_exit_seen:
                        observed = os.waitid(os.P_PID,process.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
                        if observed is not None:
                            require(observed.si_pid==process.pid,"exact owned leader observation")
                            leader_exit_seen = True
                            record["waitid_exit"] = {"pid":observed.si_pid,"code":observed.si_code,
                                                     "status":observed.si_status,"reaped":False}
                    if leader_exit_seen and not selector.get_map():
                        # Clear signal permission before a signal handler can interrupt the final reap.
                        group_cleanup_allowed = False
                        _, status, usage = os.wait4(process.pid,0)
                        process.returncode = os.waitstatus_to_exitcode(status)
                        leader_reaped = True
                        break
                    require(time.monotonic() < until, "owned child command deadline")
            require(time.monotonic() < until,"completed child exceeded its own command deadline")
            record["state"] = "EXITED"
        except BaseException as error:
            record.update(state="FAILED_OR_UNKNOWN", **failure(error))
            raise
        finally:
            # An unreaped leader retains its PID while a group-cleanup decision is still possible.
            if process is not None and not leader_reaped:
                if group_cleanup_allowed:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                        record["owned_group_killed"] = True
                    except ProcessLookupError:
                        record["owned_group_absent"] = True
                    except BaseException as error:
                        record["group_cleanup_error"] = failure(error)
                if "group_cleanup_error" not in record:
                    try:
                        _, status, usage = os.wait4(process.pid, 0)
                        process.returncode = os.waitstatus_to_exitcode(status)
                        leader_reaped = True
                    except BaseException as error:
                        record["cleanup_error"] = failure(error)
            for key in list(selector.get_map().values()):
                key.fileobj.close()
            selector.close()
            if hasattr(stdin, "close"):
                stdin.close()
            if usage is not None:
                record["wait4"] = {"user_seconds_repr": repr(usage.ru_utime),
                                  "system_seconds_repr": repr(usage.ru_stime),
                                  "maxrss_kib": usage.ru_maxrss,
                                  "cpu_user_ns": round(usage.ru_utime * 1000000) * 1000,
                                  "cpu_system_ns": round(usage.ru_stime * 1000000) * 1000,
                                  "resolution": "Linux timeval microseconds; original Python float repr retained"}
            record.update(returncode=process.returncode if process is not None else None,
                          leader_reaped=leader_reaped,leader_exit_observed_without_reaping=leader_exit_seen,
                          group_signal_permission_cleared=not group_cleanup_allowed,
                          wall_ns=time.monotonic_ns()-started, stdout_bytes=len(captured),
                          stdout_sha256=hashlib.sha256(captured).hexdigest(),
                          docker_daemon_or_container_cpu_included=False)
            save_json(self.directory / (prefix + ".receipt.json"), record)
        require(record["returncode"] in accepted, "actual command failed: " + name)
        return bytes(captured)
