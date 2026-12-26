"""Score fixed parents by task and admitted evidence on the training panel."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch

import warm as w

HERE = Path(__file__).resolve().parent
LOCK = HERE / "warm_v1.json"


def heads():
    d = json.loads(LOCK.read_text())
    if d["code"] != w.check():
        raise ValueError("parent code")
    return d


def parent(d, folder, name):
    spec = d["models"][name]
    p = folder / name / "model.npz"
    if w.rg.sha(p) != spec["file"]:
        raise ValueError("weights digest")
    m = w.load(p, name[-1])
    if w.stamp(m) != spec["trained"]:
        raise ValueError("parameters")
    return m


def metrics(labels, summary):
    q = summary[:, :, :, :4]
    choice = q.argmax(3)
    acc = choice == labels[:, :, None]
    allq = summary[:, :, :, 4:].copy()
    allq[:, :, :, 0] = acc
    gross = allq.mean(3) * 0.5 + allq.min(3) * 0.5
    report = np.concatenate([allq, gross[:, :, :, None]], 3).mean(0)
    changed = (choice != choice[:, :, :1]).mean(0)
    return {"means": report.tolist(), "changed": changed.tolist()}


@torch.inference_mode()
def evaluate(model, data):
    n = len(data["x"])
    result = np.empty((n, 2, 4, 8))
    for begin in range(0, 8 * n, 192):
        block = torch.arange(begin, min(begin + 192, n * 8))
        index = block // 8
        cue = (block // 4) % 2
        seen = block % 4
        out, parts = w.forward(model, data, index, cue, seen)
        q = w.fg.probability(parts)
        result.reshape(-1, 8)[begin : begin + len(block)] = torch.cat(
            (out.logits, q), 1
        ).numpy()
    return result


def run(home, work, folder, output, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    script = w.rg.sha(Path(__file__))
    locked = heads()
    data, info = w.training(home, work)
    if info != locked["panel"]:
        raise ValueError("panel")
    target = data["labels"].numpy()
    output.mkdir(exist_ok=True)
    records = {}
    for s, k in w.RUNS:
        if seed not in (0, s):
            continue
        name = f"{s}{k}"
        f = output / (name + ".npz")
        if not f.exists():
            x = evaluate(parent(locked, folder, name), data)
            with f.open("xb") as o:
                np.savez(
                    o, outputs=x, script=script, source=locked["models"][name]["file"]
                )
        with np.load(f) as z:
            if (
                z["script"].item() != script
                or z["source"].item() != locked["models"][name]["file"]
            ):
                raise ValueError("stale")
            rows = metrics(target, z["outputs"])
            records[name] = {**rows, "file": w.rg.sha(f)}
            print(
                name,
                "accuracy",
                np.round(np.array(rows["means"])[:, :, 0], 4).tolist(),
                "changes",
                np.round(rows["changed"], 4).tolist(),
                flush=True,
            )
    if seed == 0:
        with (HERE / "parent_fit_v1.json").open("x") as f:
            f.write(
                w.dump({"models": records, "script": script, "warm": w.rg.sha(LOCK)})
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for field in ("home", "work", "folder", "output"):
        p.add_argument(field, type=Path)
    p.add_argument("seed", type=int, choices=(0, *w.SEEDS))
    os.umask(0o077)
    run(**vars(p.parse_args()))
