"""Create-only bounded local arithmetic run; never retries an existing prefix."""
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent.parent


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


manifest = json.loads((ROOT / "SOURCE_MANIFEST.json").read_text())
before = {name: identity(ROOT / name) for name in manifest["files"]}
if before != manifest["files"]:
    raise ValueError("frozen source identity mismatch")
out = ROOT / "actual_v1"
out.mkdir(exist_ok=False)
(out / "SOURCE_BEFORE.json").write_text(json.dumps(before, indent=2) + "\n")
(out / "MANIFEST.original.json").write_bytes((ROOT / "SOURCE_MANIFEST.json").read_bytes())
args = [sys.executable, "-I", "-B", str(ROOT / "source/experiment.py"), str(out)]
request = {"argv": args, "cwd": str(out), "wall_timeout_seconds": 55,
           "cpu_soft_seconds": 40, "cpu_hard_seconds": 45,
           "address_space_limit_bytes": 536870912, "retry": False,
           "scope": "one local exact-arithmetic qualification; no model/native/targets"}
(out / "REQUEST.json").write_text(json.dumps(request, indent=2) + "\n")


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))


started = time.monotonic()
try:
    process = subprocess.run(args, cwd=out, capture_output=True, timeout=55,
                             preexec_fn=limits)
    stdout, stderr = process.stdout, process.stderr
    status = {"exit_code": process.returncode, "timed_out": False}
except subprocess.TimeoutExpired as error:
    stdout, stderr = error.stdout or b"", error.stderr or b""
    status = {"exit_code": None, "timed_out": True,
              "captured_streams_are_available_prefixes": True}
status["wall_seconds"] = time.monotonic() - started
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
status.update({"child_user_seconds": usage.ru_utime, "child_system_seconds": usage.ru_stime,
               "max_rss_kib_linux": usage.ru_maxrss,
               "stdout_bytes": len(stdout), "stderr_bytes": len(stderr)})
(out / "STDOUT.original").write_bytes(stdout)
(out / "STDERR.original").write_bytes(stderr)
(out / "PROCESS.json").write_text(json.dumps(status, indent=2) + "\n")
after = {name: identity(ROOT / name) for name in manifest["files"]}
(out / "SOURCE_AFTER.json").write_text(json.dumps(after, indent=2) + "\n")
members = sorted(p for p in out.rglob("*") if p.is_file())
archive = ROOT / "ACTUAL.original.zip"
with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as zipped:
    for path in members:
        zipped.write(path, path.relative_to(out).as_posix())
with zipfile.ZipFile(archive) as zipped:
    if zipped.testzip() is not None:
        raise ValueError("archive CRC failure")
    archive_index = []
    for info in zipped.infolist():
        data = zipped.read(info.filename)
        if data != (out / info.filename).read_bytes():
            raise ValueError("archive member differs from retained original")
        archive_index.append({"path": info.filename, "bytes": len(data),
                              "sha256": hashlib.sha256(data).hexdigest()})
readback = {"archive": identity(archive), "members": archive_index,
            "source_unchanged": before == after, "process": status}
(ROOT / "ARCHIVE_READBACK.json").write_text(json.dumps(readback, indent=2) + "\n")
print(json.dumps({"process": status, "source_unchanged": before == after,
                  "archive": readback["archive"], "members": len(archive_index)}))
sys.exit(0 if status["exit_code"] == 0 and before == after else 1)
