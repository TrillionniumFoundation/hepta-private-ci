"""Explicit observed Python and math identity; no numerical qualification here."""
import hashlib
import importlib.machinery
import math
import os
from pathlib import Path
import platform
import sys
from head_edit_filesystem import file_sha

PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"

def identity():
    executable = Path(sys.executable).resolve(strict=True)
    if (platform.python_implementation() != "CPython" or platform.python_version() != "3.14.4"
            or str(executable) != "/usr/bin/python3.14" or file_sha(executable) != PYTHON_SHA):
        raise ValueError("The previously observed exact CPython executable is required")
    spec = getattr(math, "__spec__", None)
    if spec is None or spec.name != "math":
        raise ValueError("The math module specification is absent")
    if spec.origin == "built-in":
        if (spec.loader is not importlib.machinery.BuiltinImporter or "math" not in sys.builtin_module_names
                or spec.has_location or hasattr(math, "__file__")):
            raise ValueError("Invalid built-in math provenance")
        module = {"kind": "built-in", "origin": "built-in", "executable_sha256": PYTHON_SHA}
    elif isinstance(spec.loader, importlib.machinery.ExtensionFileLoader):
        origin = Path(spec.origin).resolve(strict=True)
        if not spec.has_location or origin != Path(math.__file__).resolve(strict=True):
            raise ValueError("Extension math origin differs")
        module = {"kind": "extension", "path": str(origin), "sha256": file_sha(origin)}
    else:
        raise ValueError("Unsupported math module loader")
    mappings = []
    for line in Path("/proc/self/maps").read_text().splitlines():
        path = line.split()[-1]
        if path.startswith("/") and Path(path).name.startswith("libm."):
            item = {"path": path, "sha256": file_sha(path)}
            if item not in mappings:
                mappings.append(item)
    runtime_names = sorted(x for x in os.environ if x.startswith("HEPTA_"))
    if runtime_names != ["HEPTA_RUNTIME_JOB_ID"] or not os.environ["HEPTA_RUNTIME_JOB_ID"]:
        raise ValueError("Preserve the normal process job identity and no additional HEPTA override")
    threads={name:os.environ.get(name) for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}
    if any(v!="1" for v in threads.values()):
        raise ValueError("All four frozen thread limits must be 1")
    return {"thread_limits":threads,"implementation": platform.python_implementation(), "version": platform.python_version(),
            "executable": str(executable), "executable_sha256": PYTHON_SHA,
            "math": module, "mapped_libm": mappings, "runtime_job": os.environ["HEPTA_RUNTIME_JOB_ID"],
            "native_HIA_calls": 0, "candidate_modules_imported_at_environment_check": False}
