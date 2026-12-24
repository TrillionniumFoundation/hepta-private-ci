"""Re-synthesize both shared affine maps from prescribed population traces."""

import json
from pathlib import Path
import time
import torch
from torch.nn.functional import cross_entropy
import numpy as np

from adjoint import FastNet, Boundary
from cohort import Table, evolve
from cohort_fit import digest
from datasets import load
from inverse import Inverse
from quality import SEEDS


def train(x, y, s):
    torch.manual_seed(s)
    net = FastNet().float()
    g = torch.Generator().manual_seed(s + 333)
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    for _ in range(18):
        for i in torch.randperm(len(x), generator=g).split(256):
            opt.zero_grad(set_to_none=True)
            cross_entropy(net(x[i]), y[i]).backward()
            opt.step()
    return net.eval()


def solve(inv, x, b):
    # Inputs shared by all output units. A rejected sequence is omitted only for its unit.
    n, t, f = x.shape
    design = np.concatenate([x, np.ones((n, t, 1))], 2)
    m = b.shape[-1]
    d, ok = inv.decode(b.transpose(0, 2, 1).reshape(-1, 8))
    d = d.reshape(n, m, 8)
    ok = ok.reshape(n, m)
    out = []
    conditions = []
    residual = []
    deficient = 0
    for i in range(m):
        keep = ok[:, i]
        a = design[keep].reshape(-1, f + 1)
        z = d[keep, i].ravel()
        w, _, r, s = np.linalg.lstsq(a, z, rcond=None)
        if r != f + 1:
            deficient += 1
        else:
            conditions.append(float(s[0] / s[-1]))
        residual.append(float(np.abs(a @ w - z).max(initial=0)))
        out.append(w)
    return np.stack(out), dict(
        max_full_rank_condition=max(conditions, default=None),
        deficient=deficient,
        residual=max(residual),
        invalid=int((~ok).sum()),
        paths=int(ok.size),
        min_kept=int(ok.sum(0).min()),
    )


def write(inv, x, targets, W, m):
    candidate = []
    details = []
    for b in targets:
        output, status = solve(inv, x, b)
        candidate.append(output)
        details.append(status)
        x = W @ (b - m)
    return candidate, details


@torch.no_grad()
def inspect(net, x, e, z, inv, s, expected):
    ref = net(e)
    pred = ref.argmax(1)
    if digest(pred) != expected:
        raise ArithmeticError("teacher changed")
    tr = net.transport
    field = Table()
    W, m = tr.mix.double().numpy(), tr.offset.double().numpy()
    observations = []
    saved = [torch.cat([p.weight, p.bias[:, None]], 1).double().numpy() for p in net.blocks]
    probes = (
        torch.rand(64, 8, 8, generator=torch.Generator().manual_seed(415), dtype=torch.double) - 0.5
    )
    for kind in ["examples", "probes"]:
        for mode in ("real", "native", "q16", "q12"):
            signals = []
            source = x[:64].double() if kind == "examples" else probes
            u = source
            for p, prior in zip(net.blocks, saved, strict=True):
                if mode == "native":
                    b = Boundary.apply(p(u.float()), tr.pairs, tr.anchor)
                    u = tr.mix @ (b - tr.offset)
                else:
                    a = torch.from_numpy(prior)
                    b = evolve(field, u @ a[:, :-1].T + a[:, -1], "dual")[0]
                    u = tr.mix.double() @ (b - tr.offset.double())
                b = b.double().numpy()
                if mode.startswith("q"):
                    scale = 0.135 / (2 ** (int(mode[1:]) - 1) - 1)
                    b = np.rint(b / scale) * scale
                signals.append(b)
            start = time.process_time()
            recovered, details = write(inv, source.numpy(), signals, W, m)
            cost = time.process_time() - start
            # Overwrite both affine maps. The output head remains fixed.
            for a, p, status, old in zip(recovered, net.blocks, details, saved, strict=True):
                status["weight_max"] = float(abs(a - old).max())
                status["weight_relative"] = float(np.linalg.norm(a - old) / np.linalg.norm(old))
                p.weight.copy_(torch.from_numpy(a[:, :-1]))
                p.bias.copy_(torch.from_numpy(a[:, -1]))
            score = net(e)
            out = score.argmax(1)
            changed = int((out != pred).sum())
            row = dict(
                mode=mode,
                kind=kind,
                cpu=cost,
                layers=details,
                changed=changed,
                correct=int((out == z).sum()),
                score_delta=float((score - ref).abs().max()),
                pred=digest(out),
            )
            if (
                kind == "probes"
                and mode == "real"
                and (changed or max(q["weight_max"] for q in details) > 1e-6)
            ):
                raise ArithmeticError(row)
            observations.append(row)
            for prior, p in zip(saved, net.blocks, strict=True):
                p.weight.copy_(torch.from_numpy(prior[:, :-1]))
                p.bias.copy_(torch.from_numpy(prior[:, -1]))
            if not torch.equal(net(e), ref):
                raise ArithmeticError("restore old weights")
    return dict(seed=s, teacher=expected, correct=int((pred == z).sum()), tests=observations)


def run():
    torch.set_num_threads(1)
    x, y, e, z, key = load("digits")
    known = json.loads(Path("fast_cpu.json").read_text())
    assert key == known["dataset"]
    check = {r["seed"]: r["pred"] for r in known["results"] if r["mode"] == "fast"}
    inv = Inverse()
    return [inspect(train(x, y, s), x, e, z, inv, s, check[s]) for s in SEEDS]


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
