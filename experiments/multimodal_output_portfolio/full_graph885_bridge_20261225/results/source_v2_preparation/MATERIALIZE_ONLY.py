import ast
import difflib
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback
import zipfile

ROOT = Path("/home/qian-qi/work/ndu-full885-bridge-29c21622-20261225-v2")
STARTED = time.monotonic()
JOB_BEFORE = os.environ.get("HEPTA_RUNTIME_JOB_ID")
ERRORS = []
ROWS = []

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb", buffering=0) as handle:
        view = memoryview(raw)
        while view:
            count = handle.write(view)
            if not count:
                raise OSError("Zero or short terminal write")
            view = view[count:]
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise OSError("Readback differs: " + str(path))

def js(path, value):
    write(path, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                           allow_nan=False) + "\n").encode())

def error(stage):
    row = {"stage": stage, "traceback": traceback.format_exc()}
    ERRORS.append(row)
    print(json.dumps(row), file=sys.stderr, flush=True)

def safe_relative(value):
    p = Path(value)
    if not value or p.is_absolute() or ".." in p.parts or str(p) != value:
        raise ValueError("Unsafe source path")
    return p

ROOT.mkdir(parents=False, exist_ok=False)
raw = sys.stdin.buffer.read((1 << 20) + 1)
packet = None
try:
    write(ROOT / "INPUT_PACKET.json", raw)
    if len(raw) > (1 << 20):
        raise ValueError("Packet exceeds stdin admission")
    packet = json.loads(raw)
    if sha(packet["materializer_source"].encode()) != sys.argv[1]:
        raise ValueError("Materializer source identity differs")
    write(ROOT / "MATERIALIZE_ONLY.py", packet["materializer_source"].encode())
    js(ROOT / "PLAN_FIXED.json", packet["materialization_plan"])
    if shutil.disk_usage(ROOT).free < (16 << 20):
        raise ValueError("Insufficient metadata storage space")
    for section in ("source", "closure"):
        for name, content in packet[section].items():
            path = ROOT / section / safe_relative(name)
            write(path, content.encode())
            data = path.read_bytes()
            row = {"path": section + "/" + name, "bytes": len(data), "sha256": sha(data)}
            if name.endswith(".py"):
                tree = ast.parse(data, filename=str(path))
                compile(tree, str(path), "exec", dont_inherit=True, optimize=0)
                row["ast_and_compile_without_execution"] = True
            ROWS.append(row)
    source = ROOT / "source"
    if sha((source / "SOURCE_MANIFEST.json").read_bytes()) != packet["source_manifest_sha256"]:
        raise ValueError("Science manifest mismatch")
    if sha((source / "execution/EXECUTOR_MANIFEST.json").read_bytes()) != packet["executor_manifest_sha256"]:
        raise ValueError("Executor manifest mismatch")
    for manifest_name in ("SOURCE_MANIFEST.json", "execution/EXECUTOR_MANIFEST.json"):
        manifest = json.loads((source / manifest_name).read_bytes())
        for name, item in manifest["files"].items():
            data = (source / safe_relative(name)).read_bytes()
            if sha(data) != item["sha256"] or len(data) != item["bytes"]:
                raise ValueError("Source member mismatch: " + name)
    binding = json.loads((source / "UPSTREAM_BINDING.json").read_bytes())
    if set(packet["closure"]) != {item["closure_path"] for item in binding["closure_members"]}:
        raise ValueError("Closure member set mismatch")
    for item in binding["closure_members"]:
        data = (ROOT / "closure" / safe_relative(item["closure_path"])).read_bytes()
        if sha(data) != item["sha256"] or len(data) != item["bytes"]:
            raise ValueError("Closure member mismatch")
    prior = Path("/home/qian-qi/work/ndu-full885-bridge-29c21622-20261225-v1/source")
    if sha((prior / "SOURCE_MANIFEST.json").read_bytes()) != "916d11714855aeef65cd60291af54c122ace067f6e12955263a715ac2a50e354":
        raise ValueError("Preserved v1 source manifest differs")
    prior_manifest = json.loads((prior / "SOURCE_MANIFEST.json").read_bytes())
    prior_names = set(prior_manifest["files"]) | {"SOURCE_MANIFEST.json"}
    for name, item in prior_manifest["files"].items():
        data = (prior / name).read_bytes()
        if len(data) != item["bytes"] or sha(data) != item["sha256"]:
            raise ValueError("Preserved v1 bytes differ")
    delta = []
    for name in sorted(prior_names | set(packet["source"])):
        before = (prior / name).read_text() if name in prior_names else ""
        after = packet["source"].get(name, "")
        if before != after:
            delta.extend(difflib.unified_diff(before.splitlines(keepends=True),
                after.splitlines(keepends=True), fromfile="v1/" + name, tofile="v2/" + name))
    write(ROOT / "V1_TO_V2.patch", "".join(delta).encode())
    executable = Path(sys.executable)
    dist = importlib.metadata.distribution("numpy")
    metadata = dist.read_text("METADATA")
    lock = {"schema": "hepta.full885.environment-lock.v1",
        "python_version": sys.version, "implementation": platform.python_implementation(),
        "python_executable": sys.executable,
        "python_executable_resolved": str(executable.resolve(strict=True)),
        "python_executable_sha256": sha(executable.read_bytes()),
        "numpy": dist.version,
        "numpy_distribution_metadata_sha256": sha(metadata.encode()) if metadata is not None else None,
        "numpy_imported": "numpy" in sys.modules,
        "source_manifest_sha256": packet["source_manifest_sha256"],
        "executor_manifest_sha256": packet["executor_manifest_sha256"],
        "HEPTA_RUNTIME_JOB_ID": JOB_BEFORE,
        "affinity_observed": sorted(os.sched_getaffinity(0)),
        "numerical_environment_verification": "metadata only; NumPy and scientific modules were not imported"}
    js(ROOT / "ENVIRONMENT_LOCK.json", lock)
    if lock["numpy_imported"]:
        raise AssertionError("Unexpected numerical import")
except BaseException:
    error("materialization_and_metadata")

try:
    job_after = os.environ.get("HEPTA_RUNTIME_JOB_ID")
    if job_after != JOB_BEFORE:
        raise AssertionError("Runtime job identity changed")
except BaseException:
    job_after = None
    error("owner_identity")
try:
    js(ROOT / "STATIC_RECEIPT.json", {
        "schema": "hepta.full885.source-static-receipt.v1", "passed": not ERRORS,
        "source_manifest_sha256": packet["source_manifest_sha256"] if packet else None,
        "executor_manifest_sha256": packet["executor_manifest_sha256"] if packet else None,
        "input_packet_sha256": sha(raw), "input_packet_bytes": len(raw),
        "materialized_files": ROWS, "materialized_count": len(ROWS),
        "ast_compile_count": sum(row.get("ast_and_compile_without_execution", False) for row in ROWS),
        "runtime_job_before": JOB_BEFORE, "runtime_job_after": job_after,
        "model_imports": 0, "model_calls": 0, "qualification_graphs": 0,
        "training_iterations": 0, "native_hia_calls": 0,
        "wall_before_finalization": time.monotonic() - STARTED, "errors": list(ERRORS)})
except BaseException:
    error("static_receipt")
try:
    entries = {}
    for path in sorted(ROOT.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            entries[path.relative_to(ROOT).as_posix()] = {"bytes": len(data), "sha256": sha(data)}
    js(ROOT / "FILE_MANIFEST.json", {"schema": "metadata-prefix-manifest.v1",
                                    "files": entries, "errors": list(ERRORS)})
except BaseException:
    error("manifest")
archive = ROOT.parent / (ROOT.name + ".metadata-originals.zip")
try:
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(ROOT.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise OSError("Archive CRC failure")
    data = archive.read_bytes()
    js(ROOT / "ARCHIVE_RECEIPT.json", {"path": str(archive), "bytes": len(data),
           "sha256": sha(data), "complete_prefix": True, "errors_before_archive_receipt": list(ERRORS)})
except BaseException:
    error("archive")
summary = {"passed": not ERRORS, "root": str(ROOT), "job_id": JOB_BEFORE,
           "source_files": len(ROWS), "errors": ERRORS,
           "wall_seconds": time.monotonic() - STARTED}
print(json.dumps(summary, sort_keys=True), flush=True)
raise SystemExit(0 if not ERRORS else 1)
