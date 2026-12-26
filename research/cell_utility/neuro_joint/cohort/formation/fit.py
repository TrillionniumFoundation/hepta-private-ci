"""Freeze both orientations, all candidate heads, the same-degree pairs and 24-dialogue priors."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..hierarchy.clusters import D, head, shared_heads
from ..links import summaries
from ..samples import ROUNDS, check
from ..support.fit import stamp
from .core import POOLS, select
from .panels import prepare

HERE = Path(__file__).resolve().parent


def program():
    files = ("PLAN.md", "core.py", "panels.py", "fit.py", "scoring.py", "../online/initial.json",
             "../support/training.json", "../hierarchy/clusters.py", "../support/panels.py",
             "../samples.py", "../links.py")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def diagnostics(pair, naive, n, prefix_gain):
    rows, degrees = pair.shape[:2]
    loads = np.stack([np.bincount(q.ravel(), minlength=n) for q in pair])
    agreement = (pair[::2, :, :, None] == pair[1::2, :, None, :]).sum(axis=(2, 3))/2
    check(np.all(loads.sum(axis=1) == degrees*2), "in-degree")
    return dict(candidates=n*(n-1)//2, pair_scores=int(rows*degrees*n*(n-1)//2),
                mean_used=float((loads > 0).sum(axis=1).mean()), mean_peak=float(loads.max(axis=1).mean()),
                mean_hhi=float(((loads/(degrees*2))**2).sum(axis=1).mean()),
                greedy_same=float((pair == naive).all(axis=2).mean()),
                reverse_edge_retained=float(agreement.mean()), chance_retained=2/n,
                reverse_pair_retained=float((agreement == 1).mean()),
                prefix_gain=float(prefix_gain.mean()),
                prefix_gain_by_endpoint=prefix_gain.mean(axis=0).tolist())


def train(ids, data, gram, rhs, prefix):
    count = len(gram)
    arrays = dict(gram=gram, rhs=rhs)
    timers = {n: dict(train_s=0., projection_s=0., search_s=0.) for n in POOLS}
    audit = {}
    for n in POOLS:
        arrays[f"cand{n}"] = np.empty((ROUNDS*2, n+1, D))
        arrays[f"all{n}"] = np.empty((ROUNDS, D))
        arrays[f"pool{n}"] = np.empty((ROUNDS, count, D))
    for r in range(ROUNDS):
        halves = [summaries(group, data) for group in np.split(ids[r], 2, axis=1)]
        for n in POOLS:
            start = perf_counter()
            ga, ba = np.zeros((D, D)), np.zeros(D)
            for h, donor in enumerate(halves):
                g, b = donor.gram[:n], donor.rhs[:n]
                gs, bs = g.sum(axis=0), b.sum(axis=0)
                parent = head(gs, bs)
                arms = arrays[f"cand{n}"][2*r+h]
                arms[0], arms[1:] = parent, shared_heads(g, b, parent)
                ga += gs
                ba += bs
            arrays[f"all{n}"][r] = head(ga, ba)
            arrays[f"pool{n}"][r] = np.stack([head(ga+a, ba+b) for a, b in zip(gram, rhs, strict=True)])
            timers[n]["train_s"] += perf_counter()-start
    for n in POOLS:
        pairs, naive, gains = [], [], []
        for ds in prefix:
            start = perf_counter()
            pred = ds.predict(arrays[f"cand{n}"][:, 1:])
            projected = perf_counter()
            pair, other, gain = select(pred, ds.y, ds.w)
            timers[n]["projection_s"] += projected-start
            timers[n]["search_s"] += perf_counter()-projected
            pairs.append(pair)
            naive.append(other)
            gains.append(gain)
        p, q = (np.stack(v, axis=1).astype(np.int16) for v in (pairs, naive))
        check(np.all(p[:, :, 0] < p[:, :, 1]), "distinct")
        arrays[f"pair{n}"], arrays[f"top{n}"] = p, q
        audit[str(n)] = diagnostics(p, q, n, np.stack(gains, axis=1))
    return arrays, audit, timers


def run(repo, work):
    folder = Path(work)
    folder.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    ids, data, gram, rhs, prefix, meta = prepare(repo)
    ready = perf_counter()
    arrays, audit, timers = train(ids, data, gram, rhs, prefix)
    done = perf_counter()
    np.savez(folder/"frozen.npz", **arrays)
    (folder/"prepare.json").write_text(json.dumps(dict(load_s=ready-start, fit_s=done-ready, pools=timers)))
    return dict(program=program(), archive=stamp(arrays), inputs=meta, diagnostics=audit, rounds=ROUNDS)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
