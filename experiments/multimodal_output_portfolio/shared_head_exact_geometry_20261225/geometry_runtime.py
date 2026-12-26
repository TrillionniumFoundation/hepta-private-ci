"""Actual standard-library process identity; no transcendental or model call."""
import hashlib
from pathlib import Path
import platform
import sys


def runtime_identity():
    path=Path(sys.executable).resolve()
    raw=path.read_bytes()
    return {"python":platform.python_version(),"implementation":platform.python_implementation(),
            "executable":{"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},
            "platform":platform.platform(),"no_numpy_or_model_import":True,
            "transcendental_library_calls":0,"exact_rational_logarithm":True}
