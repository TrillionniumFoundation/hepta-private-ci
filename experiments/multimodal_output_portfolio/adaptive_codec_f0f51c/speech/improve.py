"""Causal readout rescaling and counterfactual supervision on a known problem."""

import argparse
import json
import time
from pathlib import Path

import torch
from control import Planner, T, decide
from information import data, flow, optimum, values
from torch import nn
from torch.nn import functional as F

from qvi_torch import DT

RELAX = 1 - (1 - 1.5 * DT) ** 4


class Contrast(nn.Module):
    """Use the same affine head on [f, (h-f)/scale, grant]. No new information."""

    def __init__(self, head, scale):
        super().__init__()
        self.head, self.scale = head, scale

    def forward(self, packed):
        f, h, grant = packed.split([8, 8, 2], 1)
        return self.head(torch.cat((f, (h - f) / self.scale, grant), 1))


def build(kind, seed, contrast):
    model = Planner(kind, seed)
    if contrast:
        model.after = Contrast(model.after, 1.0 if kind == "direct" else RELAX)
    return model


def targets(signal):
    """Second-decision continuation minus delivery, using *training* rewards."""
    both = torch.full_like(signal, 0.95, dtype=T)
    a = 0.95 - 0.35 * signal.to(T)
    return torch.stack([flow(both, 2 / 64) - a, flow(both, 1 / 64) - 0.55], 1)


def branch_risk(logits, advantage):
    # A weighted comparison loss for the counterfactual branch, independent
    # of visitation. Weighting by the absolute reward gap preserves the sign
    # of the conditional gain for the population optimizer.
    odds = logits[:, :, 1] - logits[:, :, 0]
    return (F.softplus(-advantage.sign() * odds) * advantage.abs()).mean()


def hard(r, c, signal):
    route = decide(r, c)
    known = 0.95 - 0.35 * signal.to(T)
    both = torch.full_like(known, 0.95)
    v = torch.full_like(known, 0.55)
    table = torch.stack(
        [
            torch.full_like(known, 0.1),
            flow(known, 1 / 64),
            flow(v, 2 / 64),
            flow(flow(both, 2 / 64), 1 / 64),
            flow(flow(both, 1 / 64), 2 / 64),
        ],
        1,
    )
    return float(table.gather(1, route[:, None]).mean())


def run(kind, contrast, warmup, seed, device="cpu", steps=96):
    torch.set_num_threads(1)
    t0 = time.perf_counter()
    model = build(kind, seed, contrast).to(device)
    x, s = data(384, 451, device)
    test, hidden = data(2048, 99077, device)
    advantage = targets(s)
    opt = torch.optim.AdamW(model.parameters(), lr=0.025, weight_decay=0.002)
    history = []
    bound = optimum()["fixed" if kind == "open" else "adaptive"]
    for k in range(steps + 1):
        opt.zero_grad(set_to_none=True)
        root, child = model.logits(x)
        value = values(root, child, s)
        if k in (0, 8, 16, 32, 64, steps):
            with torch.no_grad():
                gap = child[:, 0, 1] - child[:, 0, 0]
                history.append(
                    {
                        "step": k,
                        "soft": float(value.detach()),
                        "p_A": float(root.softmax(1)[:, 1].mean()),
                        "A_stop_correct": float((gap[::2] < 0).to(T).mean()),
                        "A_continue_correct": float((gap[1::2] > 0).to(T).mean()),
                        "paired_logit_difference": float((gap[1::2] - gap[::2]).mean()),
                    }
                )
        if k == steps:
            break
        loss = branch_risk(child, advantage) if k < warmup else -value
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
        opt.step()
    with torch.no_grad():
        r, c = model.logits(test)
        if not torch.equal(r[::2], r[1::2]) or not torch.equal(c[::2, 1], c[1::2, 1]):
            raise ValueError("future information leaked")
        if kind == "open" and not torch.equal(c[::2], c[1::2]):
            raise ValueError("open policy saw hidden information")
        soft = float(values(r, c, hidden))
        deliver = hard(r, c, hidden)
        if max(soft, deliver) > bound + 1e-12:
            raise ValueError("policy beat its analytic upper bound")
        return {
            "kind": kind,
            "contrast": contrast,
            "warmup": warmup,
            "seed": seed,
            "params": sum(p.numel() for p in model.parameters()),
            "updates": steps,
            "held_pairs": 1024,
            "train": history,
            "soft": soft,
            "greedy": deliver,
            "optimal_count": int((decide(r, c) == 1 + 2 * hidden).sum()),
            "routes": torch.bincount(decide(r, c), minlength=5).tolist(),
            "seconds": time.perf_counter() - t0,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=("open", "direct", "qvi"))
    parser.add_argument("seed", type=int)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda"))
    args = parser.parse_args()
    args.directory.mkdir(exist_ok=True)
    for contrast, warmup in [(True, 32), (False, 32), (True, 0), (False, 0)]:
        path = args.directory / f"{args.kind}-{args.seed}-{int(contrast)}-{warmup}.json"
        row = run(args.kind, contrast, warmup, args.seed, args.device)
        row.update(device=args.device, torch=str(torch.__version__), synthetic=True)
        with path.open("x") as f:
            print(json.dumps(row, allow_nan=False), file=f)
        print(
            path.name,
            row["soft"],
            row["greedy"],
            row["optimal_count"],
            row["seconds"],
            flush=True,
        )
