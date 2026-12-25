"""Validated array boundaries for the same LP64 BLAS and gate engine."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.optimize import minimize
from threadpoolctl import threadpool_info

from ..amplitude.signals import check
from ..profile_edit.train import mark, duration, menu

HERE = Path(__file__).parent
COUNTS = ("forward", "backward", "sigmoid", "ridge", "candidates", "visits", "sums", "swaps",
          "inversions", "ties", "drift", "groups", "active_rows", "cursor", "array_bytes",
          "map_items", "map_slots")
OPTIONS = np.ascontiguousarray(menu(True))
P, D = 320, 65
FLAGS = ("-std=c++17", "-O3", "-march=native", "-fno-math-errno", "-fPIC", "-shared",
         "-Wall", "-Wextra", "-Wpedantic")


def library():
    files = {x["filepath"] for x in threadpool_info() if x["internal_api"] == "openblas"
             and Path(x["filepath"]).name.startswith("libscipy_openblas-")}
    if len(files) != 1:
        raise RuntimeError("one SciPy LP64 OpenBLAS shared object is required")
    return Path(files.pop())


def link(path):
    dll = ct.CDLL(str(path))
    ptr, size = ct.c_void_p, ct.c_int
    data = np.ctypeslib.ndpointer(dtype=np.float64, flags=("C_CONTIGUOUS", "ALIGNED"))
    writable = np.ctypeslib.ndpointer(dtype=np.float64, flags=("C_CONTIGUOUS", "ALIGNED", "WRITEABLE"))
    dll.make_engine.restype = ptr
    dll.make_engine.argtypes = []
    dll.free_engine.restype = None
    dll.free_engine.argtypes = [ptr]
    dll.add_rows.argtypes = [ptr, data, size, data, size]
    dll.initialize.argtypes = [ptr, size, writable, size]
    dll.gradient.argtypes = [ptr, data, size, writable, size, writable, size]
    dll.scan.argtypes = [ptr, data, size, ct.c_double, writable, size]
    for name in ("verify", "frozen_append"):
        getattr(dll, name).argtypes = [ptr, data, size, writable, size]
    dll.counters.argtypes = [ptr, writable, size]
    dll.linear_fit.argtypes = [data, size, data, size, writable, size]
    return dll


@contextmanager
def compile_engine():
    backend = library()
    with tempfile.TemporaryDirectory(prefix="sparse-edit-") as tmp:
        path = Path(tmp)/"native.so"
        start = mark()
        subprocess.run(["g++", *FLAGS, str(HERE/"engine.cpp"), str(backend),
                        "-Wl,-rpath,"+str(backend.parent), "-o", str(path)],
                       stdin=subprocess.DEVNULL, check=True, timeout=120.)
        engine = link(path)
        yield engine, dict(build=duration(start), compiler=subprocess.check_output(
            ["g++","--version"], text=True).splitlines()[0], flags=FLAGS, blas=backend.name)


def valid(x, y):
    if x.shape != (len(y), 4, 64) or y.ndim != 1 or not 0 < len(y) <= 16384:
        raise ValueError("shape")


def ok(status):
    if status:
        raise ValueError("native contract failure")


class Engine:
    def __init__(self, dll):
        self.dll = dll
        self.ptr = dll.make_engine()
        if not self.ptr:
            raise MemoryError

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.dll.free_engine(self.ptr)
        self.ptr = None

    def add(self, x, y):
        valid(x, y)
        ok(self.dll.add_rows(self.ptr, x, x.size, y, len(y)))

    def start(self, direct):
        result = np.empty(D+1)
        ok(self.dll.initialize(self.ptr, int(direct), result, result.size))
        return result[:-1], result[-1]

    def evaluate(self, params):
        gradient, w = np.empty(params.size), np.empty(D+1)
        ok(self.dll.gradient(self.ptr, params, params.size, gradient, gradient.size, w, w.size))
        return w[-1], gradient, w[:-1]

    def scan(self, target):
        result = np.empty(P+D+1)
        ok(self.dll.scan(self.ptr, OPTIONS, OPTIONS.size, target, result, result.size))
        return result[:-1], result[-1]

    def verify(self, final):
        result = np.empty(2)
        ok(self.dll.verify(self.ptr, final, final.size, result, result.size))
        return result

    def stats(self):
        out = np.empty(len(COUNTS))
        ok(self.dll.counters(self.ptr, out, out.size))
        return {name: float(v) if name == "drift" else int(v) for name, v in zip(COUNTS, out, strict=True)}

    def frozen(self, theta):
        out = np.empty(D)
        ok(self.dll.frozen_append(self.ptr, theta, theta.size, out, out.size))
        return out


def linear(dll, x, y, tag):
    start = mark()
    valid(x, y)
    out = np.empty(dict(join=258, expand=386, lag=66)[tag])
    ok(dll.linear_fit(x, x.size, y, len(y), out, out.size))
    return out[:-1], dict(timing=duration(start), objective=float(out[-1]), parameters=out.size-1)


def bp(app, initial, target, reduced):
    current = {}
    first = np.zeros(P) if reduced else np.r_[np.zeros(P), initial]

    def loss(params):
        value, grad, w = app.evaluate(params)
        current.update(point=params.copy(), value=value, w=w)
        return value, grad

    def stop(params):
        check(np.array_equal(params, current["point"]))
        if current["value"] <= target:
            raise StopIteration

    result = minimize(loss, first, method="L-BFGS-B", jac=True, callback=stop,
                      options=dict(maxiter=200 if reduced else 50, ftol=1e-11, gtol=1e-8))
    if not np.array_equal(result.x, current["point"]):
        loss(result.x)
    return np.r_[result.x[:P], current["w"]], current["value"], int(result.nit)


def fit(dll, x, y, tag, target):
    check(tag in ("edit", "full", "reduced"))
    cold = mark()
    with Engine(dll) as app:
        app.add(x, y)
        cache = duration(cold)
        hot = mark()
        w0, initial = app.start(tag == "edit")
        check(initial > target)
        if tag == "edit":
            for steps in range(1, 6):
                final, value = app.scan(target)
                if value <= target:
                    break
        else:
            final, value, steps = bp(app, w0, target, tag == "reduced")
        actual, residual = app.verify(final)
        check(abs(actual-value) < 1e-6 and (actual <= target) == (value <= target))
        warm = duration(hot)
        total = duration(cold)
        work = app.stats()
    return final, dict(cold=total, cache=cache, warm=warm, steps=steps,
                       initial=float(initial), objective=float(actual), reached=bool(actual <= target),
                       drift=abs(float(actual-value)), normal_max=float(residual), work=work)
