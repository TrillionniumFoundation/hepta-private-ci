"""Pre-import closure verification; no network, assets, or model initialization."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

REFERENCE_SHA = "94708180c32015a1358dcf739fcb205d631cb43662d8f0608813dc1eb97ae0a8"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def load(closure_parent):
    here = Path(__file__).resolve().parent
    binding = json.loads((here / "UPSTREAM_BINDING.json").read_bytes())
    parent = Path(closure_parent).resolve(strict=True)
    for item in binding["closure_members"]:
        relative = Path(item["closure_path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Unsafe closure path")
        p = parent / relative
        if (p.is_symlink() or not p.resolve(strict=True).is_relative_to(parent)
                or digest(p.read_bytes()) != item["sha256"]):
            raise ValueError("Frozen upstream closure changed: " + str(relative))
    for item in binding["local_vendor"]:
        p = here / item["path"]
        if p.is_symlink() or digest(p.read_bytes()) != item["sha256"]:
            raise ValueError("Frozen local vendor changed")
    root = parent / "weighted_root_control_20261225"
    if digest((root / "SOURCE_MANIFEST.json").read_bytes()) != REFERENCE_SHA:
        raise ValueError("Incorrect original weighted-root identity")
    sys.path.insert(0, str(root))
    def module(name, directory):
        old = sys.modules.get(name)
        if old is not None and Path(old.__file__).resolve() != directory / (name + ".py"):
            raise ValueError("Incompatible module already loaded: " + name)
        m = importlib.import_module(name)
        if Path(m.__file__).resolve() != directory / (name + ".py"):
            raise ValueError("Wrong module resolution: " + name)
        return m
    ref = SimpleNamespace(
        core=module("weighted_control_core", root),
        objective=module("weighted_control_objective", root),
        adjoint=module("weighted_control_adjoint", root),
        dep=module("weighted_control_dependencies", root),
        support=module("weighted_control_qualification_support", root),
        signal=module("weighted_visible_kernel", root),
        runtime=module("weighted_control_runtime", root))
    original = json.loads((root / "SOURCE_MANIFEST.json").read_bytes())
    if ref.dep.source_identity() != original["reference_files"]:
        raise ValueError("Imported reference identity differs")
    vendor = here / "vendor"
    sys.path.insert(0, str(vendor))
    ext = SimpleNamespace(objective=module("external_objective", vendor),
                          adjoint=module("external_adjoint", vendor),
                          counting=module("counting", vendor))
    return ref, ext
