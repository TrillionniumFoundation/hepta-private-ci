"""Two variable-cost contracts. Same values on one-hot paths, nonzero true derivatives."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import ctypes as ct
import json
import subprocess
import tempfile
import numpy as np
from scipy.special import softmax
import torch
import restart_boundary_model as base
from restart_boundary_model import model, wire
from restart_select import matrix

BETA = 0.4


@dataclass
class State(base.State):
    residual: torch.Tensor


class VariableLM(base.BoundaryLM):
    def __init__(self, net=None, current=False, beta=BETA):
        super().__init__(net)
        if not 0 <= beta <= BETA:
            raise ValueError("unqualified gain")
        self.current = current
        self.beta = beta

    def start(self, x):
        s = super().start(x)
        return State(s.history, s.drive, s.recovery, s.recovery)

    def step(self, u, state):
        score, prefix = self.match(u, state)
        t = wire.constants()[0]
        a = 0.007 + 0.013 * torch.tanh(4 * score + state.drive)
        d = score - 0.5
        if not self.current:
            d = d * (1 + state.drive) + state.residual
        gap = base.DIST * (1 + self.beta * torch.tanh(d))
        up = t.base + t.slope * wire.reserve(a)
        down = t.base + t.slope * wire.reserve(a - gap)
        g = base.read(up, down)
        call, put = wire.channels(up)
        memory = 0.875 * state.recovery + 0.125 * call
        f = self.gains[0] * put - self.gains[1] * memory
        v = 0.875 * state.residual + 0.125 * g * (g - 1)
        return self.project(g), State(prefix, f, memory, v)


@lru_cache(None)
def native():
    with tempfile.TemporaryDirectory() as dest:
        f = Path(dest) / "jet.so"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                "-fno-math-errno",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fPIC",
                "-shared",
                str(Path(__file__).with_suffix(".cpp")),
                "-o",
                str(f),
            ],
            check=True,
        )
        fn = ct.CDLL(str(f)).matched_scan

    def array(typ, d, write=False):
        return np.ctypeslib.ndpointer(
            dtype=typ, ndim=d, flags="C_CONTIGUOUS,ALIGNED" + (",WRITEABLE" if write else "")
        )

    fn.argtypes = [
        array(np.int32, 2),
        array(np.float64, 1),
        array(np.float64, 1),
        array(np.float64, 2, True),
    ] + [ct.c_int] * 5
    fn.restype = ct.c_int
    doc = json.loads(Path(__file__).with_name("restart_table.json").read_text())
    return fn, np.asarray(doc["table"], float).ravel() / doc["unit"]


class Plan:
    def __init__(self, net, x):
        if (
            x.ndim != 2
            or not 1 <= x.shape[1] <= 16384
            or not np.issubdtype(x.dtype, np.integer)
            or x.min() < 0
            or x.max() > 64
        ):
            raise ValueError("symbol array")
        lag, W, self.bias = matrix(net)
        self.lag = np.where(lag < 0, 65, lag)
        self.W = np.vstack([W, np.zeros(65)])
        self.shape = x.shape
        self.cells = len(lag)
        self.slots = np.full((x.size, 4), self.cells, dtype=np.int32)
        first = 0
        for j, (layer, key) in enumerate(
            zip(net[1], list(model.contexts(x.astype(np.int64)))[1:], strict=True)
        ):
            k = model.index(layer, key.ravel())
            ok = k >= 0
            self.slots[ok, j] = first + k[ok]
            first += len(layer.key)

    def shift(self, theta):
        a = np.asarray(theta, float)
        if a.shape != (65,) or not np.isfinite(a).all() or np.max(abs(a)) > 0.05 + 1.0e-15:
            raise ValueError("calibration outside proven domain")
        return np.r_[a, 0.0][self.lag].sum(1)

    def scan(self, theta=None, current=False):
        # No gain vector requests the analytic slope at zero. A supplied one requests values.
        delta = np.zeros(self.cells) if theta is None else self.shift(theta)
        fn, table = native()
        out = np.empty(self.slots.shape, float)
        rc = fn(
            self.slots, delta, table, out, *self.shape, self.cells, int(current), int(theta is None)
        )
        if rc:
            raise ValueError(f"scan failed {rc}")
        return out

    def scores(self, g):
        if g.shape != self.slots.shape:
            raise ValueError("gate shape")
        out = np.empty((len(self.slots), 65))
        for lo in range(0, len(out), 8192):
            j = slice(lo, lo + 8192)
            out[j] = self.bias + np.einsum("ia,iab->ib", g[j], self.W[self.slots[j]])
        return out

    def predict(self, theta, current=False):
        return softmax(self.scores(self.scan(theta, current)), axis=1)

    def jacobian(self, current=False):
        # Only for small checks; the streaming version never materializes this array.
        slope = self.scan(current=current)
        P = np.eye(66)[self.lag].sum(1)[:, :65]
        P = np.vstack([P, np.zeros(65)])
        return np.einsum("ia,iaj,iak->ijk", slope, self.W[self.slots], P[self.slots])

    def information(self, y, current=False):
        if y.shape != self.shape:
            raise ValueError("labels")
        coeff = self.scan(current=current)
        P = np.eye(66)[self.lag].sum(1)[:, :65]
        P = np.vstack([P, np.zeros(65)])
        # Each longer suffix determines all shorter matches at that position. Thus
        # grouping a pair by its longer row also identifies its shorter parent.
        grad = np.zeros(len(self.W))
        fisher = np.zeros((65, 65))
        pairs = np.zeros((4, len(self.W)))
        parent = np.full(pairs.shape, self.cells, np.int32)
        for lo in range(0, y.size, 8192):
            j = slice(lo, lo + 8192)
            slot = self.slots[j]
            A = self.W[slot]
            s = coeff[j]
            p = softmax(self.bias + A.sum(1), axis=1)
            expected = np.einsum("ia,ika->ik", p, A)
            target = A[np.arange(len(A))[:, None], np.arange(4), y.ravel()[j, None]]
            grad += np.bincount(
                slot.ravel(), ((expected - target) * s).ravel(), minlength=len(grad)
            )
            pA = A * p[:, None, :]
            for k in range(4):
                for h in range(k + 1):
                    cov = np.einsum("ia,ia->i", pA[:, k], A[:, h]) - expected[:, k] * expected[:, h]
                    pairs[h] += np.bincount(
                        slot[:, k], cov * s[:, k] * s[:, h], minlength=len(grad)
                    )
                    ok = slot[:, k] != self.cells
                    parent[h, slot[ok, k]] = slot[ok, h]
        for h in range(4):
            a = P[parent[h]]
            w = pairs[h]
            diag = parent[h] == np.arange(len(self.W))
            block = P.T @ ((w * np.where(diag, 0.5, 1.0))[:, None] * a)
            fisher += block + block.T
        return P.T @ grad / y.size, fisher / y.size
