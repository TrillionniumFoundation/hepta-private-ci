"""Component-isolated training, calibration and deterministic edge choices."""
from itertools import accumulate
import json
import sys

import numpy as np
from unknown_api import Q, SCALE, MODELS, digest, grouped, load, need, split
from unknown_features import Blocks, WIDTH, compound

ADJ = ("N", "ND", "NP")


def matrix(rows, cache, model):
    xs, ys = [], []
    for r in rows:
        x = cache.fetch(r.prompt, model)/SCALE
        y = np.eye(len(x))[r.answer]
        xs.append(x-x.mean(0))
        ys.append(y-y.mean())
    return np.vstack(xs), np.concatenate(ys)


def fit(rows, cache):
    values = {}
    for model in MODELS:
        x, y = matrix(rows, cache, model)
        w = np.linalg.solve(x.T@x+4*np.eye(x.shape[1]), x.T@y)
        q = np.rint(w*Q)
        need(np.max(np.abs(q)) <= 8*Q, "Q24 overflow")
        values[model] = q.astype(np.int64).tolist()
    return values


def adam(rows, cache, steps=128):
    """One row per candidate, one softmax loss per request, no padding."""
    rng = np.random.default_rng(718)
    x = np.vstack([cache.fetch(r.prompt, "NDP") for r in rows])/SCALE
    lengths = np.array([len(r.prompt.options) for r in rows])
    offset = np.array([0, *list(accumulate(lengths[:-1]))], dtype=int)
    goal = offset+np.array([r.answer for r in rows])
    x = np.c_[x, np.ones(len(x))]
    w = rng.normal(size=(x.shape[1], 16))/np.sqrt(x.shape[1])
    v = rng.normal(size=16)/4
    first = [np.zeros_like(t) for t in (w, v)]
    second = [s.copy() for s in first]
    for j in range(1, steps+1):
        a = np.tanh(x @ w)
        score = a @ v
        prob = np.exp(score-np.repeat(np.maximum.reduceat(score, offset), lengths))
        prob /= np.repeat(np.add.reduceat(prob, offset), lengths)
        prob[goal] -= 1
        prob /= len(goal)
        grad = [x.T @ ((prob[:, None]*v)*(1-a*a)), a.T @ prob]
        for k, t in enumerate((w, v)):
            first[k] = .9*first[k]+.1*grad[k]
            second[k] = .999*second[k]+.001*grad[k]**2
            t -= .01*(first[k]/(1-.9**j))/(np.sqrt(second[k]/(1-.999**j))+1.e-8)
    return w, v


def neural(x, net):
    w, v = net
    return (np.tanh(np.c_[x/SCALE, np.ones(len(x))] @ w) @ v).argmax().item()


def dot(prompt, model, cache, heads):
    x = cache.fetch(prompt, model)
    v = np.array(heads[model], dtype=np.int64)
    need(x.shape[1] == len(v) == len(model)*WIDTH, "channel width")
    return x @ v


def bucket(prompt, cache, heads):
    s = np.sort(dot(prompt, "N", cache, heads))
    return int(s[-1]-s[-2] >= SCALE*Q//4) + 2*int(compound(prompt.question))


def best(cal, cache, heads):
    if not cal:
        return dict(n=0, selected="N", scores={})
    scores = {k: grouped(cal, [int(dot(r.prompt, k, cache, heads).argmax()) for r in cal])
              for k in ADJ}
    return dict(n=len(cal), selected=max(ADJ, key=scores.get),
                scores={k: str(v) for k, v in scores.items()})


def select(train, cal, cache):
    heads = fit(train, cache)
    net = adam(train, cache)
    buckets = [bucket(r.prompt, cache, heads) for r in cal]
    selection = [best([r for r, b in zip(cal, buckets) if b == j], cache, heads) for j in range(4)]
    return dict(train=digest([r.number for r in train]), cal=digest([r.number for r in cal]),
                sizes=[len(train), len(cal)], heads=heads, neural=digest([v.tolist() for v in net]),
                fixed=best(cal, cache, heads), selection=selection), net


def main(folder):
    cache = Blocks()
    data = load(folder)
    lock = [select(*split(data, h)[:2], cache)[0] for h in range(5)]
    print(json.dumps(lock, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main(sys.argv[1])
