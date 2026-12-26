"""Recreate three independent forecast sets. Keep individual qualities private."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from media import load

from joint import FEES, T
from learn import sha
from panel import GROUPS
from score import features_from_fit, forms, get_models, predictions, quality, terminal


@torch.no_grad()
def create(work, dest):
    torch.set_num_threads(1)
    dest.mkdir(mode=0o700, exist_ok=True)
    report = json.loads((work / "score_content_v1.json").read_bytes())
    panel = work / "content_panel.npz"
    digest = sha(panel)
    for stage, group in GROUPS.items():
        raw = load(work / "rav", group)
        x = torch.as_tensor(features_from_fit(raw, panel), dtype=T)
        for info, model in get_models(work):
            if info["arm"] == "open":
                continue
            key = info["arm"] + "-" + str(info["seed"])
            if report["fits"][key] != info or info["panel"] != digest:
                raise ValueError("model provenance")
            file = stage + "-" + key + ".npz"
            with np.load(work / "moment_bank" / file, allow_pickle=False) as z:
                obs = z["z"]
                actual = z["moment"]
                speakers = z["group"]
                if str(z["digest"]) != info["weight"]:
                    raise ValueError("invalid weights")
            loc = dest / file
            if loc.exists():
                with np.load(loc, allow_pickle=False) as a:
                    if str(a["digest"]) != info["weight"]:
                        raise ValueError("stale")
                    q = a["q"]
            else:
                _, _, pred = predictions(model, x)
                q = forms(raw, {"x": x}, pred)
            if (
                q.shape != (len(x), 3, 4)
                or not np.isfinite(q).all()
                or q.min() < 0
                or q.max() > 1
            ):
                raise ValueError("quality bounds")
            m = np.exp(-4 * (quality(terminal(q)) - np.array(FEES)))
            np.testing.assert_allclose(m, actual, rtol=0, atol=3e-16)
            np.testing.assert_array_equal(speakers, np.tile(raw["actor"], 2))
            if not loc.exists():
                with loc.open("xb") as f:
                    np.savez(f, q=q, z=obs, actor=speakers, digest=info["weight"])
            print(stage, key, len(q), flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("work", type=Path)
    a.add_argument("dest", type=Path)
    args = a.parse_args()
    os.umask(0o077)
    create(args.work, args.dest)
