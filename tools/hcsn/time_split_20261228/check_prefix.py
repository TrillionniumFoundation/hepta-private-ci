"""Invert unseen future events and re-execute all dense histories on CPU."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from ..renewal_evidence_20261228.runtime import Reader
from ..renewal_evidence_20261228.evaluate import ROOT, controls


def check(cond, label):
    if not cond:
        raise ValueError(label)


def replay(args, size):
    start = perf_counter()
    panel = json.loads((ROOT / "panel.json").read_bytes())
    pins = json.loads((ROOT / "corrected" / (size + ".json")).read_bytes())
    original = args.measured / size / "predictions.npz"
    with np.load(original, allow_pickle=False) as a:
        x = a["x"][:6].copy()
        ends = [8+(len(s["y"])-8)//2 for s in panel]
        changed = []
        for i, end in enumerate(ends):
            stop = len(panel[i]["y"])
            x[i, end+1:stop, i%4] *= -1
            changed.append(stop-end-1)
        with Reader(args.models / size) as model:
            check(model.identity == pins["model"], "wrong parent")
            h, heads, _ = model.forward(x)
            check(model.used == set(model.tensors), "missing tensors")
            outputs = {**controls(x), "dense": heads["PRED"]}
            prefix_max = {name:max(float(abs(y[i,:t+1] - a[name][i,:t+1]).max())
                                   for i,t in enumerate(ends)) for name,y in outputs.items()}
            after = [float(abs(heads["PRED"][i,t+1:,i%4]-a["dense"][i,t+1:,i%4]).max())
                     for i,t in enumerate(ends)]
            check(max(prefix_max.values()) < 2e-5 and min(after) > .01, "causality check")
            result = dict(size=size, parent=model.identity, changed=changed,
                          observed_prefix_max=prefix_max, future_max_by_stream=after,
                          predictions_sha256=sha256(original.read_bytes()).hexdigest(),
                          fresh_tensor_count=len(model.tensors), elapsed_seconds=perf_counter()-start)
    print(result, flush=True)
    (args.out / (size + ".json")).write_text(json.dumps(result)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("models", "measured", "out"):
        cli.add_argument(name, type=Path)
    cli.add_argument("sizes", nargs="+")
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    for name in args.sizes:
        replay(args, name)
