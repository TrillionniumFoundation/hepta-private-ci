"""Fixed-budget diagnostics. Each run uses one CPU thread and one task/seed."""

import argparse
import hashlib
import json
import random
import time

import torch
import torch.nn.functional as F

from datasets import load
from model import Attention, Encoder, flow
from write import direct

ARMS = [
    "hx",
    "tangent",
    "put",
    "call",
    "tanh",
    "lif",
    "attention",
    "frozen",
    "write",
    "tangent_frozen",
    "tanh_frozen",
    "flat",
]


def run(task, seed, arms=ARMS, epochs=18):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, y, e, z, key = load(task)
    n, steps, features = x.shape
    batches = torch.Generator().manual_seed(seed + 333)
    order = [torch.randperm(n, generator=batches).split(256) for _ in range(epochs)]
    # Pay common lazy optimizer initialization before any timed arm.
    warm = torch.nn.Linear(2, 2)
    warm(torch.ones(1, 2)).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    arms = list(arms)
    random.Random(seed).shuffle(arms)
    result = dict(
        task=task,
        seed=seed,
        source=key,
        train=n,
        eval=len(e),
        epochs=epochs,
        torch=str(torch.__version__),
        arms={},
    )
    for arm in arms:
        torch.manual_seed(seed)
        wall, cpu = time.perf_counter(), time.process_time()
        hidden = []
        mode = arm.removesuffix("_frozen")
        if arm in ("frozen", "write"):
            mode = "hx"
        if arm == "flat":
            model = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(steps * features, 10))
            from write import solve

            w, b = solve(x.flatten(1).double(), F.one_hot(y, 10).double(), 0.02)
            with torch.no_grad():
                model[1].weight.copy_(w.T)
                model[1].bias.copy_(b)
        else:
            model = (
                Attention(features) if mode == "attention" else Encoder(features, mode=mode)
            ).float()
            if arm.endswith("frozen") or arm == "write":
                hidden = direct(model, x, y, arm == "write")
            else:
                opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)
                for epoch in order:
                    for idx in epoch:
                        opt.zero_grad(set_to_none=True)
                        loss = F.cross_entropy(model(x[idx]), y[idx])
                        loss.backward()
                        opt.step()
                if not torch.isfinite(loss):
                    raise ArithmeticError("nonfinite objective")
        model.eval()
        with torch.no_grad():
            logits = model(e)
            if not torch.isfinite(logits).all():
                raise ArithmeticError("nonfinite prediction")
            pred = logits.argmax(1)
            correct = int((pred == z).sum())
            record = dict(
                cpu=time.process_time() - cpu,
                wall=time.perf_counter() - wall,
                correct=correct,
                acc=correct / len(z),
                params=sum(p.numel() for p in model.parameters()),
                predictions=hashlib.sha256(pred.numpy().astype("u1").tobytes()).hexdigest(),
            )
            if hidden:
                record["hidden"] = hidden
            if mode == "hx":
                if model(e, clamp=True).std(0).max() != 0:
                    raise ArithmeticError("non-boundary bypass")
                record["clamp_correct"] = int((model(e, clamp=True).argmax(1) == z).sum())
                act = e
                record["cross_fraction"] = []
                for block in model.blocks:
                    act, _, gap = flow(model.fields, block(act))
                    record["cross_fraction"].append((gap <= 0).any(1).float().mean().item())
            result["arms"][arm] = record
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("seed", type=int)
    ap.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    ap.add_argument("--epochs", type=int, default=18)
    args = ap.parse_args()
    print(json.dumps(run(args.task, args.seed, args.arms, args.epochs), allow_nan=False))
