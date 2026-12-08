"""Pins for the exact public learner dependency closure, without private fixture data."""

import hashlib
import importlib
from pathlib import Path
import platform
import sys


ROOT = Path(__file__).resolve().parent
FILES = ("__init__.py", "store.py", "public_exposure.py", "public_belief.py",
    "public_child_identity.py", "public_child.py")
STDLIB = ("collections", "hashlib", "json", "json.decoder", "json.encoder", "json.scanner",
    "re", "re._compiler", "re._constants", "re._parser", "pathlib", "platform", "_json", "_hashlib")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity():
    if platform.python_implementation() != "CPython":
        raise ValueError("declared CPython integer semantics required")
    sources = {}
    for name in FILES:
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("public runtime source link or escape")
        sources[name] = sha(path.read_bytes())
    libraries = {}
    for name in STDLIB:
        module = importlib.import_module(name)
        origin = module.__spec__.origin
        if origin in ("built-in", "frozen"):
            libraries[name] = dict(kind=origin)
        elif getattr(module, "__file__", None):
            libraries[name] = dict(kind="file", sha256=sha(Path(module.__file__).read_bytes()))
        else:
            raise ValueError("unrecognized declared runtime dependency")
    return dict(schema="hepta.public-tool-child-identity.v1", project_module_sha256=sources,
        runtime=dict(implementation=platform.python_implementation(), python_version=sys.version,
            executable_sha256=sha(Path(sys.executable).read_bytes()), byteorder=sys.byteorder,
            optimize=sys.flags.optimize, declared_stdlib_modules=libraries),
        scope="declared project closure/interpreter/modules; not an OS sandbox or native custody certificate")
