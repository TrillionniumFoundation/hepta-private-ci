"""Optional restarts with fixed face, paired SHD testing. No validation on a held speaker."""

import argparse
import json
import random
from pathlib import Path
from time import process_time as cpu, perf_counter as wall
from hashlib import sha256

import numpy as np
import torch

import restart_native as fast
import roll_audio as old
from roll_audio import SEEDS, features, fit, folder, head, project, predict

# Price code, linearized channels, gains (regeneration, recovery, leak)
VARIANTS = {
    k + label: (k, simple, g, h, 0.875)
    for k in ("q", "z")
    for label, simple, g, h in [
        ("", False, 0.24, 0.25),
        ("_local", True, 0.24, 0.25),
        ("_static", False, 0.0, 0.0),
        ("_nocall", False, 0.24, 0.0),
        ("_noput", False, 0.0, 0.25),
    ]
}
VARIANTS["matched_tanh"] = ("tanh", True, 0.24, 0.25, 0.875)
ARMS = tuple(VARIANTS)
JOBS = [(k, m) for k in ARMS for m in ("bp", "both")]


class Speaker(old.SpeakerNet):
    def __init__(self, arm, seed):
        super().__init__(arm, seed)
        k, t, *rates = VARIANTS[arm]
        self.code, self.simple = k, t
        self.register_buffer("rates", torch.tensor(rates, dtype=torch.double))

    def stage(self, layer, x):
        return fast.logflow(layer(x), self.code, self.rates, self.simple)


def model(k, seed):
    return Speaker(k, seed)


def setup(x, y, seed):
    start = cpu()
    fast.binary()
    fast.constants()
    init = cpu() - start
    start = cpu()
    for k in ARMS:
        net = model(k, seed)
        fit(net, x[:64], y[:64], seed, 1)
        t, b = project(net, x[:512], y[:512], seed, True)
        if (b.sum(0) > 0).all():
            head(net, t, b, 5)
    return dict(compile=init, warmup=cpu() - start)


def study(split, i, root, out):
    torch.set_num_threads(1)
    data = folder(root, i) if split == "fold" else features(root, "bands")
    x, y, e, z, h = data
    seed = SEEDS[i]
    before = setup(x, y, seed)
    print("prepared", split, i, before, flush=True)
    jobs = JOBS.copy()
    random.Random(331411 + seed).shuffle(jobs)
    runs = {}
    for k, m in jobs:
        label = m + "_" + k
        a = wall()
        b = cpu()
        net = model(k, seed)
        if m == "bp":
            history = fit(net, x, y, seed)
        else:
            f, t = project(net, x, y, seed, True)
            head(net, f, t, 5)
            history = []
        dt = cpu() - b
        elapsed = wall() - a
        assert np.isfinite(history).all() and all(torch.isfinite(p).all() for p in net.parameters())
        weights = {key: v.detach().numpy() for key, v in net.state_dict().items()}
        digest = sha256(
            b"".join(k.encode() + b"\0" + weights[k].tobytes() for k in sorted(weights))
        ).hexdigest()
        folder_name = out / "restart_models"
        folder_name.mkdir(parents=True, exist_ok=True)
        np.savez(folder_name / f"{split}_{i}_{label}.npz", **weights)
        size = sum(p.numel() for p in net.parameters())
        assert size == 6164
        result = predict(net, e, z, h)
        runs[label] = dict(**result, size=size, model=digest, cpu=dt, wall=elapsed, loss=history)
        print(i, label, size, result["right"], round(dt, 4), flush=True)
    meta = dict(
        split=split,
        index=i,
        seed=seed,
        preparation=before,
        counts=torch.bincount(h, minlength=12).tolist(),
        train=len(x),
        test=len(e),
        order=jobs,
        runs=runs,
    )
    (out / f"restart_audio_{split}_{i}.json").write_text(json.dumps(meta, allow_nan=False) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("split", choices=("official", "fold"))
    ap.add_argument("index", type=int, choices=range(5))
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    study(args.split, args.index, args.root, args.out)
