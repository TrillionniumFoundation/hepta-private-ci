"""Use exact existing fit words; new split generation requires explicit phase."""
import hashlib
from pathlib import Path
import numpy as np
from anchor import validate_observed
from feasible_config import FIT_FILE_SHA256,FIT_WORDS_SHA256,NEW_SPLITS

def load_fit(path,reference):
    path = Path(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != FIT_FILE_SHA256:
        raise ValueError("The exact prior 16-row fit file is required")
    value = np.load(path,allow_pickle=False)
    validate_observed(value,reference)
    digest = hashlib.sha256(value.tobytes(order="C")).hexdigest()
    if value.shape != (16,64) or digest != FIT_WORDS_SHA256:
        raise ValueError("Original fit F64 words differ")
    return value,{"split":"fit","seed":20261225031,"count":16,"input_f64_sha256":digest,
                  "reused_previous_fit":True,"new_rng_draws":0}

def generate(name,reference):
    if name not in NEW_SPLITS:
        raise ValueError("Only the two predeclared new post-seal splits may be generated")
    visible,missing = reference.core.VISIBLE,reference.core.MISSING
    expected = ((np.indices((8,8)).sum(axis=0)%2)==0).ravel()
    if (visible.shape != (64,) or missing.shape != (64,)
            or visible.dtype.kind != "b" or missing.dtype.kind != "b"
            or not np.array_equal(visible,expected) or not np.array_equal(missing,~expected)):
        raise ValueError("Original 64-bit boolean checkerboard ABI required")
    seed,count = NEW_SPLITS[name]
    generator = np.random.Generator(np.random.PCG64(seed))
    observed = np.zeros((count,64),dtype=np.float64)
    observed[:,visible] = .2+.6*generator.random((count,32))
    validate_observed(observed,reference)
    return observed,{"split":name,"seed":seed,"count":count,
        "input_f64_sha256":hashlib.sha256(observed.tobytes(order="C")).hexdigest(),
        "generator":"NumPy PCG64; visible .2+.6*uniform; missing zero",
        "same_synthetic_law_new_task_cohort":True}
