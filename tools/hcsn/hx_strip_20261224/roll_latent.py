"""Latent-compatible assignments and actor-isolated moment re-estimation from one target bit."""

import argparse
import numpy as np
from scipy.special import softmax, xlogy
from time import process_time as cpu
import torch
import roll_weak as wk
import roll_bits as rb
import roll_switch as sw
import roll_krylov as kry
import roll_fisher as field
from roll_fast_bits import Clock
from roll_decision import save
from write_bipolar import features

VARIANTS = ((1, 3), (4, 3), (1, 30), (4, 30))


def centered(x, scale):
    return [(v - v.mean(1, keepdims=True)) / s for v, s in zip(x, scale)]


def allowed(x, y):
    # All permutations compatible with the one observed bit, conditional as a joint event.
    ids = wk.codes(x, y).all(2)
    assert (ids.sum(1) == 36).all()
    return ids


def posterior(s, ids):
    logits = s.reshape(len(s), 36) @ sw.orders().T
    p = softmax(np.where(ids, logits, -np.inf), axis=1)
    q = (p @ sw.orders()).reshape(len(s), 6, 6)
    entropy = -float(xlogy(p, p).sum(1).mean())
    assert np.min(q) >= 0 and np.max(abs(q.sum(1) - 1)) < 1e-10
    return q, entropy


def edit(op, rhs, scale):
    lam = scale * op.trace() / len(rhs)
    if np.linalg.norm(rhs) < 1e-13:
        return np.zeros_like(rhs)
    for _, w in kry.krylov(lambda v: kry.product(op, v, lam), rhs, lambda r: r, 8):
        pass
    return w


def seed_fit(views, x, y):
    u, sd = field.prepare(*views)
    op = Clock(*u)
    w = edit(op, op.marginal(x, y), 30)
    return op, sd, w


def refit(op, q, r):
    return edit(op, op.adjoint(q) / op.g, r)


def validate(w, val, check, sd):
    loss = wk.valid(val.score(w), check)
    j = int(np.argmin(loss))
    return (w * field.MULT[j]).reshape(36, 32) / np.outer(*sd), dict(loss=loss, temp=j)


def inplace(train, val, x, y, check, tau, r):
    start = cpu()
    op, sd, w = seed_fit(train, x, y)
    test = Clock(*centered(val, sd))
    ids = allowed(x, y)
    result = {}
    for i in range(1, 9):
        q, h = posterior(op.score(w) * tau, ids)
        w = refit(op, q, r)
        if i in (1, 2, 4, 8):
            mat, row = validate(w, test, check, sd)
            row.update(entropy=h, seconds=cpu() - start)
            result[i] = (mat, q, row)
    return result


def isolation(train, val, x, y, check, groups, tau, r):
    start = cpu()
    people = np.unique(groups)
    assert len(people) == 56
    labels = allowed(x, y)
    qout = np.full((2, len(x), 6, 6), np.nan)
    ent = []
    for part in np.split(people, 7):
        held = np.isin(groups, part)
        fit = ~held
        assert held.sum() == 24 and fit.sum() == 144
        op, sd, w = seed_fit([v[fit] for v in train], x[fit], y[fit])
        ext = Clock(*centered([v[held] for v in train], sd))
        e = []
        for step in range(2):
            # The held group contributes only its visible code event at this point.
            q, h = posterior(ext.score(w) * tau, labels[held])
            qout[step, held] = q
            e.append(h)
            if step == 0:
                fit_q, _ = posterior(op.score(w) * tau, labels[fit])
                w = refit(op, fit_q, r)
        ent.append(e)
    assert np.isfinite(qout).all()
    prepared, sd = field.prepare(*train)
    op = Clock(*prepared)
    test = Clock(*centered(val, sd))
    rows = {}
    for i, q in enumerate(qout):
        w = refit(op, q, r)
        m, row = validate(w, test, check, sd)
        row["entropy"] = float(np.mean(ent, axis=0)[i])
        rows[i + 1] = m, q, row
    return rows, cpu() - start


def train_models(a, obs, g):
    start = cpu()
    x, y, xv, yv = obs
    check = wk.codes(xv, yv)
    train, val = ([z[s] for z in a] for s in (slice(168), slice(168, 192)))
    op, sd, w = seed_fit(train, x, y)
    test = Clock(*centered(val, sd))
    mat, row = validate(w, test, check, sd)
    q, h = posterior(np.zeros((len(x), 6, 6)), allowed(x, y))
    row.update(entropy=h, seconds=cpu() - start)
    results = {"start": (mat, q, row)}
    for r in (3, 30):
        w = refit(op, q, r)
        mat, row = validate(w, test, check, sd)
        row.update(entropy=h)
        results[f"uniform_{r}"] = mat, q, row
    cost = {}
    for tau, r in VARIANTS:
        z = inplace(train, val, x, y, check, tau, r)
        isolated, elapsed = isolation(train, val, x, y, check, g, tau, r)
        prefix = f"{tau}_{r}"
        cost[prefix] = elapsed
        for name, table in (("self", z), ("cross", isolated)):
            for j, v in table.items():
                results[f"{name}_{prefix}_{j}"] = v
    return results, cost


def study(i, raw, t, people, path):
    seed = rb.SEEDS[i]
    start = cpu()
    a = features([z[:192] for z in raw]) if path == "bipolar" else [z[:192] for z in raw]
    obs = (*wk.labels(t[:168], seed), *wk.labels(t[168:192], seed + 5000))
    enc = cpu() - start
    result, cost = train_models(a, obs, people[:168])
    # Only now do we assess the latent training pairs and evaluate the external split.
    rest = [z[192:] for z in raw]
    ext = features(rest) if path == "bipolar" else rest
    rows = {}
    for name, (m, q, row) in result.items():
        s = field.reapply(ext, m)
        train = q[t[:168]]
        row.update(
            actual=train.reshape(168, 6).mean(1).tolist(),
            truth_probability=float(train.mean()),
            **field.totals(s, t[192:]),
        )
        rows[name] = row
    prior = sw.read(f"roll_krylov_{i}")[path]["rows"]["plain_8"]
    assert prior["fair"] == rows["start"]["fair"]
    win = min((min(v["loss"]), k) for k, v in rows.items())
    print(seed, path, win, np.mean(rows[win[1]]["fair"]) / 6, flush=True)
    return dict(seed=seed, preparation=enc, seconds=cost, choice=win[1], rows=rows)


if __name__ == "__main__":
    torch.set_num_threads(1)
    p = argparse.ArgumentParser()
    p.add_argument("index", type=int, choices=range(5))
    i = p.parse_args().index
    a, t, g, u = rb.material()
    assert (g[:168] == 0).all() and (g[168:192] == 1).all() and (g[192:] > 1).all()
    save(f"latent_{i}", {name: study(i, a, t, u, name) for name in wk.PATHS})
