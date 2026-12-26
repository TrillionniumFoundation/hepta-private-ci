"""Assign the common comparison gauge and retain the paired training bank privately."""

import argparse
import hashlib
import json
from pathlib import Path

import frozen_grid as frozen
import gauge
import numpy as np
import torch

w = frozen.w
HERE = Path(__file__).resolve().parent
GRID = HERE.parent
LOCK = HERE / "gauge_v1.json"
PARENT = GRID / "parent_fit_v1.json"
PAIRS = GRID / "align" / "paired_v1.json"


def code():
    return {
        p.name: w.rg.sha(p)
        for p in (
            Path(__file__),
            Path(gauge.__file__),
            frozen.LOCK,
            PARENT,
            PAIRS,
            Path(frozen.__file__),
        )
    }


def stamp(v):
    return hashlib.sha256(np.ascontiguousarray(v).view(np.uint8)).hexdigest()


def summary(bank):
    return {k: stamp(v) for k, v in bank.items()}


def train(home, work, model, cache):
    torch.set_num_threads(1)
    lock = frozen.heads()
    raw, info, _ = w.rg.roster(home, work, w.c.GROUPS["train"])
    if any(info[k] != lock["panel"][k] for k in info):
        raise ValueError("training panel")
    data = w.ft.dataset(w.ft.fit(raw), raw)
    if summary(data) != lock["panel"]["features"]:
        raise ValueError("training features")
    changes = w.ft.changes(raw)
    del raw
    name = "17H"
    p = model / "scores2" / (name + ".npz")
    scores = json.loads(PARENT.read_text())
    if (
        w.rg.sha(p) != scores["models"][name]["file"]
        or w.rg.sha(frozen.LOCK) != scores["warm"]
    ):
        raise ValueError("reference check")
    with np.load(p, allow_pickle=False) as score:
        if score["source"].item() != lock["models"][name]["file"]:
            raise ValueError("reference identity")
        logits = score["outputs"][:, :, 0, :4].reshape(-1, 4)
    n = len(changes)
    gap = gauge.gap(logits).reshape(n, 2)
    cut = {
        "name": name,
        "model": lock["models"][name]["file"],
        "threshold": np.median(gap, 0).tolist(),
        "change": np.median(changes, 0).tolist(),
    }
    b = gauge.root(cut, np.arange(n * 2) % 2, logits)
    z = np.repeat(gauge.grouped(cut, changes), 2)
    cell = np.bincount(4 * b + z, minlength=16).reshape(4, 4)
    if cell.min() < 1 or min(cell.sum(1)) != n // 2:
        raise ValueError("training cells")
    bank = {**{k: v.numpy() for k, v in data.items()}, "b": b, "z": z}
    rec = {
        "cut": cut,
        "source": code(),
        "rows": len(b),
        "cells": cell.tolist(),
        "min_distance_to_cut": np.r_[
            np.min(abs(gap - cut["threshold"]), axis=0),
            np.min(abs(changes - cut["change"]), axis=0),
        ].tolist(),
        "bank": summary(bank),
    }
    store = cache / "bank.npz"
    if not store.exists():
        with store.open("xb") as f:
            np.savez(f, **bank)
    with np.load(store, allow_pickle=False) as src:
        if summary(src) != rec["bank"]:
            raise ValueError("cache drift")
    print(cut, cell, rec["min_distance_to_cut"])
    if LOCK.exists():
        if json.loads(LOCK.read_text()) != rec:
            raise ValueError("already fixed")
    else:
        with LOCK.open("x") as f:
            f.write(w.dump(rec))


def read(cache):
    frozen.heads()
    spec = json.loads(LOCK.read_text())
    if spec["source"] != code():
        raise ValueError("gauge drift")
    with np.load(cache / "bank.npz", allow_pickle=False) as source:
        data = dict(source)
    if summary(data) != spec["bank"]:
        raise ValueError("features or groups")
    b, z = data.pop("b"), data.pop("z")
    return {k: torch.from_numpy(v) for k, v in data.items()}, b, z


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("home", "work", "model", "cache"):
        p.add_argument(k, type=Path)
    train(**vars(p.parse_args()))
