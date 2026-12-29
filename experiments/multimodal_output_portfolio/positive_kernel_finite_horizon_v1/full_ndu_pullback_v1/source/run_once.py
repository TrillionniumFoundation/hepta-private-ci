"""Create-only local pure qualification supervisor. No candidate imports."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()


def pin(path):
    digest = hashlib.sha256(); size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            size += len(chunk); digest.update(chunk)
    return {"bytes": size, "sha256": digest.hexdigest()}


def create(path, value):
    data = encoded(value)
    with path.open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise IOError("Create-only control readback mismatch")
    return pin(path)


def source_inventory(source, manifest):
    result = {}
    for member in manifest["members"]:
        name = member["name"]; relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts or name in result
                or (source/name).is_symlink() or not (source/name).is_file()):
            raise ValueError("Exact local source namespace")
        result[name] = pin(source/name)
        if result[name] != {k: member[k] for k in ("bytes", "sha256")}:
            raise ValueError("Frozen source bytes differ")
    actual = sorted(p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file())
    if actual != sorted(result):
        raise ValueError("Additional or absent source member")
    return result


def archive(root, actual, originals):
    path = root/"ACTUAL.original.zip"
    paths = sorted(p for p in actual.rglob("*") if p.is_file())+originals
    if len({p.relative_to(root).as_posix() for p in paths}) != len(paths):
        raise ValueError("No duplicate archive member")
    inventory = {}
    for file in paths:
        if file.is_symlink():
            raise ValueError("Only regular retained artifact files")
        inventory[file.relative_to(root).as_posix()] = pin(file)
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for file in paths:
            output.write(file, file.relative_to(root).as_posix())
    with path.open("rb") as raw:
        raw.seek(-22, 2); end = raw.read(22)
    if end[:4] != b"PK\x05\x06" or end[-2:] != b"\x00\x00":
        raise ValueError("Archive final EOF/comment contract")
    members = []
    with zipfile.ZipFile(path) as saved:
        if len(saved.infolist()) != len(inventory) or saved.comment:
            raise ValueError("Archive inventory/count")
        for info in saved.infolist():
            expected = inventory[info.filename]
            digest = hashlib.sha256(); size = 0
            with saved.open(info) as stream:
                for chunk in iter(lambda: stream.read(1 << 20), b""):
                    size += len(chunk); digest.update(chunk)
            observed = {"bytes": size, "sha256": digest.hexdigest()}
            if observed != expected or info.file_size != size:
                raise ValueError("Full original archive member mismatch")
            members.append(dict(name=info.filename, **observed, crc32=info.CRC))
    report = {"archive": pin(path), "members": members,
              "all_original_bytes_sha_crc_and_eof_checked": True}
    create(root/"ARCHIVE_REPORT.json", report)
    return report


def main():
    if len(sys.argv) != 2:
        raise ValueError("One exact frozen qualification root")
    root = Path(sys.argv[1]).resolve()
    source = root/"source"
    protocol_path = root/"PROTOCOL.json"; manifest_path = root/"SOURCE_MANIFEST.json"
    protocol = json.loads(protocol_path.read_bytes())
    if protocol["schema"] != "ndu.full-pullback.pure-qualification.v1":
        raise ValueError("New independent pure protocol")
    limits = protocol["limits"]
    if limits != {"work_wall_seconds": 120, "normal_wall_seconds": 150,
        "child_cpu_soft_seconds": 100, "child_cpu_hard_seconds": 110,
        "outer_cpu_soft_seconds": 20, "outer_cpu_hard_seconds": 25,
        "address_space_bytes": 536870912, "raw_return_cap_bytes": 134217728,
        "single_return_cap_bytes": 16777216, "control_reserve_bytes": 8388608,
        "record_count_cap": 20000, "minimum_free_disk_bytes": 536870912}:
        raise ValueError("Unchanged bounded qualification limits")
    resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],)*2)
    # The child must inherit a sufficient hard ceiling. Parent soft20 remains
    # active; immediately after fork only the parent lowers its hard limit25.
    # This never asks an unprivileged child to raise an inherited hard limit.
    resource.setrlimit(resource.RLIMIT_CPU,
        (limits["outer_cpu_soft_seconds"], limits["child_cpu_hard_seconds"]))
    if not hasattr(os, "sched_getaffinity"):
        raise RuntimeError("Linux one-CPU affinity required by the frozen local profile")
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.alarm(limits["normal_wall_seconds"])
    manifest = json.loads(manifest_path.read_bytes())
    before = source_inventory(source, manifest)
    actual = root/"actual_v1"
    actual.mkdir(exist_ok=False)
    admission = {"free_disk_bytes": os.statvfs(root).f_bavail*os.statvfs(root).f_frsize,
                 "minimum_free_disk_bytes": limits["minimum_free_disk_bytes"]}
    create(actual/"ADMISSION.json", admission)
    if admission["free_disk_bytes"] < limits["minimum_free_disk_bytes"]:
        create(actual/"FAILED_ADMISSION.json", {"passed": False, "reason": "Fixed disk gate",
                                                "admission": admission, "automatic_retries": 0})
        raise ValueError("Fixed local disk admission")
    preserved = actual/"SOURCE_ORIGINALS"; preserved.mkdir()
    for name in before:
        target = preserved/name; target.parent.mkdir(parents=True, exist_ok=True)
        data = (source/name).read_bytes()
        with target.open("xb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        if pin(target) != before[name]:
            raise IOError("Before-source original copy differs")
    request = {"argv": [sys.executable, "-I", "-B", str(source/"experiment.py"),
        "--protocol", str(protocol_path), "--output", str(actual/"returns")],
        "cwd": str(root), "source_manifest": pin(manifest_path), "protocol": pin(protocol_path),
        "limits": limits, "attempt_number": 1, "automatic_retries": 0,
        "candidate_vector_or_model_imports_authorized": False}
    create(actual/"REQUEST.json", request)
    create(actual/"SOURCE_BEFORE.json", before)
    env = dict(os.environ)
    env.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def child_limits():
        resource.setrlimit(resource.RLIMIT_CPU,
            (limits["child_cpu_soft_seconds"], limits["child_cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (limits["single_return_cap_bytes"],)*2)

    started = time.monotonic(); code = None; error = None; process = None
    try:
        with (actual/"STDOUT.original").open("xb") as stdout, (actual/"STDERR.original").open("xb") as stderr:
            try:
                process = subprocess.Popen(request["argv"], cwd=root, env=env,
                    stdout=stdout, stderr=stderr, preexec_fn=child_limits)
            finally:
                resource.setrlimit(resource.RLIMIT_CPU,
                    (limits["outer_cpu_soft_seconds"], limits["outer_cpu_hard_seconds"]))
            create(actual/"START.original.json", {"pid": process.pid, "argv": request["argv"]})
            try:
                code = process.wait(timeout=limits["work_wall_seconds"])
            except subprocess.TimeoutExpired:
                process.kill(); code = process.wait()
                raise
    except BaseException as exception:
        error = {"type": type(exception).__name__, "message": str(exception)}
        if process is not None and process.poll() is None:
            process.kill(); code = process.wait()
    finally:
        resource.setrlimit(resource.RLIMIT_CPU,
            (limits["outer_cpu_soft_seconds"], limits["outer_cpu_hard_seconds"]))
    after = {name: pin(source/name) for name in before}
    create(actual/"SOURCE_AFTER.json", after)
    result_path = actual/"returns/RESULT.json"
    result = None; result_error = None
    try:
        result = json.loads(result_path.read_bytes()) if result_path.is_file() else None
    except Exception as exception:
        result_error = {"type": type(exception).__name__, "message": str(exception)}
    namespace_after = sorted(p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file())
    unchanged = (before == after and namespace_after == sorted(before)
        and pin(protocol_path) == request["protocol"] and pin(manifest_path) == request["source_manifest"])
    passed = (code == 0 and error is None and unchanged and type(result) is dict
              and result.get("passed") is True and result.get("named_requests") == 89
              and result.get("named_returns") == result.get("named_retained_returns") == 80
              and result.get("expected_rejections") == 9 and result_error is None)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    status = {"passed": passed, "returncode": code, "error": error, "result_parse_error": result_error,
        "wall_seconds": time.monotonic()-started, "child_user_seconds": usage.ru_utime,
        "child_system_seconds": usage.ru_stime, "child_peak_rss_kib": usage.ru_maxrss,
        "source_before_after_equal": before == after, "all_frozen_control_pins_equal": unchanged,
        "stdout": pin(actual/"STDOUT.original"), "stderr": pin(actual/"STDERR.original"),
        "result": pin(result_path) if result_path.is_file() else None,
        "actual_attempt_number": 1, "automatic_retries": 0}
    create(actual/"STATUS.original.json", status)
    archived = None; archive_error = None
    try:
        archived = archive(root, actual, [protocol_path, manifest_path])
    except BaseException as exception:
        archive_error = {"type": type(exception).__name__, "message": str(exception)}
        create(root/"ARCHIVE_FAILED.json", archive_error)
    receipt = {"passed": passed and archived is not None and archive_error is None,
        "science_status": pin(actual/"STATUS.original.json"),
        "archive": None if archived is None else archived["archive"],
        "archive_error": archive_error, "automatic_retries": 0}
    create(root/"ACTUAL_RECEIPT.json", receipt)
    signal.alarm(0)
    print(json.dumps(receipt, sort_keys=True))
    raise SystemExit(0 if receipt["passed"] else 1)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as exception:
        failure = {"passed": False, "type": type(exception).__name__,
                   "message": str(exception), "traceback": traceback.format_exc(),
                   "automatic_retries": 0}
        # Best-effort control preservation never restarts the child or an
        # already attempted archive. A hard resource kill can leave only the
        # already durable prefix, which the parent's normal controls retain.
        try:
            root = Path(sys.argv[1]).resolve()
            create(root/"OUTER_FAILED.json", failure)
            actual = root/"actual_v1"
            if actual.is_dir() and not (root/"ACTUAL.original.zip").exists():
                try:
                    archive(root, actual, [root/"PROTOCOL.json", root/"SOURCE_MANIFEST.json"])
                except BaseException as archive_error:
                    create(root/"ARCHIVE_FAILED.json", {"type": type(archive_error).__name__,
                                                       "message": str(archive_error)})
            if not (root/"ACTUAL_RECEIPT.json").exists():
                create(root/"ACTUAL_RECEIPT.json", dict(failure, scientific_success_not_asserted=True))
        except BaseException as preservation_error:
            failure["preservation_error"] = {"type": type(preservation_error).__name__,
                                            "message": str(preservation_error)}
        print(json.dumps(failure, sort_keys=True), file=sys.stderr)
        raise SystemExit(1)
