"""Owned F64 words for the natural-to-full400 research bridge."""
import hashlib
import numpy as np

MAX_BATCH=16

def checked(value,shape,name):
    if (type(value) is not np.ndarray or value.dtype!=np.dtype("<f8")
            or value.shape!=tuple(shape) or not np.isfinite(value).all()):
        raise ValueError(name+" requires finite exact-shape little-endian F64 ndarray")
    return value

def owned(value):
    result=np.array(value,dtype="<f8",order="C",copy=True)
    result.flags.writeable=False
    return result

def seal(domain,items):
    h=hashlib.sha256(domain.encode("ascii")+b"\0")
    for name,array in items:
        if type(array) is not np.ndarray or array.dtype!=np.dtype("<f8"):
            raise ValueError("Only F64 words are sealed")
        h.update(name.encode("ascii")+b"\0"+repr(array.shape).encode("ascii")+b"\0")
        h.update(array.tobytes(order="C"))
    return h.hexdigest()

def stable_tanh_derivative(raw):
    tail=np.exp(-2*np.abs(raw))
    return 4*tail/(1+tail)**2

def finite_all(items):
    if any(not np.isfinite(x).all() for x in items):
        raise FloatingPointError("Nonfinite natural bridge return")
