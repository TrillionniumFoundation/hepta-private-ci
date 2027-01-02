"""Bounded real commands and immutable inputs for complete Timestamp calendar construction equivalence."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time

if sys.flags.optimize:
    raise RuntimeError("HIA qualification requires Python assertions; run without -O or PYTHONOPTIMIZE")

ROOT = Path(__file__).resolve().parents[2]


def identity(path):
    path = Path(path)
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    assert (before.st_dev, before.st_ino, before.st_mode, before.st_nlink,
            before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (
        after.st_dev, after.st_ino, after.st_mode, after.st_nlink,
        after.st_size, after.st_mtime_ns, after.st_ctime_ns), path
    assert stat.S_ISREG(after.st_mode)
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    old = report.setdefault("inputs", {}).setdefault(str(path), row["sha256"])
    assert old == row["sha256"], path
    return row


def recheck(report):
    failures = []
    for path, digest in report.get("inputs", {}).items():
        try:
            assert identity(Path(path))["sha256"] == digest
        except BaseException as error:
            failures.append(dict(path=path, error=f"{type(error).__name__}: {error}"))
    report["input_recheck_failures"] = failures
    assert not failures, failures
    return True


def command(argv, directory, label, report, environment, *, timeout, stdin=None, cwd=None):
    """Own this one process group; command deadlines never grow on failure."""
    assert timeout in (30, 60, 300, 1800)
    directory = Path(directory)
    stdout, stderr = (directory / f"{label}.{stream}" for stream in ("stdout", "stderr"))
    row = dict(label=label, argv=list(map(str, argv)), timeout_seconds=timeout,
               cleanup_seconds=3, returncode=None, timed_out=False)
    report.setdefault("commands", []).append(row)
    started = time.monotonic()
    process = None
    libc = ctypes.CDLL(None, use_errno=True)
    assert libc.prctl(36, 1, 0, 0, 0) == 0, "Linux child-subreaper ownership is required"
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            process = subprocess.Popen(list(map(str, argv)), cwd=cwd or ROOT / "codex-rs",
                                       env=environment, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                       stdout=out, stderr=err, start_new_session=True)
            row["pid"] = process.pid
            try:
                process.communicate(stdin, timeout=timeout)
                row["returncode"] = process.returncode
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
    finally:
        if process is not None:
            cleanup = time.monotonic()
            signalled = []
            reaped = []
            def present():
                try:
                    os.killpg(process.pid, 0)
                    return True
                except ProcessLookupError:
                    return False
            row["group_alive_after_command"] = present()
            while present() and time.monotonic() - cleanup < 3:
                wanted = signal.SIGKILL if time.monotonic() - cleanup >= 1.5 else signal.SIGTERM
                if int(wanted) not in signalled:
                    try:
                        os.killpg(process.pid, wanted)
                        signalled.append(int(wanted))
                    except ProcessLookupError:
                        pass
                process.poll()
                while True:
                    try:
                        child, status = os.waitpid(-process.pid, os.WNOHANG)
                    except ChildProcessError:
                        break
                    if not child:
                        break
                    reaped.append([child, status])
                time.sleep(0.005)
            process.poll()
            row.update(cleanup_elapsed_seconds=time.monotonic() - cleanup,
                       termination_signals=signalled, reaped_group_children=reaped,
                       process_group_gone=not present(),
                       returncode_after_cleanup=process.returncode)
        row["elapsed_seconds"] = time.monotonic() - started
        for name, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                row[name] = identity(path)
    assert process is not None and row["process_group_gone"], row
    assert not row["timed_out"] and row["returncode"] == 0, row
    assert not row["group_alive_after_command"], "returned command left owned descendants"
    return stdout


def json_file(path):
    return json.loads(Path(path).read_bytes())
