"""Fixed-budget fits. Reads only the training panels, never tuning or test media."""

import argparse
import hashlib
import io
import json
import os
import time
from pathlib import Path

import torch
from control import T, payoffs, posterior_gain
from improve import branch_risk, build
from train_data import read

from policy import pooled

SEEDS = (17, 71, 131)
# kind, eta, readout change, branch update count
ARMS = {
    "direct": ("direct", 4, True, 32),
    "direct_plain": ("direct", 4, False, 0),
    "qvi": ("qvi", 4, True, 32),
    "open": ("open", 4, True, 32),
    "fixed": ("fixed", 4, True, 32),
    "neutral": ("qvi", 0, True, 32),
    "qvi_plain": ("qvi", 4, False, 0),
}
STEPS = 96
BATCH = 96
RATE = 0.0125


def batches(seed, n):
    if n % 2 or BATCH % 2:
        raise ValueError("requires paired text intervention")
    gen = torch.Generator().manual_seed(32600 + seed)
    order = torch.cat(
        [torch.randperm(n // 2, generator=gen) for _ in range(1 + STEPS * BATCH // n)]
    )
    for part in order[: STEPS * BATCH // 2].reshape(STEPS, BATCH // 2):
        yield torch.cat((part, part + n // 2))


def train(arm, seed, x, q):
    kind, eta, contrast, warmup = ARMS[arm]
    model = build(kind, seed, contrast)
    opt = torch.optim.AdamW(
        (p for p in model.parameters() if p.requires_grad), lr=RATE, weight_decay=0.002
    )
    reward = payoffs(q)
    gains = posterior_gain(q, eta)
    target = gains[:, 3:5] - gains[:, 1:3]
    log = []
    for step, idx in enumerate(batches(seed, len(x))):
        opt.zero_grad(set_to_none=True)
        if step < warmup:
            _, child = model.logits(x[idx])
            loss = branch_risk(child, target[idx])
        else:
            loss = -pooled(model(x[idx]), reward[idx], eta)
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(
            model.parameters(), 1, error_if_nonfinite=True
        )
        opt.step()
        if step in (0, 31, 32, 95):
            log.append(
                {
                    "update": step + 1,
                    "loss": float(loss.detach()),
                    "norm": float(norm),
                    "branch_update": step < warmup,
                }
            )
    return model, log


def encode(model):
    buf = io.BytesIO()
    torch.save(model.state_dict(), buf)
    return buf.getvalue()


def recover(arm, seed, raw, expected):
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("checkpoint identity")
    kind, _, contrast, _ = ARMS[arm]
    m = build(kind, seed, contrast)
    m.load_state_dict(
        torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True), strict=True
    )
    return m.eval()


@torch.no_grad()
def scores(model, x, q, chunk=96):
    ll = []
    actions = []
    for piece in x.split(chunk):
        ll.append(model(piece))
        actions.append(model.greedy(piece))
    pi = torch.cat(ll)
    act = torch.cat(actions)
    reward = payoffs(q)
    return {
        "soft": float(pooled(pi, reward, 4)),
        "hard": float(
            -(torch.exp(-4 * reward.gather(1, act[:, None])).mean()).log() / 4
        ),
        "counts": torch.bincount(act, minlength=5).tolist(),
    }


def run(panel, dest, arms):
    torch.set_num_threads(1)
    x, q, _, _ = read(panel)
    digest = hashlib.sha256(panel.read_bytes()).hexdigest()
    x, q = torch.as_tensor(x, dtype=T), torch.as_tensor(q, dtype=T)
    dest.mkdir(exist_ok=True)
    for seed in SEEDS:
        for arm in arms:
            key = f"{arm}-{seed}"
            result = dest / (key + ".json")
            weight = dest / (key + ".pt")
            if weight.exists() or result.exists():
                raise ValueError("refusing to replace fit")
            tic = time.perf_counter()
            model, log = train(arm, seed, x, q)
            trained = time.perf_counter()
            raw = encode(model)
            sha = hashlib.sha256(raw).hexdigest()
            with weight.open("xb") as out:
                out.write(raw)
            reload = recover(arm, seed, weight.read_bytes(), sha)
            with torch.no_grad():
                torch.testing.assert_close(model(x[:8]), reload(x[:8]), rtol=0, atol=0)
            stats = scores(reload, x, q)
            row = {
                "arm": arm,
                "seed": seed,
                "train_sha256": digest,
                "checkpoint_sha256": sha,
                "config": ARMS[arm],
                "log": log,
                "params": sum(p.numel() for p in model.parameters() if p.requires_grad),
                "train_s": trained - tic,
                "save_replay_s": time.perf_counter() - trained,
                "train": stats,
                "steps": STEPS,
                "batch": BATCH,
                "rate": RATE,
                "torch": str(torch.__version__),
                "device": "cpu",
            }
            with result.open("x") as out:
                print(json.dumps(row, allow_nan=False), file=out)
            print(key, stats, round(trained - tic, 2), flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("training", type=Path)
    a.add_argument("directory", type=Path)
    a.add_argument("arms", nargs="+", choices=tuple(ARMS))
    args = a.parse_args()
    os.umask(0o077)
    run(args.training, args.directory, args.arms)
