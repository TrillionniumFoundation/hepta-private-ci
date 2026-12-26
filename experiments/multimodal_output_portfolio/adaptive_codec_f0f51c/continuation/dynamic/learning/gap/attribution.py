"""Reprice all sixteen delivery definitions on training requests only."""

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path

import allocation as a
import content_loss as cl
import empirical as e
import material_dynamic as md
import numpy as np
import select_portfolio as sel
import torch
import train_portfolio as train
import training_ieo as tr
from build_inputs import labels
from train_coverage import frozen_context
from train_rate import open_tables

import hybrid_grades as hg

HERE = Path(__file__).resolve().parent


def version():
    return {
        p.name: e.digest(p)
        for p in [HERE / "PLAN_ZH.md", Path(__file__), Path(hg.__file__), sel.LOCK]
    }


def contribution(series):
    increments = np.zeros(4)
    for order in itertools.permutations(range(4)):
        before = 0
        for k in order:
            later = before | (1 << k)
            increments[k] += (series[later] - series[before]) / 24
            before = later
    if abs(increments.sum() - series[15] + series[0]) > 1e-13:
        raise ArithmeticError("Shapley identity")
    return dict(zip(hg.KEYS, increments.tolist(), strict=True))


def root_equiv(left, right):
    def canonical(row):
        return sorted((str(p), str(w)) for p, w in row)

    return sum(canonical(x) == canonical(y) for x, y in zip(left, right, strict=True))


def study(cells, model, doc, raw, const, plans, views, data, y):
    pair = hg.produce(model, raw, const, plans, views, data, y, doc)
    old, s = cl.materials(model, data)
    proxy = hg.moment(pair, 0)
    gap = float(np.max(np.abs(proxy - old)))
    if gap > 2e-13 or abs(s - doc["fit"]["after"]["supervision"]) > 2e-13:
        raise ArithmeticError("proxy mismatch")
    actual = hg.moment(pair, 15)
    markets = cells.tables(actual)
    exact, _, plan, entries = a.adjoint(cells, actual, markets=markets)
    if (
        json.loads(json.dumps([t["installed"] for t in entries]))
        != doc["choice"]["roots"]
        or exact != doc["choice"]["value"]
    ):
        raise ValueError("deployment mismatch")
    series = []
    losses = []
    overlap = []
    witnesses = []
    other = []
    origin = None
    for mask in range(16):
        value, _, choice, _ = a.adjoint(cells, hg.moment(pair, mask))
        if not mask:
            if abs(value - doc["fit"]["after"]["value"]) > 2e-13:
                raise ArithmeticError("continuous value changed")
            origin = choice
        held = a.adjoint(cells, actual, "X", choice, markets)[0]
        if held > exact + 2e-14:
            raise ArithmeticError("excess")
        series.append(value)
        losses.append(exact - held)
        overlap.append(root_equiv(choice, plan))
        other.append(root_equiv(choice, origin))
        witnesses.append(hashlib.sha256(str(choice).encode()).hexdigest())
    if losses[-1] != 0 or overlap[-1] != 4:
        raise ArithmeticError("wrong endpoint")
    return {
        "values": series,
        "loss": losses,
        "value_effect": contribution(series),
        "loss_effect": contribution(losses),
        "matches_deployed": overlap,
        "matches_proxy": other,
        "proxy_replay": gap,
        "support_sha": witnesses,
    }


def run(repo, root, books, folder, seed, out):
    spec = sel.verified()
    _, parent, const, raw, meta, law = frozen_context(repo, root)
    _, plans = open_tables(books)
    views = md.captures(raw, const, plans)
    y = labels(raw)
    data = cl.batch(raw, const, plans)
    cells = a.Cells.from_law(law)
    expected = version()
    out.mkdir(exist_ok=True)
    for arm in train.ARMS:
        name = f"{seed}{arm}"
        path = out / (name + ".json")
        if path.exists():
            if json.loads(path.read_text())["code"] != expected:
                raise ValueError("stale analysis")
            continue
        m, summary = sel.get_model(seed, arm, parent, meta, root, folder)
        doc = spec["models"][name]
        if summary != doc["fit"] or tr.stamp(m) != doc["model"]:
            raise ValueError("fit changed")
        r = study(cells, m, doc, raw, const, plans, views, data, y)
        if expected != version():
            raise ValueError("source drift")
        with path.open("x") as f:
            f.write(tr.dumps({"results": r, "code": expected}))
        print(
            name, r["matches_deployed"][0], r["loss"][0], r["value_effect"], flush=True
        )


def finalize(out):
    records = {}
    for seed, arm in train.ITEMS:
        name = f"{seed}{arm}"
        doc = json.loads((out / (name + ".json")).read_text())
        if doc["code"] != version():
            raise ValueError("stale result")
        records[name] = doc["results"]
    with (HERE / "decomposition_v1.json").open("x") as f:
        f.write(tr.dumps({"models": records, "code": version(), "order": hg.KEYS}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("repo", "root", "books", "folder", "out"):
        parser.add_argument(k, type=Path)
    parser.add_argument("seed", type=int, choices=(0, *tr.SEEDS))
    args = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if args.seed:
        run(**vars(args))
    else:
        finalize(args.out)
