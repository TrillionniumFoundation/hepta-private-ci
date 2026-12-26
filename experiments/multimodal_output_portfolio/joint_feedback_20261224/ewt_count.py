"""Offset-specific suffix counts. Only allocate tables for the requested suffixes."""
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from ewt_score import TIMES, corpus, letters
from resource_opt import require


def prior(train):
    freq = np.stack([np.bincount(col, minlength=27) for col in train[:, 8:].T])
    return (freq+1.)/(len(train)+27.)


def code(x):
    return x @ (27**np.arange(x.shape[1]-1, -1, -1, dtype=np.int64))


def propose(train, visible):
    """Query values at one date. Queries do not enter any count, including smoothing."""
    t = visible.shape[1]
    require(t in TIMES and train.shape[1] == 16 and visible.min() >= 0 and visible.max() < 27,
            "panel")
    base = np.broadcast_to(prior(train), (len(visible), 8, 27)).copy()
    source = code(train[:, :t])
    keys = code(visible)
    for k in range(1, t+1):
        query, idx = np.unique(keys % (27**k), return_inverse=True)
        have = source % (27**k)
        match = query.searchsorted(have).clip(max=len(query)-1)
        take = match[query[match] == have]
        y = train[query[match] == have, 8:]
        counts = np.stack([np.bincount(27*take+z, minlength=len(query)*27).reshape(-1, 27)
                           for z in y.T], 1)
        mass = counts.sum(-1)
        require(np.array_equal(mass, np.broadcast_to(mass[:, :1], mass.shape)), "horizon alignment")
        base = (counts[idx]+12.*base)/(mass[idx, :, None]+12.)
    return base


def baseline():
    data = corpus()
    train = data["train"]
    visible = np.vstack((data["dev"], data["test"]))[:, :8]
    p = prior(train)
    predictions = np.stack([propose(train, visible[:, :t]) for t in TIMES], 1)
    out = {}
    store = {}
    for key, q in zip(("dev", "test"), np.split(predictions, [len(data["dev"])]), strict=True):
        out[key] = dict(prior=letters(np.broadcast_to(p, q.shape), data, key), count=letters(q, data, key))
        store[key] = q
        print(key, {k: v["all"]["means"] for k, v in out[key].items()})
    path = Path(os.environ["EWT_ROOT"])/"count.npz"
    np.savez(path, **store)
    dump(Path("ewt-count.json"), dict(marginal=out, prior=p.tolist(), predictions=digest(path),
                                     sources={k: digest(k) for k in ("ewt_count.py", "ewt-data.json", "ewt_score.py")}))


if __name__ == "__main__":
    baseline()
