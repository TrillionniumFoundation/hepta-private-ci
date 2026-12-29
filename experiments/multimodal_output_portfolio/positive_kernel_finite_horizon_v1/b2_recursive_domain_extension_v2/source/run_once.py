"""One bounded fixed-cost calculation; preserves failures and never retries."""
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    with path.open("x") as file:
        json.dump(value, file, sort_keys=True, indent=2)
        file.write("\n")


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (25, 27))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))


def main():
    manifest = json.loads((ROOT / "SOURCE_MANIFEST.json").read_text())
    before = {name: identity(ROOT / name) for name in manifest["files"]}
    if before != manifest["files"]:
        raise ValueError("source identity changed before the fixed calculation")
    if (ROOT / "actual_v1").exists():
        raise FileExistsError("actual calculation prefix already exists")
    control = ROOT / "run_control_v1"
    control.mkdir(exist_ok=False)
    args = [sys.executable, "-I", "-B", str(ROOT / "source/check_fixed_cost_domain.py")]
    write(control / "REQUEST.json", {"argv": args, "cwd": str(ROOT),
          "wall_seconds": 30, "cpu_seconds": [25, 27], "AS_bytes": 268435456,
          "no_automatic_retry": True, "models_native_exp_log_or_new_targets": 0})
    write(control / "SOURCE_BEFORE.json", before)
    start = time.monotonic()
    with (control / "STDOUT.original").open("xb") as stdout:
        with (control / "STDERR.original").open("xb") as stderr:
            child = subprocess.Popen(args, cwd=ROOT, stdout=stdout, stderr=stderr,
                                     preexec_fn=limits)
            try:
                code = child.wait(timeout=30)
                timed_out = False
            except subprocess.TimeoutExpired:
                child.kill()
                code = child.wait()
                timed_out = True
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    status = {"exit_code": code, "timed_out": timed_out,
              "wall_seconds": time.monotonic() - start,
              "child_user_seconds": usage.ru_utime, "child_system_seconds": usage.ru_stime,
              "max_rss_kib_linux": usage.ru_maxrss,
              "stdout": identity(control / "STDOUT.original"),
              "stderr": identity(control / "STDERR.original")}
    write(control / "PROCESS.json", status)
    after = {name: identity(ROOT / name) for name in manifest["files"]}
    write(control / "SOURCE_AFTER.json", after)
    members = sorted(p for directory in (control, ROOT / "actual_v1")
                     for p in directory.glob("*") if p.is_file())
    archive = ROOT / "ACTUAL.original.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as zipped:
        for path in members:
            zipped.write(path, path.relative_to(ROOT).as_posix())
    index = []
    with zipfile.ZipFile(archive) as zipped:
        for info in zipped.infolist():
            raw = zipped.read(info)
            if raw != (ROOT / info.filename).read_bytes():
                raise ValueError("archive differs from original")
            index.append({"name": info.filename, "bytes": len(raw),
                          "sha256": hashlib.sha256(raw).hexdigest()})
    readback = {"archive": identity(archive), "members": index,
                "all_members_SHA_CRC_EOF_disk_equal": True, "source_unchanged": before == after}
    write(ROOT / "ARCHIVE_READBACK.json", readback)
    print(json.dumps({"process": status, "source_unchanged": before == after,
                      "archive": readback["archive"], "member_count": len(index)}))
    return 0 if code == 0 and not timed_out and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())
