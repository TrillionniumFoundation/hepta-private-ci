"""Bounded subprocesses and full-byte custody for the temporal whole-object gate."""
import hashlib
import os
from pathlib import Path
import signal
import stat
import subprocess
import time

LIMITS = {"compile_seconds": 300, "execute_seconds": 60, "cleanup_seconds": 3}


def identity(path):
    path = Path(path)
    before = path.stat(follow_symlinks=False)
    assert stat.S_ISREG(before.st_mode), path
    raw = path.read_bytes()
    after = path.stat(follow_symlinks=False)
    assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
            before.st_ctime_ns) == (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                after.st_ctime_ns), path
    return {"path": str(path), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report.setdefault("inputs", {})[str(path)] = row["sha256"]
    return row


def command(argv, work, label, report, *, compile=False, environment=None):
    timeout = LIMITS["compile_seconds" if compile else "execute_seconds"]
    stdout = work / f"{label}.stdout"
    stderr = work / f"{label}.stderr"
    row = {"argv": list(map(str, argv)), "timeout_seconds": timeout,
           "cleanup_seconds": LIMITS["cleanup_seconds"], "returncode": None,
           "timed_out": False}
    report.setdefault("original_commands", []).append(row)
    started = time.monotonic()
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            process = subprocess.Popen(
                list(map(str, argv)), stdout=out, stderr=err,
                env=environment, start_new_session=True,
            )
            row["pid"] = process.pid
            try:
                row["returncode"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    row["returncode_after_cleanup"] = process.wait(
                        timeout=LIMITS["cleanup_seconds"])
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    row["returncode_after_kill"] = process.wait()
                raise
    finally:
        row["elapsed_seconds"] = time.monotonic() - started
        for name, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                row[name] = identity(path)
    assert row["returncode"] == 0, row
    return stdout


def unchanged(report):
    for name, expected in report.get("inputs", {}).items():
        assert identity(Path(name))["sha256"] == expected, name


def compiler(rustc, work, report):
    rustc = Path(rustc).resolve(strict=True)
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    host = next(line.removeprefix("host: ") for line in version.splitlines()
                if line.startswith("host: "))
    assert host == "x86_64-unknown-linux-gnu", host
    sysroot = Path(command([rustc, "--print", "sysroot"], work,
                           "rustc-sysroot", report).read_text().strip()).resolve(strict=True)
    paths = {rustc, (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in paths)
    report["original_tool_inputs"] = {str(p): track(report, p) for p in sorted(paths)}
    report["rustc_verbose"] = version
    return rustc, host
