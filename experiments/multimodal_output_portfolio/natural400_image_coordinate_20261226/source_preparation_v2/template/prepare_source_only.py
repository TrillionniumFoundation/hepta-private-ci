"""Create-only source materialization and AST/compile checks; no task imports."""
import ast
import hashlib
import json
import os
import platform
import resource
import sys
import time
import traceback
import zipfile
from pathlib import Path

ROOT = "/home/qian-qi/work/ndu-natural400-image-interval-29c21622-20261226-v1"
SCIENCE_MANIFEST = "c774e903ccf817e5e8907e32de2cacc93e462f9b4b86444033af31dc807d08bd"
EXECUTOR_MANIFEST = "d3d2b23a77e3e842f0fe411d6be34b5a2c8b6f24818bfbfad08ecaf582050ae4"
SOURCE_PACKET = "12fa24b752b3ebd16dc87ecd642d3d28af3dee7a"
MAX_INPUT = 1048576
MAX_ARCHIVE = 2097152
ENTERED = time.monotonic()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def enc(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()

def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        remaining = memoryview(raw)
        while remaining:
            count = os.write(fd, remaining)
            if count <= 0:
                raise OSError("Non-progressing create-only metadata write")
            remaining = remaining[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError("Static file readback differs")

def record(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}

def source_maps(payload):
    groups = {"science_files", "executor_files"}
    if set(payload["files"]) != groups or set(payload["expected"]) != groups:
        raise ValueError("Exactly two frozen source maps required")
    for group, count, manifest_name, manifest_sha in (
            ("science_files", 27, "SOURCE_MANIFEST.json", SCIENCE_MANIFEST),
            ("executor_files", 9, "EXECUTOR_MANIFEST.json", EXECUTOR_MANIFEST)):
        files = payload["files"][group]
        expected = payload["expected"][group]
        if type(files) is not dict or len(files) != count or set(files) != set(expected):
            raise ValueError("Complete original source-member set required")
        for name, text in files.items():
            if (type(name) is not str or not name or Path(name).name != name
                    or name in (".", "..") or type(text) is not str
                    or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_." for c in name)):
                raise ValueError("Flat safe name and exact UTF-8 source required")
            raw = text.encode("utf-8")
            if len(raw) > 262144 or record(raw) != expected[name]:
                raise ValueError("Source byte identity differs: " + group + "/" + name)
        manifest_raw = files[manifest_name].encode("utf-8")
        if digest(manifest_raw) != manifest_sha:
            raise ValueError("Frozen source manifest differs")
        manifest = json.loads(manifest_raw)
        remaining = {name: info for name, info in expected.items() if name != manifest_name}
        if manifest["files"] != remaining:
            raise ValueError("Source manifest does not bind the complete source map")

def archive_source(root, paths):
    members = {}
    for path in paths:
        relative = path.relative_to(root).as_posix()
        raw = path.read_bytes()
        members[relative] = record(raw)
    manifest = {
        "schema": "natural400.image-interval.static-archive.v1",
        "source_packet_blob": SOURCE_PACKET,
        "source_manifest_sha256": SCIENCE_MANIFEST,
        "executor_manifest_sha256": EXECUTOR_MANIFEST,
        "payload_files": members,
        "task_module_imports": 0,
        "scientific_execution": False,
    }
    manifest_raw = enc(manifest)
    put(root / "STATIC_ARCHIVE_MANIFEST.json", manifest_raw)
    archive = root / "source_and_static.original.zip"
    with zipfile.ZipFile(archive, mode="x", compression=zipfile.ZIP_STORED) as target:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 26, 0, 0, 0))
            info.external_attr = 0o100600 << 16
            target.writestr(info, (root / name).read_bytes())
        info = zipfile.ZipInfo("STATIC_ARCHIVE_MANIFEST.json", date_time=(2026, 12, 26, 0, 0, 0))
        info.external_attr = 0o100600 << 16
        target.writestr(info, manifest_raw)
    with archive.open("rb") as stream:
        os.fsync(stream.fileno())
    if archive.stat().st_size > MAX_ARCHIVE:
        raise ValueError("Static archive exceeds its fixed 2 MiB metadata cap")
    with zipfile.ZipFile(archive) as check:
        names = check.namelist()
        if len(names) != len(set(names)) or set(names) != set(members) | {"STATIC_ARCHIVE_MANIFEST.json"}:
            raise ValueError("Static archive member set differs")
        if check.testzip() is not None:
            raise ValueError("Static archive CRC failure")
        for name, expected in members.items():
            if record(check.read(name)) != expected:
                raise ValueError("Static archive byte identity differs: " + name)
        if check.read("STATIC_ARCHIVE_MANIFEST.json") != manifest_raw:
            raise ValueError("Static archive manifest bytes differ")
    return {
        "path": str(archive), **record(archive.read_bytes()),
        "payload_count": len(members), "members": len(members) + 1,
        "all_member_sha256_and_crc_checked": True,
        "manifest": record(manifest_raw),
    }

def main():
    incoming = sys.stdin.buffer.read(MAX_INPUT + 1)
    if len(incoming) > MAX_INPUT:
        raise ValueError("Static preparation input exceeds 1 MiB")
    payload = json.loads(incoming)
    if payload["root"] != ROOT:
        raise ValueError("The fixed new owned source directory is required")
    root = Path(ROOT)
    os.umask(0o077)
    root.mkdir(parents=True, exist_ok=False)
    retained = {}
    parsed = []
    paths = []
    try:
        put(root / "STATIC_INPUT.original.json", incoming)
        paths.append(root / "STATIC_INPUT.original.json")
        code = payload["preparation_source"].encode("utf-8")
        if record(code) != payload["preparation_source_identity"]:
            raise ValueError("Static preparation source identity differs")
        put(root / "prepare_source_only.py", code)
        paths.append(root / "prepare_source_only.py")
        source_maps(payload)
        executable = Path(sys.executable).resolve()
        actual_python = {
            "path": str(executable), **record(executable.read_bytes()),
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
        }
        if actual_python != payload["expected_python"]:
            raise ValueError("The actual static Python executable identity differs")
        for group in ("science_files", "executor_files"):
            directory = root / "frozen_source"
            if group == "executor_files":
                directory = directory / "execution"
            for name, text in payload["files"][group].items():
                path = directory / name
                raw = text.encode("utf-8")
                put(path, raw)
                retained[group + "/" + name] = record(raw)
                paths.append(path)
                if name.endswith(".py"):
                    tree = ast.parse(text, filename=str(path))
                    compile(tree, str(path), "exec", dont_inherit=True)
                    parsed.append(group + "/" + name)
        task_names = {Path(name).stem for files in payload["files"].values()
                      for name in files if name.endswith(".py")}
        if any(name in task_names or name == "numpy" or name.startswith("numpy.")
               for name in sys.modules):
            raise ValueError("A task module or NumPy was imported during static preparation")
        report = {
            "schema": "natural400.image-interval.static-preparation.v1",
            "source_and_AST_passed": True,
            "source_packet_blob": SOURCE_PACKET,
            "science_manifest_sha256": SCIENCE_MANIFEST,
            "executor_manifest_sha256": EXECUTOR_MANIFEST,
            "files": retained, "file_count": len(retained),
            "AST_and_compile_only": parsed, "AST_count": len(parsed),
            "raw_input": record(incoming),
            "python": actual_python,
            "runtime_job_id": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "effective_affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "wall_seconds": time.monotonic() - ENTERED,
            "cpu_user_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime,
            "cpu_system_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_stime,
            "task_module_imports": 0, "qualification_calls": 0,
            "bank_reads": 0, "model_calls": 0, "scientific_execution": False,
            "archive_verification_is_a_later_metadata_phase": True,
        }
        put(root / "STATIC_PREPARATION.json", enc(report))
        paths.append(root / "STATIC_PREPARATION.json")
        archive = archive_source(root, paths)
        receipt = {
            "schema": "natural400.image-interval.static-complete.v1",
            "passed": True, "root": str(root),
            "science_manifest_sha256": SCIENCE_MANIFEST,
            "executor_manifest_sha256": EXECUTOR_MANIFEST,
            "retained_file_count": len(retained), "AST_count": len(parsed),
            "static_preparation": record((root / "STATIC_PREPARATION.json").read_bytes()),
            "archive": archive,
            "runtime_job_id": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "wall_seconds": time.monotonic() - ENTERED,
            "task_module_imports": 0, "qualification_calls": 0,
            "bank_reads": 0, "model_calls": 0, "scientific_execution": False,
        }
        put(root / "STATIC_COMPLETE.json", enc(receipt))
        sys.stdout.buffer.write(enc(receipt))
        sys.stdout.buffer.flush()
        return 0
    except BaseException as caught:
        failure = {
            "passed": False, "root": str(root),
            "type": type(caught).__name__, "message": str(caught),
            "traceback": traceback.format_exc(),
            "retained_files": retained, "completed_AST": parsed,
            "runtime_job_id": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "wall_seconds": time.monotonic() - ENTERED,
            "qualification_calls": 0, "bank_reads": 0,
            "model_calls": 0, "scientific_execution": False,
        }
        try:
            put(root / "STATIC_FAILURE.json", enc(failure))
        except BaseException as secondary:
            failure["failure_record_error"] = repr(secondary)
        sys.stdout.buffer.write(enc(failure))
        sys.stdout.buffer.flush()
        return 1

raise SystemExit(main())
