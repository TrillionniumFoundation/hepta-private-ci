"""Private fitting of a joint encoder, policy, and the actual output heads."""

import argparse
import hashlib
import io
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
from joint import Joint, T, continuous, expected_score

ARMS = ("qvi", "direct", "open", "supervised")
SEEDS = (17, 71, 131)
BATCH = 96
STEPS = 192
PRETRAIN = 96
RATE = 0.003


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def panel(path):
    with np.load(path, allow_pickle=False) as z:
        data = {
            k: torch.as_tensor(z[k], dtype=T)
            for k in ("x", "label", "mse", "tile_error", "target_spectral")
        }
    if (
        data["x"].shape != (1440, 3, 257)
        or len(data["label"]) != 720
        or not all(torch.isfinite(a).all() for a in data.values())
    ):
        raise ValueError("incomplete training set")
    return data


def batch(data, index):
    n = len(data["label"])
    return {k: t[index if k == "x" else index % n] for k, t in data.items()}


def schedule(seed, recordings=720):
    # Two displacements of the same recording remain in the same mini-batch.
    random = torch.Generator().manual_seed(seed + 59200)
    rows = torch.cat(
        [
            torch.randperm(recordings, generator=random)
            for _ in range(STEPS * (BATCH // 2) // recordings + 1)
        ]
    )
    for piece in rows[: STEPS * (BATCH // 2)].view(STEPS, BATCH // 2):
        yield torch.cat((piece, piece + recordings))


def restore(weight, arm, seed, digest):
    raw = weight.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("weight digest")
    model = Joint(arm, seed)
    model.load_state_dict(
        torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True), strict=True
    )
    return model.eval()


def train(arm, seed, data, digest, dest):
    key = f"{arm}-{seed}"
    weight = dest / (key + ".pt")
    result = dest / (key + ".json")
    if weight.exists() or result.exists():
        raise ValueError("existing fit")
    start = time.perf_counter()
    model = Joint(arm, seed)
    opt = torch.optim.AdamW(model.parameters(), lr=RATE, weight_decay=0.002)
    log = []
    for k, idx in enumerate(schedule(seed, len(data["label"]))):
        part = batch(data, idx)
        opt.zero_grad(set_to_none=True)
        r, c, pred = model(part["x"])
        q, supervised = continuous(pred, part)
        value = expected_score(r, c, q)
        joint = k >= PRETRAIN and arm != "supervised"
        loss = 0.2 * supervised - value if joint else supervised
        if k == PRETRAIN and joint:
            # Keep the contribution of the utility term separate from the
            # supervised part. One diagnostic gradient, without an update.
            groups = {
                "encoder": model.encoder[0].weight,
                "text": model.text.weight,
                "audio": model.acoustic.weight,
                "still_video": model.visual.weight,
                "root": model.root.weight,
                "child": model.child.weight,
            }
            if arm != "direct":
                groups["physical"] = model.physical.p
                groups["initial"] = model.physical.adapter
            grad = torch.autograd.grad(value, tuple(groups.values()), retain_graph=True)
            sizes = {
                name: float(g.norm()) for name, g in zip(groups, grad, strict=True)
            }
            sizes["still"] = float(grad[3][:64].norm())
            sizes["video"] = float(grad[3][64:].norm())
        if k == PRETRAIN and not joint:
            sizes = {}
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(
            model.parameters(), 1, error_if_nonfinite=True
        )
        opt.step()
        if k in (0, 47, 95, 96, 143, 191):
            log.append(
                [k + 1, float(supervised.detach()), float(value.detach()), float(norm)]
            )
    duration = time.perf_counter() - start
    with weight.open("xb") as f:
        torch.save(model.state_dict(), f)
    identifier = sha(weight)
    clone = restore(weight, arm, seed, identifier)
    with torch.no_grad():
        probe = data["x"][:10]
        torch.testing.assert_close(model(probe), clone(probe), rtol=0, atol=0)
    summary = {
        "arm": arm,
        "seed": seed,
        "steps": STEPS,
        "batch": BATCH,
        "warmup": PRETRAIN,
        "rate": RATE,
        "params": sum(p.numel() for p in model.parameters()),
        "panel": digest,
        "weight": identifier,
        "utility_gradient_norm": sizes,
        "log": log,
        "fit_s": duration,
        "cpu_torch": str(torch.__version__),
    }
    with result.open("x") as f:
        print(json.dumps(summary, allow_nan=False), file=f)
    print(key, log[-1], duration, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("training", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("arms", choices=ARMS, nargs="+")
    args = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    args.dest.mkdir(exist_ok=True)
    dataset = panel(args.training)
    digest = sha(args.training)
    for seed in SEEDS:
        for name in args.arms:
            train(name, seed, dataset, digest, args.dest)
