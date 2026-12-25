"""Pinned complete joint-law and fixed neural-driver reference; no data loading."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REFERENCE_PARENT = Path(os.environ.get("HEPTA_SOLVER_REFERENCE_ROOT", str(HERE.parent))).resolve()
REFERENCE = REFERENCE_PARENT/"hepta_conditional_target_law_20261225"
SOURCE_COMMIT = "d062b73b645cf53987694813db3e3afd94c9e99c"
RESULT_COMMIT = "0b110a34dcca4b2c84946009edd80248f28f5914"
MANIFEST_SHA = "c9097bfa22146be0329c913b43b1b7ecc5ebadda1261c8e062c1bd404e97cbc4"
QUALIFICATION_SHA = "e45effd5cca4fd5f60bf3e6cc5738ff15441fd53e68a657f885a9186ad3babf5"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


receipt_path = REFERENCE/"results/qualification_v1/qualification.json"
if sha(REFERENCE/"SOURCE_MANIFEST.json") != MANIFEST_SHA or sha(receipt_path) != QUALIFICATION_SHA:
    raise RuntimeError("The qualified conditional-target reference identity changed")
receipt = json.loads(receipt_path.read_bytes())
if receipt["status"] != "passed" or receipt["benchmark_rows_read"] != 0:
    raise RuntimeError("The conditional-target reference lacks the required synthetic qualification")
REFERENCE_SOURCES = receipt["source_sha256"]
for name, digest in REFERENCE_SOURCES.items():
    if sha(REFERENCE/name) != digest:
        raise RuntimeError("Qualified terminal dependency changed: "+name)
sys.path.insert(0, str(REFERENCE))


def checked(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != REFERENCE/(name+".py"):
        raise RuntimeError("Conflicting qualified module origin: "+name)
    return module


dep = checked("conditional_dependencies")
target_law = checked("target_law")
old_terminal = checked("conditional_terminal")
model, q, driver = dep.model, dep.q, dep.driver


def source_paths():
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_bytes())
    paths = {name: (HERE/name, info["sha256"]) for name, info in manifest["files"].items()}
    for name, digest in REFERENCE_SOURCES.items():
        paths[str(Path("../hepta_conditional_target_law_20261225")/name)] = (REFERENCE/name, digest)
    paths["../hepta_conditional_target_law_20261225/SOURCE_MANIFEST.json"] = (REFERENCE/"SOURCE_MANIFEST.json", MANIFEST_SHA)
    paths["../hepta_conditional_target_law_20261225/results/qualification_v1/qualification.json"] = (receipt_path, QUALIFICATION_SHA)
    return paths


def source_identity():
    result = {}
    for name, (path, digest) in source_paths().items():
        if sha(path) != digest:
            raise RuntimeError("Solver or qualified reference changed: "+name)
        result[name] = digest
    return result
