"""Root-operated once wrapper. No HIA, model, codec, target source, or retry."""
from pathlib import Path
import hashlib
import json
import os
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from q13_io import encoded, identity, load_json, package_inventory, read_regular, safe_relative, sync_dir

MIB = 1024 * 1024
MIN_FREE = 192 * MIB
ARCHIVE_CAP = 80 * MIB
TOTAL_RAW_CAP = 80 * MIB
STREAM_CAP = MIB
FILE_CAP = 5000


def save(path, value, raw=False):
    data = value if raw else (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    sync_dir(path.parent)
    if path.read_bytes() != data:
        raise IOError("full create-only control readback")
    return {"path": str(path), **identity(data)}


def stream_pin(path):
    h, n = hashlib.sha256(), 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(MIB), b""):
            n += len(chunk)
            h.update(chunk)
    return {"bytes": n, "sha256": h.hexdigest()}


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (60, 75))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * MIB, 2 * MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))


def collect(root):
    files, total = [], 0
    for path in sorted(root.rglob("*")):
        st = path.lstat()
        if stat.S_ISDIR(st.st_mode):
            continue
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("archive only regular actual files")
        pin = stream_pin(path)
        total += pin["bytes"]
        files.append({"path": path.relative_to(root).as_posix(), **pin})
        if len(files) > FILE_CAP or total > TOTAL_RAW_CAP:
            raise ValueError("fixed complete archive inventory budget")
    return files


def archive_once(out):
    members = collect(out)
    save(out / "OUTER_FILE_MANIFEST.json", {"members": members})
    members = collect(out)
    zpath = Path(str(out) + ".original.zip")
    with zpath.open("xb") as fh:
        with zipfile.ZipFile(fh, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False) as z:
            for row in members:
                z.write(out / row["path"], arcname=row["path"])
        fh.flush()
        os.fsync(fh.fileno())
    sync_dir(zpath.parent)
    if zpath.stat().st_size > ARCHIVE_CAP:
        raise ValueError("fixed archive cap exceeded")
    actual = []
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        if names != [x["path"] for x in members] or len(set(names)) != len(names):
            raise ValueError("complete archive member inventory mismatch")
        for row in members:
            safe_relative(row["path"])
            h, n = hashlib.sha256(), 0
            with z.open(row["path"]) as f:
                for chunk in iter(lambda: f.read(MIB), b""):
                    n += len(chunk)
                    h.update(chunk)
            got = {"path": row["path"], "bytes": n, "sha256": h.hexdigest()}
            if got != row or z.getinfo(row["path"]).file_size != n:
                raise ValueError("full archive member SHA/EOF/CRC failure")
            actual.append(got)
    return {"archive": {"path": str(zpath), **stream_pin(zpath)}, "member_count": len(actual),
            "all_member_sha_eof_crc_checked": True, "members": actual}


def main(root, out):
    root, out = Path(root).resolve(), Path(out).absolute()
    if out.exists() or Path(str(out) + ".original.zip").exists() or Path(str(out) + ".RECEIPT.json").exists():
        raise ValueError("one new output namespace; no retry/overwrite")
    if not out.parent.is_dir() or shutil.disk_usage(out.parent).free < MIN_FREE:
        raise ValueError("existing parent and fixed 192 MiB free-space gate required")
    before = package_inventory(root)
    out.mkdir(mode=0o700)
    sync_dir(out.parent)
    def deadline(*_):
        raise TimeoutError("fixed 135 second complete-wrapper wall ceiling")
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(135)
    # The child must inherit hard CPU 75, not the parent's eventual hard 30.
    resource.setrlimit(resource.RLIMIT_CPU, (20, 75))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (ARCHIVE_CAP, ARCHIVE_CAP))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    start, child, error, normal, scientific, preservation = time.monotonic(), None, None, None, None, None
    passed = False
    try:
        save(out / "SOURCE_BEFORE.json", before)
        package = out / "frozen_package"
        package.mkdir()
        for row in before["members"] + [{"path": "SOURCE_MANIFEST.json", **before["source_manifest"]}]:
            rel = safe_relative(row["path"])
            target = package / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = read_regular(root / rel)
            if identity(raw) != {k: row[k] for k in ("bytes", "sha256")}:
                raise ValueError("source changed before execution copy")
            save(target, raw, raw=True)
        if package_inventory(package) != before:
            raise ValueError("exact complete portable package copy")
        argv = [sys.executable, "-I", "-B", str(package / "source/qualification.py"), str(package), str(out / "science")]
        save(out / "REQUEST.json", {"schema": "ndu.text-q13-hia.once-process-request.v1",
            "argv": argv, "cwd": str(package), "source_manifest": before["source_manifest"],
            "one_child_only": True, "retry": False, "child_wall_seconds": 90,
            "wrapper_wall_seconds": 135, "parent_cpu_soft_hard": [20, 30],
            "child_cpu_soft_hard": [60, 75], "cpu_limits_are_per_process": True,
            "AS_bytes_per_process": 512 * MIB, "science_output_bytes": 64 * MIB,
            "archive_bytes": ARCHIVE_CAP, "complete_raw_bytes": TOTAL_RAW_CAP,
            "stream_bytes_each": STREAM_CAP, "minimum_free_bytes": MIN_FREE,
            "future_HIA_execution_is_not_part_of_this_request": True})
        child_start = time.monotonic()
        with (out / "stdout.original").open("xb") as stdout, (out / "stderr.original").open("xb") as stderr:
            try:
                child = subprocess.Popen(argv, cwd=package, stdin=subprocess.DEVNULL, stdout=stdout,
                                         stderr=stderr, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                                         "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"},
                                         start_new_session=True, preexec_fn=child_limits)
                resource.setrlimit(resource.RLIMIT_CPU, (20, 30))
                save(out / "START.json", {"pid": child.pid, "started_once": True, "argv": argv})
                timed_out = stream_exceeded = False
                while child.poll() is None:
                    timed_out = time.monotonic() - child_start > 90
                    stream_exceeded = stdout.tell() > STREAM_CAP or stderr.tell() > STREAM_CAP
                    if timed_out or stream_exceeded:
                        os.killpg(child.pid, signal.SIGKILL)
                        break
                    time.sleep(0.05)
                code = child.wait(timeout=5)
            finally:
                resource.setrlimit(resource.RLIMIT_CPU, (20, 30))
                stdout.flush(); os.fsync(stdout.fileno())
                stderr.flush(); os.fsync(stderr.fileno())
        normal = {"exit_code": code, "timed_out": timed_out, "stream_exceeded": stream_exceeded,
                  "wall_seconds": time.monotonic() - child_start,
                  "stdout": stream_pin(out / "stdout.original"), "stderr": stream_pin(out / "stderr.original")}
        save(out / "PROCESS.json", normal)
        scientific = load_json(read_regular(out / "science/RESULT.json"))
        mf = load_json(read_regular(out / "science/FILE_MANIFEST.json"))
        readback = []
        for row in mf["members"]:
            rel = safe_relative(row["path"])
            if len(rel.parts) != 1:
                raise ValueError("science result namespace")
            pin = identity(read_regular(out / "science" / rel))
            if pin != {k: row[k] for k in ("bytes", "sha256")}:
                raise ValueError("science full member readback")
            readback.append({"path": row["path"], **pin})
        if sorted(p.name for p in (out / "science").iterdir()) != sorted([x["path"] for x in readback] + ["FILE_MANIFEST.json"]):
            raise ValueError("complete science member coverage")
        save(out / "SCIENCE_READBACK.json", {"members": readback, "full_bytes_checked": True})
        after = package_inventory(root)
        copied_after = package_inventory(package)
        save(out / "SOURCE_AFTER.json", {"original": after, "execution_copy": copied_after})
        passed = (normal["exit_code"] == 0 and not normal["timed_out"] and not normal["stream_exceeded"]
                  and normal["stderr"]["bytes"] == 0 and normal["stdout"]["bytes"] <= STREAM_CAP
                  and scientific["passed"] is True and scientific["error"] is None
                  and after == before == copied_after)
        if not passed:
            raise ValueError("child/result/source completion gate failed")
    except BaseException as e:
        passed = False
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=5)
        error = {"type": type(e).__name__, "message": str(e), "traceback": traceback.format_exc()}
        save(out / "OUTER_FAILED_PREFIX.json", error)
    try:
        preservation = archive_once(out)
        save(Path(str(out) + ".ARCHIVE_READBACK.json"), preservation)
    except BaseException as e:
        passed = False
        preservation = {"archive_failed": True, "type": type(e).__name__, "message": str(e),
                        "traceback": traceback.format_exc()}
        save(Path(str(out) + ".ARCHIVE_ERROR.json"), preservation)
    receipt = {"schema": "ndu.text-q13-hia.once-receipt.v1", "passed": passed,
               "error": error, "normal": normal, "science_result": scientific is not None and scientific.get("passed") is True,
               "source_manifest": before["source_manifest"], "preservation": preservation,
               "total_wall_seconds": time.monotonic() - start, "retry": False,
               "HIA_calls": 0, "native_calls": 0, "model_calls": 0, "codec_calls": 0, "new_target_source_reads": 0}
    save(Path(str(out) + ".RECEIPT.json"), receipt)
    signal.alarm(0)
    print(json.dumps({"passed": passed, "normal": normal, "archive": preservation.get("archive")}, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: run_once.py PACKAGE_ROOT NEW_OUTPUT_DIR")
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
