"""Rebuild the trained models, then compare readouts of the same lower cells."""

import argparse
import hashlib
import json
from pathlib import Path

import torch
from torch.nn.functional import cross_entropy, one_hot

from datasets import load
from model import Encoder, flow
from write import direct, solve


@torch.no_grad()
def measure(model, data, labels, test, truth, expected):
    prediction = model(test).argmax(1)
    digest = hashlib.sha256(prediction.numpy().astype("u1").tobytes()).hexdigest()
    if digest != expected["predictions"]:
        raise ArithmeticError("encoder replay differs")

    # Keep temporal structure. No observation here changes subsequent cell states.
    n = len(data)
    drive = model.blocks[0](torch.cat([data, test]))
    boundary, _, margin = flow(model.fields, drive)
    below = margin <= 0
    entered = below.clone()
    entered[:, 1:] &= ~below[:, :-1]
    threshold = boundary[:n].median(dim=0).values
    static = flow(model.fields, drive.reshape(-1, 1, drive.shape[-1]))[0].reshape_as(boundary)
    rows = {
        "boundary": boundary,
        "margin": margin,
        "static": static,
        "downcross": entered,
        "below": below,
        "one_bit": boundary > threshold,
        "positive_only": torch.where(below, 0.0, boundary),
        "stopped_only": torch.where(below, boundary, 0.0),
    }
    result = {}
    targets = one_hot(labels, 10).double()
    for name, obs in rows.items():
        design = obs.flatten(1).double()
        std = design[:n].std(0, correction=0).clamp_min(1e-4)
        design = design / std
        w, b = solve(design[:n], targets, 0.02)
        logits = design[n:] @ w + b
        if not torch.isfinite(logits).all():
            raise ArithmeticError(name)
        result[name] = int((logits.argmax(1) == truth).sum())
    return dict(
        replay=digest,
        eval=len(test),
        below_fraction=below[n:].double().mean().item(),
        downcross_fraction=entered[n:].double().mean().item(),
        correct=result,
    )


def run(task, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    reference = Path(__file__).with_name("classification.jsonl").read_text().splitlines()
    [record] = [r for r in map(json.loads, reference) if (r["task"], r["seed"]) == (task, seed)]
    x, y, e, z, key = load(task)
    if record["source"] != key:
        raise ValueError("dataset mismatch")
    arms = {}
    for arm in ["write", "hx"]:
        torch.manual_seed(seed)
        net = Encoder(x.shape[-1]).float()
        if arm == "write":
            direct(net, x, y, True)
        else:
            opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
            order = torch.Generator().manual_seed(seed + 333)
            for _ in range(record["epochs"]):
                for idx in torch.randperm(len(x), generator=order).split(256):
                    opt.zero_grad(set_to_none=True)
                    cross_entropy(net(x[idx]), y[idx]).backward()
                    opt.step()
        net.eval()
        arms[arm] = measure(net, x, y, e, z, record["arms"][arm])
    return dict(task=task, seed=seed, arms=arms)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=["pen", "digits", "speech"])
    ap.add_argument("seed", type=int)
    args = ap.parse_args()
    print(json.dumps(run(args.task, args.seed), allow_nan=False))
