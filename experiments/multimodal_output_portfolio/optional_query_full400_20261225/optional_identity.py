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


def record(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def sources(root, expected):
    root = Path(root).resolve()
    manifest_path = root/"SOURCE_MANIFEST.json"
    actual = record(manifest_path)
    if actual["sha256"] != expected:
        raise ValueError("The complete optional-query source manifest differs")
    manifest = json.loads(manifest_path.read_text())
    for name, wanted in manifest["files"].items():
        candidate = root/name
        if (candidate.is_symlink() or not candidate.resolve().is_relative_to(root)
                or record(candidate) != wanted):
            raise ValueError("A source member differs: "+name)
    return {"manifest": actual, "files": manifest["files"]}


def environment():
    executable = Path(sys.executable).resolve()
    result = {"implementation": platform.python_implementation(), "python": platform.python_version(),
        "executable": str(executable), "executable_identity": record(executable),
        "numpy": importlib.metadata.version("numpy"),
        "threads": {key: os.environ.get(key) for key in THREAD_KEYS},
        "dontwritebytecode": os.environ.get("PYTHONDONTWRITEBYTECODE")}
    if (result["implementation"] != "CPython" or result["python"] != "3.12.16"
            or executable != Path(PYTHON).resolve() or result["numpy"] != "2.3.5"
            or result["executable_identity"]["sha256"] != PYTHON_SHA256
            or any(value != "1" for value in result["threads"].values())
            or result["dontwritebytecode"] != "1"):
        raise ValueError("The fixed local synthetic environment differs")
    return result

