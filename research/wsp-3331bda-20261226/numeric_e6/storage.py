"""Fixed arithmetic profile for one two-layer E6 policy. Arrays carry FP32 values."""
import os
for thread_key in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[thread_key] = "1"

import numpy as np

KEYS = ("w1", "b1", "w2", "b2")
TYPES = ("f32", "f16", "bf16")


def store(x, kind):
    f = np.asarray(x, dtype=np.float32)
    if kind == "f32":
        return f
    if kind == "f16":
        return f.astype(np.float16).astype(np.float32)
    if kind == "bf16":
        u = f.view(np.uint32)
        # Round nearest, ties to even, after the conversion to FP32.
        carry = (u >> np.uint32(16)) & np.uint32(1)
        t = ((u + np.uint32(32767) + carry) & np.uint32(0xffff0000))
        # Preserve infinities and NaNs even when all nonzero mantissa bits drop.
        return np.where(np.isfinite(f), t.view(np.float32), f)
    raise ValueError(kind)


def encode(x, kind):
    """Signed monotonically ordered code, identifying +0 with -0."""
    f = store(x, kind)
    if not np.isfinite(f).all():
        raise ValueError("nonfinite word")
    if kind == "f16":
        z = np.abs(f).astype(np.float16).view(np.uint16)
    else:
        z = np.abs(f).view(np.uint32)
        if kind == "bf16":
            z = z >> np.uint32(16)
    i = z.astype(np.int64)
    return np.where(f < 0, -i, i)


def decode(i, kind):
    i = np.asarray(i, dtype=np.int64)
    if kind == "f16":
        z = np.abs(i).astype(np.uint16).view(np.float16).astype(np.float32)
    elif kind in ("f32", "bf16"):
        z = (np.abs(i).astype(np.uint32) << np.uint32(16 if kind == "bf16" else 0))
        z = z.view(np.float32)
    else:
        raise ValueError(kind)
    return np.where(i < 0, -z, z)


def weights(p, kind):
    return {k: store(p[k], kind).copy() for k in KEYS}


def serial(products, bias, reverse=False):
    if reverse:
        products = products[..., ::-1]
    # This is ordered accumulation, unlike numpy.sum or BLAS.
    u = np.add.accumulate(products, axis=-1, dtype=np.float32)[..., -1]
    return np.add(u, bias, dtype=np.float32)


def activate(u, kind, native=False):
    z = np.tanh(u if native else u.astype(np.float64))
    return store(z, kind)


def forward(p, x, kind, reverse=False, native=False):
    x = store(x, kind)
    u = serial(x[:, None, :] * p["w1"], p["b1"], reverse)
    h = activate(u, kind, native)
    y = serial(h[:, None, :] * p["w2"], p["b2"], reverse)
    if y.dtype != np.float32 or not np.isfinite(y).all():
        raise ValueError("nonfinite or non-FP32 result")
    return y, h, u


def replace(p, proposal, kind):
    q = weights(p, kind)
    if proposal is not None:
        key, ix, value = proposal
        q[key][ix] = store(value, kind)
    return q
