"""Smooth byte-specific decoding, analytic coverage, and matched subset posteriors."""

import argparse
from functools import lru_cache
import json
from pathlib import Path
from time import process_time
import numpy as np
from scipy.special import logsumexp
import torch
import roll_switch as base

ALPHAS = (1, 4, 16, 64)
STEPS = (1, 4, 16, 64)


def sharpen(p, alpha):
    if alpha == 1:
        return p
    if alpha not in ALPHAS or np.min(p) < 0:
        raise ValueError("invalid mass or exponent")
    q = p**alpha
    return q / q.sum(-1, keepdims=True)


def ratio_bound(p, alpha):
    top = np.sort(p, axis=-1)
    return top[..., -1] >= (65 / 7) ** (1 / alpha) * top[..., -2]


def decision(p, t, delays=(64, 512), alphas=ALPHAS):
    gates = np.stack([sharpen(p, n) for n in alphas])
    r, y = base.run(gates, t, delays, details=True)
    _, symbols = base.payload(t.shape[1])
    candidate = np.eye(6)[p.argmax(-1)] @ symbols
    one = gates.max(-1) >= 0.65
    assert np.array_equal(r["covered"], one & r["assignment"])
    proven = np.stack([ratio_bound(p, j) for j in alphas])
    assert (one[proven]).all()
    r["top_covered"] = one
    r["ratio_sufficient"] = proven
    r["top_margin"] = np.min((gates @ symbols) * candidate, axis=-1)
    r["bit_now"] = base.matches(gates @ symbols, t @ symbols).sum(-1)
    r["invalid_now"] = (
        ~base.matches((gates @ symbols)[..., None, :], symbols[..., None, :, :]).all(-1).any(-1)
    )
    for j, z in y.items():
        keep = base.matches(z, candidate).all(-1)
        assert keep[one].all()
        assert (r[f"strong_{j}"][one] == r["assignment"][one]).all()
        r[f"top_{j}"] = keep
    return dict(zip(map(str, alphas), base.compact(r)))


def many(p, t, n=64):
    # Without replacement within each six-item group. Count each decision before applying noise.
    rng = np.random.default_rng(842015)
    gates = np.stack([sharpen(p, j) for j in ALPHAS])
    expectation = {k: 0 for k in ("bytes", "bits", "invalid", "posterior_bytes", "posterior_bits")}
    for _ in range(n):
        ids = rng.random((*t.shape[:2], 256)).argsort(-1)[..., :6]
        x = np.unpackbits(ids.astype(np.uint8)[..., None], axis=-1).astype(float) * 2 - 1
        y = gates @ x
        hit = base.matches(y, t @ x)
        cand = base.matches(y[..., None, :], x[..., None, :, :]).all(-1)
        choices = (p * cand).sum(-1)
        risk_bits = (1 + np.where(y > 0, 1, -1) * (p @ x)).sum(-1) / 16
        assert (choices <= p.max(-1) + 1e-12).all()
        assert np.max(risk_bits - risk_bits[:1]) < 1e-12
        expectation["bytes"] += hit.all(-1).sum(-1)
        expectation["bits"] += hit.sum((-1, -2))
        expectation["invalid"] += (~cand.any(-1)).sum(-1)
        expectation["posterior_bytes"] += choices.sum(-1)
        expectation["posterior_bits"] += risk_bits.sum(-1)
    return {
        str(j): {
            d: {k: v[i, l].tolist() for k, v in expectation.items()}
            for l, d in enumerate(base.DIRECTIONS)
        }
        for i, j in enumerate(ALPHAS)
    }


def normalize(x, steps):
    z = x.copy()
    for _ in range(steps):
        z -= logsumexp(z, axis=-1, keepdims=True)
        z -= logsumexp(z, axis=-2, keepdims=True)
    return z - logsumexp(z, axis=-1, keepdims=True)


@lru_cache(None)
def transitions(n):
    # D_j(S) sums assignments of the first j rows to subset S, |S|=j.
    if not 1 <= n <= 16:
        raise ValueError("exact solver for 1..16 slots")
    order = [[s for s in range(1 << n) if s.bit_count() == k] for k in range(n + 1)]
    result = []
    for old, new in zip(order, order[1:]):
        ix = {s: i for i, s in enumerate(old)}
        adj = [[(ix[s ^ (1 << j)], j) for j in range(n) if s >> j & 1] for s in new]
        result.append(torch.tensor(adj, dtype=torch.long).unbind(-1))
    return result


def partition(x):
    if x.ndim < 2 or x.shape[-1] != x.shape[-2] or not x.is_floating_point():
        raise ValueError("square scores")
    z = x.new_zeros((*x.shape[:-2], 1))
    for i, (a, b) in enumerate(transitions(x.shape[-1])):
        z = torch.logsumexp(z[..., a.to(x.device)] + x[..., i, b.to(x.device)], -1)
    return z.squeeze(-1)


def exact(x):
    return torch.autograd.grad(partition(x).sum(), x, create_graph=True)[0]


def evaluate_router():
    _, i, name, _ = base.read("roll_select")["winner"]
    g, _, t = base.seed_data()
    a = g == 1
    x = base.scores(i, name)
    ref = base.read("roll_select")["options"][i][name]
    z = x[:, ~a] * ref["set"]["beta"]
    goal = base.router(z, 1, "set")
    dp = exact(torch.tensor(z, requires_grad=True)).detach().numpy()
    err = float(abs(dp - goal).max())
    assert err < 5e-11
    out = {}
    for k in STEPS:
        loss = [float(-normalize(x[:, a] * b, k)[t[:, a]].mean()) for b in base.TEMPS]
        beta = base.TEMPS[np.argmin(loss)]
        u = np.exp(normalize(x[:, ~a] * beta, k))
        same = np.exp(normalize(z, k))
        out[str(k)] = dict(
            loss=loss,
            beta=beta,
            matched_tv=(0.5 * abs(same - goal).sum(-1).mean(-1)).tolist(),
            tv=(0.5 * abs(u - goal).sum(-1).mean(-1)).tolist(),
            col=abs(u.sum(-2) - 1).max(-1).tolist(),
            correct=(u.argmax(-1) == t[:, ~a].argmax(-1)).sum(-1).tolist(),
        )
    return dict(dp_error=err, steps=out)


def bench():
    rng = np.random.default_rng(1964)
    data = {}
    for n in (4, 6, 8, 10, 12):
        b = 12
        x = rng.normal(size=(b, n, n))
        t = torch.tensor(x, requires_grad=True)
        fun = {
            "subset": lambda: exact(t).detach().numpy(),
            "four": lambda: np.exp(normalize(x, 4)),
            "sixteen": lambda: np.exp(normalize(x, 16)),
        }
        if n == 6:
            fun["enum"] = lambda: base.router(x, 1, "set")
        out = {k: f() for k, f in fun.items()}
        rows = {k: [] for k in fun}
        for _ in range(7):
            for k in rng.permutation(list(fun)):
                start = process_time()
                val = fun[k]()
                rows[k].append(1e3 * (process_time() - start))
                assert np.isfinite(val).all() and np.max(abs(val - out[k])) < 1e-11
        data[str(n)] = dict(
            ms=rows,
            delta={k: float(abs(u - out["subset"]).sum(-1).mean() / 2) for k, u in out.items()},
        )
    return data


def save(name, data):
    Path("roll_" + name + ".json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"
    )


def selected():
    _, i, name, route = base.read("roll_select")["winner"]
    p, g, _, t = base.batches(i, name)
    return p[base.ROUTES.index(route)], t


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=("short", "long", "risk", "scale", "router", "smoke"))
    args = ap.parse_args()
    torch.set_num_threads(1)
    if args.task == "scale":
        save("scale", bench())
    elif args.task == "router":
        save("router", evaluate_router())
    elif args.task == "smoke":
        p = base.router(np.random.default_rng(17).normal(size=(2, 3, 6, 6)), 2, "set")
        t = np.broadcast_to(np.eye(6, dtype=bool), p.shape)
        print(decision(p, t, (8,))["1"][base.DIRECTIONS[0]]["strong_8"])
        print(many(p, t, 2)["1"][base.DIRECTIONS[1]]["bytes"])
    else:
        p, t = selected()
        if args.task == "risk":
            save("risk", many(p, t))
        elif args.task == "short":
            save("decision", decision(p, t))
        else:
            save("distant", decision(p, t, (64, 512, 4096), (1, 64)))
