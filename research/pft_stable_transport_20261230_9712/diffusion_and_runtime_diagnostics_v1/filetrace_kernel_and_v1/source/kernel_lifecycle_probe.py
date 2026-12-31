"""PROPOSAL ONLY: one owned synthetic strace lifecycle, never the normal plan."""
import argparse
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time

STRACE = Path("/usr/bin/strace")
STRACE_PIN = (2370264, "f47342683309e807bca57d6d89b82f94a9b39aa614e9c28c2b67cefbc35eee58")
PYTHON_REAL = Path("/usr/bin/python3.14")
PYTHON_PIN = (7477160, "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
OWNED_PIN = (7137, "4cc13f1fb9c0681320f62eb35418b05a0f68a323e5f410389b99ea2aad0d91e7")
TOY = """import json,os,signal
r,w=os.pipe()
pid=os.fork()
signal.alarm(12)
if pid==0:
    os.close(r)
    os.setsid()
    row={'child_pid':os.getpid(),'child_ppid':os.getppid(),
         'child_sid':os.getsid(0),'child_pgid':os.getpgrp()}
    raw=json.dumps(row,sort_keys=True).encode()+b'\\n'
    if os.write(w,raw)!=len(raw): raise RuntimeError('short toy pipe')
    os.close(w)
    while True: signal.pause()
os.close(w)
raw=os.read(r,513)
os.close(r)
row=json.loads(raw)
row['parent_pid']=os.getpid()
raw=json.dumps(row,sort_keys=True).encode()+b'\\n'
if os.write(1,raw)!=len(raw): raise RuntimeError('short toy stdout')
while True: signal.pause()
"""
STOP = []


def need(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def read_pin(path, size, digest, cap):
    need(not path.is_symlink() and path.is_file(), "regular pin")
    with path.open("rb") as handle:
        raw = handle.read(cap + 1)
    need(len(raw) <= cap and len(raw) == size and sha256(raw).hexdigest() == digest,
         "source or binary pin mismatch")
    return raw


def stop(sig, frame):
    STOP.append(sig)
    signal.signal(sig, signal.SIG_IGN)
    raise TimeoutError("synthetic lifecycle interrupted")


def limits(cpu):
    resource.setrlimit(resource.RLIMIT_CPU, cpu)
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (48, 48))
    available = os.sched_getaffinity(0)
    need(bool(available), "affinity")
    os.sched_setaffinity(0, {min(available)})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)


def identity_metadata(pid):
    need(type(pid) is int and 1 < pid < 2 ** 31, "toy PID domain")
    path = Path("/proc/%d/stat" % pid)
    with path.open("rb") as handle:
        raw = handle.read(4097)
    need(len(raw) <= 4096, "toy stat cap")
    end = raw.rfind(b") ")
    fields = raw[end + 2:].split()
    need(end >= 0 and len(fields) >= 20 and fields[1].isdigit()
         and fields[2].isdigit() and fields[3].isdigit() and fields[19].isdigit(),
         "toy stat structure")
    return {"ppid": int(fields[1]), "pgid": int(fields[2]),
            "sid": int(fields[3]), "starttime": int(fields[19])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owned-source", required=True)
    parser.add_argument("--self-sha256", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out, owned_path = Path(args.out).resolve(), Path(args.owned_source).resolve()
    wall0, cpu0 = time.monotonic(), time.process_time()
    record = {"schema": "pft.colab.filetrace.kernel-lifecycle-proposal.v1",
              "status": "entered", "errors": [], "popen_attempted": 0,
              "popen_handle_returned": 0, "normal_plan_calls": 0, "auth_calls": 0,
              "sdk_provider_imports": 0, "model_calls": 0, "toy_fork_expected": 1,
              "real_strace_attempts": 0, "exitkill_passively_observed": False}
    owner = process = selector = None
    sources = {}
    terminal_known = False
    stdout, stderr = bytearray(), bytearray()
    made_out = False
    try:
        limits((5, 8))
        for sig in (signal.SIGALRM, signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, stop)
        signal.setitimer(signal.ITIMER_REAL, 20.0)
        need(not out.exists(), "create-only output")
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        made_out = True
        own = read_pin(owned_path, *OWNED_PIN, 65536)
        strace_raw = read_pin(STRACE, *STRACE_PIN, 4194304)
        python_raw = read_pin(PYTHON_REAL, *PYTHON_PIN, 16777216)
        self_path = Path(__file__).resolve()
        with self_path.open("rb") as handle:
            self_raw = handle.read(65537)
        need(len(self_raw) <= 65536 and sha256(self_raw).hexdigest() == args.self_sha256,
             "probe source pin")
        need(Path(sys.executable).resolve() == PYTHON_REAL, "fixed actual interpreter")
        sources = {"owned": identity(own), "strace": identity(strace_raw),
                   "python": identity(python_raw), "probe": identity(self_raw)}
        record["source_before"] = sources
        scope = {"__name__": "frozen_owned_lifecycle", "__file__": str(owned_path)}
        exec(compile(own, str(owned_path), "exec"), scope)
        owner = scope["OwnedChildren"]()
        owner.enable()
        need(owner.children() == [], "initial own children empty")
        parent_pid = os.getpid()
        def child_limits():
            limits((5, 7))
            libc = ctypes.CDLL(None, use_errno=True)
            need(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0, "PDEATHSIG")
            need(os.getppid() == parent_pid, "parent alive before exec")
        argv = [str(STRACE), "--follow-forks", "--kill-on-exit", "--quiet",
                "--trace=none", "--signal=none", "--interruptible=1",
                "-o", "/dev/null", "--", sys.executable, "-I", "-B",
                "-X", "pycache_prefix=/dev/null", "-c", TOY]
        record["toy_source"] = identity(TOY.encode())
        record["real_strace_attempts"] = record["popen_attempted"] = 1
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True, preexec_fn=child_limits)
        record["popen_handle_returned"] = 1
        owner.tracer = process.pid
        selector = selectors.DefaultSelector()
        for pipe, label in ((process.stdout, "stdout"), (process.stderr, "stderr")):
            os.set_blocking(pipe.fileno(), False)
            selector.register(pipe, selectors.EVENT_READ, label)
        ready_deadline = min(wall0 + 8.0, time.monotonic() + 5.0)
        while b"\n" not in stdout and time.monotonic() < ready_deadline:
            for key, _ in selector.select(0.05):
                target, cap = (stdout, 512) if key.data == "stdout" else (stderr, 4096)
                data = os.read(key.fd, min(1024, cap + 1 - len(target)))
                if not data:
                    selector.unregister(key.fileobj)
                    continue
                target.extend(data)
                need(len(target) <= cap, "toy stdio cap")
            owner.reap()
            need(owner.tracer_exit() is None, "tracer exited before ready")
        need(stdout.endswith(b"\n") and stdout.count(b"\n") == 1, "one toy ready record")
        row = json.loads(stdout)
        need(type(row) is dict and set(row) ==
             {"parent_pid", "child_pid", "child_ppid", "child_sid", "child_pgid"}
             and all(type(x) is int for x in row.values()), "toy ready schema")
        need(row["parent_pid"] != row["child_pid"] and
             row["child_ppid"] == row["parent_pid"] and
             row["child_sid"] == row["child_pgid"] == row["child_pid"], "toy setsid report")
        parent_meta = identity_metadata(row["parent_pid"])
        child_meta = identity_metadata(row["child_pid"])
        need(parent_meta["ppid"] == process.pid and child_meta["ppid"] == row["parent_pid"]
             and child_meta["sid"] == child_meta["pgid"] == row["child_pid"],
             "own synthetic tree and distinct session")
        record["toy_identity_metadata"] = {"ready": row, "parent": parent_meta, "child": child_meta}
        owner.signal_child(process.pid, signal.SIGKILL)
        record["tracer_only_kill_sent"] = owner.work["signals_sent"] == 1
        passive_deadline = time.monotonic() + 2.0
        while time.monotonic() < passive_deadline:
            if owner.settled():
                terminal_known = True
                break
            time.sleep(0.01)
        record["passive_wait4_records"] = list(owner.rows)
        record["exitkill_passively_observed"] = (
            terminal_known and owner.reaped == {process.pid, row["parent_pid"], row["child_pid"]}
            and len(owner.rows) == 3 and all(x["exit_code"] == -signal.SIGKILL for x in owner.rows)
            and owner.work["signals_sent"] == 1)
        need(record["exitkill_passively_observed"], "EXITKILL not passively confirmed")
        record["status"] = "passed"
    except BaseException as error:
        record["status"] = "failed"
        record["errors"].append({"stage": "body", "type": type(error).__name__,
                                 "message": str(error)[:512]})
    finally:
        record["fallback_cleanup_required"] = not record["exitkill_passively_observed"]
        if owner is not None:
            try:
                owner.cleanup()
                record["owned_cleanup"] = owner.public()
                terminal_known = owner.local_terminal_confirmed
                if process is not None:
                    process.returncode = owner.tracer_exit()
            except BaseException as error:
                terminal_known = False
                record["errors"].append({"stage": "cleanup", "type": type(error).__name__})
        if selector is not None:
            try:
                drain_deadline = time.monotonic() + 1.0
                while selector.get_map() and time.monotonic() < drain_deadline:
                    for key, _ in selector.select(0.02):
                        target, cap = (stdout, 512) if key.data == "stdout" else (stderr, 4096)
                        data = os.read(key.fd, min(1024, cap + 1 - len(target)))
                        if not data:
                            selector.unregister(key.fileobj)
                            continue
                        target.extend(data)
                        need(len(target) <= cap, "final stdio cap")
                record["stdio_eof_complete"] = not bool(selector.get_map())
            except BaseException as error:
                record["stdio_eof_complete"] = False
                record["errors"].append({"stage": "drain", "type": type(error).__name__})
            finally:
                selector.close()
        if process is not None:
            for pipe in (process.stdout, process.stderr):
                if pipe is not None:
                    pipe.close()
        no_handle_unknown = bool(record["popen_attempted"] and process is None)
        record["spawn_without_returned_handle_unknown"] = no_handle_unknown
        record["terminal_unknown"] = no_handle_unknown or not terminal_known
        record["stdio"] = {"stdout": identity(bytes(stdout)), "stderr": identity(bytes(stderr))}
        if sources:
            try:
                final_deadline = min(wall0 + 35.0, time.monotonic() + 5.0)
                after = {}
                for label, path, pin, cap in (
                        ("owned", owned_path, OWNED_PIN, 65536),
                        ("strace", STRACE, STRACE_PIN, 4194304),
                        ("python", PYTHON_REAL, PYTHON_PIN, 16777216),
                        ("probe", Path(__file__).resolve(),
                         (sources["probe"]["bytes"], args.self_sha256), 65536)):
                    need(time.monotonic() < final_deadline, "final identity deadline")
                    after[label] = identity(read_pin(path, *pin, cap))
                record["source_after"] = after
                need(after == sources, "pre/post identity")
            except BaseException as error:
                record["errors"].append({"stage": "final_source", "type": type(error).__name__})
        if (record["errors"] or STOP or record["terminal_unknown"]
                or not record.get("stdio_eof_complete") or not record["exitkill_passively_observed"]):
            record["status"] = "failed"
        record["stop_signals"] = list(STOP)
        record["parent_cpu_seconds"] = time.process_time() - cpu0
        record["parent_wall_seconds"] = time.monotonic() - wall0
        record["parent_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        record["whole_tree_cpu_seconds"] = None
        record["cost_scope"] = ("raw own-child wait4 retained separately, not summed; parent cost "
                                "through cleanup/source reads, before serialization; normal outer cost separate")
        signal.setitimer(signal.ITIMER_REAL, 0)
        raw = (json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        need(len(raw) <= 65536, "receipt cap")
        try:
            need(made_out, "no output directory")
            with (out / "KERNEL_LIFECYCLE_RESULT.private.json").open("xb") as handle:
                handle.write(raw)
        except BaseException as error:
            record["status"] = "failed"
            record["errors"].append({"stage": "receipt_write", "type": type(error).__name__})
            raw = (json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
            need(len(raw) <= 65536, "fallback cap")
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
            return 1
        print(json.dumps({"status": record["status"], "receipt": identity(raw)}, sort_keys=True))
    return 0 if record["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

