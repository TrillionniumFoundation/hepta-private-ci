"""Class codes, direct writing, and physical two-exit scoring for 10 finite grid cells."""

import torch, math
from dual_hit import rates, midpoint, law
from contact_contract import physical, coefficients
from abandonment import rate
from hit_scale import quote, read
from contract_table import START, END, DENSITY, CELLS
from shd_reversible import inputs
from soft_record import encode
from vocab_model import timer, digest
from torch.nn import functional as F


SEEDS = (431, 773, 991)
PAIRS = ("bilingual", "adjacent", *SEEDS)


def order(group):
    if group == "bilingual":
        return torch.arange(20).reshape(2, 10).T.flatten()
    if group == "adjacent":
        return torch.arange(20)
    if group not in SEEDS:
        raise ValueError("group")
    return torch.randperm(20, generator=torch.Generator().manual_seed(group))


def exact(u):
    return rate(physical(u, torch.zeros_like(u))[0])


def table(u, c):
    t = (u - START).clamp(0, END - START) * DENSITY
    i = t.long().clamp_max(CELLS - 1)
    z = t - i
    a, b, w, k = c[i].unbind(-1)
    return rate(a + z * (b + z * (w + z * k)))


def logs(r):
    mu = 1.1 * (2 * r[:, ::2] - 1)
    s = 0.35 + 0.45 * r[:, 1::2]
    z = rates(mu, s, torch.ones_like(s))
    k, g = z.unbind(-1)
    delta = 16 * k
    base = torch.logaddexp(16 * g, -16 * g)
    return torch.stack([delta - base, -delta - base], -1).flatten(1)


def responses(u, kind, co=None):
    if kind == "linear":
        return u
    if kind == "sigmoid":
        v = (2 * u).sigmoid()
    elif kind == "physical":
        v = exact(u) if co is None else table(u, co)
    else:
        raise ValueError("model")
    return logs(v)


def codes(ix, kind):
    if kind == "linear":
        return torch.eye(20, dtype=torch.float64), {}
    basis = torch.eye(20, dtype=torch.float64)[:, ix].reshape(20, 10, 2)
    up, low = basis.unbind(-1)
    R = torch.stack([0.5 + 0.25 * (up - low), 0.35 + 0.30 * (up + low)], -1).flatten(1)
    req = quote(logs(R).exp())
    assert req[:, ix.argsort()].argmax(1).equal(torch.arange(20))
    obs = read(req).reshape(20, 10, 2)
    param = law(midpoint(obs), torch.ones_like(up))
    mu, s = param.unbind(-1)
    v = torch.stack([(1 + mu / 1.1) * 0.5, (s - 0.35) / 0.45], -1).flatten(1)
    if kind == "physical":
        left = torch.full_like(v, -1.0)
        right = torch.full_like(v, 4.0)
        for _ in range(49):
            m = (left + right) * 0.5
            take = exact(m) < v
            left = torch.where(take, m, left)
            right = torch.where(take, right, m)
        target = (left + right) / 2
    elif kind == "sigmoid":
        target = torch.logit(v) / 2
    else:
        raise ValueError("kind")
    recovered = quote(responses(target, kind).exp())
    delta = float((recovered - req).abs().max())
    assert delta < 1e-11 and float((v - R).abs().max()) < 1e-9
    return target, dict(
        price_gap=delta,
        level_gap=float((v - R).abs().max()),
        rank=int(torch.linalg.matrix_rank(target)),
        code=target.tolist(),
    )


def get(path):
    train, valid, test = inputs(path)

    def pack(X):
        return (X[0].flatten(1).contiguous(), *X[1:])

    a, b, c = map(pack, (train, valid, test))
    assert a[0].shape == (7158, 1120)
    return a, b, c


def fit(x, y, C):
    X = x - x.mean(0)
    Y = C[y]
    t = Y - Y.mean(0)
    G = X.T @ X / len(X)
    G.diagonal().add_(0.01)
    J = X.T @ t / len(X)
    W = torch.cholesky_solve(J, torch.linalg.cholesky(G))
    bias = Y.mean(0) - x.mean(0) @ W
    rem = float((G @ W - J).abs().max())
    assert rem < 1e-10
    return torch.cat([W, bias[None]]), rem


def linear(x, W):
    return x @ W[:-1] + W[-1]


def report(W, kind, ix, data, co=None):
    x, y, *sp = data
    u = linear(x, W.double())
    a = responses(u, kind)
    reverse = ix.argsort()
    v = a[:, reverse]
    price = quote(v.exp()) if kind != "linear" else v
    pred = price.argmax(1)
    hit = pred == y
    panel = dict(
        hits=int(hit.sum()),
        n=len(y),
        loss=float(F.cross_entropy(4 * v, y)),
        scores=digest(price),
        rounding=int((v.argmax(1) != pred).sum()),
        first=encode(pred.numpy().astype("uint8")),
    )
    if sp:
        panel["people"] = [int((hit & (sp[0] == i)).sum()) for i in (4, 5)]
    if co is not None:
        q = responses(linear(x.float(), W.float()), kind, co)[:, reverse]
        panel["fast"] = dict(
            changed=int((q.argmax(1) != pred).sum()),
            logit_gap=float((q - v).abs().max()),
        )
    return panel


def lookup():
    t = coefficients()[0][:, 0].contiguous()
    assert float(t[int(-START * DENSITY), 1]) == 1 / DENSITY and math.isfinite(
        float(t.sum())
    )
    return t


@torch.no_grad()
def direct(data):
    (x, y), valid, test = data
    ix = order("adjacent")
    clock = {}
    with timer(clock, "plain_fit"):
        W, err = fit(x, y, torch.eye(20, dtype=x.dtype))
    with timer(clock, "plain_eval"):
        ref = [report(W, "linear", ix, d) for d in (valid, test)]
    record = []
    init = None
    for group in PAIRS:
        idx = order(group)
        for kind in ("physical", "sigmoid"):
            ts = {}
            with timer(ts, "invert"):
                code, check = codes(idx, kind)
            with timer(ts, "fit"):
                Z, res = fit(x, y, code)
            with timer(ts, "compose"):
                H = W @ code
            with timer(ts, "eval"):
                rows = [report(Z, kind, idx, d) for d in (valid, test)]
            alternate = report(H, kind, idx, test)
            assert alternate["first"] == rows[1]["first"]
            gap = float((Z - H).abs().max())
            assert gap < 1e-9
            if kind == "physical" and group == "bilingual":
                init = Z
            record.append(
                dict(
                    group=group,
                    kind=kind,
                    order=idx.tolist(),
                    calibration=check,
                    seconds=ts,
                    normal=res,
                    equivalence=gap,
                    weight=digest(Z),
                    valid=rows[0],
                    test=rows[1],
                )
            )
    return init, dict(
        plain=dict(
            weight=digest(W), normal=err, seconds=clock, valid=ref[0], test=ref[1]
        ),
        rows=record,
    )
