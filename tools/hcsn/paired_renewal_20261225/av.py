"""CREMA-D follow-up. Use the pinned, verified eight-frame features, no media in results."""

import hashlib
import json
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
from torch import nn

from paired import PairedEncoder
from bench import LIF, Attention, Linear, SEEDS, fit
from fisher_eval import fit_fisher

VIEWS = dict(audio=36, still=41, motion=32, text=27)
ARMS = [
    "hx_bp",
    "flat_bp",
    "sigmoid_bp",
    "lif",
    "attention",
    "linear",
    "hx_write",
    "frozen",
    "hx_fisher",
    "flat_fisher",
    "sigmoid_fisher",
]


def prepare(path, metadata):
    meta = json.loads(Path(metadata).read_text())
    if (
        meta["commit"] != "1658cd342dff90010aa843eaeebd53610a08b1dc"
        or meta["inputs"] != 1536
    ):
        raise ValueError("expected original CREMA-D panel")
    with np.load(path, allow_pickle=False) as d:
        for name in [*VIEWS, "target", "group", "actor", "length"]:
            if hashlib.sha256(d[name].tobytes()).hexdigest() != meta["digests"][name]:
                raise ValueError("panel array mismatch")
        group, actor, target = d["group"], d["actor"], d["target"]
        ids = [set(actor[group == i]) for i in range(4)]
        if (
            np.bincount(group).tolist() != [1008, 144, 288, 96]
            or list(map(len, ids)) != [56, 8, 16, 16]
            or ids[2] != ids[3]
            or ids[0] & ids[1]
            or ids[0] & ids[2]
            or ids[1] & ids[2]
        ):
            raise ValueError("actor split")
        if (
            not (target.reshape(-1, 6) == np.arange(6)).all()
            or np.ptp(actor.reshape(-1, 6), axis=1).any()
        ):
            raise ValueError("group layout")
        views = []
        for name, width in VIEWS.items():
            a = d[name].astype("float64")
            if a.shape != (1536, 8, width) or not np.isfinite(a).all():
                raise ValueError(name)
            fit_rows = a[group == 0]
            sd = fit_rows.std((0, 1))
            z = np.divide(
                a - fit_rows.mean((0, 1)), sd, out=np.zeros_like(a), where=sd > 1e-5
            )
            views.append(z.clip(-5, 5) * np.sqrt(34 / width))
        x = torch.from_numpy(np.concatenate(views, -1)).float()
        y = torch.from_numpy(target).long()
    return [(x[group == i], y[group == i]) for i in range(4)], actor, group, meta


def build_av(arm, seed):
    torch.manual_seed(seed)
    if arm == "lif":
        net = LIF()
        net.a, net.b, net.head = nn.Linear(136, 28), nn.Linear(28, 28), nn.Linear(28, 6)
    elif arm == "attention":
        net = Attention()
        net.embed = nn.Linear(136, 18)
        net.pos = nn.Parameter(0.02 * torch.randn(8, 18))
        net.block = nn.TransformerEncoderLayer(
            18, 3, 18, dropout=0.0, batch_first=True, activation="gelu"
        )
        net.head = nn.Linear(18, 6)
    elif arm == "linear":
        net = Linear()
        net.head = nn.Linear(136, 6)
    else:
        net = PairedEncoder(
            dim=136, mode="hx" if arm == "frozen" else arm.split("_")[0]
        )
    return net


@torch.no_grad()
def evaluate(model, split, people):
    x, y = split

    def predictions(t):
        logits = model(t)
        if not torch.isfinite(logits).all():
            raise ValueError("invalid logits")
        return logits.argmax(1)

    def correct(t):
        return int((predictions(t) == y).sum())

    pred = predictions(x)
    actor_hits = [
        int((pred[people == i] == y[people == i]).sum()) for i in np.unique(people)
    ]
    masks = {}
    start = 0
    for name, width in VIEWS.items():
        masked = x.clone()
        masked[:, :, start : start + width] = 0
        masks[name] = correct(masked)
        start += width
    reshaped = x.reshape(-1, 6, 8, 136)
    # Fix sound and script. Cycle the two visual views together within each six-way block.
    visual_counts = []
    for lag in range(6):
        shifted = reshaped.clone()
        shifted[:, :, :, 36:109] = reshaped[:, :, :, 36:109].roll(lag, 1)
        visual_counts.append(correct(shifted.reshape_as(x)))
    return dict(
        n=len(y),
        hits=sum(actor_hits),
        by_actor=actor_hits,
        masked=masks,
        matched_and_shifts=visual_counts,
        predictions="".join(map(str, pred.tolist())),
    )


def run(path, metadata, out):
    torch.set_num_threads(1)
    (train, valid, known, novel), actor, groups, meta = prepare(path, metadata)
    result = dict(inputs=meta, torch=torch.__version__, records=[])

    def train_net(model, arm, s, epochs=24):
        if arm.endswith("_fisher"):
            return fit_fisher(model, train, valid)
        return fit(model, arm, train, valid, s, epochs)

    t0 = time.perf_counter()
    for arm in ARMS:
        train_net(build_av(arm, 53), arm, 53, 1)
    result["warmup"] = time.perf_counter() - t0
    for seed in SEEDS[:3]:
        order = ARMS.copy()
        random.Random(seed).shuffle(order)
        for arm in order:
            net = build_av(arm, seed)
            rec = train_net(net, arm, seed)
            rec.update(
                arm=arm,
                seed=seed,
                parameters=sum(p.numel() for p in net.parameters()),
                familiar=evaluate(net, known, actor[groups == 2]),
                transfer=evaluate(net, novel, actor[groups == 3]),
            )
            result["records"].append(rec)
            print(
                seed, arm, rec["familiar"]["hits"], rec["transfer"]["hits"], flush=True
            )
            Path(out).write_text(
                json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
            )


if __name__ == "__main__":
    run(*sys.argv[1:])
