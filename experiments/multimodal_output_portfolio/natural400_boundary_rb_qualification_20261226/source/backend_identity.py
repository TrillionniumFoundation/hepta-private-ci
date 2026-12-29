"""Observed CPython math-module provenance; not a libm accuracy proof."""
import hashlib
from importlib.machinery import BuiltinImporter, ExtensionFileLoader
import math
from pathlib import Path
import sys


def describe():
    spec = math.__spec__
    if spec is None or spec.name != "math":
        raise ValueError("Expected actual math ModuleSpec")
    filename = getattr(math, "__file__", None)
    if spec.origin == "built-in":
        if (spec.loader is not BuiltinImporter or "math" not in sys.builtin_module_names
                or spec.has_location or filename is not None):
            raise ValueError("Inconsistent built-in math identity")
        module = {"kind": "built-in", "origin": spec.origin, "loader": "BuiltinImporter",
                  "module_file": None}
    else:
        if not isinstance(spec.loader, ExtensionFileLoader) or not spec.has_location or not filename:
            raise ValueError("Explicit CPython extension math module required")
        path, origin = Path(filename).resolve(), Path(spec.origin).resolve()
        if path != origin:
            raise ValueError("Extension ModuleSpec/file binding differs")
        raw = path.read_bytes()
        module = {"kind": "extension", "origin": str(origin), "loader": "ExtensionFileLoader",
                  "module_file": {"path": str(path), "bytes": len(raw),
                                  "sha256": hashlib.sha256(raw).hexdigest()}}
    functions = {}
    for name in ("exp", "erfc", "sqrt", "fsum"):
        value = getattr(math, name)
        if getattr(value, "__module__", None) != "math" or getattr(value, "__name__", None) != name:
            raise ValueError("Expected named standard math callable")
        functions[name] = {"module": value.__module__, "name": value.__name__,
                           "python_type": type(value).__module__ + "." + type(value).__name__}
    executable = Path(sys.executable).resolve()
    return {"module": module, "functions": functions,
            "python": sys.version, "platform": sys.platform, "executable": str(executable),
            "executable_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
            "transitive_native_libraries_not_exhaustively_pinned": True,
            "ordinary_f64_observed_backend_not_correct_rounding_or_outward_proof": True}
