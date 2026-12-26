"""Locked quantized deployment on previously studied actors, with actor-paired inference."""

import argparse
import json
import os
from pathlib import Path

import assessment as ae
import compare_memory as common
import empirical as e
import material_dynamic as md
import numpy as np
import recursive_value as rv
import scoring
import torch
import training_ieo as tr
from build_inputs import labels
from train_coverage import frozen_context
from train_rate import open_tables

import select_portfolio as select

HERE = Path(__file__).resolve().parent
TESTS = {arm: ("HP", arm) for arm in select.ARMS if arm != "HP"}


def run(repo, root, books, folder, rav, stage):
    doc = select.verified()
    index, parent, const, _, train_meta, _ = frozen_context(repo, root)
    if doc["panel"] != train_meta["panel_sha256"]:
        raise ValueError("training actors changed")
    raw, meta = md.roster(index, root, rav, stage)
    expected = json.loads((md.HERE / f"materials_{stage}_v1.json").read_text())
    if json.loads(json.dumps(meta)) != expected["meta"]:
        raise ValueError("wrong sample")
    _, plans = open_tables(books)
    views = md.captures(raw, const, plans)
    y = labels(raw)
    law = rv.history(raw, parent["cut"])
    n = len(np.unique(law.actor))
    draw = ae.draws(n)
    metrics = {}
    forced = {}
    inputs = {}
    series = {}
    for seed in tr.SEEDS:
        for arm in select.ARMS:
            name = str(seed) + arm
            spec = doc["models"][name]
            model, fit = select.get_model(seed, arm, parent, train_meta, root, folder)
            if tr.stamp(model) != spec["model"] or fit != spec["fit"]:
                raise ValueError("changed fit or metadata")
            bank, stamp = select.material(
                stage, raw, const, plans, views, y, model, seed, arm
            )
            inputs[name] = stamp
            rows = select.packets(law, bank, spec["choice"]["roots"])
            series[name], metrics[name] = scoring.summary(law, rows, draw)
            start = select.packets(law, bank)
            forced[name] = scoring.summary(law, start, draw[:8])[1]
            print(stage, name, metrics[name]["J"], forced[name]["J"], flush=True)
    if doc != select.verified():
        raise ValueError("changed contract")
    return {
        "stage": stage,
        "actors": n,
        "requests": len(y),
        "models": len(inputs),
        "draws": len(draw) - n - 1,
        "source": e.digest(Path(__file__)),
        "selection": e.digest(select.LOCK),
        "prior": e.digest(md.HERE / f"materials_{stage}_v1.json"),
        "materials": inputs,
        "individual": metrics,
        "stop": forced,
        "average": common.mean(metrics, select.ARMS),
        "instant": common.mean(forced, select.ARMS),
        "tests": common.compare(series, n, TESTS, 12),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for label in ("repo", "root", "books", "folder", "rav"):
        p.add_argument(label, type=Path)
    p.add_argument("stage", choices=("ieo", "rav"))
    args = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = run(**vars(args))
    with (HERE / f"delivered_{args.stage}_v1.json").open("x") as f:
        f.write(tr.dumps(data))
