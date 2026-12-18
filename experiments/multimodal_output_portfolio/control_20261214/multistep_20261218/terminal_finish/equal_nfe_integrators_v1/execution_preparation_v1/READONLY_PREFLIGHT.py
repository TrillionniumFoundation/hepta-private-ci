"""Read-only exact-asset/environment preflight; no model modules are imported."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import shutil
import sys
import time
from datetime import datetime, timezone

ASSET = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
PREFIX = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2")
FINISH = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-finish-5a5f5233-81f0-v1")
DESTINATION = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-equal-nfe-63c8b045-81f0-v1")
EXPECTED_PROTOCOL = "18500275edb7958ae738df4874fad7d008f6024800cf9df88362f5407fe2a78c"
COMMIT = "63c8b045b4478c9899cd1198a450214af02670c4"
began = time.monotonic()
report = {"schema": "muni-equal-nfe-readonly-preflight-v1", "complete": False,
          "started_utc": datetime.now(timezone.utc).isoformat(), "source_commit": COMMIT,
          "files": [], "model_imports": 0, "model_calls": 0, "filesystem_writes_by_probe": 0}

def hashed(path, expected):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1048576):
            digest.update(chunk)
            size += len(chunk)
    actual = digest.hexdigest()
    if actual != expected:
        raise ValueError("Frozen input differs: " + str(path))
    report["files"].append({"path": str(path), "bytes": size, "sha256": actual})

def git_hash(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

try:
    raw = sys.stdin.buffer.read(1048577)
    if len(raw) > 1048576:
        raise ValueError("Input exceeds one MiB")
    bundle = json.loads(raw)
    protocol_raw = bundle["files"]["PROTOCOL.json"].encode()
    if bundle["source_commit"] != COMMIT or hashlib.sha256(protocol_raw).hexdigest() != EXPECTED_PROTOCOL:
        raise ValueError("Expected published protocol required")
    protocol = json.loads(protocol_raw)
    for name, expected in protocol["source_git_blobs"].items():
        if git_hash(bundle["files"][name].encode()) != expected:
            raise ValueError("Published source differs: " + name)
    if sys.platform != "linux" or Path(sys.prefix).resolve() != (ASSET / "venv").resolve():
        raise ValueError("Exact existing Linux venv required")
    versions = {name: importlib.metadata.version(name) for name in protocol["runtime"]["packages"]}
    if versions != protocol["runtime"]["packages"] or platform.python_version() != protocol["runtime"]["python"]:
        raise ValueError("Original Python and dependency versions required")
    if DESTINATION.exists():
        raise FileExistsError("Proposed create-only namespace already exists")
    pp_path = PREFIX / "sources/PROTOCOL.json"
    hashed(pp_path, protocol["prefix_protocol_sha256"])
    pp = json.loads(pp_path.read_bytes())
    for name, expected in pp["new_sources"].items():
        hashed(PREFIX / "sources" / name, expected)
    for name, expected in pp["cached_sources"].items():
        hashed(ASSET / name, expected)
    admission_path = ASSET / pp["original_admission_relative_path"]
    hashed(admission_path, pp["original_admission_sha256"])
    admission = json.loads(admission_path.read_bytes())
    if admission["package_versions"] != versions or admission["route"] != "cpu_reference":
        raise ValueError("Original CPU admission differs")
    original = Path(admission["scientific_output"])
    for name, expected in pp["original_files"].items():
        hashed(original / name, expected)
    for name, expected in protocol["prefix_files"].items():
        hashed(PREFIX / name, expected)
    for name, expected in protocol["finish_files"].items():
        hashed(FINISH / name, expected)
    for name, expected in protocol["legacy_source_git_blobs"].items():
        data = (FINISH / "sources" / name).read_bytes()
        if git_hash(data) != expected:
            raise ValueError("Legacy frozen source differs: " + name)
        report["files"].append({"path": str(FINISH / "sources" / name), "bytes": len(data),
                                "sha256": hashlib.sha256(data).hexdigest(), "git_blob": expected})
    checkpoint = Path(admission["paths"]["muni_checkpoint"])
    pinned = next(item for item in admission["assets"] if item["path"] == str(checkpoint))
    hashed(checkpoint, pinned["sha256"])
    if checkpoint.stat().st_size != pinned["bytes"]:
        raise ValueError("Checkpoint length differs")
    free = shutil.disk_usage(DESTINATION.parent).free
    if free < 268435456:
        raise ValueError("Less than 256 MiB free for new results and preservation")
    report.update(complete=True, python=platform.python_version(), platform=platform.platform(),
                  venv=sys.prefix, versions=versions, package_code_bytes_rehashed=False,
                  original_scientific_output=str(original), destination=str(DESTINATION),
                  destination_absent=True, free_disk_bytes=free,
                  free_disk_is_reservation=False, checkpoint_file_bytes=pinned["bytes"],
                  checkpoint_file_sha256=pinned["sha256"], decoder_tensors_loaded_or_rehashed=False,
                  source_input_sha256=hashlib.sha256(raw).hexdigest())
except BaseException as exc:
    report.update(error_type=type(exc).__name__, error=str(exc))
report["elapsed_seconds"] = time.monotonic() - began
report["finished_utc"] = datetime.now(timezone.utc).isoformat()
print(json.dumps(report, sort_keys=True), flush=True)
raise SystemExit(0 if report["complete"] else 4)
