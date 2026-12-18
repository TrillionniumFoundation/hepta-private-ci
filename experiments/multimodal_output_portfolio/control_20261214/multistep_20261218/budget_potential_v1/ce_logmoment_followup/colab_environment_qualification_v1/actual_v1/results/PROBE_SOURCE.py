import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys

observed = {
    "python_version": platform.python_version(),
    "python_full": sys.version,
    "executable": str(Path(sys.executable).resolve()),
    "implementation": sys.implementation.name,
    "platform": platform.platform(),
    "machine": platform.machine(),
    "byteorder": sys.byteorder,
    "float_info": {"mant_dig": sys.float_info.mant_dig,
                   "max_exp": sys.float_info.max_exp, "radix": sys.float_info.radix},
    "limits": {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
               "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
               "file_size": list(resource.getrlimit(resource.RLIMIT_FSIZE))},
    "scientific_cases": 0, "model_calls": 0, "fit_calls": 0,
    "mpmath_imported": False, "package_installations": 0,
}
try:
    dist = importlib.metadata.distribution("mpmath")
    observed["mpmath_version"] = dist.version
    selected = sorted(str(name) for name in (dist.files or ())
                      if str(name).startswith("mpmath/") and str(name).endswith(".py"))
    if not selected or len(selected) > 256:
        raise ValueError("mpmath Python file count outside qualification bound")
    total, binding = 0, {}
    for name in selected:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Non-relative package metadata entry")
        path = Path(dist.locate_file(name))
        if path.is_symlink() or not path.is_file():
            raise ValueError("Package source is not an ordinary non-symlink file")
        with path.open("rb") as stream:
            raw = stream.read(4194305-total)
        total += len(raw)
        if total > 4194304:
            raise ValueError("mpmath source exceeds 4 MiB qualification bound")
        binding[name] = hashlib.sha256(raw).hexdigest()
    canonical = json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()
    observed["mpmath_source_binding"] = binding
    observed["mpmath_source_binding_sha256"] = hashlib.sha256(canonical).hexdigest()
    observed["mpmath_source_bytes"] = total
except Exception as exc:
    observed["mpmath_metadata_error"] = {"type": type(exc).__name__, "message": str(exc)}
print(json.dumps(observed, sort_keys=True, allow_nan=False), flush=True)
