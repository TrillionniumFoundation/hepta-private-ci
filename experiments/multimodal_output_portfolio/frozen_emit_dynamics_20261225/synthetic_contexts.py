"""Generate only the named predeclared split when explicitly called."""
import hashlib
import numpy as np
from settings import SPLITS

def generate(name, visible, missing):
    if name not in SPLITS:
        raise ValueError("Unknown predeclared split")
    seed, count = SPLITS[name]
    visible, missing = np.asarray(visible), np.asarray(missing)
    expected_visible = ((np.indices((8, 8)).sum(axis=0) % 2) == 0).ravel()
    if (visible.shape != (64,) or missing.shape != (64,)
            or visible.dtype.kind != "b" or missing.dtype.kind != "b"
            or not np.array_equal(visible,expected_visible)
            or not np.array_equal(missing,~expected_visible)):
        raise ValueError("The original 64-element boolean checkerboard masks are required")
    rng = np.random.Generator(np.random.PCG64(seed))
    observed = np.zeros((count,64),dtype=np.float64)
    observed[:,visible] = .2+.6*rng.random((count,32))
    raw = observed.tobytes(order="C")
    return observed, {"split":name,"seed":seed,"count":count,
        "input_f64_sha256":hashlib.sha256(raw).hexdigest(),
        "generator":"NumPy PCG64; visible .2+.6*uniform; missing exactly zero"}
