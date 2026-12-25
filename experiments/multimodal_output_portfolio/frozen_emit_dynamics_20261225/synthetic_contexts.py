"""Generate only the named predeclared split when explicitly called."""
import hashlib
import numpy as np
from settings import SPLITS

def generate(name, visible, missing):
    if name not in SPLITS:
        raise ValueError("Unknown predeclared split")
    seed, count = SPLITS[name]
    visible, missing = np.asarray(visible), np.asarray(missing)
    if (visible.shape != (32,) or missing.shape != (32,)
            or visible.dtype.kind not in "iu" or missing.dtype.kind not in "iu"
            or set(map(int,visible)) & set(map(int,missing))
            or set(map(int,visible)) | set(map(int,missing)) != set(range(64))):
        raise ValueError("The original 32/32 mask is required")
    rng = np.random.Generator(np.random.PCG64(seed))
    observed = np.zeros((count,64),dtype=np.float64)
    observed[:,visible] = .2+.6*rng.random((count,32))
    raw = observed.tobytes(order="C")
    return observed, {"split":name,"seed":seed,"count":count,
        "input_f64_sha256":hashlib.sha256(raw).hexdigest(),
        "generator":"NumPy PCG64; visible .2+.6*uniform; missing exactly zero"}
