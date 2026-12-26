"""Fold identical inputs exactly, retaining all class counts for editing and reverse mode."""
import ctypes as ct
from dataclasses import dataclass
from pathlib import Path
import subprocess
from time import perf_counter_ns

import numpy as np
from scipy.optimize import minimize

from hidden_edit import RIDGE, features, scores, vector
from student import Adam
from teachers import HERE, require


class Compiled:
    def __init__(self, temp):
        path = (Path(temp)/"libedit.so").resolve()
        flags = ["-O3", "-std=c++17", "-ffp-contract=off", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared"]
        t = perf_counter_ns()
        subprocess.run(["g++", *flags, str(HERE/"edit_pass.cc"), "-o", str(path)], check=True)
        self.elapsed = perf_counter_ns()-t
        self.version = subprocess.check_output(["g++", "--version"], text=True).splitlines()[0]
        self.flags = flags
        lib = ct.CDLL(str(path))
        arr = np.ctypeslib.ndpointer(dtype=np.float64, flags=("C_CONTIGUOUS", "ALIGNED"))
        self.pass_kernel = lib.sweep
        self.pass_kernel.argtypes = [ct.c_int]*4+[arr]*6
        self.pass_kernel.restype = ct.c_int
        self.min_kernel = lib.scalar_min
        self.min_kernel.argtypes = [ct.c_int, arr, arr, arr, ct.c_double]
        self.min_kernel.restype = ct.c_double

    def scalar(self, roots, b, q, center):
        require(roots.shape == b.shape == q.shape == (len(roots),) and len(roots) <= 65536, "events")
        return self.min_kernel(len(roots), roots, b, q, center)

    def sweep(self, batch, net, prior):
        x, n, y = batch.x, batch.freq, batch.labels
        u, v = net[0].copy(order="C"), np.ascontiguousarray(net[1])
        require(u.shape == prior[0].shape == (65, 16) and v.shape == (17, y.shape[1]) and
                n.shape == (len(x), 1) and y.shape[0] == len(x) and x.shape == (len(x), 65), "shape")
        residual = np.ascontiguousarray(n*scores(x, (u, v))-y)
        rc = self.pass_kernel(len(x), 65, 16, y.shape[1], x, n, np.ascontiguousarray(prior[0]),
                              u, v, residual)
        require(rc == 0, "compiled update")
        fresh = n*scores(x, (u, v))-y
        require(np.max(abs(residual-fresh)) < 1e-8*(1+n.max()), "drift")
        return batch.read(u, prior[1])


@dataclass
class Batch:
    x: np.ndarray
    freq: np.ndarray
    labels: np.ndarray

    @classmethod
    def from_rows(cls, x, y, group):
        require(x.shape == (len(x), 65) and y.shape[0] == len(x) and 2 <= y.shape[1] <= 16
                and x.dtype == y.dtype == np.float64 and 0 < len(x) <= 65536, "batch")
        require(((x == 0) | (x == 1)).all() and ((y == 0) | (y == 1)).all() and
                (y.sum(1) == 1).all(), "one-hot observations")
        if not group:
            return cls(np.ascontiguousarray(x), np.ones((len(x), 1)), y)
        packed = np.packbits(x.astype(np.uint8), axis=1)
        keys = packed.view("V9").ravel()
        _, idx, inverse, f = np.unique(keys, return_index=True, return_inverse=True, return_counts=True)
        c = y.shape[1]
        slots = c*inverse+y.argmax(1)
        totals = np.bincount(slots, minlength=c*len(idx)).reshape(-1, c)
        require(np.array_equal(totals.sum(1), f), "class support")
        return cls(np.ascontiguousarray(x[idx]), f.astype(float)[:, None], totals.astype(float))

    def read(self, u, v0):
        h = features(self.x, u)
        a = h.T@(h*self.freq)+RIDGE*np.eye(h.shape[1])
        b = h.T@(self.labels-self.freq*(h@v0))
        return u.copy(), v0+np.linalg.solve(a, b)

    def reverse(self, net, prior):
        u, v = net
        h = features(self.x, u)
        logits = h@v
        err = self.freq*logits-self.labels
        du, dv = u-prior[0], v-prior[1]
        val = ((logits*(err-self.labels)).sum()+self.freq.sum()
               +RIDGE*(np.square(du).sum()+np.square(dv).sum()))/2
        gu = self.x.T@((err@v[:-1].T)*(h[:, :-1] > 0))+RIDGE*du
        gv = h.T@err+RIDGE*dv
        return float(val), (gu, gv)

    def fit(self, method, prior, kernel):
        net = self.read(*prior)
        if method.startswith("direct") or method == "head":
            passes = {"head": 0, "direct1": 1, "direct3": 3}[method]
            for _ in range(passes):
                net = kernel.sweep(self, net, prior)
            return net, dict(steps=passes)
        if method.startswith("adam"):
            steps = {"adam32": 32, "adam96": 96}[method]
            opt = Adam(net)
            for _ in range(steps):
                opt.update(self.reverse(net, prior)[1])
            return net, dict(steps=steps)
        require(method == "lbfgs", "method")
        a, b = prior
        def unpack(w):
            return w[:a.size].reshape(a.shape), w[a.size:].reshape(b.shape)
        def objective(w):
            loss, gradient = self.reverse(unpack(w), prior)
            return loss, vector(gradient)
        out = minimize(objective, vector(net), method="L-BFGS-B", jac=True, options={"maxiter": 96})
        return unpack(out.x), dict(reason=str(out.message), steps=int(out.nit), evaluations=int(out.nfev))
