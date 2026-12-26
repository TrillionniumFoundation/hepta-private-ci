"""Replay forward and backward CUDA logic as C++20 coroutines on a CPU."""
import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np

if __package__:
    from . import pack
else:
    import pack


def emulate(path, dtype):
    spec = pack.source().replace('extern "C" __global__ void', "Lane")
    (path/"kernel.inc").write_text(spec)
    lib = path/(dtype.__name__ + ".so")
    opts = ["-DDOUBLE"] if dtype == np.float64 else []
    subprocess.run(["g++", "-std=c++20", "-O2", "-fPIC", "-shared", "-DWIDTH=128",
                    "-DPARTS=4", *opts, "-I", str(path), str(pack.HERE/"cpu.cpp"),
                    "-o", str(lib)], check=True)
    fn = ct.CDLL(str(lib)).replay
    fn.argtypes = [np.ctypeslib.ndpointer(dtype, flags="C_CONTIGUOUS")]*7+[ct.c_int]*2
    fn.restype = None

    def run(x, w, dy):
        y = np.empty_like(x)
        tape = np.empty_like(x)
        grad = np.empty_like(x)
        fn(x, w, np.ascontiguousarray(w.T), dy, y, tape, grad, *x.shape[:2])
        dw = y[:, :-1].reshape(-1,128).T @ grad[:, 1:].reshape(-1,128)
        return y, tape, grad, dw
    return run


def primitive(v):
    return .5*sum(k*np.maximum(0, v-i)**2 for i,k in enumerate([1.,-2.,1.]))


def forward(x, w, offsets=None):
    u = z = np.zeros_like(x[:,0])
    volt, out = [], []
    for j in range(x.shape[1]):
        v = .75*u + x[:,j] + z @ w
        z = (v >= 1).astype(x.dtype) if offsets is None else offsets[:,j]+primitive(v)
        u = v-z
        volt.append(v)
        out.append(z)
    return np.stack(out,1), np.stack(volt,1)


def reference(x, w, dy):
    z, v = forward(x, w)
    g = np.maximum(0, 1-abs(v-1))
    du = np.zeros_like(x)
    dw = np.zeros_like(w)
    uf, zf = 0, 0
    for j in reversed(range(x.shape[1])):
        a = uf+(dy[:,j]+zf-uf)*g[:,j]
        du[:,j] = a
        if j:
            dw += z[:,j-1].T @ a
        zf = a @ w.T
        uf = .75*a
    return z, g, du, dw


def run():
    rng = np.random.default_rng(971)
    shape = (3,128,128)
    # Exact dyadic inputs include ties, zero-gradient regions and both ramps.
    v = rng.integers(-8,41,shape)/16
    w = rng.integers(-3,4,(128,128))/128
    dy = rng.integers(-8,9,shape)/64
    z = (v >= 1).astype(float)
    x = v.copy()
    x[:,1:] -= .75*(v-z)[:,:-1] + z[:,:-1] @ w
    ref = reference(x,w,dy)
    assert np.array_equal(ref[0],z)
    result = dict(shape=shape, ties=int((v==1).sum()), active=int(z.sum()),
                  worker_sha256=hashlib.sha256(pack.payload()).hexdigest())
    with TemporaryDirectory() as root:
        for dtype, limit in ((np.float64,1e-10),(np.float32,2e-5)):
            f = emulate(Path(root), dtype)
            errors = []
            # Exercise the empty temporal weight gradient and a full-length graph.
            for t in (1,128):
                args = [np.ascontiguousarray(a,dtype=dtype) for a in (x[:,:t],w,dy[:,:t])]
                got = f(*args)
                target = ref if t == 128 else reference(x[:,:1],w,dy[:,:1])
                err = [float(abs(a-b).max()) for a,b in zip(got,target)]
                assert err[0]==err[1]==0 and max(err)<=limit, err
                errors.append(err)
            result[dtype.__name__] = errors
    # Differentiate a smooth graph pinned to the hard path. Hard spikes alone
    # cannot be checked by finite differences. Stay away from ramp junctions.
    jx = x+rng.normal(0,.015,shape)
    base, volt = forward(jx,w)
    offset = base-primitive(volt)
    _,_,dx,dw = reference(jx,w,dy)
    err = []
    for _ in range(5):
        a = rng.normal(size=x.shape)
        b = rng.normal(size=w.shape)
        a /= np.linalg.norm(a)
        b /= np.linalg.norm(b)
        h = 2e-6
        yp = forward(jx+h*a,w+h*b,offset)[0]
        ym = forward(jx-h*a,w-h*b,offset)[0]
        numerical = (dy*(yp-ym)).sum()/(2*h)
        exact = (dx*a).sum()+(dw*b).sum()
        err.append(float(abs(numerical-exact)))
    assert max(err)<2e-6, err
    result["directional_abs"] = err
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
