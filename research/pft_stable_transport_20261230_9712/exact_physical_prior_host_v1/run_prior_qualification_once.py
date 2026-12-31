#!/usr/bin/env python3
"""Small physical-prior qualification; audited source-dual lifecycle reused."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "qualification_attempt1"

def record(path, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def identity(pid):
    tail = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return (int(tail[1]), int(tail[2]), int(tail[3]), int(tail[19]))

def main():
    protocol_raw = (ROOT / "QUALIFICATION_PROTOCOL.private.json").read_bytes()
    protocol = json.loads(protocol_raw)
    if len(sys.argv) != 2 or hashlib.sha256(protocol_raw).hexdigest() != sys.argv[1]:
        raise ValueError("Externally frozen protocol required")
    for name, pin in protocol["sources"].items():
        raw = (ROOT / name).read_bytes()
        if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise ValueError("source changed before launch: " + name)
    declared = {row["name"]: {"bytes": row["bytes"], "sha256": row["sha256"]} for row in protocol["files"]}
    if declared != protocol["sources"]:
        raise ValueError("Duplicated source rosters differ")
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ValueError("external SIGCHLD reaper disallowed")
    OUT.mkdir(mode=0o700, exist_ok=False)
    parent = os.getpid()
    cpu = min(os.sched_getaffinity(0))
    def preexec():
        if os.getppid() != parent:
            os._exit(120)
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        if libc.prctl(1, int(signal.SIGKILL), 0, 0, 0) != 0 or os.getppid() != parent:
            os._exit(121)
        resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {cpu})
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    command = [sys.executable, "-I", "-B", str(ROOT / "qualify_prior_host.py"),
               "--protocol", str(ROOT / "QUALIFICATION_PROTOCOL.private.json"),
               "--protocol-sha256", sys.argv[1], "--output", str(OUT)]
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    terminal = {"status": "TERMINAL_UNCONFIRMED", "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest()}
    with (OUT / "STDOUT.txt").open("xb") as stdout, (OUT / "STDERR.txt").open("xb") as stderr:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 start_new_session=True, preexec_fn=preexec,
                                 env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
                                      "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                                      "MKL_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
                                      "NUMEXPR_NUM_THREADS": "1"})
        ident = identity(child.pid)
        if ident[:3] != (parent, child.pid, child.pid):
            raise RuntimeError("new child session identity mismatch")
        record(OUT / "PROCESS_START.private.json", {
            "pid": child.pid, "identity": ident, "command": command,
            "protocol_sha256": terminal["protocol_sha256"], "affinity": [cpu],
            "limits": {"cpu": [30, 35], "address_space": 512 << 20,
                       "file_size": 2 << 20, "file_descriptors": 64,
                       "core_dump": 0, "nice": 15, "parent_death_signal": 9,
                       "wall_seconds": 60}})
        timed_out = False
        try:
            while True:
                if child.returncode is not None or identity(child.pid) != ident:
                    raise RuntimeError("owned unreaped leader identity changed")
                event = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if event is not None:
                    break
                if time.monotonic() - started >= 60:
                    timed_out = True
                    os.killpg(child.pid, signal.SIGKILL)
                    break
                time.sleep(0.05)
            if child.returncode is not None or identity(child.pid) != ident:
                raise RuntimeError("identity changed before final reap")
            # Keep the authenticated leader unreaped until any owned descendants
            # have received the cleanup signal. This scalar source spawns none.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            code = child.wait(timeout=5)
            terminal.update({"status": "PROCESS_REAPED", "exit_code": code, "timed_out": timed_out})
        except BaseException as e:
            terminal["error"] = {"type": type(e).__name__, "message": str(e)}
            if child.returncode is None:
                try:
                    if identity(child.pid) == ident:
                        os.killpg(child.pid, signal.SIGKILL)
                        terminal["cleanup_returncode"] = child.wait(timeout=5)
                except BaseException as ce:
                    terminal["cleanup_error"] = str(ce)
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    terminal.update({
        "supervisor_wall_seconds": time.monotonic() - started,
        "os_child_user_cpu_seconds": usage1.ru_utime - usage0.ru_utime,
        "os_child_system_cpu_seconds": usage1.ru_stime - usage0.ru_stime,
        "result_present": (OUT / "RESULT.private.json").is_file(),
        "stdout_bytes": (OUT / "STDOUT.txt").stat().st_size,
        "stderr_bytes": (OUT / "STDERR.txt").stat().st_size,
    })
    terminal["source_bookends_match"] = True
    for name,pin in protocol["sources"].items():
        raw=(ROOT/name).read_bytes()
        if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:
            terminal["source_bookends_match"]=False
    if (OUT/"RESULT.private.json").is_file():
        raw=(OUT/"RESULT.private.json").read_bytes()
        terminal["result_identity"]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    terminal["protocol_bookends_match"] = (ROOT / "QUALIFICATION_PROTOCOL.private.json").read_bytes() == protocol_raw
    record(OUT / "PROCESS_STATUS.private.json", terminal)
    print(json.dumps(terminal, sort_keys=True))
    return 0 if (terminal.get("status") == "PROCESS_REAPED" and terminal.get("exit_code") == 0
                 and not terminal.get("timed_out", True) and terminal["result_present"]
                 and terminal["source_bookends_match"] and terminal["protocol_bookends_match"]) else 1

if __name__ == "__main__":
    raise SystemExit(main())

