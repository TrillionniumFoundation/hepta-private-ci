"""Standard-library-only source and exact local environment admission."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

PYTHON = "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12"
PYTHON_SHA256 = "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"
THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def file_record(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def sources(root, expected):
    root = Path(root).resolve()
    manifest_path = root/"SOURCE_MANIFEST.json"
    actual = file_record(manifest_path)
    if actual["sha256"] != expected:
        raise ValueError("The complete published source manifest differs")
    manifest = json.loads(manifest_path.read_text())
    for name, record in manifest["files"].items():
        candidate = root/name
        path = candidate.resolve()
        if not path.is_relative_to(root) or candidate.is_symlink() or file_record(path) != record:
            raise ValueError("Source member differs: "+name)
    return {"manifest": actual, "files": manifest["files"]}


def environment():
    executable = Path(sys.executable).resolve()
    record = {"implementation": platform.python_implementation(), "python": platform.python_version(),
              "executable": str(executable), "python_executable": file_record(executable),
              "numpy": importlib.metadata.version("numpy"),
              "threads": {key: os.environ.get(key) for key in THREAD_KEYS},
              "dontwritebytecode": os.environ.get("PYTHONDONTWRITEBYTECODE")}
    if (record["implementation"] != "CPython" or record["python"] != "3.12.16"
            or executable != Path(PYTHON).resolve() or record["numpy"] != "2.3.5"
            or record["python_executable"]["sha256"] != PYTHON_SHA256
            or any(record["threads"][key] != "1" for key in THREAD_KEYS)
            or record["dontwritebytecode"] != "1"):
        raise ValueError("The frozen local synthetic qualification environment differs")
    return record
