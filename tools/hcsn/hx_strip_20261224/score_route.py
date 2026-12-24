"""An optional HIA score router with an exact-comparison fallback only for unresolved rows."""

import ctypes as ct
import numpy as np
from hia_score import quant, raw


def byte_view(q):
    return np.ascontiguousarray((q.astype(np.int32) - 32640).astype(np.uint8))


def raw8(lib, X, W, via_hia):
    if X.ndim != 2 or X.shape[1] != 20 or len(X) > 65535 or W.shape != (20, 20):
        raise ValueError("expected bounded 20-way inputs")
    u1 = np.ctypeslib.ndpointer(dtype=np.uint8, ndim=2, flags="C_CONTIGUOUS,ALIGNED")
    i8 = np.ctypeslib.ndpointer(dtype=np.int64, ndim=2, flags="C_CONTIGUOUS,ALIGNED,WRITEABLE")
    lib.hx_apply8.argtypes = [u1, u1, ct.c_size_t, i8, ct.c_int]
    lib.hx_apply8.restype = ct.c_int
    result = np.empty((len(X), 20), np.int64)
    if lib.hx_apply8(X, W, len(X), result, int(via_hia)):
        raise ArithmeticError("invalid byte accumulator")
    return result


class ScoreRouter:
    """Inputs are already computed ridge scores; returns class decisions, not logits."""

    def __init__(self, lib, adapter):
        M = np.array(adapter, dtype=float, copy=True)
        if M.shape != (20, 21) or not np.isfinite(M).all() or abs(M).max() > 2.0**20:
            raise ValueError("a finite bounded 20 by 21 adapter is required")
        self.lib = lib
        self.W = M[:, :20].copy()
        self.b = M[:, 20].copy()
        self.mass = abs(self.W).sum(1)
        W = self.W
        self.separation = abs(W[:, None] - W[None, :]).sum(2)
        self.quantized = {}
        for bits in (8, 12, 16):
            P, V = quant(W, bits)
            delta = W - (P.astype(float) - 32768) * V
            mismatch = abs(delta[:, None] - delta[None, :]).max(2)
            self.quantized[bits] = (byte_view(P) if bits == 8 else P, V, mismatch)

    def classify(self, scores, levels=(8, 16), via_hia=True):
        a = np.asarray(scores, dtype=np.float64)
        if a.ndim != 2 or a.shape[1] != 20 or len(a) > 65535 or not np.isfinite(a).all():
            raise ValueError("invalid scores")
        if tuple(levels) not in ((8,), (12,), (16,), (8, 16), (8, 12, 16)):
            raise ValueError("invalid cascade")
        labels = np.empty(len(a), dtype=np.int64)
        remain = np.arange(len(a))
        counts = []
        for bits in levels:
            counts.append(len(remain))
            if not len(remain):
                continue
            u = a[remain]
            Q, U = quant(u, bits)
            P, V, mismatch = self.quantized[bits]
            z = (
                raw8(self.lib, byte_view(Q), P, via_hia)
                if bits == 8
                else raw(self.lib, Q, P, via_hia)
            )
            approx = z * (U * V.T) + self.b
            j = approx.argmax(1)
            index = np.arange(len(j)), j
            represented = (Q.astype(float) - 32768) * U
            ex = abs(u - represented).max(1, keepdims=True)
            dev = ex * self.separation[j] + abs(represented).sum(1, keepdims=True) * mismatch[j]
            top = abs(u).max(1, keepdims=True) * self.mass + abs(self.b) + abs(approx) + 1
            guard = 128 * np.finfo(float).eps * (top + top[index][:, None] + dev)
            gaps = approx[index][:, None] - approx
            gaps[index] = np.inf
            ok = np.all(gaps > dev + guard, axis=1)
            labels[remain[ok]] = j[ok]
            remain = remain[~ok]
        if len(remain):
            labels[remain] = (a[remain] @ self.W.T + self.b).argmax(1)
        return labels, counts + [len(remain)]
