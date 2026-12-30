"""Rebuild paired confidence intervals and exact conditional sign-flip tests."""
import sys
sys.dont_write_bytecode = True
import probe as q
import json
import numpy as np
from itertools import product

CONTRASTS = ([("hx", k) for k in ("linear", "leak", "tanh", "even_pool", "learn_curve")]
             + [("hx_gate", k) for k in ("odd_hx", "odd_linear", "odd_leak", "odd_tanh",
                                         "quadratic", "learn_curve", "even_pool", "hx")])


def signflip(counts):
    """Two-sided P(abs(sum_i S_i*d_i) >= abs(sum_i d_i)), integer d_i."""
    weights = np.ones(1)
    for d in abs(counts):
        if d == 0:
            continue
        nxt = np.zeros(len(weights)+2*d)
        nxt[2*d:] += .5*weights
        nxt[:-2*d] += .5*weights
        weights = nxt
    support = np.arange(len(weights))-len(weights)//2
    return float(weights[abs(support)>=abs(sum(counts))].sum())


def holm(rows):
    upper = 0.
    for idx, row in enumerate(sorted(rows, key=lambda r: r["p"])):
        upper = min(1., max(upper, row["p"]*(len(rows)-idx)))
        row["holm"] = upper


def scores(rows, n, pair, methods):
    fits = {}
    copies = 2 if pair else 1
    for r in rows:
        assert r["n"] == n*copies
        ok = np.unpackbits(np.frombuffer(bytes.fromhex(r["correct"]), dtype=np.uint8))
        ok = ok[:r["n"]].reshape(copies, n)
        assert np.isclose(ok.mean(), r["acc"])
        row = (r["kind"], r["seed"])
        assert row not in fits
        fits[row] = ok
    assert set(fits)==set(product(methods, q.exp.SEEDS))
    return {k: np.stack([fits[k, seed] for seed in q.exp.SEEDS]) for k in methods}


def summarize(name, task, rows, methods=q.METHODS, contrasts=CONTRASTS):
    _, yt, gt = q.exp.load_data(name, q.HERE.parents[1]/"audio")[-1]
    n = len(yt)
    groups = np.arange(n) if gt is None else gt
    levels, count = np.unique(groups, return_counts=True)
    assert np.all(count==count[0])
    pair = task=="pair"
    counts = np.bincount(yt)/n
    upper = .5*(1+counts.max())
    entropy = -np.sum(counts*np.log(counts))
    m = dict(sources=n, groups=len(levels), odd_top1_upper=float(upper) if pair else None,
             odd_ce_lower=float(entropy) if pair else None, variants={}, comparisons={})
    ok = scores(rows, n, pair, methods)
    assert len({r["params"] for r in rows})==1
    for k in methods:
        fits = [r for r in rows if r["kind"]==k]
        v = dict(acc=float(ok[k].mean()), ce=float(np.mean([r["ce"] for r in fits])),
                 seed_min=float(ok[k].mean((1,2)).min()), seed_max=float(ok[k].mean((1,2)).max()))
        if pair:
            v["both_correct"] = float(ok[k].all(1).mean())
            if k.startswith("odd_"):
                assert all(r["acc"]<=upper+1e-10 and r["ce"]>=entropy-1e-10 for r in fits)
        m["variants"][k] = v
    rng = np.random.default_rng(9191)
    # Each bootstrap resample contains entire sources or entire speakers.
    indices = rng.integers(len(levels), size=(20000, len(levels)), dtype=np.uint16)
    for i, j in contrasts:
        diff = ok[i].astype(int)-ok[j]
        by_seed = diff.mean((1, 2))
        paired_counts = np.array([diff[:, :, groups==g].sum() for g in levels])
        within = diff.shape[0]*diff.shape[1]*count[0]
        boot_means = paired_counts[indices].mean(1)/within
        ci = np.quantile(boot_means, [.025, .975])
        m["comparisons"][f"{i}-{j}"] = dict(delta=float(diff.mean()), ci=ci.tolist(),
            p=signflip(paired_counts), by_seed=by_seed.tolist(), pos_groups=int(sum(paired_counts>0)),
            neg_groups=int(sum(paired_counts<0)))
    return m


def main():
    for a in ([0,1,1,-2], [-2,1,1,3,0,1], [68,2,-50,1,1], [0,0]):
        brute = np.mean([abs(np.dot(s,a))>=abs(sum(a)) for s in product((-1,1), repeat=len(a))])
        assert abs(signflip(np.array(a))-brute)<1.e-12
    out = {}
    for name, task in product(("audio","digits"),("clean","pair")):
        stem = f"{name}_{task}"
        rows = json.loads((q.HERE/f"{stem}.json").read_text())
        out[stem] = summarize(name, task, rows)
    holm([r for s in out.values() for r in s["comparisons"].values()])
    q.save(q.HERE/"summary.json", out)
    for k in q.METHODS:
        print(k, *["%.2f"% (100*s["variants"][k]["acc"]) for s in out.values()])
    for stem, res in out.items():
        print(stem)
        for key, r in res["comparisons"].items():
            print(key, *(round(100*v,2) for v in (r["delta"], *r["ci"])), "%.3g"%(r["holm"]))


if __name__ == "__main__":
    main()
