"""Precompute the prefix-only English lookup on the designated GRID partition."""
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch

from audience_data import dates, read
from av_data import digest, dump, identity
from ewt_score import corpus
from fallback_offer import Forecaster, code
from resource_opt import require
from spoken_energy import load as sound
from spoken_source import references, SPLIT
from spoken_text import load as lexical


def sources():
    return {k: digest(k) for k in ("spoken_offers.py", "spoken-energy.json", "spoken-text.json",
                       "spoken_energy.py", "spoken_text.py", "fallback_offer.py", "fallback-offer.json",
                       "ewt-blend.json", "SPOKEN.md", "SPOKEN_TIMING.md", "SPOKEN_ROBUST.md")}


def build(root, ewt, av, stage):
    torch.set_num_threads(1)
    start = time.monotonic()
    old = json.loads(Path("fallback-offer.json").read_bytes())
    require(all(digest(k) == v for k, v in old["sources"].items()), "same AV reference")
    forecaster = Forecaster(read(av, "train")["x"], ewt, corpus()["train"])
    require(forecaster.cuts == old["markers"], "unchanged detection")
    cache = dict(cut=np.array([[r["center"], *r["limits"]] for r in forecaster.cuts]))
    words = []
    checks = []
    for i in SPLIT[stage]:
        d = sound(root, i, references(root)["audio_25k.zip"][1])
        names, text = lexical(root, int(d["alignment"]))
        require(np.array_equal(names, d["names"]), "source match")
        words.append(text[:, :8])
    raw = np.vstack(words)
    for t, end in enumerate(dates()):
        items = np.unique(raw[:, :end].astype(int), axis=0)
        keys = code(items)
        keep = ~np.isin(keys, forecaster.known[t])
        items = items[keep]
        pred = forecaster.query(t, items)
        solo = forecaster.query(t, items[-1:])
        err = max(float(abs(v-pred[k][-1:]).max()) for k, v in solo.items())
        require(err < 1.e-12 and (np.diff(keys) > 0).all(), "batch independent")
        checks.append(dict(seen=int((~keep).sum()), new=int(keep.sum()), error=err))
        cache[f"keys{t}"], cache[f"known{t}"] = keys[keep], forecaster.known[t]
        for k, val in pred.items():
            cache[k+str(t) if k == "count" else k+"_"+str(t)] = val
    np.savez(root/f"lookup-{stage}.npz", **cache)
    return dict(stage=stage, rows=checks, sources=sources(), arrays=identity(cache), seconds=time.monotonic()-start)


def load(root, stage):
    d = json.loads(Path(f"spoken-{stage}-offers.json").read_bytes())
    with np.load(root/f"lookup-{stage}.npz", allow_pickle=False) as z:
        cache = dict(z)
    require(d["stage"] == stage and d["sources"] == sources() and identity(cache) == d["arrays"], "forecasts")
    return cache


if __name__ == "__main__":
    stage = sys.argv[1]
    folders = [Path(os.environ[k]) for k in ("GRID_ROOT", "EWT_ROOT", "AV_CACHE")]
    print(dump(Path(f"spoken-{stage}-offers.json"), build(*folders, stage)))
