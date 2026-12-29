"""Stdlib-only admission of the unchanged complete finite reference closure."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

REFERENCE_COMMIT = "a83672d2114c7599eccb380174acea756edcc9cc"
REFERENCE_MANIFEST = "5421ac5fd780467003adc8819ec1d907538a4aff31e810c290a32e907d3eb380"
REFERENCE = Path(__file__).resolve().parent.parent / "fixed_law_vector_reference_20261225"
MODULES = ("vector_contracts", "vector_recording", "vector_admission", "vector_kernel",
           "vector_solver", "vector_promises")


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verify_source(root, expected):
    root = Path(root).resolve()
    manifest = root / "SOURCE_MANIFEST.json"
    if identity(manifest)["sha256"] != expected:
        raise ValueError("The complete source manifest differs")
    rows = json.loads(manifest.read_bytes())["files"]
    for name, binding in rows.items():
        member = root / name
        if (Path(name).is_absolute() or ".." in Path(name).parts or member.is_symlink()
                or not member.resolve().is_relative_to(root) or identity(member) != binding):
            raise ValueError("An exact source member differs: " + name)
    return rows


def reference():
    verify_source(REFERENCE, REFERENCE_MANIFEST)
    for name in MODULES:
        if name in sys.modules and Path(sys.modules[name].__file__).resolve() != REFERENCE / (name + ".py"):
            raise ValueError("An incompatible reference module is already loaded: " + name)
    path = str(REFERENCE)
    if path not in sys.path:
        sys.path.insert(0, path)
    loaded = {}
    for name in MODULES:
        module = importlib.import_module(name)
        if Path(module.__file__).resolve() != REFERENCE / (name + ".py"):
            raise ValueError("The reference import resolved outside the admitted closure")
        loaded[name.removeprefix("vector_")] = module
    return SimpleNamespace(**loaded)
