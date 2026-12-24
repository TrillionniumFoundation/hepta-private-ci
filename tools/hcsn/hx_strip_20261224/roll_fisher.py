"""One quadratic edit for the full matching likelihood on frozen time features."""

import argparse
from hashlib import sha256
from math import lgamma
from pathlib import Path
from time import process_time as timer

import numpy as np
from scipy.linalg import solve
from scipy.optimize import minimize
from scipy.special import logsumexp, softmax
import torch
import roll_switch as sw
from roll_decision import save, decision

RIDGE = (0.03, 0.3, 3.0, 30.0, 300.0)
MULT = (1 / 16, 1 / 4, 1.0, 4.0, 16.0, 64.0)
METHODS = ("write", "lbfgs")


def prepare(x, y):
    """x, y: group x candidate x time x feature. First G=168 groups are the only fit data."""
    scales = []
    u = []
    for z in (x, y):
        a = z - z.mean(1, keepdims=True)
        s = np.sqrt((a[:168] ** 2).mean(axis=(0, 1, 2))).clip(min=1e-9)
        u.append(a / s)
        scales.append(s)
    return u, scales


def design(x, y):
    if x.ndim != 4 or x.shape[:3] != y.shape[:3] or x.shape[1] != 6:
        raise ValueError("two aligned six-element sequences")
    z = np.einsum("gitd,gjte->gijde", x, y, optimize=True) / x.shape[2]
    return z.reshape(*z.shape[:3], -1)


def stats(z):
    # E(sum selected scores)^2 for a uniform permutation equals ||scores||^2/(n-1)
    # for centered rows and columns. Center the design to remove round-off first.
    g, n, _, d = z.shape
    if max(abs(z.sum(2)).max(), abs(z.sum(1)).max()) > 1e-9:
        raise ValueError("center along both candidate axes before fitting")
    a = z.reshape(-1, d)
    h = a.T @ a / ((n - 1) * g)
    c = z.trace(axis1=1, axis2=2).mean(0)
    return h, c


def fgrad(w, z, reg):
    # Exact full-permutation likelihood, one label per group. Fit pairs run along the diagonal.
    p = sw.orders()
    a = z.reshape(-1, len(w))
    s = (a @ w).reshape(-1, 36)
    b = s @ p.T
    n = len(b)
    val = (logsumexp(b, axis=-1) - s[:, ::7].sum(1)).mean()
    err = softmax(b, axis=1) @ p
    err[:, ::7] -= 1
    return val + 0.5 * reg * (w @ w), (a.T @ err.ravel()) / n + reg * w


def quadratic(h, c, reg):
    m = h.copy()
    m.flat[:: len(c) + 1] += reg
    w = solve(m, c, assume_a="pos")
    err = np.linalg.norm(m @ w - c) / max(1e-30, np.linalg.norm(c))
    assert err < 1e-9
    return w, float(err)


def fit(z, h, c, reg, kind):
    start = timer()
    if kind == "write":
        w, err = quadratic(h, c, reg)
        info = dict(residual=err, steps=1, calls=0)
    else:
        res = minimize(
            fgrad,
            np.zeros_like(c),
            args=(z, reg),
            method="L-BFGS-B",
            jac=True,
            options=dict(maxiter=20, ftol=1e-12, gtol=1e-9),
        )
        assert res.status in (0, 1) and res.nit <= 20
        w = res.x
        info = dict(steps=int(res.nit), calls=int(res.nfev), code=int(res.status))
    elapsed = timer() - start
    obj, grad = fgrad(w, z, reg)
    info.update(fit=elapsed, objective=float(obj), grad=float(np.linalg.norm(grad)))
    if kind == "write":
        lower, _ = fgrad(w / 15, z, reg)
        # The Hessian cap guarantees this fixed shrinkage improves on the uniform prediction.
        guaranteed = float(c @ w) / 30
        assert lower <= lgamma(7) - guaranteed + 1e-10
        info.update(safe=float(lower), drop_bound=guaranteed)
    else:
        assert obj <= lgamma(7) + 1e-10
    return w, info


def totals(s, t):
    p = sw.router(s, 1, "set")
    target = np.stack((t, t.swapaxes(-1, -2)))
    a = np.stack((p, p.swapaxes(-1, -2)))
    winner = a.argmax(-1) == target.argmax(-1)
    # Fractional top credit on a 1e-12 tie, also preserve the first-index metric.
    ties = a >= a.max(-1, keepdims=True) - 1e-12
    fair = (target * ties).sum(-1) / ties.sum(-1)
    return dict(
        wins=winner.sum(-1).tolist(),
        fair=fair.sum(-1).tolist(),
        nll=sw.loss(s, t, 1, "set"),
        ties=(ties.sum(-1) > 1).sum(-1).tolist(),
    )


def mm(z, w):
    return (z.reshape(-1, len(w)) @ w).reshape(z.shape[:3])


def select(z, g, t, kind, h, c):
    train = z[:168]
    v = z[168:][g == 1]
    q = t[g == 1]
    costs = []
    best = None
    total = 0.0
    for i, r in enumerate(RIDGE):
        reg = float(r * h.trace() / len(c))
        w, info = fit(train, h, c, reg, kind)
        start = timer()
        s = mm(v, w)
        loss = [sw.loss(s, q, b, "set") for b in MULT]
        j = int(np.argmin(loss))
        sec = timer() - start
        assert min(loss) >= 0 and np.isfinite(loss).all()
        info.update(loss=loss, valid=sec, ridge=reg)
        costs.append(info)
        total += sec + info["fit"]
        if best is None or loss[j] < best[0]:
            best = (loss[j], i, j, w * MULT[j])
    val, i, j, w = best
    pred = mm(z[168:][g > 1], w)
    return w, dict(val=val, option=[i, j], costs=costs, total=total, **totals(pred, t[g > 1]))


def views(x, g, method, i):
    import roll_address as ra
    from retrieval import embed

    k = sw.read(f"roll_keys_{i}")
    y = ra.identities(int((g > 0).sum()))
    train = [z[g == 0] for z in x]
    held = [z[g > 0][torch.arange(len(idx))[:, None], idx] for z, idx in zip(x, y)]
    if i == 5:
        net, _ = ra.write(train, method)
    else:
        net, _ = ra.fit(train, method, k["seed"])
    with torch.no_grad():
        a, v = [embed(op, arr) for op, arr in zip(net, held)]
        s = (a @ v.transpose(1, 2)).contiguous().numpy()
        assert sha256(s.tobytes()).hexdigest() == k["models"][method]["sha"]
        assert np.array_equal(s, sw.scores(i, method)[0])
        start = timer()
        feats = []
        for op, tr, ev in zip(net, train, held):
            src = torch.cat((tr, ev))
            if method == "raw":
                a = src
            else:
                op.head = torch.nn.Identity()
                a = op(src.flatten(0, 1)).reshape(len(src), 6, 8, -1)
            feats.append(a.double().numpy())
    return feats, timer() - start, net


def run(i):
    import roll_address as ra
    from retrieval import inputs

    torch.use_deterministic_algorithms(True)
    ra.binary()
    x, full, _, _ = inputs()
    g, _, truth = sw.seed_data()
    t = truth[0]
    assert np.array_equal(full[full > 0].numpy(), g)
    table = {}
    for method in sw.read(f"roll_keys_{i}")["models"]:
        features, fe_time, _ = views(x, full, method, i)
        t0 = timer()
        u, sd = prepare(*features)
        z = design(*u)
        made = timer() - t0
        t0 = timer()
        h, c = stats(z[:168])
        cost = timer() - t0
        item = dict(features=fe_time, design=made, stats=cost, shape=[len(q) for q in sd])
        for kind in METHODS:
            w, row = select(z, g, t, kind, h, c)
            if i == 5 and kind == "write":
                # Fold channel scales into the edit for a raw, centered activation interface.
                weight = w.reshape(*item["shape"]) / np.outer(*sd)
                path = Path(f"roll_cache/field_{method}.npy")
                np.save(path, weight, allow_pickle=False)
                row["sha"] = sha256(weight.tobytes()).hexdigest()
                s = reapply(features, weight)
                assert abs(s - mm(z, w)).max() < 1e-8
            item[kind] = row
            print(
                i,
                method,
                kind,
                row["option"],
                round(row["val"], 5),
                round(row["total"], 5),
                flush=True,
            )
        table[method] = item
    return table


def reapply(features, w):
    x, y = [z - z.mean(1, keepdims=True) for z in features]
    return np.einsum("gitd,gjtd->gij", x @ w, y, optimize=True) / x.shape[2]


def serialized(replay=False):
    import roll_address as ra
    from retrieval import inputs

    torch.use_deterministic_algorithms(True)
    x, full, _, ref = inputs()
    table = sw.read("roll_fisher_5")
    g, _, truth = sw.seed_data()
    loss, name = min((row["write"]["val"], m) for m, row in table.items())
    info = table[name]["write"]
    w = np.load(f"roll_cache/field_{name}.npy", allow_pickle=False)
    assert sha256(w.tobytes()).hexdigest() == info["sha"]
    features, _, net = views(x, full, name, 5)
    heads = (
        []
        if name == "raw"
        else [
            {k: v.detach().numpy().tolist() for k, v in layer.state_dict().items()} for layer in net
        ]
    )
    s = reapply(features, w)[168:]
    s0 = s[g == 1]
    assert abs(sw.loss(s0, truth[0, g == 1], 1, "set") - loss) < 1e-10
    record = dict(
        source=ref,
        name=name,
        loss=loss,
        matrix=w.tolist(),
        towers=heads,
        scores=sha256(np.ascontiguousarray(s[g > 1]).tobytes()).hexdigest(),
    )
    if replay:
        assert record == sw.read("roll_field")
    else:
        save("field", record)
    a = deployed(
        sw.read("roll_field"),
        (
            [z[168:] for z in features]
            if name == "raw"
            else [
                z[full > 0][torch.arange(len(idx))[:, None], idx].numpy()
                for z, idx in zip(x, ra.identities(len(g)))
            ]
        ),
    )
    assert np.array_equal(a, s)
    print(name, loss, flush=True)
    pre = sw.router(a[g > 1], 1, "set")
    p = np.stack((pre, pre.swapaxes(-1, -2)))
    return decision(p, truth[:, g > 1], (64, 512, 4096), (1, 64))


@torch.no_grad()
def deployed(record, views):
    """views are two independent, unlabeled (batch,6,8,d) arrays, normalized as in retrieval."""
    name = record["name"]
    if len(views) != 2 or any(x.shape != (len(views[0]), 6, 8, d) for x, d in zip(views, (36, 32))):
        raise ValueError("two complete synchronized candidate sets")
    if not len(views[0]) or not all(np.isfinite(v).all() for v in views):
        raise ValueError("empty or nonfinite query")
    if name == "raw":
        x = [np.asarray(z, dtype=np.float64) for z in views]
    else:
        from roll_address import Encoder

        if name not in ("write_roll", "write_tanh"):
            raise ValueError(name)
        x = []
        for states, v in zip(record["towers"], views, strict=True):
            net = Encoder(v.shape[-1], name.removeprefix("write_"))
            net.head = torch.nn.Identity()
            net.load_state_dict(
                {k: torch.tensor(t, dtype=torch.float32) for k, t in states.items()}
            )
            u = net.eval()(torch.as_tensor(v, dtype=torch.float32).flatten(0, 1))
            x.append(u.reshape(len(v), 6, 8, -1).double().numpy())
    w = np.asarray(record["matrix"], dtype=np.float64)
    if w.shape != (x[0].shape[-1], x[1].shape[-1]) or not np.isfinite(w).all():
        raise ValueError("invalid weight matrix")
    return reapply(x, w)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", choices=["selected", *map(str, range(6))])
    j = p.parse_args().index
    torch.set_num_threads(1)
    if j == "selected":
        save("field_delay", serialized())
    else:
        save("fisher_" + j, run(int(j)))
