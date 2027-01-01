"""Bounded single-execution envelope and complete original-payload archive."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent


def digest(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}


def save(name, value):
    path = ROOT/name
    with path.open("x") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def bound_child():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (400, 405))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024**2, 16*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def main():
    started = time.monotonic()
    protocol = json.loads((ROOT/"PROTOCOL_R1.json").read_text())
    before = {p: digest(ROOT/p) for p in protocol["inputs"]}
    if before != protocol["inputs"]:
        raise ValueError("envelope frozen source/input identity")
    save("ENVELOPE_ATTEMPT_R1.json", {"protocol": digest(ROOT/"PROTOCOL_R1.json"),
         "automatic_retry": False, "start_unix_seconds": time.time(),
         "inputs": before, "source_execution_attempts": 1})
    with (ROOT/"ORIGINAL_STDOUT.txt").open("xb") as out, (ROOT/"ORIGINAL_STDERR.txt").open("xb") as err:
        process = subprocess.Popen([sys.executable, "-I", "-S", "-B", str(ROOT/"run_qualification.py")],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            start_new_session=True, preexec_fn=bound_child,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"})
        timeout = False
        try:
            code = process.wait(timeout=420)
        except subprocess.TimeoutExpired:
            timeout = True
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                code = process.wait(timeout=5)
        out.flush(); os.fsync(out.fileno())
        err.flush(); os.fsync(err.fileno())
    after = {p: digest(ROOT/p) for p in protocol["inputs"]}
    accepted = not timeout and code == 0 and before == after
    result = ROOT/"RESULT_R1.json"
    accepted = accepted and result.is_file() and json.loads(result.read_text()).get("status") == "passed"
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    save("EXECUTION_R1.json", {"schema": "hepta.hazard-prior.original-execution.r1",
         "exit_code": code, "timed_out": timeout, "accepted": accepted,
         "wall_seconds_before_archiving": time.monotonic()-started,
         "all_child_user_cpu_seconds": usage.ru_utime, "all_child_system_cpu_seconds": usage.ru_stime,
         "inputs_before": before, "inputs_after": after,
         "stdout": digest(ROOT/"ORIGINAL_STDOUT.txt"), "stderr": digest(ROOT/"ORIGINAL_STDERR.txt"),
         "automatic_retry": False, "owner_adoption": False})
    files = []
    for path in sorted(ROOT.rglob("*")):
        mode = path.lstat()
        if path.is_dir():
            if stat.S_ISLNK(mode.st_mode):
                raise ValueError("symlinked archive directory")
            continue
        if (not stat.S_ISREG(mode.st_mode) or mode.st_nlink != 1
                or path.name in ("MANIFEST_R1.json", "FULL_ORIGINAL_R1.zip", "ENVELOPE_TERMINAL_R1.json")):
            raise ValueError("unexpected original archive entry")
        files.append((path, str(path.relative_to(ROOT)), digest(path)))
    if len(files) > 3000 or sum(info["bytes"] for _, _, info in files) > 32*1024**2:
        raise ValueError("frozen archive capacity")
    save("MANIFEST_R1.json", {"schema": "hepta.hazard-prior.full-original-manifest.r1",
         "members": [{"path": name, **info} for _, name, info in files],
         "original_child_accepted": accepted})
    with zipfile.ZipFile(ROOT/"FULL_ORIGINAL_R1.zip", "x", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path, name, info in files:
            if digest(path) != info:
                raise ValueError("original file changed during archiving")
            z.write(path, name)
        z.write(ROOT/"MANIFEST_R1.json", "MANIFEST_R1.json")
    with zipfile.ZipFile(ROOT/"FULL_ORIGINAL_R1.zip") as z:
        if z.testzip() is not None:
            raise ValueError("complete original archive CRC")
        for _, name, info in files:
            b = z.read(name)
            if {"bytes": len(b), "sha256": sha256(b).hexdigest()} != info:
                raise ValueError("complete original archive member identity")
    with (ROOT/"FULL_ORIGINAL_R1.zip").open("r+b") as f:
        os.fsync(f.fileno())
    directory = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    terminal = {"accepted": accepted, "scientific_exit_code": code, "timed_out": timeout,
                "wall_seconds": time.monotonic()-started, "archive": digest(ROOT/"FULL_ORIGINAL_R1.zip"),
                "payload_members": len(files), "archive_members": len(files)+1,
                "new_native_calls_at_archiving": 0}
    save("ENVELOPE_TERMINAL_R1.json", terminal)
    print(json.dumps(terminal, sort_keys=True), flush=True)
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
