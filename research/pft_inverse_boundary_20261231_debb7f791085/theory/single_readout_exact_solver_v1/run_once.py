"""Single bounded exact-readout qualification; reused reviewed owned-child lifecycle."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).parent

def require(ok, message):
    if not ok:
        raise ValueError(message)

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.getuid(), "owned regular single-link file")
        require(before.st_size <= cap, "file byte cap")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "file changed during read")
    require(len(raw) == before.st_size and len(raw) <= cap, "complete file read")
    return raw

def record(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def identity(pid):
    fields = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return int(fields[1]), int(fields[2]), int(fields[3]), int(fields[19])

def validate(out, p, digest, child_pid, parent_pid):
    raw = read_regular(out / "RESULT.json", 131072)
    result = json.loads(raw)
    require(result["status"] == "PASSED" and result["protocol_sha256"] == digest, "result success and protocol")
    require(result["pid"] == child_pid and result["parent_pid"] == parent_pid, "result process identity")
    require(result["source_bookends_match"] and not result["forbidden_modules"], "source and import scope")
    require(result["actual_limits"] == p["limits"] and result["affinity"] == p["affinity"]
            and result["nice"] == 15, "actual resources")
    require(result["counts"] == p["expected_counts"], "exact qualification counts")
    cases = result["cases"]
    require([r["case"] for r in cases] == p["case_ids"]
            and all(r["status"] == "PASSED" for r in cases), "ordered finite cases")
    require(all(result[k] == 0 for k in
                ("native_calls", "LLM_loads", "LLM_forwards", "real_checkpoint_matrix_calls")),
            "zero real-checkpoint/model/native execution")
    ledger = read_regular(out / "CASE_EVENTS.jsonl", 1 << 20)
    require(pin(ledger) == result["ledger_identity"], "ledger identity")
    lines = ledger.splitlines()
    require(len(lines) == 112 and all(len(line) <= 4096 for line in lines), "bounded exact ledger")
    for i, name in enumerate(p["case_ids"]):
        a, b = json.loads(lines[2 * i]), json.loads(lines[2 * i + 1])
        require(a["event"] == "STARTED" and b["event"] == "VALIDATED"
                and a["case"] == b["case"] == name, "case boundary order")
        require(a["counts"]["cases_attempted"] == i + 1
                and b["counts"]["cases_returned"] == i + 1
                and b["counts"]["cases_validated"] == i + 1, "case count chronology")
        require(a["counts"]["events_fsynced"] == 2 * i
                and b["counts"]["events_fsynced"] == 2 * i + 1, "fsync prefix counts")
        require(b["details"] == cases[i]["details"], "ledger/result details join")
    artifact = read_regular(out / "PRIMAL_DUAL_WITNESSES.json", 1 << 20)
    require(pin(artifact) == result["positive_outputs_identity"], "all witness artifact identity")
    decoded = json.loads(artifact)
    require(decoded["schema"] == "pft.synthetic-single-readout-witnesses.v1", "witness artifact schema")
    records = decoded["results"]
    require(len(records) == result["positive_outputs_count"] == 21
            and [r["case"] for r in records] == p["case_ids"][:21], "complete positive-call outputs")
    for item in records:
        require(item["status"] == "VALIDATED", "returned and independently validated are distinct")
        problem_raw = item["problem_utf8"].encode("utf-8")
        witness_raw = item["witness_utf8"].encode("utf-8")
        require(pin(problem_raw) == item["problem_identity"] and pin(witness_raw) == item["witness_identity"],
                "exact input/witness byte identities")
        value = item["validation"]
        require(value["schema"] == "pft.single-readout-exact-validation.v1" and value["accepted"] is True,
                "independent validator returned success")
        require(value["problem_sha256"] == pin(problem_raw)["sha256"]
                and value["witness_sha256"] == pin(witness_raw)["sha256"], "validator input/output binding")
        require(value["branch_used_for_mathematical_acceptance"] is False,
                "optimizer branch is not optimality authority")
    return pin(raw)

def main():
    require(len(sys.argv) == 3 and ROOT.is_absolute() and ROOT.resolve() == ROOT, "absolute root and external protocol arguments")
    protocol_path = Path(sys.argv[1])
    require(protocol_path == ROOT / "protocol.private.json", "fixed protocol location")
    raw = read_regular(protocol_path, 65536)
    require(hashlib.sha256(raw).hexdigest() == sys.argv[2], "external protocol identity")
    p = json.loads(raw)
    require(p["schema"] == "pft.single-readout-exact-qualified-run.v1", "protocol schema")
    plan_raw = read_regular(ROOT / "QUALIFICATION_PLAN.json", 65536)
    require(pin(plan_raw) == p["qualification_plan_identity"], "fixed qualification plan")
    require(p["limits"] == {"CPU": [10, 12], "AS": [134217728, 134217728],
                           "FSIZE": [2097152, 2097152], "NOFILE": [64, 64], "CORE": [0, 0]}, "fixed limits")
    require(p["child_wall_seconds"] == 15 and p["external_wall_seconds"] == 20, "fixed wall bounds")
    require(str(ROOT) == p["task_root"], "frozen task root")
    host = p["host"]
    require(type(host) is dict, "host binding absent; source-only template is not executable")
    exe = Path(sys.executable).resolve(strict=True)
    require(str(exe) == host["resolved_executable"] and pin(exe.read_bytes()) == host["executable_identity"], "fixed Python binary")
    require(platform.python_version() == host["python_version"] and sys.version == host["python_full"], "fixed Python patch build")
    require(platform.machine() == host["machine"] and os.getuid() == host["uid"], "fixed host")
    require(hashlib.sha256(Path("/etc/machine-id").read_bytes()).hexdigest() == host["machine_id_sha256"], "host identity")
    require(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, "no external SIGCHLD reaper")
    require(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_AUDIT"), "no loader injection")
    for name, expected in p["sources"].items():
        require(name == Path(name).name and pin(read_regular(ROOT / name, 65536)) == expected, "source pin " + name)
    disk = os.statvfs(ROOT)
    require(disk.f_bavail * disk.f_frsize >= 16 << 20 and disk.f_favail >= 128, "bounded qualification storage admission")
    cpu = p["affinity"][0]
    require(p["affinity"] == [cpu] and cpu in os.sched_getaffinity(0), "one admitted CPU")
    os.umask(0o077)
    out = ROOT / "actual_attempt1"
    out.mkdir(mode=0o700, exist_ok=False)
    parent = os.getpid()
    def preexec():
        if os.getppid() != parent:
            os._exit(120)
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        if libc.prctl(1, int(signal.SIGKILL), 0, 0, 0) != 0 or os.getppid() != parent:
            os._exit(121)
        resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
        resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {cpu})
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    command = [str(exe), "-I", "-B", str(ROOT / "qualify_exact.py"), str(protocol_path), sys.argv[2], str(out)]
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    terminal = {"schema": "pft.single-readout-exact-qualification-process.v1",
                "status": "TERMINAL_UNCONFIRMED", "protocol_sha256": sys.argv[2]}
    with (out / "STDOUT.txt").open("xb") as stdout, (out / "STDERR.txt").open("xb") as stderr:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 start_new_session=True, preexec_fn=preexec, close_fds=True,
                                 env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"})
        ident = None
        timed_out = False
        try:
            ident = identity(child.pid)
            if ident[:3] != (parent, child.pid, child.pid):
                raise RuntimeError("new child session identity mismatch")
            record(out / "PROCESS_START.private.json", {
                "pid": child.pid, "identity": ident, "command": command,
                "protocol_sha256": sys.argv[2], "affinity": [cpu], "limits": p["limits"],
                "nice": 15, "parent_death_signal": 9, "wall_seconds": 15})
            while True:
                if child.returncode is not None or identity(child.pid) != ident:
                    raise RuntimeError("owned unreaped leader identity changed")
                event = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if event is not None:
                    break
                if time.monotonic() - started >= 15:
                    timed_out = True
                    os.killpg(child.pid, signal.SIGKILL)
                    break
                time.sleep(0.02)
            if child.returncode is not None or identity(child.pid) != ident:
                raise RuntimeError("identity changed before final reap")
            # Retain the authenticated leader until cleanup of its owned group.
            # The frozen stdlib worker creates no subprocesses.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            code = child.wait(timeout=2)
            terminal.update(status="PROCESS_REAPED", exit_code=code, timed_out=timed_out)
        except BaseException as exc:
            terminal["error"] = {"type": type(exc).__name__, "message": str(exc)[:1024]}
            if child.returncode is None:
                try:
                    if ident is None:
                        os.kill(child.pid, signal.SIGKILL)
                        terminal["cleanup_returncode"] = child.wait(timeout=2)
                    elif identity(child.pid) == ident:
                        os.killpg(child.pid, signal.SIGKILL)
                        terminal["cleanup_returncode"] = child.wait(timeout=2)
                except BaseException as cleanup_error:
                    terminal["cleanup_error"] = str(cleanup_error)[:1024]
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    terminal.update(launch_scope_wall_seconds=time.monotonic() - started,
                    os_child_user_cpu_seconds=usage1.ru_utime - usage0.ru_utime,
                    os_child_system_cpu_seconds=usage1.ru_stime - usage0.ru_stime,
                    stdout_bytes=(out / "STDOUT.txt").stat().st_size,
                    stderr_bytes=(out / "STDERR.txt").stat().st_size,
                    source_bookends_match=False, protocol_bookends_match=False,
                    result_artifacts_validated=False)
    try:
        for name, expected in p["sources"].items():
            require(pin(read_regular(ROOT / name, 65536)) == expected, "source bookend " + name)
        terminal["source_bookends_match"] = True
        require(read_regular(protocol_path, 65536) == raw, "protocol bookend")
        require(read_regular(ROOT / "QUALIFICATION_PLAN.json", 65536) == plan_raw, "qualification plan bookend")
        terminal["protocol_bookends_match"] = True
        if terminal.get("exit_code") == 0 and not terminal.get("timed_out", True):
            terminal["result_identity"] = validate(out, p, sys.argv[2], child.pid, parent)
            terminal["result_artifacts_validated"] = True
    except BaseException as exc:
        terminal["validation_error"] = {"type": type(exc).__name__, "message": str(exc)[:1024]}
    terminal["launch_scope_wall_seconds_before_terminal"] = time.monotonic() - started
    try:
        record(out / "PROCESS_STATUS.private.json", terminal)
    except BaseException as exc:
        print(json.dumps({"status": "PROCESS_TERMINAL_IO_FAILED", "error": type(exc).__name__,
                          "protocol_sha256": sys.argv[2], "observed_exit_code": terminal.get("exit_code")}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(terminal, sort_keys=True))
    return 0 if (terminal.get("status") == "PROCESS_REAPED" and terminal.get("exit_code") == 0
                 and not terminal.get("timed_out", True) and terminal["source_bookends_match"]
                 and terminal["protocol_bookends_match"] and terminal["result_artifacts_validated"]) else 1

if __name__ == "__main__":
    raise SystemExit(main())
