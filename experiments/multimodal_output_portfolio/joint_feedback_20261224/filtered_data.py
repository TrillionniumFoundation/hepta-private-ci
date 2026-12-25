"""Four tradable claims on the same sample. Grammar holdings filter at the last paid date."""
from pathlib import Path
import os

import numpy as np
from av_data import digest, dump
from joint_dates import SEEDS
from resource_opt import require
from syntax_data import load, PHYS, anchor, BODIES
from syntax_eval import forecast
from syntax_fit import restore, sources as training
from syntax_law import factors, SPANS, laws
from verify_ewt import read

DATES = (4, 5, 6, 8)
FLOOR = 1./64.
SIMPLE = ("static", "latest")
ALL = (*BODIES, *SIMPLE)


def activity(raw):
    row = raw[:, -1].astype(np.float64)
    return row[:, 91:95].mean(1)+10.*row[:, 95:111].mean(1)


def bit(h, x, cut):
    return 2*h+(activity(x) > np.array(cut)[h])


def history(x, cuts):
    group = np.zeros(len(x), int)
    rows = []
    for end, threshold in zip(DATES, cuts, strict=True):
        group = bit(group, x[:, :end], threshold)
        rows.append(group)
    return np.column_stack(rows)


def thresholds(x, w):
    h = np.zeros(len(x), int)
    cuts = []
    support = []
    for t, end in enumerate(DATES):
        a = activity(x[:, :end])
        vals = []
        for j in range(1 << t):
            idx = np.flatnonzero(h == j)
            require(len(idx) > 1, "signal support")
            order = idx[a[idx].argsort(kind="stable")]
            weight = np.cumsum(w[order])
            vals.append(float(a[order[weight.searchsorted(weight[-1]*.5)]]))
        cuts.append(vals)
        h = bit(h, x[:, :end], vals)
        support.append(np.bincount(h, minlength=2 << t).tolist())
    require(min(support[-1]) > 0 and np.array_equal(history(x, cuts)[:, -1], h), "train bits")
    return cuts, support


def uniform(allowed):
    return factors(np.zeros((*allowed.shape[:-1], 43)), allowed)


def condition(p, allowed):
    """Keep the slot law of an existing holding and remove colors that are now impossible."""
    q = p.copy()
    c = q[..., :4]
    c *= allowed
    denom = c.sum(-1, keepdims=True)
    require(denom.min() > 0., "compatibility")
    c /= denom
    return q


def at_target(p, labels):
    out = np.ones(p.shape[:-1])
    for a, b in SPANS:
        out *= (p[..., a:b]*labels[..., a:b]).sum(-1)
    require(out.min() > 0. and out.max() < 1.+1.e-12, "supported target")
    return out


def probability(q, colors, labels):
    """Teacher side only. Calendar j, order i <= j, no suffix dictionary in memory."""
    base = at_target(uniform(colors), labels[:, None])
    n, s = q.shape[:2]
    require(q.shape == (n, s, 4, 43) and colors.shape == (n, 4, 4), "shape")
    tilt = np.zeros((n, s, 4, 4))
    for j in range(4):
        p = condition(q[:, :, :j+1], colors[:, None, j:j+1])
        mass = at_target(p, labels[:, None, None])
        tilt[:, :, j, :j+1] = (1.-FLOOR)*(mass-base[:, None, j:j+1])
    return base, tilt


def spelling(k, orders, offers, allowed):
    """Inference, for a batch with common first word. No target access."""
    require(orders.shape == offers.shape[:2] and offers.shape[2] == 43, "orders")
    use = orders*(1.-FLOOR)
    require(orders.min() >= 0. and orders.sum(1).max() <= 1.+1.e-10, "trading limit")
    u = laws(k, uniform(allowed))
    dist = u*(1.-use.sum(1, keepdims=True))
    for t in range(offers.shape[1]):
        active = use[:, t] > 0.
        if active.any():
            part = condition(offers[active, t], allowed[active])
            dist[active] += use[active, t:t+1]*laws(k, part)
    require(abs(dist.sum(1)-1.).max() < 1.e-9 and
            (dist-u*(FLOOR-1.e-10)).min() >= -1.e-13 and (dist[u == 0.] == 0.).all(), "legal law")
    return dist


def opening(x, prior):
    require(x.shape[1] >= 4, "opening time")
    start = np.broadcast_to(prior, (len(x), 144)).copy()
    start[:, :64] = x[:, 3, 27:91]
    start[:, 80:] = np.tile(x[:, :4, 95:111].astype(float).mean(1), (1, 4))
    return start


def simple(x, prior, body):
    out = np.broadcast_to(prior, (len(x), 144)).copy()
    out[:, :64] = x[:, -1, 27:91]
    out[:, 80:] = np.tile(x[:, :, 95:111].astype(float).mean(1), (1, 4))
    if body == "latest":
        out[:, 64:80] = np.tile(x[:, -1, 91:95], (1, 4))
    return out


def estimates(root, panel, name, fit):
    if name in SIMPLE:
        p = uniform(panel["colors"])
        v = np.stack([simple(panel["x"][:, :t], fit["stats"]["prior"], name) for t in DATES], 1)
        return p[:, None], v[:, None]
    pairs = []
    for seed in SEEDS:
        model = restore(root, f"{name}_all_{seed}", fit)
        q, a, _ = forecast(model, panel)
        pairs.append((q, a))
    return tuple(np.stack(x, 1) for x in zip(*pairs))


def parameters():
    fit = read("syntax-fits.json")
    require(fit["sources"] == training(), "locked models")
    return fit


def sources():
    return {k: digest(k) for k in ("FILTERED.md", "filtered_data.py", "syntax_eval.py", "syntax-fits.json",
         "syntax_law.py", "syntax_data.py", "spoken-train-panel.json")}


def measure(data, prior):
    w, x = data["w"], data["x"]
    cuts, counts = thresholds(x, w)
    start = opening(x, prior)
    scales = [-float(w @ np.log(at_target(uniform(data["colors"]), data["target"][:, None])).mean(1))]
    for a, b in PHYS:
        scales.append(float(w @ ((start[:, a:b]-data["y"][:, a:b])**2).mean(1)))
    return dict(cuts=cuts, counts=counts, scales=scales, sources=sources(), floor=FLOOR)


if __name__ == "__main__":
    d = load(Path(os.environ["GRID_ROOT"]), "train")
    obj = measure(d, parameters()["stats"]["prior"])
    print(dump(Path("filtered-train.json"), obj))
