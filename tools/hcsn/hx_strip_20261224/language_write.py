"""Write a causal bigram teacher into the same 4,385-parameter HCSN without BP."""

import json
import math
import time

import torch

from language import CharModel, evaluate, text
from model import ADAPT, BETA, FEEDBACK, REST, RHO, SCALE, SPAN, Fields
from write import inverse, solve


def driver(code):
    """Tabulate the inverse for all predecessor/current token pairs, including BOS."""
    k, h = code.shape
    before = torch.cat([code, code.new_zeros(1, h)])
    paths = torch.stack(
        (before[:, None].expand(k + 1, k, h), code[None].expand(k + 1, k, h)), 2
    ).reshape(-1, 2, h)
    fields = Fields()
    d = inverse(fields, paths)
    y0 = (1 - RHO) * d[:, 0]
    a0 = BETA * ADAPT * fields.delta(REST + SPAN * y0.tanh(), "hx")[1]
    y = RHO * y0 + (1 - RHO) * (d[:, 1] - FEEDBACK * paths[:, 0] + a0)
    p = fields.delta(REST + SPAN * y.tanh(), "hx")[1]
    return before, y.view(k + 1, k, h), p.view(k + 1, k, h)


def targets(table, tokens):
    before, values, risks = table
    prev = torch.full_like(tokens[:, 0], len(before) - 1)
    a = last = torch.zeros(len(tokens), before.shape[1], dtype=torch.float64)
    out = []
    for cur in tokens.unbind(1):
        v = values[prev, cur]
        out.append((v - RHO * last) / (1 - RHO) + FEEDBACK * before[prev] - a)
        a = (1 - BETA) * a + BETA * ADAPT * risks[prev, cur]
        prev, last = cur, v
    return torch.stack(out, 1)


@torch.no_grad()
def fit():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(11)
    (tr, va, te), k = text()
    tick, start = time.perf_counter(), time.process_time()
    net = CharModel(k, "hx").float()
    tokens = tr[:, :-1]
    counts = (
        (1 + torch.bincount((k * tokens + tr[:, 1:]).flatten(), minlength=k * k)).view(k, k).double()
    )
    logits = (counts / counts.sum(1, keepdim=True)).log()
    mu = counts.sum(1) @ logits / counts.sum()
    teacher = logits - mu
    u, s, vt = torch.linalg.svd(teacher, full_matrices=False)
    # Fix SVD sign with the largest magnitude entry. No evaluation-dependent tuning.
    u = u[:, :24]
    orient = u[u.abs().argmax(0), torch.arange(24)].sign()
    code = 0.048 * torch.tanh(math.sqrt(k) * u * orient)
    table = driver(code)
    drive = torch.cat([targets(table, ids) for ids in tokens.split(512)])
    # Index projection for symbol embeddings. Average submitted drives, not targets.
    emb = torch.zeros(k, 24, dtype=torch.float64)
    emb.index_add_(0, tokens.flatten(), drive.flatten(0, 1))
    emb /= tokens.flatten().bincount()[:, None]
    net.embed.weight.copy_(emb)
    a, b = net.body.blocks
    a.weight.copy_(torch.eye(24))
    a.bias.zero_()

    def mapped(layer, z):
        return torch.cat([net.body.layer(layer(v)) for v in z.split(512)])

    h1 = mapped(a, net.embed(tokens))
    w, bias = solve(h1.flatten(0, 1).double(), drive.flatten(0, 1), 0.0001)
    b.weight.copy_(w.T)
    b.bias.copy_(bias)
    del drive
    h2 = mapped(b, h1)
    # Sufficient statistics per current token avoid materializing N x vocabulary.
    z = h2.flatten(0, 1).double()
    mean = z.mean(0)
    centered = z - mean
    summary = torch.zeros_like(emb)
    summary.index_add_(0, tokens.flatten(), centered)
    w = torch.linalg.solve(centered.T @ centered + 0.0001 * len(z) * torch.eye(24), summary.T @ teacher)
    net.head.weight.copy_(w.T)
    net.head.bias.copy_(mu + tokens.flatten().bincount().double() @ teacher / len(z) - mean @ w)
    val = evaluate(net, va)
    score = evaluate(net, te)
    cpu, wall = time.process_time() - start, time.perf_counter() - tick
    err = [float((SCALE * h - code[tokens]).square().mean().sqrt()) for h in (h1, h2)]
    return dict(
        validation_bpc=val,
        test_bpc=score,
        cpu=cpu,
        wall=wall,
        parameters=sum(p.numel() for p in net.parameters()),
        hidden_rmse=err,
        zero_predictor_rmse=float(code[tokens].square().mean().sqrt()),
    )


if __name__ == "__main__":
    print(json.dumps(fit(), indent=2, allow_nan=False))
