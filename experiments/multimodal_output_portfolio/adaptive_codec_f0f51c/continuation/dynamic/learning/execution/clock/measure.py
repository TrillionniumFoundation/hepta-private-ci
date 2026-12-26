"""Compute phase-averaged, batch-first objectives on the pre-existing, locked order."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import empirical as e
import material_dynamic as md
import numpy as np
import pace
import recursive_value as rv
import reservation as pr
import schedule6 as sch
import scoring
import select_portfolio as sel
import torch
import training_ieo as tr
from blend_rule import sample_weights
from build_inputs import labels
from train_coverage import frozen_context
from train_rate import open_tables

import batch_risk as br
import phase_law as pl

HERE = Path(__file__).resolve().parent


def discount(bank, law, order, b, policies):
    pos = order[law.b[order] == b]
    z = law.z[pos]
    w = sample_weights(law.actor)[pos]
    data = np.zeros((len(pos), 3, 2))
    proof = np.zeros(3, dtype=np.int64)
    for p, num in policies:
        a, r = divmod(pr.valid("joint", p) - 65, 17)
        if r or p[0] != "E" or proof[a]:
            raise ArithmeticError("depth")
        proof[a] = num
        for signal in range(4):
            subset = np.flatnonzero(z == signal)
            if not len(subset):
                continue
            for event in pr.trace(p, signal):
                data[subset, a] += (
                    event.prob
                    / pr.DEN
                    * scoring.outcome(bank[pos[subset]], p, event, 1024)[:, :2]
                )
    if sum(proof) != 2**32:
        raise ValueError("tickets")
    return {
        "mass": float(w.sum()),
        **br.compare(
            data[:, :, 0], data[:, :, 1], z, w / w.sum(), proof // np.gcd.reduce(proof)
        ),
    }


def sources(stage):
    paths = [
        HERE / "clock_v1.json",
        HERE / "PHASE_ZH.md",
        Path(__file__),
        Path(pl.__file__),
        Path(br.__file__),
        Path(pace.__file__),
        sel.LOCK,
        sel.HERE / f"delivered_{stage}_v1.json",
    ]
    return {p.name: e.digest(p) for p in paths}


def run(repo, root, books, folder, rav, stage):
    stamp = sources(stage)
    saved = json.loads((sel.HERE / f"delivered_{stage}_v1.json").read_text())
    doc = sel.verified()["models"]
    index, parent, const, _, meta, _ = frozen_context(repo, root)
    _, plans = open_tables(books)
    raw, _ = md.roster(index, root, rav, stage)
    y = labels(raw)
    law = rv.history(raw, parent["cut"])
    views = md.captures(raw, const, plans)
    results = {}
    for seed in tr.SEEDS:
        order = pace.material(seed, stage, len(y))[0]
        for arm in ("HP", "HS", "FP"):
            name = str(seed) + arm
            m, r = sel.get_model(seed, arm, parent, meta, root, folder)
            if r != doc[name]["fit"] or tr.stamp(m) != doc[name]["model"]:
                raise ValueError("model")
            bank, scripts, streams = md.table(m, "E", raw, const, plans, views, y)
            check = {
                "streams": streams,
                "grades": hashlib.sha256(
                    bank.tobytes() + scripts.tobytes()
                ).hexdigest(),
            }
            if check != saved["materials"][name]["E"]:
                raise ValueError("delivery drift")
            roots = [
                discount(bank, law, order, i, row)
                for i, row in enumerate(sch.rows(doc[name]))
            ]
            base = sum(t["ideal"] * t["mass"] for t in roots)
            if abs(base - saved["individual"][name]["J"]) > 2e-13:
                raise ArithmeticError("wrong law")
            gap = {
                k: sum(t[k]["gap"] * t["mass"] for t in roots) for k in ("clock", "iid")
            }
            print(stage, name, base, gap, flush=True)
            results[name] = {"roots": roots, "J": base, "loss": gap}
    if sources(stage) != stamp:
        raise ValueError("version changed")
    with (HERE / f"risk_{stage}_v1.json").open("x") as out:
        out.write(
            tr.dumps(
                {
                    "stage": stage,
                    "data": results,
                    "version": stamp,
                    "short": pl.check(),
                    "iid": br.checks(),
                }
            )
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "root", "books", "folder", "rav"):
        p.add_argument(k, type=Path)
    p.add_argument("stage", choices=("ieo", "rav"))
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(**vars(p.parse_args()))
