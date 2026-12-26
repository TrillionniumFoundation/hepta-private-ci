"""Cached 1537-parameter residual edits at 768 channels on public counterfactual inputs."""

import hashlib
import math
import time
import torch
from torch.nn import functional as F
from torch.optim.adam import adam

from large_core import read_weights, run_layers, output, WIDTH, EPS
from abandonment import velocity, transmit, quotes_to_coordinates
from quotes import Q0


def directions(W, targets):
    dev = targets.device
    head = W["embed_out.weight"].double()
    g = head * W["gpt_neox.final_layer_norm.weight"].double()
    g = g - g.mean(-1, keepdim=True)
    beta = head @ W["gpt_neox.final_layer_norm.bias"].double()
    power = g.square().sum(-1)
    y = g[targets]
    b = ((beta[targets, None] - beta[None, :] - 0.251) / math.sqrt(WIDTH)).clamp_max(
        0.0
    )
    rhs = (power[targets, None] + power[None, :] - 2 * y @ g.T).clamp_min(
        0.0
    ).sqrt() - b
    loc = torch.arange(len(y), device=dev)
    rhs[loc, targets] = 1.0
    u = F.normalize(y)
    done = torch.zeros(len(y), dtype=torch.bool, device=dev)
    counts = done.long()

    def residual(v):
        logits = v @ g.T
        score = (
            logits[loc, targets, None] - logits + b * v.norm(dim=-1, keepdim=True)
        ) / rhs
        score[loc, targets] = torch.inf
        return score.min(-1)

    for _ in range(48):
        capacity, j = residual(u)
        done = done | (capacity > 0.015)
        if bool(done.all()):
            break
        a = y - g[j]
        step = (0.025 * rhs[loc, j] - b[loc, j] - (a * u).sum(-1)).clamp_min(
            0
        ) / a.square().sum(-1).clamp_min(1.0e-12)
        u = torch.where(done[:, None], u, F.normalize(u + a * step[:, None]))
        counts = counts + (~done).long()
    cap, _ = residual(u)
    vec = (1.005 * u / cap.clamp_min(0.001)[:, None]).float()
    centered = vec.double() - vec.double().mean(-1, keepdim=True)
    cert, _ = residual(centered)
    ok = (cap > 0.001) & (cert > 1.0)
    return torch.where(ok[:, None], vec, 0.0), dict(
        iterations=counts.tolist(),
        cap=cap.tolist(),
        norm=vec.norm(dim=-1).tolist(),
        certificate=cert.tolist(),
        success=ok.tolist(),
    )


def keymask(rows, dev):
    def member(s, queries):
        return any(
            s[i : i + len(k)] == k for k in queries for i in range(len(s) - len(k) + 1)
        )

    return torch.tensor(
        [[member(z, r["keys"]) for z in r["ids"]] for r in rows], device=dev
    )


def interpolate(x):
    f = F.pad(x.double(), (0, 1), value=1.0)
    labels = f.new_tensor([4.0] * 4 + [-4.0] * 12).expand(len(x), 16)
    coef = torch.linalg.solve(f @ f.transpose(1, 2), labels[:, :, None])
    incoming = (f.transpose(1, 2) @ coef).squeeze(-1).float()
    gap = (F.pad(x, (0, 1), value=1.0) @ incoming[:, :, None]).squeeze(-1) - labels
    return incoming, gap.abs().amax(1).tolist()


def ratio(score):
    def wave(s):
        rate = velocity(s, torch.full_like(s, Q0))
        pair = rate.reshape(-1, 1, 1).expand(-1, 1, 2)
        msg, _ = transmit(pair)
        decoded = (quotes_to_coordinates(msg).mean(-1) + 0.5).reshape_as(s)
        assert float((rate - decoded).abs().max()) < 1e-9
        return decoded

    a, b = wave(score.double()), wave(-score.double())
    return (a / (a + b)).float()


def inject(z, h, v):
    size = ((z - z.mean(-1, keepdim=True)).square().sum(-1) + WIDTH * EPS).sqrt()
    return z + (size * h)[:, :, None] * v[:, None, :]


def logits(W, x, z, gate, params):
    q = F.pad(x, (0, 1), value=1.0)
    h = (q * params[:, None, : WIDTH + 1]).sum(-1).sigmoid() * gate
    return output(W, inject(z, h, params[:, WIDTH + 1 :]))


def cached_bp(W, x, z, mask, y):
    initial = x.new_zeros((len(x), WIDTH * 2 + 1)).requires_grad_()
    left = output(W, z[:, 4:]).log_softmax(-1)
    target = y[:, None, None].expand(-1, 4, 1)
    ma, mb, t = torch.zeros_like(initial), torch.zeros_like(initial), torch.tensor(0.0)
    for _ in range(32):
        initial.grad = None
        r = logits(W, x, z, mask, initial).log_softmax(-1)
        ce = -r[:, :4].gather(2, target).mean((1, 2))
        kl = (left.exp() * (left - r[:, 4:])).sum(-1).mean(1)
        (ce + kl).sum().backward()
        with torch.no_grad():
            adam(
                [initial],
                [initial.grad],
                [ma],
                [mb],
                [],
                [t],
                amsgrad=False,
                beta1=0.9,
                beta2=0.999,
                lr=0.005,
                weight_decay=0.0,
                eps=1e-8,
                maximize=False,
            )
    assert torch.isfinite(initial).all()
    return initial.detach()


def summary(log, baseline, y):
    ix = torch.arange(len(log), device=log.device)
    main = log[ix, :, y]
    top, who = log.topk(2, -1)
    gap = main - torch.where(who[:, :, 0] == y[:, None], top[:, :, 1], top[:, :, 0])
    keep = baseline == who[:, :, 0]
    assert bool(torch.isfinite(gap).all())
    return dict(
        target=(gap[:, 0] > 0).tolist(),
        para=(gap[:, 1:3] > 0).sum(1).tolist(),
        near=keep[:, 3:13].sum(1).tolist(),
        same=keep[:, 13:].sum(1).tolist(),
        margins=gap[:, :3].tolist(),
    )


def benchmark(path, rows, device, batch=12):
    timings = {}

    def clock(k=None):
        if device == "cuda":
            torch.cuda.synchronize()
        now = time.perf_counter()
        if k is not None:
            timings[k] = timings.get(k, 0.0) + now - last
        return now

    last = clock()
    W = read_weights(path, device)
    last = clock("load")
    groups = []
    for i in range(0, len(rows), batch):
        group = rows[i : i + batch]
        y = torch.tensor([r["new"] for r in group], device=device)
        old = torch.tensor([r["old"] for r in group], device=device)
        inputs = [s for r in group for s in r["ids"]]
        mask = keymask(group, device)
        all_x, all_z = [], []
        for start in range(0, len(inputs), 32):
            x, z = run_layers(W, inputs[start : start + 32])
            all_x.append(x)
            all_z.append(z)
        xs, zs = [torch.cat(q).view(len(group), 41, WIDTH) for q in (all_x, all_z)]
        x, z = xs[:, 16:], zs[:, 16:]
        key = mask[:, 16:]
        last = clock("frozen")
        v, record = directions(W, y)
        fit, residual = interpolate(xs[:, :16])
        last = clock("analytic")
        bp = cached_bp(W, xs[:, :16], zs[:, :16], mask[:, :16], y)
        last = clock("bp")
        base = output(W, z)
        ref = base.argmax(-1)
        scores = (F.pad(x, (0, 1), value=1.0) * fit[:, None, :]).sum(-1)
        gate = ratio(scores)
        last = clock("base_and_price")
        label = base.clone()
        ix = torch.arange(len(group), device=device)
        label[ix, :, y] = -torch.inf
        label[ix, :, y] = torch.where(key, label.max(-1).values + 0.25, base[ix, :, y])
        result = dict(
            original=summary(base, ref, y),
            override=summary(label, ref, y),
            bp=summary(logits(W, x, z, key, bp), ref, y),
        )
        for name, h in [
            ("entity", key),
            ("smooth", key * gate),
            ("binary", key * (scores > 0)),
            ("sigmoid", key * scores.sigmoid()),
        ]:
            out = output(W, inject(z, h, v))
            result[name] = summary(out, ref, y)
            if name == "entity":
                valid = (h > 0) & torch.tensor(record["success"], device=device)[
                    :, None
                ]
                rival = out.clone()
                rival[ix, :, y] = -torch.inf
                raw = out[ix, :, y] - rival.max(-1).values
                minimum = torch.where(valid, raw, torch.inf).amin(-1)
                assert bool((minimum >= 0.25).all())
                record["on_min"] = [
                    v if math.isfinite(v) else None for v in minimum.tolist()
                ]
        groups.append(
            dict(
                cases=[r["id"] for r in group],
                write=record,
                arms=result,
                known=(ref[:, 0] == old).tolist(),
                base_top=ref[:, 0].tolist(),
                frozen_signature=hashlib.sha256(
                    x.detach().cpu().contiguous().numpy().tobytes()
                ).hexdigest(),
                equality_residual=residual,
            )
        )
        last = clock("test")
    return dict(groups=groups, timing=timings)
