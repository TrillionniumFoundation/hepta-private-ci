#!/usr/bin/env python3
"""Fixed Actions phase capture, Linux only. No retries or replacement child."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import time
import traceback

MIB = 1 << 20
GIB = 1 << 30

def raw_json(x):
    return (json.dumps(x, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()

def put(p, b):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with p.open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())

def children():
    return [int(s) for s in Path("/proc/self/task", str(os.getpid()),
                                "children").read_text().split()]

def enable():
    if os.name != "posix" or not hasattr(os, "pidfd_open"):
        raise RuntimeError("Linux pidfd is required")
    if children():
        raise RuntimeError("owner did not start empty")
    c = ctypes.CDLL(None, use_errno=True)
    if c.prctl(36, 1, 0, 0, 0):
        raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")

def usage(r):
    return {"user_seconds": r.ru_utime, "system_seconds": r.ru_stime,
            "max_rss_kib": r.ru_maxrss, "minor_faults": r.ru_minflt,
            "major_faults": r.ru_majflt, "in_blocks": r.ru_inblock,
            "out_blocks": r.ru_oublock}

class PhaseFailure(RuntimeError):
    def __init__(self, result):
        super().__init__(result["name"] + ": phase failed")
        self.result = result

def run(name, argv, cwd, env, out, *, wall, cpu, as_bytes=12*GIB,
        fsize=8*GIB, nofile=1024, stream_cap=8*MIB):
    if children():
        raise RuntimeError("unsettled previous phase; no new child")
    root = Path(out, "phases", name)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    r = {"name": name, "argv": list(argv), "cwd": str(cwd),
         "limits": {"wall": wall, "cpu": list(cpu), "as": as_bytes,
                    "fsize": fsize, "nofile": nofile,
                    "each_stream": stream_cap, "cleanup_wall": 10},
         "popen_attempted": False, "popen_returned": False,
         "terminal_unknown": True, "exit_code": None, "wait4": None,
         "errors": [], "cleanup_errors": [], "adopted_wait4": [],
         "owned_empty": False, "accepted": False, "streams": {}}
    put(root/"REQUEST.json", raw_json(r))
    streams = {n: open(root/(n+".raw"), "xb", buffering=0)
               for n in ("stdout", "stderr")}
    counts = {n: {"read_bytes": 0, "saved_bytes": 0, "eof": False,
                  "complete": True, "hash": hashlib.sha256()}
              for n in streams}
    sel = selectors.DefaultSelector()
    proc = None
    pidfd = None
    reaped = False
    begun = time.monotonic()
    deadline = begun + wall

    def child_limits():
        os.umask(0o077)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, cpu)
        resource.setrlimit(resource.RLIMIT_AS, (as_bytes, as_bytes))
        resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
        resource.setrlimit(resource.RLIMIT_NOFILE, (nofile, nofile))

    def pump(delay):
        for key, _ in sel.select(delay):
            n = key.data
            try:
                b = os.read(key.fd, 65536)
            except BlockingIOError:
                continue
            if not b:
                counts[n]["eof"] = True
                sel.unregister(key.fileobj)
                key.fileobj.close()
                continue
            row = counts[n]
            row["read_bytes"] += len(b)
            kept = b[:max(0, stream_cap-row["saved_bytes"])]
            if kept:
                try:
                    wrote = streams[n].write(kept)
                except BaseException:
                    row["complete"] = False
                    raise
                if type(wrote) is not int or not 0 <= wrote <= len(kept):
                    row["complete"] = False
                    raise RuntimeError("invalid stream write count")
                row["saved_bytes"] += wrote
                row["hash"].update(kept[:wrote])
                if wrote != len(kept):
                    row["complete"] = False
                    raise RuntimeError("short stream write")
            if len(kept) != len(b):
                row["complete"] = False
                raise RuntimeError("stream cap reached")

    def kill_group():
        if proc is not None and not reaped:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def reap_leader():
        nonlocal reaped
        pid, status, ru = os.wait4(proc.pid, 0)
        if pid != proc.pid:
            raise RuntimeError("wait4 identity")
        reaped = True
        proc.returncode = os.waitstatus_to_exitcode(status)
        r.update(exit_code=proc.returncode, wait4=usage(ru),
                 terminal_unknown=False)

    try:
        r["popen_attempted"] = True
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                close_fds=True, start_new_session=True,
                                preexec_fn=child_limits)
        r.update(popen_returned=True, pid=proc.pid)
        pidfd = os.pidfd_open(proc.pid)
        for n, pipe in (("stdout", proc.stdout), ("stderr", proc.stderr)):
            os.set_blocking(pipe.fileno(), False)
            sel.register(pipe, selectors.EVENT_READ, n)
        while True:
            pump(0.05)
            if time.monotonic() >= deadline:
                raise TimeoutError("phase wall deadline")
            vfs=os.statvfs(out)
            free=vfs.f_bavail*vfs.f_frsize
            r["minimum_observed_free_bytes"]=min(r.get("minimum_observed_free_bytes",free),free)
            if free < 2*GIB:
                raise RuntimeError("runner free-space floor 2 GiB")
            status = os.waitid(os.P_PID, proc.pid,
                               os.WEXITED | os.WNOHANG | os.WNOWAIT)
            if status is not None:
                r["terminal_observed_wall"] = time.monotonic()-begun
                if time.monotonic() >= deadline:
                    raise TimeoutError("late terminal observation")
                # Original leader is still unreaped, so group identity is held.
                kill_group()
                reap_leader()
                break
    except BaseException as exc:
        r["errors"].append({"type": type(exc).__name__, "message": str(exc),
                            "traceback": traceback.format_exc()})
    finally:
        cleanup_deadline = time.monotonic()+10
        try:
            kill_group()
            while time.monotonic() < cleanup_deadline:
                try:
                    pump(0.02)
                except BaseException as exc:
                    r["cleanup_errors"].append(repr(exc))
                if proc is not None and not reaped:
                    term = os.waitid(os.P_PID, proc.pid,
                                     os.WEXITED | os.WNOHANG | os.WNOWAIT)
                    if term is not None:
                        reap_leader()
                # Only this process's kernel-reported adopted children.
                for pid in children():
                    if proc is not None and pid == proc.pid and not reaped:
                        continue
                    r["errors"].append({"unexpected_adopted_child": pid})
                    fd = os.pidfd_open(pid)
                    try:
                        signal.pidfd_send_signal(fd, signal.SIGKILL)
                    finally:
                        os.close(fd)
                if reaped or proc is None:
                    while True:
                        try:
                            pid, status, ru = os.wait4(-1, os.WNOHANG)
                        except ChildProcessError:
                            break
                        if not pid:
                            break
                        r["adopted_wait4"].append(
                            {"pid": pid, "exit_code": os.waitstatus_to_exitcode(status),
                             "usage": usage(ru)})
                if not children() and not sel.get_map():
                    r["owned_empty"] = True
                    break
            if not r["owned_empty"]:
                r["cleanup_errors"].append("cleanup/EOF not complete by deadline")
        except BaseException as exc:
            r["cleanup_errors"].append(repr(exc))
        for n, f in streams.items():
            try:
                os.fsync(f.fileno())
            except BaseException as exc:
                counts[n]["complete"] = False
                r["cleanup_errors"].append(repr(exc))
            finally:
                try:
                    f.close()
                except BaseException as exc:
                    counts[n]["complete"] = False
                    r["cleanup_errors"].append(repr(exc))
            h = counts[n].pop("hash")
            r["streams"][n] = dict(counts[n], sha256_of_saved_prefix=h.hexdigest())
            try:
                observed_hash = hashlib.sha256()
                observed_bytes = 0
                with (root/(n+".raw")).open("rb") as saved:
                    for b in iter(lambda: saved.read(MIB), b""):
                        observed_hash.update(b)
                        observed_bytes += len(b)
                observed = {"bytes": observed_bytes, "sha256": observed_hash.hexdigest()}
                r["streams"][n]["observed_file_identity"] = observed
                if observed_bytes != counts[n]["saved_bytes"] or observed["sha256"] != h.hexdigest():
                    r["streams"][n]["complete"] = False
                    r["cleanup_errors"].append("saved stream counter/file mismatch")
            except BaseException as exc:
                r["streams"][n]["complete"] = False
                r["streams"][n]["observed_file_identity"] = None
                r["cleanup_errors"].append(repr(exc))
        try:
            sel.close()
        except BaseException as exc:
            r["cleanup_errors"].append(repr(exc))
        if pidfd is not None:
            try:
                os.close(pidfd)
            except BaseException as exc:
                r["cleanup_errors"].append(repr(exc))
        r["wall_including_cleanup"] = time.monotonic()-begun
        r["accepted"] = (
            r["popen_returned"] and not r["terminal_unknown"]
            and r["exit_code"] == 0 and r["owned_empty"]
            and not r["errors"] and not r["cleanup_errors"]
            and all(v["eof"] and v["complete"] for v in r["streams"].values()))
        put(root/"RESULT.json", raw_json(r))
    if not r["accepted"]:
        raise PhaseFailure(r)
    return r
