"""Assemble complete paths without using a held actor's inputs at any fit stage."""
from pathlib import Path
import numpy as np
from av_data import digest, weights
from av_opt import ETA
from bank_opt import deliver
from bank_policy import index
from cross_mix import ORDER
from resource_opt import C, aggregate, require


def order(d, anchor, mode, x):
    size = 4 if mode == "single" else 30
    require(x.shape == (13*size,), "parameters")
    source = "RLH".index(anchor)
    node = index(d["dist"], mode)
    a = x[:-size].reshape(size, 4, 3)[node]
    a[:, :, :, source] += x[-size:][node][:, :, None]*d["shadow"][:, :, source-1]
    require(a.min() >= -1.e-12 and a.sum((1, 3)).max() <= 1.+1.e-10
            and (a.sum((1, 3)) @ C).max() <= 15.+1.e-10, "complete path")
    return a


def sample(d, ix):
    out = {k: v if k == "scale" else v[ix] for k, v in d.items()}
    out["w"] = weights(out["ids"])
    return out


def support(train, held):
    count = np.empty_like(held["dist"])
    for t in range(4):
        evidence = np.zeros(2**(t+1), int)
        for who in np.unique(train["ids"]):
            nodes = np.unique(train["dist"][train["ids"] == who, t])
            evidence[nodes] += 1
        count[:, t] = evidence[held["dist"][:, t]]
    return count


def table(root, key, locks, j=None):
    if j is None:
        path = root/"retention"/(key+"-final.npy")
        expected = locks[0]["models"][key]["table"]
    else:
        path = root/"cross-actor"/(key+f"-{j}.npy")
        expected = locks[1]["models"][key]["tables"][j]
    require(digest(path) == expected, "policy")
    return np.load(path, allow_pickle=False)


def full(root, subset, anchor, d, locks, j=None):
    current = np.zeros((len(d["ids"]), 4, 4, 3))
    i = "RLH".index(anchor)
    current[:, :, :, i] = d["shadow"][:, :, i-1]
    requests = [current]
    for name in ORDER[1:]:
        k = f"{subset}_{anchor}_{name}"
        requests.append(order(d, anchor, name.split("_")[0], table(root, k, locks, j)))
    return np.stack(requests, 1)


def metrics(d, orders):
    net = []
    for plan in orders.transpose(1, 0, 2, 3, 4):
        net.append(deliver(d["prior"], d["y"], d["offers"], plan, d["scale"])[0])
    return np.stack(net, 1)


def ce(d, score):
    return aggregate(score.ravel(), np.repeat(d["w"]/4, 4), ETA)[0]


def excluded(root, subset, anchor, d, locks):
    n = len(d["ids"])
    steps = np.full((n, 7, 4, 4, 3), np.nan)
    counts = np.full((n, 4), -1, int)
    fit = []
    for j, who in enumerate(np.unique(d["ids"])):
        mask = d["ids"] == who
        train = sample(d, ~mask)
        held = sample(d, mask)
        require(len(np.unique(train["ids"])) == 7, "training actors")
        counts[mask] = support(train, held)
        steps[mask] = full(root, subset, anchor, held, locks, j)
        joint = full(root, subset, anchor, train, locks, j)
        train_net = metrics(train, joint)
        fit.append([ce(train, x)-ce(train, train_net[:, 0]) for x in train_net.transpose(1, 0, 2)])
    require(np.isfinite(steps).all() and counts.min() >= 0, "one held path per row")
    return steps, counts, np.mean(fit, 0)


def decompose(d, a, b, counts):
    left = np.exp(-ETA*b)
    right = np.exp(-ETA*a)
    delta = left-right
    margin = ce(d, a)-ce(d, b)
    w = d["w"]
    denom = w @ delta.mean(1)
    # log1p preserves precision even when movement is very small.
    ref = w @ right.mean(1)
    factor = np.log1p(denom/ref)/(ETA*denom) if denom else 1./(ETA*ref)
    steps = np.diff(delta, axis=1, prepend=0.)
    contrib = steps*w[:, None]*np.array([1., .75, .5, .25])*factor
    groups = np.searchsorted([1, 3], counts, side="left")
    rows = {}
    for j, tag in enumerate(("zero_one", "two_three", "four_plus")):
        hit = groups == j
        rows[tag] = dict(terms=int(hit.sum()), by_date=(contrib*hit).sum(0).tolist(),
                         total=float(contrib[hit].sum()))
    require(abs(margin-sum(z["total"] for z in rows.values())) < 1.e-10, "telescope")
    return dict(delta=margin, parts=rows, by_date=contrib.sum(0).tolist())


def diagnostics(d, steps, counts):
    v = metrics(d, steps)
    values = {name: ce(d, y) for name, y in zip(ORDER, v.transpose(1, 0, 2), strict=True)}
    gains = {}
    for r in ("fixed", "forward", "floor"):
        i, j = ORDER.index("feedback_"+r), ORDER.index("single_"+r)
        gains[r] = decompose(d, v[:, i], v[:, j], counts)
    return dict(values=values, gains=gains)
