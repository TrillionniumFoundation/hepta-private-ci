"""Load the unchanged scientific core only after checking the frozen source hashes."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1]/"persistent_passage_20261225"


def load(name):
    manifest = json.loads((HERE/"ORIGINAL_SNAPSHOT.json").read_text())
    entry = next(x for x in manifest["files"] if x["path"] == name+".py")
    path = SOURCE/entry["path"]
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != entry["sha256"]:
        raise RuntimeError("original scientific source changed: "+name)
    module_name = "hcsn_persistent_review_"+name
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module
