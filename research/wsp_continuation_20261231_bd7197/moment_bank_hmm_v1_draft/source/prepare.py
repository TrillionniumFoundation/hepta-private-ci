"""Metadata-only compile and source freeze; never import experiment.py."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import os
from pathlib import Path
import platform

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    "source/experiment.py", "source/prepare.py", "source/CONFIG.json",
    "source/PROTOCOL_ZH.md", "source/DERIVATION_ZH.md",
]

def main():
    if (ROOT / "actual_once").exists():
        raise RuntimeError("A scientific output directory already exists")
    if platform.system() != "Linux":
        raise RuntimeError("The frozen limits and RSS units require Linux")
    configuration = json.loads((ROOT / "source/CONFIG.json").read_bytes())
    entries = []
    compiled = 0
    for relative in FILES:
        data = (ROOT / relative).read_bytes()
        if relative.endswith(".py"):
            compile(data, str(ROOT / relative), "exec", dont_inherit=True, optimize=0)
            compiled += 1
        entries.append({"path": relative, "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest()})
    if len(entries) != 5 or compiled != 2:
        raise RuntimeError("Unexpected source closure")
    if configuration["execution_id"] != "bd719729-moment-bank-hmm-v1-once":
        raise RuntimeError("Experiment identity mismatch")
    free = os.statvfs(ROOT)
    free_bytes = free.f_bavail*free.f_frsize
    if free_bytes < configuration["resources"]["minimum_free_disk_bytes_before_intent"]:
        raise RuntimeError("Insufficient scratch space; no scientific intent or execution created")
    obj = {
        "schema": "hepta.moment-bank-hmm.source-freeze.v1",
        "execution_id": configuration["execution_id"],
        "source_files": entries, "configuration": configuration,
        "python_version": sys.version, "python_executable": sys.executable,
        "platform": platform.platform(), "optimization_level": sys.flags.optimize,
        "compiled_source_files": compiled, "source_imports": 0,
        "scientific_executions": 0, "model_calls": 0, "reference_calls": 0,
        "head_calls": 0, "native_calls": 0,
        "free_disk_bytes_at_metadata_preparation": free_bytes,
        "source_review_required_before_dispatch": True,
        "real_external_exit_required_for_any_execution_success_claim": True,
    }
    path = ROOT / "SOURCE_FREEZE.json"
    data = (json.dumps(obj, indent=2, sort_keys=True)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise RuntimeError("Freeze readback mismatch")
    for item in entries:
        raw = (ROOT / item["path"]).read_bytes()
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise RuntimeError("Source changed during metadata freeze")
    fd = os.open(ROOT, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({"status": "FROZEN_NOT_DISPATCHED", "path": str(path),
                      "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                      "compiled_source_files": compiled, "scientific_executions": 0}))

if __name__ == "__main__":
    main()
