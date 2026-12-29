"""Byte identity and environment admission before any scientific import."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(expected_manifest):
    manifest_path = HERE / "SOURCE_MANIFEST.json"
    if digest(manifest_path) != expected_manifest:
        raise ValueError("The externally frozen source manifest differs")
    manifest = json.loads(manifest_path.read_bytes())
    for name, row in manifest["execution_files"].items():
        path = HERE / name
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise ValueError("Frozen execution source changed: " + name)
    inputs = json.loads((HERE / "INPUT_MANIFEST.json").read_bytes())
    for name, row in inputs["files"].items():
        path = HERE / name
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise ValueError("Frozen physical or HIA input changed: " + name)
    environment = {
        "python": platform.python_version(),
        "numpy": importlib.metadata.version("numpy"),
        "machine": platform.machine(),
        "system": platform.system(),
        "byteorder": sys.byteorder,
        "platform": platform.platform(),
        "executable": sys.executable,
    }
    protocol = json.loads((HERE / "PROTOCOL.json").read_bytes())
    for name, value in protocol["required_environment"].items():
        if environment[name] != value:
            raise ValueError("The frozen reference environment differs: " + name)
    return {"source_manifest_sha256": expected_manifest,
            "input_manifest_sha256": digest(HERE / "INPUT_MANIFEST.json"),
            "input_files": len(inputs["files"]), "environment": environment}


def load_upstream():
    import importlib
    reference = HERE / "inputs/reference/weighted_floor_constrained_recovery_v2_20261225"
    sys.path.insert(0, str(HERE / "inputs"))
    sys.path.insert(0, str(reference))
    result = {}
    for name in ("root_dependencies", "observable_policy", "policy_compiler",
                 "execution_checks", "verify_execution"):
        module = importlib.import_module(name)
        if Path(module.__file__).resolve() != reference / (name + ".py"):
            raise RuntimeError("A conflicting frozen module was imported: " + name)
        result[name] = module
    result["original_identity"] = result["verify_execution"].identity()
    return result
