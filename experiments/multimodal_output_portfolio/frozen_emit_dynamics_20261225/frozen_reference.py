"""Read exact source identities before importing the original scientific closure."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from settings import REFERENCE_MANIFEST

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load(reference_directory):
    root = Path(reference_directory).resolve()
    if digest(root/"SOURCE_MANIFEST.json") != REFERENCE_MANIFEST:
        raise ValueError("The complete published weighted-root source manifest differs")
    manifest = json.loads((root/"SOURCE_MANIFEST.json").read_bytes())
    checked = {}
    for name, row in manifest["execution_files"].items():
        path = root/name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("Unsafe root source member")
        expected = row["sha256"] if isinstance(row,dict) else row
        if digest(path) != expected:
            raise ValueError("Frozen original source changed: "+name)
        checked[name] = expected
    for name, expected in manifest["reference_files"].items():
        path = root/name
        if path.is_symlink() or not path.resolve().is_relative_to(root.parent):
            raise ValueError("Frozen closure escaped the declared parent")
        if digest(path) != expected:
            raise ValueError("Frozen upstream source changed: "+name)
        checked[name] = expected
    sys.path.insert(0,str(root))
    def module(name):
        existing = sys.modules.get(name)
        if existing is not None and Path(existing.__file__).resolve() != root/(name+".py"):
            raise ValueError("An incompatible original module is already loaded")
        value = importlib.import_module(name)
        if Path(value.__file__).resolve() != root/(name+".py"):
            raise ValueError("Incorrect original module resolution")
        return value
    result = SimpleNamespace(root=root, source_id=REFERENCE_MANIFEST, checked_files=checked,
        core=module("weighted_control_core"), adjoint=module("weighted_control_adjoint"),
        objective=module("weighted_control_objective"), dep=module("weighted_control_dependencies"),
        signal=module("weighted_visible_kernel"), support=module("weighted_control_qualification_support"),
        runtime=module("weighted_control_runtime"))
    if result.dep.source_identity() != manifest["reference_files"]:
        raise ValueError("The imported dependency closure differs")
    return result

def unchanged(reference):
    if digest(reference.root/"SOURCE_MANIFEST.json") != REFERENCE_MANIFEST:
        raise ValueError("Original manifest changed during execution")
    for name,expected in reference.checked_files.items():
        if digest(reference.root/name) != expected:
            raise ValueError("Original source changed during execution: "+name)
    return reference.source_id
