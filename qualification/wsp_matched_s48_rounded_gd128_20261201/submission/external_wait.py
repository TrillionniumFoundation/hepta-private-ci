"""One external wait4 for the unchanged cooperative 9bc owner.

An owner timeout or uncertain wait is not proof that its separately sessioned
science child has stopped. Such an outcome never permits reading that tree.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import stat
import subprocess
import sys
import time
import traceback

ROOT = Path("/tmp/hepta_matched_s48_gd128_4cbd_v1")
OWNER_SHA = "9bc0f7b69d57c948f9a05f4b87b1303016ec5897c9cfee61a377b69b664ba214"


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_size > limit:
            raise ValueError("EXTERNAL_REGULAR_LIMIT")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        b = os.fstat(fd)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > limit or any(getattr(a, k) != getattr(b, k) for k in keys):
            raise ValueError("EXTERNAL_FILE_CHANGED")
        return raw
    finally:
        os.close(fd)


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    if len(raw) > 262144:
        raise ValueError("EXTERNAL_RECEIPT_LIMIT")
    path = ROOT / "external" / name
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("EXTERNAL_SHORT_WRITE")
        stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return pin(raw)


def observe(request_sha, deadline):
    started = time.monotonic()
    request_path = ROOT / "OWNER_REQUEST.json"
    raw = read(request_path, 65536)
    if hashlib.sha256(raw).hexdigest() != request_sha:
        raise ValueError("EXTERNAL_REQUEST_IDENTITY")
    owner_path = ROOT / "owner_source" / "owned_process.py"
    if hashlib.sha256(read(owner_path, 65536)).hexdigest() != OWNER_SHA:
        raise ValueError("EXTERNAL_OWNER_SOURCE")
    if not isinstance(deadline, float) or not started < deadline <= started + 150:
        raise ValueError("EXTERNAL_REMAINING_WHOLE_DEADLINE")
    out = ROOT / "external"
    out.mkdir(mode=0o700, exist_ok=False)
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    argv = [sys.executable, "-B", str(owner_path), str(request_path), request_sha]
    write("EXECUTION_CLAIM.json", {"schema": "hepta-matched-gd128-external-claim-v1",
          "request_sha256": request_sha, "argv": argv, "unix_time": time.time(),
          "deadline_monotonic": deadline, "no_repeat_on_unknown": True})
    result = {"schema": "hepta-matched-gd128-external-wait4-v1",
              "request_sha256": request_sha, "owner_started": False, "owner_reaped": False,
              "owner_exit_code": None, "waited_owner_and_waited_descendants_cpu_seconds": None,
              "timed_out": False, "complete_writer_cleanup": False,
              "whole_cost_complete": False, "qualified_owner": False,
              "owner_final": None, "errors": [], "streams": {}}
    process, pidfd, waited = None, None, False
    logs = []

    def wait_owner():
        nonlocal waited
        observed, status, usage = os.wait4(process.pid, 0)
        if observed != process.pid:
            raise RuntimeError("EXTERNAL_WAIT4_IDENTITY")
        waited = True
        code = os.waitstatus_to_exitcode(status)
        process.returncode = code
        result.update(owner_reaped=True, owner_exit_code=code, wait_status=status,
            waited_owner_and_waited_descendants_cpu_seconds=usage.ru_utime + usage.ru_stime)

    try:
        logs = [(out / name).open("xb") for name in ("STDOUT.log", "STDERR.log")]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
                   OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        for name in ("PYTHONPATH", "PYTHONSTARTUP", "PYTHONINSPECT"):
            env.pop(name, None)
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=logs[0],
                    stderr=logs[1], close_fds=True, env=env, cwd=ROOT)
        result.update(owner_started=True, owner_pid=process.pid)
        write("LAUNCH_ACK.json", {"request_sha256": request_sha,
                                  "pid": process.pid, "unix_time": time.time()})
        pidfd = os.pidfd_open(process.pid, 0)
        while not select.select([pidfd], [], [], 0.02)[0]:
            if time.monotonic() >= deadline:
                result["timed_out"] = True
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                break
        if select.select([pidfd], [], [], 3)[0]:
            wait_owner()
        else:
            raise TimeoutError("EXTERNAL_OWNER_DEATH_UNKNOWN")
    except BaseException:
        result["errors"].append(traceback.format_exc()[:32768])
        if process is not None and not waited:
            try:
                if pidfd is not None:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                    if select.select([pidfd], [], [], 3)[0]:
                        wait_owner()
                else:
                    # This is our unreaped direct child. Its PID cannot be
                    # reused until wait4 acknowledges it; no foreign-PID kill.
                    os.kill(process.pid, signal.SIGKILL)
                    stop = time.monotonic() + 3
                    while time.monotonic() < stop:
                        got, status, usage = os.wait4(process.pid, os.WNOHANG)
                        if got:
                            if got != process.pid:
                                raise RuntimeError("EXTERNAL_FALLBACK_WAIT_IDENTITY")
                            waited = True
                            code = os.waitstatus_to_exitcode(status)
                            process.returncode = code
                            result.update(owner_reaped=True, owner_exit_code=code,
                                wait_status=status,
                                waited_owner_and_waited_descendants_cpu_seconds=usage.ru_utime + usage.ru_stime)
                            break
                        time.sleep(0.01)
            except BaseException:
                result["errors"].append(traceback.format_exc()[:32768])
    finally:
        for stream in logs:
            try:
                stream.flush(); os.fsync(stream.fileno()); stream.close()
            except BaseException:
                result["errors"].append(traceback.format_exc()[:32768])
        if pidfd is not None:
            try:
                os.close(pidfd)
            except BaseException:
                result["errors"].append(traceback.format_exc()[:32768])
    if waited and not result["timed_out"] and not result["errors"]:
        try:
            final_raw = read(ROOT / "owner" / "OWNED_FINAL.json", 1048576)
            final = json.loads(final_raw)
            request = json.loads(raw)
            if (final["request_sha256"] != request_sha
                    or final["protocol_sha256"] != request["protocol_sha256"]):
                raise ValueError("EXTERNAL_OWNER_RESULT_IDENTITY")
            child = final["process"]
            clean = (child["child_reaped"] is True
                     and child["all_children_absent_echild"] is True
                     and child["cleanup_certain"] is True
                     and child["scientific_cost_complete"] is True
                     and child["unexpected_descendants"] is False)
            result.update(owner_final=pin(final_raw), complete_writer_cleanup=clean,
                          whole_cost_complete=clean,
                          qualified_owner=bool(clean and result["owner_exit_code"] == 0
                              and final["terminal"] == "SUCCEEDED"))
            if clean:
                for name in ("STDOUT.log", "STDERR.log"):
                    result["streams"][name] = pin(read(out / name, 1048576))
        except BaseException:
            result["errors"].append(traceback.format_exc()[:32768])
            result["qualified_owner"] = False
    result.update(wall_seconds=time.monotonic() - started,
                  observer_self_cpu_cumulative_seconds=time.process_time(),
                  wait4_includes_owner_waited_children=True,
                  owner_internal_cpu_is_not_added_again=True,
                  final_receipt_and_provider_tail_not_zero=True)
    write("EXTERNAL_WAIT4.json", result)
    return result
