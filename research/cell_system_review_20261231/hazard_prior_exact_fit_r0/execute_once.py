"""Bound one exact reference attempt and retain original success or failure."""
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


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}


def save(name, value):
    with (ROOT/name).open("x") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n"); f.flush(); os.fsync(f.fileno())


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8*1024**2, 8*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def main():
    start = time.monotonic()
    protocol = json.loads((ROOT/"PROTOCOL_R0.json").read_text())
    before = {name: identity(ROOT/name) for name in protocol["inputs"]}
    if before != protocol["inputs"]:
        raise ValueError("frozen pre-import source identity")
    save("ENVELOPE_ATTEMPT_R0.json", {"protocol": identity(ROOT/"PROTOCOL_R0.json"),
         "start_unix_seconds": time.time(), "automatic_retry": False, "inputs": before})
    timed_out = False
    with (ROOT/"ORIGINAL_STDOUT.txt").open("xb") as out, (ROOT/"ORIGINAL_STDERR.txt").open("xb") as err:
        child = subprocess.Popen([sys.executable, "-I", "-S", "-B", str(ROOT/"verify_once.py")],
            cwd=ROOT, stdout=out, stderr=err, start_new_session=True, preexec_fn=limits)
        try:
            code = child.wait(timeout=40)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(child.pid, signal.SIGTERM)
            try:
                code = child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                code = child.wait(timeout=3)
        out.flush(); os.fsync(out.fileno())
        err.flush(); os.fsync(err.fileno())
    after = {name: identity(ROOT/name) for name in protocol["inputs"]}
    result_path = ROOT/"RESULT_R0.json"
    accepted = (not timed_out and code == 0 and before == after and result_path.is_file()
                and json.loads(result_path.read_text()).get("status") == "passed")
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    save("EXECUTION_R0.json", {"accepted": accepted, "exit_code": code,
         "timed_out": timed_out, "automatic_retry": False, "inputs_before": before,
         "inputs_after": after, "wall_seconds_before_archiving": time.monotonic()-start,
         "child_user_cpu_seconds": usage.ru_utime, "child_system_cpu_seconds": usage.ru_stime,
         "stdout": identity(ROOT/"ORIGINAL_STDOUT.txt"), "stderr": identity(ROOT/"ORIGINAL_STDERR.txt"),
         "HIA_or_native_calls": 0, "owner_adoptions": 0})
    members = []
    for p in sorted(ROOT.rglob("*")):
        mode = p.lstat()
        if stat.S_ISDIR(mode.st_mode):
            continue
        if not stat.S_ISREG(mode.st_mode) or mode.st_nlink != 1:
            raise ValueError("original archive entry type")
        members.append({"path": str(p.relative_to(ROOT)), **identity(p)})
    if len(members) > 64 or sum(row["bytes"] for row in members) > 16*1024**2:
        raise ValueError("bounded original payload")
    save("MANIFEST_R0.json", {"members": members, "original_child_accepted": accepted})
    archive = ROOT/"FULL_ORIGINAL_R0.zip"
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as z:
        for row in members:
            if identity(ROOT/row["path"]) != {k:v for k,v in row.items() if k != "path"}:
                raise ValueError("source changed while archiving")
            z.write(ROOT/row["path"], row["path"])
        z.write(ROOT/"MANIFEST_R0.json", "MANIFEST_R0.json")
    if archive.stat().st_size > 32*1024**2:
        raise ValueError("actual provider archive size")
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError("original CRC")
        for row in members:
            raw = z.read(row["path"])
            if len(raw) != row["bytes"] or sha256(raw).hexdigest() != row["sha256"]:
                raise ValueError("original payload identity")
    with archive.open("r+b") as f:
        os.fsync(f.fileno())
    directory = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    terminal = {"accepted": accepted, "scientific_exit_code": code, "timed_out": timed_out,
                "archive": identity(archive), "payload_members": len(members),
                "archive_members": len(members)+1, "wall_seconds": time.monotonic()-start,
                "new_HIA_or_native_calls_at_custody": 0}
    save("ENVELOPE_TERMINAL_R0.json", terminal)
    print(json.dumps(terminal, sort_keys=True), flush=True)
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
