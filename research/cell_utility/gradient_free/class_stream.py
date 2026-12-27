"""Growing readout with per-cohort removal and two equal-budget BP streams."""
from time import perf_counter_ns

import numpy as np

import hybrid as h

EXACT = ("history", "info", "rls")
ADAM = ("new", "replay", "refit")
EPOCHS = 120


def elapsed(start):
    return (perf_counter_ns()-start)/1e6


def solve_history(x, labels, active):
    targets = (labels[:, None] == active[None, :]).astype(float)
    return h.readout(x, targets)


class Growing:
    """Classes arrive once. A cohort can be removed as a whole after it was added."""

    def __init__(self, d, mode):
        if mode not in ("info", "rls"):
            raise ValueError("mode")
        self.mode = mode
        self.matrix = h.RIDGE*np.eye(d) if mode == "info" else np.eye(d)/h.RIDGE
        self.w = np.zeros((d, 0))
        self.rhs = np.zeros((d, 0)) if mode == "info" else None
        self.ledger = {}
        self.ids = np.empty(0, dtype=np.int64)
        self.seen = set()
        self.version = 0

    def extend(self, x, labels, cohort):
        ids, index = np.unique(labels, return_inverse=True)
        if (not len(ids) or len(x) != len(labels) or x.shape[1] != len(self.w)
                or not np.isfinite(x).all() or cohort in self.ledger
                or self.seen.intersection(ids.tolist())):
            raise ValueError("invalid or repeated group")
        d, k = x.shape[1], len(ids)
        if self.mode == "info":
            increment = x.T @ x
            local = x.T @ np.eye(k)[index]
            matrix = self.matrix+increment
            rhs = np.column_stack((self.rhs, local))
            weights = np.linalg.solve(matrix, rhs)
        else:
            matrix = self.matrix.copy()
            weights = np.column_stack((self.w, np.zeros((d, k))))
            rhs = None
            increment, local = np.zeros((d, d)), np.zeros((d, k))
            offset = len(self.ids)
            for row, target in zip(x, index, strict=True):
                vec = matrix @ row
                denom = 1. + row @ vec
                if denom <= 0. or not np.isfinite(denom):
                    raise ArithmeticError("invalid rank-one update")
                gain = vec/denom
                residual = -(row @ weights)
                residual[offset+target] += 1.
                weights += np.outer(gain, residual)
                matrix -= np.outer(gain, vec)
                if self.version:
                    increment += np.outer(row, row)
                    local[:, target] += row
        if not np.isfinite(weights).all():
            raise ArithmeticError("invalid weights")
        if self.version:
            self.ledger[cohort] = (ids, increment, local)
        self.ids = np.r_[self.ids, ids]
        self.matrix, self.w, self.rhs = matrix, weights, rhs
        self.seen.update(ids.tolist())
        self.version += 1

    def revoke(self, cohort, expected_version):
        if self.version != expected_version or cohort not in self.ledger:
            raise ValueError("unknown, stale or already withdrawn")
        ids, increment, local = self.ledger[cohort]
        gone = np.isin(self.ids, ids)
        if self.mode == "rls":
            a = np.linalg.solve(self.matrix, np.eye(len(self.matrix)))
            c = a @ self.w
        else:
            a, c = self.matrix, self.rhs
        if not np.allclose(c[:, gone], local, atol=1e-7, rtol=1e-10):
            raise ArithmeticError("class ledger mismatch")
        a, c = a-increment, c[:, ~gone]
        np.linalg.cholesky(a)
        w = np.linalg.solve(a, c)
        matrix = a if self.mode == "info" else np.linalg.solve(a, np.eye(len(a)))
        if not np.isfinite(w).all() or not np.isfinite(matrix).all():
            raise ArithmeticError("invalid deletion")
        self.matrix, self.w, self.ids = matrix, w, self.ids[~gone]
        self.rhs = c if self.mode == "info" else None
        del self.ledger[cohort]
        self.version += 1

    def bytes(self):
        core = self.matrix.nbytes+self.w.nbytes+self.ids.nbytes
        if self.rhs is not None:
            core += self.rhs.nbytes
        ledger = sum(sum(a.nbytes for a in record) for record in self.ledger.values())
        return dict(core=core, ledger=ledger, replay=0, history=0)


def verify(x, state, active, reference):
    if not np.array_equal(state.ids, active):
        raise ArithmeticError("wrong active set")
    got, expected = x @ state.w, x @ reference
    residual = float(np.max(np.abs(got-expected)))
    mismatch = int(np.sum(got.argmax(axis=1) != expected.argmax(axis=1)))
    if not residual < 1e-7 or mismatch:
        raise ArithmeticError("readout and complete refit disagree")
    return dict(score_max_abs=residual, mismatched=mismatch)


def initial(d, nout, seed):
    rng = np.random.default_rng(seed)
    b = rng.normal(scale=1/np.sqrt(d), size=(d, h.WIDTH))
    w = rng.normal(scale=.1/np.sqrt(h.WIDTH), size=(h.WIDTH+1, nout))
    return b, w


def remember(memory, x, labels, rng):
    ids = np.concatenate([rng.choice(np.flatnonzero(labels == c), size=5, replace=False)
                          for c in np.unique(labels)])
    if memory is None:
        return x[ids], labels[ids]
    return np.vstack((memory[0], x[ids])), np.r_[memory[1], labels[ids]]


def bp_update(x, labels, active, previous, memory, seed, cohort, width, epochs=EPOCHS):
    b0, w0 = initial(x.shape[1], width, seed)
    if previous is None:
        b, w = b0, w0[:, active]
    else:
        old_b, old_w = previous
        b = old_b.copy()
        w = np.column_stack((old_w, w0[:, active[old_w.shape[1]:]]))
    rng = np.random.default_rng(36000+seed+cohort*210)
    params = (b, w)
    moments = [(np.zeros_like(a), np.zeros_like(a)) for a in params]
    if memory is None:
        y = (labels[:, None] == active[None, :]).astype(float)
    elif len(x) % 2:
        raise ValueError("equal current/replay batch required")
    for step in range(1, epochs+1):
        if memory is None:
            batch = x
        else:
            new = rng.choice(len(x), len(x)//2, replace=False)
            old = rng.integers(len(memory[0]), size=len(x)//2)
            batch = np.vstack((x[new], memory[0][old]))
            joint = np.r_[labels[new], memory[1][old]]
            y = (joint[:, None] == active[None, :]).astype(float)
        hidden = h.hidden(batch, b)
        grads = h.gradients(batch, hidden, y, b, w)
        h.adam(params, grads, moments, step)
    return b, w


def cold(x, y, repeats=51):
    def primal():
        return h.readout(x, y)

    def dual():
        return x.T @ np.linalg.solve(x @ x.T+h.RIDGE*np.eye(len(x)), y)

    def one_gradient():
        w = np.zeros((x.shape[1], y.shape[1]))
        grad = x.T @ (x @ w-y) + h.RIDGE*w
        return w-grad/(h.RIDGE+x[0] @ x[0])

    methods = {"primal": primal, "dual": dual}
    if len(x) == 1:
        methods["one_gradient"] = one_gradient
    reference = primal()
    errors = {k: float(np.max(np.abs(f()-reference))) for k, f in methods.items()}
    if max(errors.values()) > 1e-8:
        raise ArithmeticError("dual and primal ridge disagree")
    rng = np.random.default_rng(705)
    times = {k: [] for k in methods}
    for _ in range(repeats):
        for method in rng.permutation(list(methods)).tolist():
            start = perf_counter_ns()
            methods[method]()
            times[method].append(elapsed(start)*1000.)
    return dict(max_error=errors, median_us={k: float(np.median(v)) for k, v in times.items()},
                gram_bytes=dict(primal=8*x.shape[1]**2, dual=8*len(x)**2),
                model_bytes=reference.nbytes, trials=repeats)
