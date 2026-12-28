"""Exploratory challenge after observing preliminary retrieval and the length shortcut.

Condition on BOTH the raw padded width and the active sample count. Only groups
with at least three candidates enter the conditional test. No tuning is done.
"""
import pen
from collections import Counter
import json
from time import perf_counter

import numpy as np

EXTRA = ("quadratic", "raw", "hx_time", "leak_time", "linear_time", "hx_time_wrong",
         "hx_plus", "linear_plus", "leak_plus", "motion", "motion_hx", "motion_linear", "motion_leak")


def factors(samples):
    def active(z):
        idx = np.flatnonzero(np.any(z != 0, axis=0))
        return int(idx[-1]-idx[0]+1)
    triples = [(x.shape[1], active(x[:2]), active(x[2:])) for x in samples]
    codes, labels = np.unique(triples, axis=0, return_inverse=True)
    if not np.array_equal(codes[:, 1], codes[:, 2]):
        raise ValueError("duration agreement changed")
    return labels, codes


def subsets(groups):
    ids = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    return [i for i in ids if len(i) >= 3]


def winner(scores):
    w = scores == scores.max(1, keepdims=True)
    return w / w.sum(1, keepdims=True)


def motion(x):
    speed = np.linalg.norm(x, axis=2, keepdims=True)
    diff = np.diff(x, axis=1, prepend=x[:, :1])
    accel = np.linalg.norm(diff, axis=2, keepdims=True)
    radial = np.sum(diff * x, axis=2, keepdims=True)
    signals = np.concatenate([x, abs(x), x*x, speed, accel, radial], axis=2) if x.shape[-1] == 2 else \
              np.concatenate([x, abs(x), x*x, accel], axis=2)
    return signals.reshape(len(x), -1)


def features(views, seed):
    flat = [pen.encode(None, x, "raw") for x in views]
    quad = [pen.encode(None, x, "quadratic") for x in views]
    shaped = [motion(x) for x in views]
    values = dict(raw=flat, quadratic=quad, motion=shaped)
    for kind in ("hx", "linear", "leak"):
        z = [pen.encode(t, x, kind+"_time") for t, x in zip(pen.towers(kind, seed), views)]
        values[kind+"_time"] = z
        values[kind+"_plus"] = [np.column_stack(pair) for pair in zip(quad, z)]
        values["motion_"+kind] = [np.column_stack(pair) for pair in zip(shaped, z)]
    values["hx_time_wrong"] = values["hx_time"]
    return values


def test_model(method, xy, seed, widths):
    a, b = xy
    n = pen.N
    idx = pen.derange(widths[:n], seed) if method.endswith("_wrong") else np.arange(n)
    projections, _ = pen.maps(a[:n], b[idx])
    x, y = [pen.normalize(z[n:] @ w + bias)[0] for z, (w, bias) in zip((a,b), projections)]
    return x @ y.T


def conditional(blocks, groups, draws=5000):
    """Aggregate across models/seeds with one common permutation per group."""
    keys = sorted(blocks)
    n = sum(map(len, groups))
    rng = np.random.default_rng(19253)
    sims = np.zeros((draws, len(keys)))
    obs = np.zeros(len(keys))
    var = np.zeros(len(keys))
    deltas = []
    for g, ids in enumerate(groups):
        m = len(ids)
        b = np.stack([blocks[k][g] for k in keys])
        sel = rng.random((draws, m)).argsort(1)
        # Row i receives the label of column pi(i) in both directions.
        sims += b[:, np.arange(m)[None, :], sel].sum(2).T
        traces = b.trace(axis1=1, axis2=2)
        obs += traces
        centered = b-b.mean(1, keepdims=True)-b.mean(2, keepdims=True)+b.mean((1,2), keepdims=True)
        var += (centered**2).sum((1,2))/(m-1)
        deltas.append(traces)
    p = ((sims >= obs[None, :] - 1e-10).sum(0)+1)/(draws+1)
    counts = rng.multinomial(len(groups), np.full(len(groups), 1/len(groups)), size=2000)
    means = 100 * (counts @ np.stack(deltas)) / (counts @ np.array(list(map(len, groups))))[:, None]
    params = dict(group_counts=dict(sorted(Counter(map(len, groups)).items())), n=n,
                  chance=round(100*len(groups)/n, 6), draws=draws, models={}, differences={})
    for j, key in enumerate(keys):
        params["models"][key] = dict(r1=round(100*obs[j]/n, 6),
             null_sd=round(100*np.sqrt(var[j])/n, 6),
             p_perm=round(p[j], 6), p_bonf=round(min(1., p[j]*len(keys)), 6))
    for a,b in [("hx_time","leak_time"), ("hx_time","linear_time"),
                ("hx_time","hx_time_wrong"), ("quadratic","hx_time"), ("motion","quadratic"),
                ("hx_plus","quadratic"), ("motion_hx","motion"), ("motion_hx","motion_leak"),
                ("motion_hx","motion_linear")]:
        i,j = keys.index(a), keys.index(b)
        ci = np.quantile(means[:, i]-means[:, j], [.025, .975])
        params["differences"][a+"-"+b] = np.round([100*(obs[i]-obs[j])/n, *ci], 6).tolist()
    return params


def main():
    start = perf_counter()
    views, widths, _ = pen.data()
    labels, codes = factors(pen.read("xtest")["xtest"])
    groups = subsets(labels)
    parts = {k:[np.zeros((len(g),len(g))) for g in groups] for k in EXTRA}
    out = dict(total_duration_cells=len(codes), steps=pen.STEPS, width=pen.H,
               seeds=pen.SEEDS, exploratory=True, full_recall_pct={})
    duration_only = np.equal.outer(labels, labels).astype(float)
    out["padding_and_active_length_only_r1"] = round(pen.topk(duration_only)[:,0].mean()*100,6)
    full = {k:[] for k in EXTRA}
    for seed in pen.SEEDS:
        feats = features(views, seed)
        for key in EXTRA:
            score = test_model(key, feats[key], seed, widths)
            for j, ids in enumerate(groups):
                a = score[np.ix_(ids,ids)]
                parts[key][j] += (winner(a) + winner(a.T).T) / (2 * len(pen.SEEDS))
            full[key].append(np.r_[pen.topk(score).mean(0), pen.topk(score.T).mean(0)])
    out["full_recall_pct"] = {k:pen.pct(np.asarray(v)) for k,v in full.items()}
    out["conditional"] = conditional(parts, groups)
    out["seconds"] = round(perf_counter()-start, 3)
    print(json.dumps(out["conditional"], indent=2))
    (pen.HERE / "duration.json").write_text(json.dumps(out, indent=1, allow_nan=False)+"\n")


if __name__ == "__main__":
    with pen.threadpool_limits(limits=1):
        main()
