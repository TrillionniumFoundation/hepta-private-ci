"""Read and bind installed numerical binaries before any registered fit."""

from contextlib import redirect_stdout
import hashlib
import io
from pathlib import Path
import platform
import re
import sys


def file_identity(path):
    path = Path(path).resolve()
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return {
        "path": str(path),
        "bytes": path.stat().st_size,
        "sha256": digest.hexdigest(),
    }


def collect(expected):
    import numpy as np
    import mpmath as mp

    compatible = bool(
        platform.python_version() == expected["python"]
        and mp.__version__ == expected["mpmath"]
        and re.fullmatch(r"2\.[0-9]+\.[0-9]+", np.__version__)
        and callable(np.linalg.lstsq)
        and callable(np.linalg.solve)
        and np.dtype(np.float64).itemsize == 8
        and np.finfo(np.float64).bits == 64
        and sys.float_info.radix == 2
        and sys.float_info.mant_dig == 53
        and sys.float_info.rounds == 1
    )
    capture = io.StringIO()
    with redirect_stdout(capture):
        np.show_config()
    paths = set()
    extensions = {}
    for name, module in tuple(sys.modules.items()):
        path = getattr(module, "__file__", None)
        if (
            name.startswith("numpy")
            and path
            and (".so" in path or path.endswith(".pyd"))
        ):
            resolved = str(Path(path).resolve())
            extensions[name] = resolved
            paths.add(resolved)
    maps = Path("/proc/self/maps")
    if maps.exists():
        for line in maps.read_text().splitlines():
            candidate = line.split()[-1]
            if (
                candidate.startswith("/")
                and ".so" in candidate
                and any(
                    token in candidate.lower() for token in ("numpy", "blas", "mkl")
                )
            ):
                if Path(candidate).is_file():
                    paths.add(str(Path(candidate).resolve()))
    return {
        "compatible": compatible,
        "python": platform.python_version(),
        "python_executable": file_identity(sys.executable),
        "numpy": np.__version__,
        "mpmath": mp.__version__,
        "numpy_init": file_identity(np.__file__),
        "mpmath_init": file_identity(mp.__file__),
        "numpy_extension_modules": extensions,
        "loaded_numpy_blas_binaries": [file_identity(path) for path in sorted(paths)],
        "numpy_configuration": capture.getvalue(),
        "required_apis": ["float64", "numpy.linalg.lstsq", "numpy.linalg.solve"],
        "scientific_loss_or_fit_calls": 0,
    }
