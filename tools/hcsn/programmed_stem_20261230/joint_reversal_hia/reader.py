"""Receive the 142-byte packed field. Default to exact state recovery."""
from pathlib import Path
from contextlib import contextmanager, ExitStack
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from premise import validate, np, check, LIMBS
from native_pst import build


def choose(trace):
    check(np.all(trace[:,0]<=2))
    return np.array([0,1,-1], "i1")[trace[:,0]]


def protect(x, fast, exact):
    local = fast(x)
    route = local[:,26].astype(bool)
    trace = local[:,28:].copy()
    if route.any():
        trace[route] = exact(x[route])[:,10*LIMBS:]
    return dict(candidate=choose(trace), trace=trace, redirect=route, approximate=local)


@contextmanager
def reader(raw, *, bits=None):
    validate(raw)
    check(bits is None or (type(bits) is int and bits in (20,24,52)))
    with ExitStack() as stack:
        exact,_ = stack.enter_context(build(raw))
        if bits is not None:
            fast,_ = stack.enter_context(build(raw,bits))
        active = True

        def infer(symbols):
            check(active,"closed")
            check(type(symbols) is np.ndarray and symbols.ndim==2 and symbols.dtype==np.int8)
            check(0<len(symbols)<=32768 and 1<=symbols.shape[1]<=128)
            x = symbols.copy(order="C")
            if bits is not None:
                return protect(x,fast,exact)
            words = exact(x)
            trace = words[:,10*LIMBS:]
            return dict(candidate=choose(trace),trace=trace,redirect=np.zeros(len(x),bool),
                        states=words[:,:8*LIMBS].reshape(len(x),4,2,LIMBS),
                        sides=words[:,8*LIMBS:10*LIMBS].reshape(len(x),2,LIMBS))
        try:
            yield infer
        finally:
            active = False
