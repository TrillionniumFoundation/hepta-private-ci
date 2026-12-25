"""Frozen direct-model dependencies and the two retained initialization identities."""
import hashlib
import importlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "hepta_initial_state_20261225"
DEPENDENCIES = {
    "qvi_batch.py": "40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca",
    "joint_model.py": "2af94dc4a8845e6a8f2286f9dcb8f8060022b152f9c80f30350eb37361290a7f",
    "train_qvi_study.py": "6c540f5389a846497da026f9639238354eb66573094314be04f1fae8cf4bfb16",
    "verify_joint_model.py": "fb3345ead1beaaf4e9b3e8591728fa61f0a848786b3acea6ea9ca4a3592aef2e",
}
INPUT_SHA = "da44c1aef01f0c1461c572e634a1a13dc798b0384eefb03e1511e4ff6773a40f"
INITIAL = {
    17: {"checkpoint": "f5a4fc938ee783f855c6e7160eb7489a307a6fe5066ab8c3c131a5a02baafd64",
         "summary": "329832e42e14811cf104972b036458a6be4587303e769ff722d6114bd839c81c"},
    71: {"checkpoint": "b2f5db2f804fa6c26d901cefc586b88acfe9eecfae93c7e9946a14c1e38c03f6",
         "summary": "fe980b0c4ea07a20d0865d06a2fda512e89cb5752ed03bc95133b484dda0e4f6"},
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def import_legacy(name):
    for filename, expected in DEPENDENCIES.items():
        if sha(BASE / filename) != expected:
            raise ValueError("Frozen direct dependency differs: " + filename)
    if str(BASE) not in sys.path:
        sys.path.insert(0, str(BASE))
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != BASE / (name + ".py"):
        raise ValueError("Conflicting direct dependency module")
    for filename in DEPENDENCIES:
        loaded = sys.modules.get(Path(filename).stem)
        if loaded is not None and Path(loaded.__file__).resolve() != BASE / filename:
            raise ValueError("A frozen dependency was imported from a different location")
    return module


def source_identity():
    manifest_path = ROOT / "SOURCE_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text())
    if manifest["schema"] != "hepta.direct-restart.source.v1" or manifest["dependencies"] != DEPENDENCIES:
        raise ValueError("The published restart source manifest is required")
    for name, expected in manifest["files"].items():
        path = ROOT / name
        if path.name != name or path.is_symlink() or not path.is_file():
            raise ValueError("One local regular source file required")
        if {"bytes": path.stat().st_size, "sha256": sha(path)} != expected:
            raise ValueError("Frozen restart source differs: " + name)
    for name, expected in DEPENDENCIES.items():
        if sha(BASE / name) != expected:
            raise ValueError("Frozen original source differs")
    return {"manifest_sha256": sha(manifest_path), "dependencies": dict(DEPENDENCIES)}


model = import_legacy("joint_model")
