"""Exact control teacher and amortized critic. NumPy, no private data."""
import os
for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[k] = "1"
import hashlib
import itertools
import json
from pathlib import Path
import platform
import numpy as np

M = np.arange(16)
BITS = 1 << np.arange(4)
FLAG = (M[:, None] & BITS) != 0
DEPTH = 3
FEE = .018
GAMMA = 1.8


def instance(n, seed, shift=False):
    rng = np.random.default_rng(seed)
    p = rng.integers(10 if shift else 25, 96 if shift else 81, (n, 4))
    weight = rng.uniform(.09, .35, (n, 4))
    need = rng.choice([1, 3, 5, 9, 15], n)
    return p, weight, need


def emit_table(w, need, t):
    # Simultaneous output. No mode substitution for a mandatory modality.
    valid = ((need[:, None] & M) == need[:, None]) & (FLAG.sum(1) <=
            (FLAG[need].sum(1)[:, None] + t))
    v = np.einsum("ij,nj,kj->nik", .27+.73*FLAG, w, FLAG)
    # Complementarity for successfully refined synchronized audio and video.
    av = ((M & 10) == 10).astype(float)
    v += .15*av[None, :, None]*av[None, None, :]
    v -= .025*FLAG.sum(1)[None, None, :]
    return np.where(valid[:, None, :], v, -np.inf)


def ce(p, a, b):
    return -np.log((1-p)*np.exp(-GAMMA*a)+p*np.exp(-GAMMA*b))/GAMMA


def features(p, w, need, t):
    n = len(w)
    z = np.broadcast_to(FLAG, (n, 16, 4))
    common = np.concatenate([p, w*3, FLAG[need]], axis=-1)
    return np.concatenate([np.broadcast_to(common[:, None], (n, 16, 12)), z,
                           w[:, None, :]*p[:, None, :]*(1-z)*4,
                           np.full((n, 16, 1), t/DEPTH)], axis=-1)


def solve(inp, actor=None):
    pp, w, need = inp
    p = pp/100
    rows = []
    for t in range(DEPTH+1):
        e = emit_table(w, need, t)
        best = e.max(-1)
        if not t:
            value = best
            continue
        q = ce(p[:, None, :], value[:, :, None], value[:, M[:, None] | BITS]) - FEE
        x = features(p, w, need, t)
        gain = q - best[:, :, None]
        rows.append((x, gain))
        pred = gain if actor is None else predict(x, actor)
        action = np.concatenate([np.zeros_like(best[:, :, None]), pred], axis=-1).argmax(-1)
        table = np.concatenate([best[:, :, None], q], axis=-1)
        value = np.take_along_axis(table, action[:, :, None], axis=-1)[:, :, 0]
    return value[:, 0], rows


def committed(inp):
    # For each input optimize over every sequence of 0..3 attempts committed at t=0.
    # Failures are independent, retries allowed. Give even this comparator
    # the optimal *observed* final output subset. Unit discount makes order
    # irrelevant, so evaluate just 35 multisets instead of 85 sequences.
    pp, w, need = inp
    best = np.full(len(w), -np.inf)
    for k in range(DEPTH+1):
        e = emit_table(w, need, DEPTH-k).max(-1)
        for seq in itertools.combinations_with_replacement(range(4), k):
            prob = 1-(1-pp/100)**np.bincount(seq, minlength=4)
            mass = np.prod(np.where(FLAG, prob[:, None, :], 1-prob[:, None, :]), axis=-1)
            assert np.allclose(mass.sum(1), 1.)
            u = -np.log((mass*np.exp(-GAMMA*e)).sum(1))/GAMMA - k*FEE
            best = np.maximum(best, u)
    return best


def predict(x, actor):
    a, b, c, d = actor
    return (np.maximum(0., x@a + b)@c + d)/10


def train(rows, seed):
    x = np.concatenate([r[0] for r in rows]).reshape(-1, 21)
    y = 10*np.concatenate([r[1] for r in rows]).reshape(-1, 4)
    rng = np.random.default_rng(seed)
    a, b, c, d = params = [rng.normal(0, .22, (21, 64)), np.zeros(64),
                          rng.normal(0, .1, (64, 4)), np.zeros(4)]
    mom, var = [[np.zeros_like(p) for p in params] for _ in range(2)]
    for j in range(1, 1601):
        i = rng.integers(len(x), size=256)
        h = np.maximum(0., x[i]@a+b)
        dy = (h@c+d-y[i])/len(i)
        dh = (dy@c.T)*(h > 0)
        for u, m, v, g in zip(params, mom, var,
                (x[i].T@dh, dh.sum(0), h.T@dy, dy.sum(0))):
            m[:] = .9*m + .1*g
            v[:] = .999*v + .001*g*g
            u -= (.004 if j <= 1200 else .001)*(m/(1-.9**j))/(np.sqrt(v/(1-.999**j))+1e-8)
    return params


def study(seed):
    _, rows = solve(instance(768, seed))
    net = train(rows, seed+1)
    result = {"seed": seed, "updates": 1600, "parameters": sum(x.size for x in net)}
    for name, shifted in [("iid", False), ("wider", True)]:
        inp = instance(1024, seed+2+shifted, shifted)
        opt, _ = solve(inp)
        learned, _ = solve(inp, net)
        fixed = committed(inp)
        assert np.all(opt+1e-12 >= np.maximum(fixed, learned))
        def stats(mask):
            return {k: round(float(v[mask].mean()), 9) for k,v in
                    [("teacher", opt), ("critic", learned), ("committed", fixed),
                     ("gap", opt-learned), ("critic_minus_committed", learned-fixed),
                     ("critic_loses", learned < fixed-1e-10)]} | {"n": int(mask.sum())}
        result[name] = {k: stats(m) for k,m in
                        [("all", inp[2]>0), ("mandatory_four", inp[2]==15),
                         ("optional", inp[2]!=15)]}
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("run with checks enabled")
    results = [study(s) for s in [81231, 91321, 147131]]
    doc = dict(studies=results, numpy=np.__version__, python=platform.python_version())
    Path("result.json").write_text(json.dumps(doc, separators=(",", ":"), allow_nan=False))
    print(results[0]["iid"]["all"])
