"""A difference of log partitions, a conditional moment surrogate, and warm linear solves."""

import numpy as np
import torch
from scipy.special import softmax, logsumexp
from time import process_time as cpu
import roll_latent as lat
import roll_fast_bits as fast
import roll_krylov as kry
import roll_weak as wk
import roll_bits as rb
import roll_fisher as field
import roll_switch as sw
from roll_decision import save
from write_bipolar import features

ARMS = ("cold", "plain", "pre", "pre2", "pre4", "zero", "safe", "search")
STEPS = (1, 2, 4, 8, 16)
COMPARE = ("joint_8", "adam", "adam_compact")


class Moment:
    def __init__(self, u, v, x, y):
        self.op = fast.Clock(u, v)
        self.reg = 3 * self.op.trace() / (self.op.d * self.op.e)
        self.table = sw.orders()[np.nonzero(lat.allowed(x, y))[1]].reshape(len(u), 36, 36)
        self.inv = kry.precondition(self.op, x, y, self.reg)
        self.c = self.op.marginal(x, y)

    def mat(self, w):
        return kry.product(self.op, w, self.reg)

    def logits(self, w):
        s = self.op.score(w).reshape(self.op.g, 36)
        local = (self.table @ s[..., None]).squeeze(-1)
        return s, local

    def posterior(self, local):
        return (softmax(local, axis=1)[:, None, :] @ self.table).squeeze(1)

    def true(self, w):
        s, l = self.logits(w)
        return float(
            (logsumexp(s @ sw.orders().T, axis=1) - logsumexp(l, axis=1)).mean()
            + 0.5 * self.reg * (w @ w)
        )

    def energy(self, w):
        _, l = self.logits(w)
        return float(logsumexp(l, axis=1).mean() - np.log(36) - 0.5 * w @ self.mat(w))

    def rhs(self, w, likelihood):
        s, l = self.logits(w)
        p = self.posterior(l)
        if not likelihood:
            return self.op.adjoint(p) / self.op.g
        q = softmax(s @ sw.orders().T, axis=1) @ sw.orders()
        return self.op.adjoint(p - q) / self.op.g - self.reg * w

    def step(self, w, kind, diagnose=False):
        if kind not in ARMS:
            raise ValueError("unknown solver")
        true = kind in ("safe", "search")
        rhs = self.rhs(w, true)
        initial = kind == "cold"
        r = rhs if initial or true else rhs - self.mat(w)
        n = {"cold": 8, "pre2": 2, "pre4": 4}.get(kind, 1)
        pre = (lambda x: x) if initial or kind == "plain" else self.inv
        d = np.zeros_like(r)
        if np.linalg.norm(r) > 1e-13:
            for _, d in kry.krylov(self.mat, r, pre, n):
                pass
        if initial:
            d = d - w
        mult = 1 / 15 if kind == "safe" else 1.0
        if kind == "search":
            old = self.true(w)
            while self.true(w + mult * d) > old - 0.5 * mult * (r @ d) + 1e-12:
                mult *= 0.5
                if mult < 1 / 32:
                    raise ArithmeticError("global curvature bound failed")
        out = w + mult * d
        if not diagnose:
            return out
        residual = rhs if true else rhs - self.mat(w)
        a = float(d @ residual)
        b = float(d @ self.mat(d))
        before, after = self.energy(w), self.energy(out)
        ll0, ll1 = self.true(w), self.true(out)
        e = abs(a - b)
        low = mult * a - 0.5 * mult**2 * b * (15 if true else 1)
        if kind != "cold":
            assert e <= 5e-9 * max(1, abs(a))
        if not true:
            assert after - before >= low - 1e-10
        else:
            assert ll0 - ll1 >= low - 1e-10 and ll0 - ll1 >= 0.5 * mult * a - 1e-10
        return out, dict(
            slope=a,
            norm=b,
            weak=low,
            rate=mult,
            residual=float(np.linalg.norm(residual)),
            energy=after,
            before=before,
            loss=ll1,
            prior=ll0,
        )


def fit(a, obs, path, kind, study=False):
    start = cpu()
    views = features(a) if path == "bipolar" else a
    (u, v), sd = field.prepare(*views)
    x, y, xv, yv = obs
    check = wk.codes(xv, yv)
    model = Moment(u[:168], v[:168], x, y)
    held = fast.Clock(u[168:], v[168:])
    w = np.zeros_like(model.c) if kind == "zero" else lat.edit(model.op, model.c, 30)
    prepared = cpu() - start
    history = []
    snapshots = {}
    for j in range(1, 17 if study else 9):
        if study:
            w, trace = model.step(w, kind, True)
            history.append(trace)
        else:
            w = model.step(w, kind)
        if (study and j in STEPS) or (not study and j == 8):
            m, selection = lat.validate(w, held, check, sd)
            snapshots[j] = m, selection
    return snapshots, history, dict(seconds=cpu() - start, prepared=prepared)


def score(ext, t, m):
    info = field.totals(field.reapply(ext, m), t)
    return dict(
        fair=np.mean(info["fair"], axis=0).tolist(), nll=info["nll"], ties=int(np.sum(info["ties"]))
    )


def run(raw, t, i):
    seed = rb.SEEDS[i]
    obs = (*wk.labels(t[:168], seed), *wk.labels(t[168:192], seed + 5000))
    x = [np.ascontiguousarray(a[:192]) for a in raw]
    jobs = [(p, k) for p in wk.PATHS for k in (*ARMS, *COMPARE)]
    np.random.default_rng(13287 + seed).shuffle(jobs)
    fitted = {}
    for p, k in jobs:
        if k in COMPARE:
            m, r = fast.train(x, obs[:2], obs[2:], seed, p, k)
            fitted[p, k] = (
                dict(
                    seconds=r["cpu"], prepared=r["encode"], selection=r["selection"], val=r["val"]
                ),
                {8: (m, None)},
                [],
            )
        else:
            snaps, _, timing = fit(x, obs, p, k)
            fitted[p, k] = timing, snaps, []
    for p in wk.PATHS:
        for k in ARMS:
            timing, orig, _ = fitted[p, k]
            snaps, h, _ = fit(x, obs, p, k, study=True)
            assert np.max(abs(snaps[8][0] - orig[8][0])) < 1e-10
            fitted[p, k] = timing, snaps, h
    out = dict(seed=seed, order=jobs)
    old = sw.read(f"roll_latent_{i}")
    for p in wk.PATHS:
        ext = [z[192:] for z in raw]
        if p == "bipolar":
            ext = features(ext)
        out[p] = {}
        for k in (*ARMS, *COMPARE):
            timing, snaps, h = fitted[p, k]
            details = {}
            for j, (m, v) in snaps.items():
                row = score(ext, t[192:], m)
                if v is not None:
                    row.update(val=min(v["loss"]), temp=v["temp"], loss=v["loss"])
                else:
                    row.update(val=timing["val"])
                details[j] = row
            if k == "cold":
                assert np.array_equal(
                    details[8]["fair"], np.mean(old[p]["rows"]["self_1_3_8"]["fair"], axis=0)
                )
            out[p][k] = dict(**timing, history=h, steps=details)
            print(
                i,
                p,
                k,
                round(timing["seconds"], 5),
                round(np.mean(details[8]["fair"]) / 6, 5),
                flush=True,
            )
    save(f"moment_step_{i}", out)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    a, t, g, u = rb.material()
    assert (g[:168] == 0).all() and (g[168:192] == 1).all() and (g[192:] > 1).all()
    obs = (*wk.labels(t[:168], 11), *wk.labels(t[168:192], 5011))
    x = [z[:192] for z in a]
    for k in ARMS:
        fit(x, obs, "bipolar", k)
    for k in COMPARE:
        fast.train(x, obs[:2], obs[2:], 11, "bipolar", k)
    for i in range(len(rb.SEEDS)):
        run(a, t, i)
