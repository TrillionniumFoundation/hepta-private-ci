"""Direct writes in a continuous two-layer network. Fit all time scales before test."""

import json
import sys
import torch
from torch.nn import functional as F
from live import Recognition
from physical import Physical
from shd import data, rank_scores
from study import ridge


def drive(layer, frames, code):
    u = frames.flatten(0, 1)
    w, b = ridge(u, code, 0.04)
    z = u @ w
    values, vectors = torch.linalg.eigh(z.T @ z)
    v = vectors[:, -layer.out_features :].flip(1)
    v = v * torch.gather(v, 0, v.abs().argmax(0, keepdim=True)).sign()
    w, b = w @ v, b @ v
    scale = 0.4 / (u @ w).std(0, correction=0).clamp_min(1e-5)
    layer.weight.copy_((w * scale).T)
    layer.bias.copy_(b * scale)
    return float(values[-layer.out_features :].sum() / values.sum())


def trace(model, x, durations, n):
    rows = [model(b.transpose(0, 1), durations, steps=n)[0] for b in x.split(512)]
    return 6 * (torch.cat(rows, dim=1) - 0.375)


def scores(model, x, n):
    return torch.cat([model(b, n) for b in x.split(512)])


def fit(x, labels, n):
    net = Recognition()
    net.durations.fill_(0.2 * n)
    y = F.one_hot(labels, 20).to(x)
    t = (torch.arange(16, dtype=x.dtype) + 0.5) * (torch.pi / 16)
    basis = torch.cos(t[:, None] * torch.arange(3))
    code = (basis[:, None, :, None] * (y - y.mean(0))[None, :, None, :]).reshape(-1, 60)
    first, second = net.physical.layers
    keep1 = drive(first, x.transpose(0, 1), code)
    prefix = Physical([70, 24])
    prefix.layers[0].load_state_dict(first.state_dict())
    assert torch.equal(prefix.clock, net.physical.clock[:1])
    keep2 = drive(second, trace(prefix, x, net.durations, n), code)
    h = trace(net.physical, x, net.durations, n)
    z = h.unflatten(0, (8, 2)).mean(1).transpose(0, 1).flatten(1)
    sd = z.std(0, correction=0).clamp_min(0.05)
    w, b = ridge(z / sd, y, 0.1)
    net.output.weight.copy_((w / sd[:, None]).T)
    net.output.bias.copy_(b)
    return net, (keep1, keep2)


@torch.no_grad()
def run(path):
    torch.set_num_threads(1)
    torch.manual_seed(701)
    ((x, y), (v, label), (q, gold)), people, _ = data(path)
    new = (people == 4) | (people == 5)
    assert new.sum() == 1840
    candidates = {}
    for n in (1, 5, 10):
        net, keep = fit(x, y, n)
        rank = rank_scores(scores(net, v, n), label)
        candidates[n] = (rank, net, keep)
        print(n, rank, file=sys.stderr, flush=True)
    chosen = max(candidates, key=lambda i: candidates[i][0])
    rows = []
    for n, (rank, net, keep) in candidates.items():
        pred = scores(net, q, n)
        fine = scores(net, q, n * 2)
        a, b = pred.argmax(1), fine.argmax(1)
        rows.append(
            dict(
                steps=n,
                duration=float(net.durations[0]),
                parameters=sum(p.numel() for p in net.parameters()),
                energy=keep,
                validation=rank[0],
                mse=-rank[1],
                official=int((a == gold).sum()),
                unseen=int((a[new] == gold[new]).sum()),
                fine_official=int((b == gold).sum()),
                fine_unseen=int((b[new] == gold[new]).sum()),
                flips=int((a != b).sum()),
                deviation=float((fine - pred).abs().max()),
            )
        )
    return dict(selected=chosen, trials=rows)


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=2, allow_nan=False))
