"""Independent history renderings for dynamic reservations on frozen checkpoints."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import assess_ieo as ieo
import media
import numpy as np
import recursive_value as rv
import test_corpus as ext
import torch
import training_ieo as tr
from blend_rule import sample_weights
from build_inputs import labels
from material_ieo import read
from policy_tree import PATHS
from quantize_ieo import target
from train_coverage import PARENT, frozen_context
from train_rate import LOCK, open_tables

import causal_wire as cw

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "memory/hybrid/mux_v1.json"
FAMILIES = ("HE", "HS", "FE")
TRAIN = HERE / "training_v1.json"


def version():
    return {
        file.name: tr.digest(file)
        for file in (
            Path(__file__),
            HERE / "PLAN_ZH.md",
            Path(cw.__file__),
            PARENT,
            REFERENCE,
            LOCK,
        )
    }


def roster(index, root, rav, stage):
    if stage == "train":
        return read(root, index, "train")
    if stage == "ieo":
        return read(root, index, "final")
    if stage == "rav":
        return ext.load(rav)
    raise ValueError("stage")


def captures(raw, const, plans):
    w = raw["wav"]
    f = raw["frames"]
    x0 = np.vstack(
        [cw.observed(const, w[:, :12], f[:, :12], np.full(len(w), j)) for j in (0, 1)]
    )
    x1 = cw.new_input(const, 1, w[:, 12:16])
    x2 = cw.new_input(const, 2, f[:, 12:16])
    x = [x0, np.tile(x1, (2, 1)), np.tile(x2, (2, 1))]
    pictures = {0: cw.prepare(plans, f[:, 11]), 2: cw.prepare(plans, f[:, 15])}
    return x, pictures


def load_checkpoint(root, parent, name):
    model, _ = ieo.checkpoint(root, name)
    if tr.stamp(model) != parent["rules"][name]["model"]:
        raise ValueError("changed model")
    return model


def table(model, mode, raw, const, plans, views, y):
    n = len(y)
    result = np.full((n, 5, 4), np.nan)
    text = np.full((n, 5), 255, dtype="u1")
    streams = [hashlib.sha256() for _ in range(3)]
    for start in range(0, n, 96):
        pos = np.arange(start, min(start + 96, n))
        idx = pos % (n // 2)
        encoded = {}
        for g in (0, 1, 2):
            b = cw.boundary(model, views[0][g][pos], g)
            visual = tuple(r[idx] for r in views[1][g]) if cw.still(mode, g) else None
            encoded[g] = cw.send(b, mode, g, visual)
            streams[g].update(b"".join(encoded[g]))
        states = {}
        forecasts = []
        for path in PATHS:
            g = path[-1] if path else 0
            old = states[path[:-1]] if path else None
            states[path], out = cw.receive(
                plans, model, const.template, mode, g, encoded[g], old
            )
            forecasts.append(out)
        truth = target(raw, idx, y[pos])
        for h, out in enumerate(forecasts):
            result[pos, h] = media.scores(out, truth)
            text[pos, h] = out.script
    if not (
        np.isfinite(result).all()
        and np.array_equal(result[:, :, 0], text == y[:, None])
        and text.max() <= 3
    ):
        raise ValueError("incomplete history")
    return result, text, [s.hexdigest() for s in streams]


def path_for(folder, stage, name):
    return folder / stage / (name + ".npz")


def saved(folder, stage, name, info):
    path = path_for(folder, stage, name)
    if tr.digest(path) != info["file"]:
        raise ValueError("changed scores")
    with np.load(path, allow_pickle=False) as data:
        q, s = data["quality"], data["text"]
    if hashlib.sha256(q.tobytes() + s.tobytes()).hexdigest() != info["grades"]:
        raise ValueError("changed tensors")
    return q


def run(repo, root, rav, books, folder, stage):
    training = stage == "train"
    if not training:
        from reserve_policy import verify_lock

        verify_lock()
    index, parent, const, *_ = frozen_context(repo, root)
    _, plans = open_tables(books)
    raw, meta = roster(index, root, rav, stage)
    views = captures(raw, const, plans)
    y = labels(raw)
    law = rv.history(raw, parent["cut"])
    (folder / stage).mkdir(mode=0o700)
    record = {}
    for seed in tr.SEEDS:
        for family in FAMILIES:
            for mode in cw.MODES:
                name = str(seed) + mode + family
                original = str(seed) + ("B" if mode == "B" else "A") + family
                model = load_checkpoint(root, parent, original)
                q, s, wires = table(model, mode, raw, const, plans, views, y)
                if not training and mode == "E":
                    ref = json.loads(REFERENCE.read_text())["panels"][stage]
                    key = {"HE": "mux", "HS": "AHS", "FE": "AFE"}[family]
                    tag = str(seed) + key
                    if wires[0] != ref["wire"][tag]:
                        raise ArithmeticError("different initial packet")
                    np.testing.assert_allclose(
                        sample_weights(law.actor) @ q[:, 0],
                        ref["metrics"][tag]["quality"],
                        atol=1e-13,
                        rtol=0,
                    )
                dest = path_for(folder, stage, name)
                with dest.open("xb") as f:
                    np.savez(f, quality=q, text=s)
                entry = {
                    "file": tr.digest(dest),
                    "model": tr.stamp(model),
                    "grades": hashlib.sha256(q.tobytes() + s.tobytes()).hexdigest(),
                    "streams": wires,
                }
                np.testing.assert_array_equal(saved(folder, stage, name, entry), q)
                record[name] = entry
                print(stage, name, len(q), flush=True)
    return {
        "versions": version(),
        "meta": meta,
        "stage": stage,
        "models": record,
        "requests": len(y),
        "histories": len(y) * 5 * len(record),
        "law": hashlib.sha256(
            law.b.tobytes() + law.z.tobytes() + law.actor.tobytes()
        ).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("repo", "root", "rav", "books", "folder"):
        parser.add_argument(key, type=Path)
    parser.add_argument("stage", choices=("train", "ieo", "rav"))
    args = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    report = run(args.repo, args.root, args.rav, args.books, args.folder, args.stage)
    dest = (
        TRAIN
        if args.stage == "train"
        else HERE / ("materials_" + args.stage + "_v1.json")
    )
    with dest.open("x") as f:
        print(json.dumps(report, sort_keys=True, allow_nan=False, indent=2), file=f)
