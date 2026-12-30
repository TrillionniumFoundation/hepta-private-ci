"""Generate and verify the integer LUT and call the CPU consumer in a local scratch folder."""
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np

Q, H, D = 1 << 24, 1 << 56, 384
HERE = Path(__file__).resolve().parent


def lut():
    # e^(-x)=(e^(-x/64))^64. At x<=50 the inner alternating Taylor series
    # has decreasing terms. Its even truncation is an upper bound, odd a lower bound.
    result = []
    for j in range(50):
        t = Fraction(25 << j, 64*Q*Q)
        term = total = Fraction(1)
        for k in range(1, 30):
            term *= -t/k
            total += term
        lo, hi = total, total-term
        assert 0 < lo < hi <= 1
        def nearest(x):
            a, b = x.numerator**64, x.denominator**64
            return (2*H*a+b)//(2*b)
        v = nearest(lo)
        assert v == nearest(hi)
        result.append(v)
    return result


def quant(v):
    a = np.asarray(v, dtype=np.float64)
    if not np.isfinite(a).all() or np.max(np.abs(a)) > 1:
        raise ValueError("outside normalized fixed-point range")
    return np.ascontiguousarray(np.rint(a*Q), dtype=np.int32)


def ptr(a):
    if not a.flags.c_contiguous:
        raise ValueError("noncontiguous")
    return ct.c_void_p(a.ctypes.data)


class Consumer:
    def __init__(self, path, table):
        self.lib = ct.CDLL(str(path))
        self.lib.dots.restype = None
        self.lib.dots.argtypes = [ct.c_int]*2+[ct.c_void_p]*3
        self.lib.readout.restype = ct.c_int
        self.lib.readout.argtypes = [ct.c_int]*3+[ct.c_void_p]*10
        assert table == lut()
        self.table = np.array(table, dtype=np.uint64)

    def dot(self, a, b):
        n, m = len(a), len(b)
        assert a.shape==(n,D) and b.shape==(m,D) and 1<=n<=4096 and 1<=m<=4096
        left, right = quant(a), quant(b)
        out = np.empty((n,m), np.int64)
        self.lib.dots(n, m, ptr(left), ptr(right), ptr(out))
        assert np.max(np.abs(out)) < (1<<49)
        return out

    def scores(self, a, x, c, labels, field):
        sx, sc = self.dot(a,x), self.dot(a,c)
        y = np.ascontiguousarray(labels, dtype=np.int32)
        f = quant(field)
        n, m, p = len(a), len(x), len(c)
        assert y.shape == (p,) and set(y)==set(range(10)) and f.shape == (m,10)
        shapes = [(n,13),(n,10),(n,12),(n,10),(n,)]
        ix, seed, mix, z, pred = [np.empty(shape, dtype=dt) for shape, dt in
                                 zip(shapes, [np.int32]*3+[np.int64,np.int32])]
        args = [sx, sc, y, f, self.table, ix, seed, mix, z, pred]
        code = self.lib.readout(n,m,p,*map(ptr,args))
        if code:
            raise ValueError(f"consumer error {code}")
        assert np.array_equal(pred,z.argmax(1)) and (z>=0).all() and z.max() < (1<<51)
        exact = Q*seed.astype(np.int64)+3*(mix.astype(np.int64)[:,:,None]*f[ix[:,:12]]).sum(1)
        assert np.array_equal(z, exact)
        return sx, sc, ix, seed, mix, z, pred


@contextmanager
def consumer(table):
    with tempfile.TemporaryDirectory(dir=HERE, prefix="build_") as tmp:
        path = Path(tmp)/"consumer.so"
        args = ["c++", "-std=c++17", "-O3", "-march=native", "-shared", "-fPIC",
                "-Wall", "-Wextra", "-Werror", str(HERE/"consumer.cpp"), "-o", str(path)]
        subprocess.run(args, env={**os.environ, "TMPDIR":tmp}, check=True)
        yield Consumer(path, table)
