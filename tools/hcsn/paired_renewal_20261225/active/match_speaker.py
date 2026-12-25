"""Compare low-rank analytic edits and local BP with identical support and raw queries."""

import hashlib
import json
import sys
from pathlib import Path

import torch
from torch.nn import functional as F

from acoustic_cv import encode
from acoustic_model import features, fit, hit, project, transform
from hear_search import load
from speaker_edits import SEEDS, now, partitions


def cost(z, y, w, w0):
    return 0.5 * ((z @ w - y).square().sum() + 0.25 * (w - w0).square().sum())


def ridge(x, y, w0):
    s = x @ x.T + 0.25 * torch.eye(len(x))
    d = torch.linalg.solve(s, y - x @ w0)
    return w0 + x.T @ d


@torch.enable_grad()
def solve(x, y, w0):
    start = now()
    w = ridge(x, y, w0)
    elapsed = now() - start
    result = {"edit": (w, elapsed)}
    start = now()
    lipschitz = torch.linalg.eigvalsh(x @ x.T)[-1].item() + 0.25
    a = w0.clone().requires_grad_()
    for i in range(1, 65):
        (grad,) = torch.autograd.grad(cost(x, y, a, w0), a)
        with torch.no_grad():
            a.add_(grad, alpha=-1 / lipschitz)
        if i in [1, 4, 16, 64]:
            result[f"step{i}"] = (a.detach().clone(), now() - start)
    return result, lipschitz


@torch.enable_grad()
def ce_update(raw, y, w0, mean, arm=None, proj=None):
    start = now()
    w = w0.clone().requires_grad_()
    params = [w]
    p = None
    if proj is not None:
        p = [v.clone().requires_grad_() for v in proj]
        params.extend(p)
    opt = torch.optim.AdamW(params, lr=0.01, weight_decay=0.01)
    for _ in range(16):
        opt.zero_grad(set_to_none=True)
        z = raw if p is None else features(raw @ p[0] + p[1], arm)
        out = F.normalize(z - mean) @ w
        loss = F.cross_entropy(10 * out, y)
        loss.backward()
        opt.step()
    dt = now() - start
    return (w.detach(), dt), None if p is None else [v.detach() for v in p]


def score(z, y, w, m):
    return hit(F.normalize(z - m) @ w, y)


def trial(arm, proj, base, x, y, s, q, xold, yold, all_feats):
    orig, w0 = base
    t0 = now()
    raw = x[s]
    tags = y[s]
    z = transform(raw, arm, proj)
    enc = now() - t0
    t0 = now()
    mean = z.mean(0)
    target = F.one_hot(tags, 20).float()
    unit = F.normalize(z - mean)
    prep = now() - t0
    models, L = solve(unit, target, w0)
    models["head_ce"], _ = ce_update(z, tags, w0, mean)
    full = None
    if arm != "linear":
        models["all_ce"], full = ce_update(raw, tags, w0, mean, arm, proj)
    opt = models["edit"][0]
    init_dist = float((opt - w0).norm())
    optimal = float(cost(unit, target, opt, w0))
    grad = unit.T @ (unit @ opt - target) + 0.25 * (opt - w0)
    diagnostic = {
        "L": L,
        "start_gap": init_dist,
        "optimum": optimal,
        "residual": float(grad.abs().max()),
        "steps": {},
    }
    # Report theoretical contraction and measured errors separately.
    for i in (1, 4, 16, 64):
        w = models[f"step{i}"][0]
        bound = init_dist * (1 - 0.25 / L) ** i
        gap = float((w - opt).norm())
        if gap > bound + 5.0e-5:
            raise ArithmeticError((gap, bound))
        diagnostic["steps"][str(i)] = [gap, bound]
    models = {"unchanged": (w0, 0.0), "center": (w0, 0.0), **models}
    outcomes = {}
    frozen, old = all_feats
    assert torch.allclose(frozen[s], z, rtol=1.0e-5, atol=3.0e-5)
    for name, (w, dt) in models.items():
        current = mean if name != "unchanged" else orig
        a, b, c = z, frozen[q], old
        redo = 0.0
        if name == "all_ce":
            t0 = now()
            a = transform(raw, arm, full)
            b = transform(x[q], arm, full)
            c = transform(xold, arm, full)
            redo = now() - t0
        start = now()
        adapted = score(b, y[q], w, current)
        transferred = score(c, yold, w, current)
        inference = now() - start
        u = F.normalize(a - current)
        outcomes[name] = dict(
            seconds=dt,
            head_eval=inference,
            encode_eval=redo,
            support=hit(u @ w, tags),
            query=adapted,
            other=transferred,
            old_center=score(c, yold, w, orig),
            objective=float(cost(u, target, w, w0)),
            logloss=float(F.cross_entropy(10 * (u @ w), tags)),
        )
    return dict(support_encoder=enc, prepare=prep, methods=outcomes, algebra=diagnostic)


def warmup():
    g = torch.Generator().manual_seed(2026)
    x = torch.randn(20, 16, 70, generator=g)
    tags = torch.arange(20)
    p = (0.01 * torch.randn(70, 60, generator=g), torch.zeros(60))
    for k in ["linear", "sighybrid", "hybrid"]:
        r = transform(x, k, p)
        w = torch.zeros(r.size(1), 20)
        y = F.one_hot(tags, 20).float()
        z = F.normalize(r - r.mean(0))
        solve(z, y, w)
        ce_update(r, tags, w, r.mean(0))
        if k != "linear":
            ce_update(x, tags, w, r.mean(0), k, p)


@torch.no_grad()
def run(path):
    torch.set_num_threads(1)
    torch.manual_seed(557)
    warmup()
    (x, y, s), (v, w, h) = load(path, True)
    t0 = now()
    tr = x[s != 11], y[s != 11]
    train = encode(tr[0], "roll"), tr[1]
    cost_train = now() - t0
    data = {11: (encode(x[s == 11], "roll"), y[s == 11])}
    for k in (4, 5):
        data[k] = (encode(v[h == k], "roll"), w[h == k])
    t0 = now()
    proj = project(*train)
    report = {"train_prep": cost_train, "projection": now() - t0, "replicas": {}}
    prior = {
        p["speaker"]: p
        for key in ["official", "development"]
        for p in json.loads(Path("enroll_" + key + ".json").read_text())["speakers"]
    }
    for arm in ["linear", "hybrid", "sighybrid"]:
        base, elapsed = fit(*train, arm, proj)
        keys = [11, 4, 5]
        results = {}
        for k in keys:
            old = [j for j in keys if (j == 11) != (k == 11)]
            xa, ya = data[k]
            xb, yb = (torch.cat([data[j][i] for j in old]) for i in [0, 1])
            start = now()
            cache = transform(xa, arm, proj), transform(xb, arm, proj)
            duration = now() - start
            original = score(cache[1], yb, base[1], base[0])
            assert original == sum(prior[j]["methods"][arm]["correct"] for j in old)
            rows = []
            for seed in SEEDS:
                for shots, sup, q in partitions(ya, seed):
                    ref = next(
                        item
                        for item in prior[k]["records"]
                        if item["seed"] == seed and item["shots"] == shots
                    )
                    assert (
                        hashlib.sha256(sup.numpy().tobytes()).hexdigest()
                        == ref["support"]
                        and len(q) == ref["n"]
                    )
                    check = trial(arm, proj, base, xa, ya, sup, q, xb, yb, cache)
                    for col, name in [(0, "unchanged"), (1, "center"), (3, "edit")]:
                        assert check["methods"][name]["query"] == ref["hits"][arm][col]
                    assert check["methods"]["unchanged"]["other"] == original
                    rows.append(dict(seed=seed, shots=shots, queries=len(q), **check))
            results[str(k)] = dict(
                held=k,
                other=old,
                other_n=len(yb),
                original=original,
                cache_seconds=duration,
                records=rows,
            )
            print(
                arm,
                k,
                len(rows),
                max(r["algebra"]["residual"] for r in rows),
                flush=True,
            )
        report["replicas"][arm] = dict(fit=elapsed, panels=results)
    return report


if __name__ == "__main__":
    Path("match_speaker.json").write_text(
        json.dumps(run(sys.argv[1]), separators=(",", ":"), allow_nan=False) + "\n"
    )
