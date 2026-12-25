"""One public scale per direction column and one scale per sufficient-statistic block."""
from math import sqrt

import numpy as np

from ..hidden_federated import wire as w

LEVELS = ("f64", "f32", "i16", "i8")
ARMS = tuple(f"{name}_{level}" for name in ("linear", "one") for level in LEVELS)+("one_b8", "fixed_f64")
TYPES = dict(f64=np.dtype("<f8"), f32=np.dtype("<f4"), i16=np.dtype("<i2"), i8=np.dtype("i1"))


def route(arm):
    name, fmt = arm.split("_")
    return name, ("i8" if fmt == "b8" else fmt), ("f64" if fmt == "b8" else fmt)


def size(count, fmt, columns=1):
    return count*TYPES[fmt].itemsize+(columns*8 if fmt.startswith("i") else 0)


def encode(values, fmt):
    a = np.asarray(values, dtype=float)
    if not np.isfinite(a).all():
        raise ArithmeticError("nonfinite input")
    dtype = TYPES[fmt]
    if fmt.startswith("f"):
        result = a.astype(dtype)
        if not np.isfinite(result).all():
            raise ArithmeticError("float overflow")
        return result.tobytes()
    maximum = np.max(np.abs(a), axis=0)
    limit = np.iinfo(dtype).max
    scale = maximum/limit
    if np.any((maximum > 0.) & (scale < np.finfo(float).tiny)):
        raise ArithmeticError("unsupported subnormal scale")
    q = np.rint(a/np.where(scale > 0., scale, 1.))
    if np.max(np.abs(q)) > limit:
        raise ArithmeticError("saturation")
    return w.binary(scale)+q.astype(dtype).tobytes()


def decode(body, fmt, shape):
    columns = 1 if len(shape) == 1 else shape[1]
    if len(body) != size(int(np.prod(shape)), fmt, columns):
        raise ValueError("packet size")
    dtype = TYPES[fmt]
    if fmt.startswith("f"):
        a = np.frombuffer(body, dtype).astype(float).reshape(shape)
        if not np.isfinite(a).all():
            raise ValueError("float overflow")
        bound = 0. if fmt == "f64" else float(
            np.max(np.abs(a))*2**-24/(1.-2**-24)+2.**-149)
        return a, bound
    scale = np.frombuffer(body, w.F8, count=columns)
    q = np.frombuffer(body, dtype, offset=8*columns).reshape(shape)
    if ((scale < 0).any() or not np.isfinite(scale).all() or np.any(q == np.iinfo(dtype).min)
            or np.any((q != 0) & (scale == 0))):
        raise ValueError("invalid integer encoding")
    a = q*scale
    if not np.isfinite(a).all():
        raise ArithmeticError("decoder overflow")
    # Round-to-nearest plus a conservative allowance for a normal FP64 division/product.
    bound = float(scale.max()*(.5+8*np.finfo(float).eps*np.iinfo(dtype).max))
    return a, bound


def pack_pair(z, y, fmt):
    gram = (z.T @ z)[np.triu_indices(z.shape[1])]
    rhs = (z.T @ y).ravel()
    return encode(gram, fmt)+encode(rhs, fmt)


def decode_pair(body, d, fmt):
    tri = d*(d+1)//2
    offset = size(tri, fmt)
    values, delta_g = decode(body[:offset], fmt, (tri,))
    rhs, delta_r = decode(body[offset:], fmt, (d*w.K,))
    return np.r_[values, rhs], np.array([d*delta_g, sqrt(d*w.K)*delta_r])
