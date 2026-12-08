"""The public-only dependency closure and declared CPython semantics for this epoch."""

import importlib
from pathlib import Path
import platform
import sys
import unicodedata

from .common import sha


ROOT = Path(__file__).resolve().parent
FILES = ("__init__.py", "common.py", "exposure.py", "belief.py", "planner.py", "child_identity.py", "child.py")
STDLIB = ("argparse", "collections", "hashlib", "json", "json.decoder", "json.encoder", "json.scanner",
    "re", "re._compiler", "re._constants", "re._parser", "pathlib", "platform", "unicodedata", "_json", "_hashlib", "time")


def identity():
    if platform.python_implementation() != "CPython":
        raise ValueError("declared CPython exact integer semantics required")
    sources = {}
    for name in FILES:
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("public source link or escape")
        sources[name] = sha(path.read_bytes())
    modules = {}
    for name in STDLIB:
        module = importlib.import_module(name)
        origin = module.__spec__.origin
        if origin in ("built-in", "frozen"):
            modules[name] = dict(kind=origin)
        elif getattr(module, "__file__", None):
            modules[name] = dict(kind="file", sha256=sha(Path(module.__file__).read_bytes()))
        else:
            raise ValueError("unrecognized declared runtime module")
    return dict(schema="hepta.public-stage-cas-child-identity.v2", project_module_sha256=sources,
        runtime=dict(implementation=platform.python_implementation(), python_version=sys.version,
            executable_sha256=sha(Path(sys.executable).read_bytes()), unicode_version=unicodedata.unidata_version,
            byteorder=sys.byteorder, optimize=sys.flags.optimize, declared_stdlib_modules=modules),
        scope="only declared public modules/interpreter/runtime; not OS isolation or native custody")
