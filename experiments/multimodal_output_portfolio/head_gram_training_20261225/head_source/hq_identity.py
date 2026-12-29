"""Standard-library admission, including the exact post-qualification input seal."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

PYTHON = "/usr/bin/python3.14"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def record(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def hex_id(value, length):
    if type(value) is not str or len(value) != length or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("A lowercase immutable identity is required")
    return value


def sources(root, expected):
    hex_id(expected, 64)
    root = Path(root).resolve()
    raw = (root/"SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("The complete new source manifest differs")
    files = json.loads(raw)["files"]
    for name, wanted in files.items():
        path = root/name
        if path.is_symlink() or not path.resolve().is_relative_to(root) or record(path) != wanted:
            raise ValueError("A source member differs: " + name)
    return {"manifest_sha256": expected, "files": files}


def environment():
    executable = Path(sys.executable).resolve()
    result = {"implementation": platform.python_implementation(), "python": platform.python_version(),
        "executable": str(executable), "executable_sha256": record(executable)["sha256"],
        "numpy": importlib.metadata.version("numpy"),
        "threads": {k: os.environ.get(k) for k in THREADS}, "dont_write_bytecode": sys.dont_write_bytecode}
    if (result["implementation"] != "CPython" or result["python"] != "3.14.4"
            or executable != Path(PYTHON) or result["executable_sha256"] != PYTHON_SHA
            or result["numpy"] != "2.3.5" or not sys.dont_write_bytecode
            or any(x != "1" for x in result["threads"].values())):
        raise ValueError("The locked new host environment differs")
    return result


def qualified(root, manifest_sha, source_sha, runtime):
    root = Path(root).resolve()
    hex_id(manifest_sha, 64)
    raw = (root/"FILE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest_sha:
        raise ValueError("The approved first qualification manifest differs")
    files = json.loads(raw)["files"]
    for name, wanted in files.items():
        path = root/name
        if path.is_symlink() or not path.resolve().is_relative_to(root) or record(path) != wanted:
            raise ValueError("A first qualification original differs: " + name)
    result = json.loads((root/"data/RESULT.json").read_bytes())
    admission = json.loads((root/"ADMISSION.json").read_bytes())
    process = json.loads((root/"PROCESS.json").read_bytes())
    if (result.get("passed") is not True or result.get("role") != "qualify"
            or result.get("source_manifest") != source_sha or process.get("status") != "PASSED"
            or admission["environment"] != runtime or admission["source"]["manifest_sha256"] != source_sha):
        raise ValueError("A successful same-source, same-environment qualification is required")
    if files.get("data/ANCHOR.npz") != result["anchor"]:
        raise ValueError("The approved 847-word snapshot is not in the first result manifest")
    return result
