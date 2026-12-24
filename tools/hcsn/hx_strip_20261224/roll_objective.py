"""Matched solver, objective and stopping point for assignment-gradient timing."""

from time import process_time as cpu, perf_counter as wall
from itertools import product
from hashlib import sha256
import numpy as np
import torch
from scipy.optimize import minimize
import roll_rav as rv
import roll_switch as sw
import roll_weak as wk
import roll_bits as rb
import roll_fast_bits as fast
import roll_fisher as field
from roll_decision import save
from write_bipolar import features

OBJECTIVES = ("joint", "marginal")
ENGINES = ("numpy", "tensor", "auto")
SOLVERS = ("lb8", "a8", "a12", "a72", "mini72")
JOBS = list(product(wk.PATHS, OBJECTIVES, ENGINES, SOLVERS))


class Match:
    def __init__(self, u, v, obs, loss, engine):
        self.u, self.v = u, v
        self.op = fast.Clock(u, v)
        self.allowed = wk.codes(*obs)
        if loss == "joint":
            self.allowed = self.allowed.all(2, keepdims=True)
        elif loss != "marginal":
            raise ValueError("loss")
        self.n = self.op.d * self.op.e
        self.reg = self.op.trace() / self.n * 3.0 / (5 if loss == "joint" else 25)
        self.engine = engine
        if engine in ("tensor", "auto"):
            self.a = torch.from_numpy(u)
            self.b = torch.from_numpy(v).flatten(2)
            self.perm = torch.from_numpy(sw.orders())
            self.keep = torch.from_numpy(self.allowed).to(dtype=torch.double)
        elif engine != "numpy":
            raise ValueError("engine")
        self.calls = 0

    def __call__(self, w, ix=None):
        self.calls += 1
        if self.engine == "numpy":
            if ix is None:
                return fast.objective(w, self.op, self.allowed, self.reg)
            return fast.objective(w, fast.Clock(self.u[ix], self.v[ix]), self.allowed[ix], self.reg)
        if ix is None:
            a, b, keep = self.a, self.b, self.keep
        else:
            a, b, keep = self.a[ix], self.b[ix], self.keep[ix]
        g, n, t, d = a.shape
        m = torch.from_numpy(w).view(d, -1).requires_grad_(self.engine == "auto")
        scores = (a @ m).flatten(2) @ b.transpose(1, 2) / t
        logits = scores.flatten(1) @ self.perm.T
        p = logits.softmax(1)
        mass = (p[:, None, :] @ keep).squeeze(1)
        ordinary = mass.min().item() > 1e-70
        if ordinary:
            neg = -mass.log().mean()
        else:
            restricted = logits.unsqueeze(2).masked_fill(keep == 0, -torch.inf)
            neg = (logits.logsumexp(1)[:, None] - restricted.logsumexp(1)).mean()
        val = neg + 0.5 * self.reg * (m * m).sum()
        if self.engine == "auto":
            grad = torch.autograd.grad(val, m)[0]
        else:
            if ordinary:
                q = (keep @ mass.reciprocal().unsqueeze(2)).squeeze(2)
                conditional = p * q / mass.shape[-1]
            else:
                conditional = restricted.softmax(1).mean(-1)
            h = ((p - conditional) @ self.perm).view(g, n, n) @ b
            grad = a.reshape(-1, d).T @ h.reshape(-1, m.shape[1]) / (t * g) + self.reg * m
        return val.item(), grad.detach().numpy().ravel()


def solve(fn, kind, seed):
    w = np.zeros(fn.n)
    if kind == "lb8":
        r = minimize(
            fn, w, jac=True, method="L-BFGS-B", options=dict(maxiter=8, ftol=1e-12, gtol=1e-9)
        )
        assert r.status in (0, 1)
        return r.x, int(r.nit)
    first, second = w.copy(), w.copy()
    if kind == "mini72":
        rng = np.random.default_rng(seed + 11723)
        plan = [ix for _ in range(12) for ix in np.split(rng.permutation(fn.op.g), 6)]
    else:
        plan = [None] * int(kind[1:])
    for i, ix in enumerate(plan, 1):
        _, grad = fn(w, ix)
        first = 0.9 * first + 0.1 * grad
        second = 0.999 * second + 0.001 * (grad * grad)
        w -= 0.01 * (first / (1 - 0.9**i)) / (np.sqrt(second / (1 - 0.999**i)) + 1e-8)
    return w, len(plan)


def fit(a, obs, job, seed):
    path, loss, engine, solver = job
    start = wall()
    t0 = cpu()
    keys = features(a) if path == "bipolar" else a
    (u, v), sd = field.prepare(*keys)
    t1 = cpu()
    fn = Match(u[:168], v[:168], obs[:2], loss, engine)
    check = wk.codes(*obs[2:])
    valid = fast.Clock(u[168:], v[168:])
    t2 = cpu()
    w, nit = solve(fn, solver, seed)
    t3 = cpu()
    val = wk.valid(valid.score(w), check)
    j = int(np.argmin(val))
    m = w.reshape(36, 32) * field.MULT[j] / np.outer(*sd)
    t4 = cpu()
    report = dict(
        cpu=t4 - t0,
        wall=wall() - start,
        keys=t1 - t0,
        prepare=t2 - t1,
        solve=t3 - t2,
        select=t4 - t3,
        calls=fn.calls,
        iter=nit,
        temp=j,
        loss=val,
        val=float(val[j]),
    )
    report.update(train=fn(w)[0], digest=sha256(m.tobytes()).hexdigest())
    return m, w, report


def code(t, seed):
    return (*wk.labels(t[:168], seed), *wk.labels(t[168:192], seed + 5000))


def measure(raw, t):
    a = [np.ascontiguousarray(z[:192]) for z in raw]
    obs = code(t, 11)
    for job in JOBS:
        if job[0] == "bipolar" and job[-1] in ("lb8", "mini72"):
            fit(a, obs, job, 11)
    all_runs = []
    for i, seed in enumerate(rb.SEEDS):
        obs = code(t, seed)
        jobs = JOBS.copy()
        np.random.default_rng(seed + 5092).shuffle(jobs)
        data = {}
        for j, job in enumerate(jobs):
            data[job] = fit(a, obs, job, seed)
            if j % 10 == 9:
                print(seed, j + 1, flush=True)
        all_runs.append((jobs, data))
    return all_runs


def evaluate(views, t, ids, m):
    votes = field.totals(field.reapply(views, m), t)
    z = np.mean(votes["fair"], axis=0) / 6
    people = [float(z[ids == i].mean()) for i in np.unique(ids)]
    return dict(
        top=float(z.mean()), nll=votes["nll"], people=people, ties=int(np.sum(votes["ties"]))
    )


def main():
    raw, t, g, people = rb.material()
    runs = measure(raw, t)
    v, h, _ = rv.data()
    a = [z[192:] for z in raw]
    cache = dict(raw=(a, v), bipolar=(features(a), features(v)))
    for i, (jobs, fitted) in enumerate(runs):
        doc = dict(seed=rb.SEEDS[i], order=jobs, rows={})
        for path, loss, engine, solver in JOBS:
            m, w, row = fitted[path, loss, engine, solver]
            base, z, ref = fitted[path, loss, "numpy", solver]
            row["weight_error"] = float(np.max(abs(w - z)))
            assert np.allclose(w, z, atol=2e-7, rtol=1e-6) and row["temp"] == ref["temp"]
            x, y = cache[path]
            row.update(
                source=evaluate(x, t[192:], people[192:], m),
                external=evaluate(y, h, np.repeat(np.arange(24), 8), m),
            )
            if solver == "lb8":
                old = sw.read(f"roll_fast_bits_{i}")["data"][path]["rows"][loss + "_8"]
                assert np.allclose(row["loss"], old["loss"][0], rtol=1e-7, atol=1e-8)
                assert abs(row["source"]["top"] - np.mean(old["fair"]) / 6) < 1e-10
                if engine == "numpy":
                    assert row["digest"] == old["digest"]
            doc["rows"][".".join([path, loss, engine, solver])] = row
        save(f"objective_{i}", doc)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    main()
