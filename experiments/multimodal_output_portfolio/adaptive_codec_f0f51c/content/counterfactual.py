"""Offline target construction. Retain only private moment information and causal covariates."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from media import bands, load

from joint import FEES, decide
from learn import sha
from panel import GROUPS, visible
from score import body_inputs, forms, get_models, predictions, quality, terminal


def known(obs):
    # Causal movement, level, change in speed, and concentration of motion.
    _, s = bands(obs.audio[:, -8:])
    pic = obs.visual[:, -8:].astype(float) / 255
    transitions = np.diff(pic, axis=1)
    speed = (transitions**2).mean((2, 3, 4)) / 0.0025
    relative = ((pic - obs.initial[:, None].astype(float) / 255) ** 2).mean(
        (2, 3, 4)
    ) / 0.0025
    volume = np.log1p((s**2).mean(2))
    change = (np.diff(s, axis=1) ** 2).mean(2)
    center = (transitions[:, :, 8:24, 8:24] ** 2).mean((2, 3, 4)) / 0.0025
    return np.column_stack(
        [
            np.log1p(
                np.stack([a[:, -1], a[:, -3:].mean(1), a[:, :3].mean(1), a.max(1)], 1)
            )
            for a in (speed, center, relative, volume, change)
        ]
    )


def predictors(data, pred, x):
    n = len(data["script"])
    root = []
    for g in range(3):
        z = known(visible(data, g))
        logit = pred[0][:, g].numpy()
        strength = np.log1p(abs(logit))
        amp = pred[1][:, g].numpy()
        vis = pred[2][:, g].numpy()
        root.append(
            np.column_stack(
                (
                    np.tile(z, (2, 1)),
                    abs(x[:, g, -1].numpy()),
                    strength,
                    np.sign(logit),
                    amp.mean((1, 2)),
                    amp.std((1, 2)),
                    np.sqrt((vis**2).mean((1, 2, 3))),
                )
            )
        )
    a = np.stack(root, axis=1)
    if a.shape != (2 * n, 3, 26) or not np.isfinite(a).all():
        raise ValueError("bad covariates")
    return a


@torch.no_grad()
def prepare(work, dest):
    torch.set_num_threads(1)
    series = json.loads((work / "score_content_v1.json").read_bytes())
    panel = work / "content_panel.npz"
    dest.mkdir(mode=0o700, exist_ok=True)
    for stage in ("train", "validation", "diagnostic"):
        raw = load(work / "rav", GROUPS[stage])
        b = body_inputs(raw, panel)
        for info, model in get_models(work):
            if info["arm"] == "open":
                continue
            key = info["arm"] + "-" + str(info["seed"])
            if info != series["fits"][key] or info["panel"] != sha(panel):
                raise ValueError("model changed")
            location = dest / (stage + "-" + key + ".npz")
            if location.exists():
                with np.load(location, allow_pickle=False) as prev:
                    if str(prev["digest"]) != info["weight"]:
                        raise ValueError("stale")
                continue
            r, c, pred = predictions(model, b["x"])
            v = terminal(forms(raw, b, pred))
            y = quality(v) - np.asarray(FEES)
            z = predictors(raw, pred, b["x"])
            choice = (
                decide(r, c).numpy()
                if info["arm"] != "supervised"
                else np.zeros(len(y), dtype=int)
            )
            h = np.exp(-4 * y)
            if stage != "train":
                ce = -np.log(h[np.arange(len(y)), choice].mean()) / 4
                if abs(ce - series[stage][key]["chosen"]["ce"]) > 1e-14:
                    raise ValueError("invalid results")
            by = np.tile(raw["actor"], 2)
            with location.open("xb") as f:
                np.savez(
                    f, z=z, moment=h, group=by, route=choice, digest=info["weight"]
                )
            print(stage, key, len(y), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("dest", type=Path)
    a = p.parse_args()
    os.umask(0o077)
    prepare(a.work, a.dest)
