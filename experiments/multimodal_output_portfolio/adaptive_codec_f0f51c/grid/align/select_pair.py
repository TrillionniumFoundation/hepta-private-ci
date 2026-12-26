"""Verify each matched pair against the common parent and implementation."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

import paired as t

w = t.w


def read(run, name, tag, code, tape):
    dest = run / (name + "_" + tag)
    v = json.loads((dest / "record.json").read_text())
    weights = dest / "model.npz"
    if (
        v["source"] != code
        or v["name"] != name
        or v["tag"] != tag
        or v["tape"] != tape
        or v["weights"] != w.rg.sha(weights)
        or v["trained"] != w.stamp(w.load(weights, name[-1]))
        or v["training"]["steps"] != t.STEPS
        or len(v["training"]["trajectory"]) != t.STEPS // 64
    ):
        raise ValueError("unmatched run")
    v.pop("source")
    return v


def summary(run, kind, code, n):
    pairs = {}
    for seed in w.SEEDS:
        name = str(seed) + kind
        tape = hashlib.sha256(
            b"".join(a.numpy().tobytes() for a in t.sequence(seed, n))
        ).hexdigest()
        part = {k: read(run, name, k, code, tape) for k in ("start", "end")}
        if part["start"]["basis"] != part["end"]["basis"]:
            raise ValueError("basis changed")
        pairs[name] = part
    a = np.array(
        [
            [v[tag]["results"]["means"] for v in pairs.values()]
            for tag in ("start", "end")
        ]
    )
    if a.shape != (2, 3, 2, 4, 5) or not np.isfinite(a).all():
        raise ValueError("incomplete scores")
    avg = a.mean(1)
    gap = avg[0] - avg[1]
    contrast = gap[:, 1, 0]
    print(kind, "audio, command/color by seed", a[:, :, :, 1, 0].round(5))
    print("mean", avg.round(5), "difference", gap.round(5))
    return {
        "pair": pairs,
        "contrast_A": contrast.tolist(),
        "pass_H_screen": bool(contrast[1] >= 0.10 and contrast[0] >= -0.02)
        if kind == "H"
        else None,
        "cpu": sum(v["training"]["cpu"] for p in pairs.values() for v in p.values()),
    }


def run(path, all_kinds):
    code = t.fingerprint()
    n = t.frozen.heads()["panel"]["usable"]
    h = summary(path, "H", code, n)
    print("advance", h["pass_H_screen"])
    record = {"source": code, "H": h}
    if all_kinds:
        if not h["pass_H_screen"]:
            raise RuntimeError("did not pass")
        for k in "FR":
            record[k] = summary(path, k, code, n)
        for seed in w.SEEDS:
            for tag in ("start", "end"):
                if (
                    len({record[k]["pair"][str(seed) + k][tag]["tape"] for k in "HFR"})
                    != 1
                ):
                    raise ValueError("draws changed")
    if all_kinds or not h["pass_H_screen"]:
        with (t.HERE / "paired_v1.json").open("x") as f:
            f.write(w.dump(record))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    p.add_argument("--all-kinds", action="store_true")
    torch.set_num_threads(1)
    run(**vars(p.parse_args()))
