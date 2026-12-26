"""Finalize parent-paired training and independently reprice quantized training deliveries."""

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path

import assessment as ae
import empirical as e
import material_dynamic as md
import numpy as np
import optimum as op
import reservation as pr
import scoring
import torch
import training_ieo as tr
from build_inputs import labels
from train_coverage import frozen_context
from train_rate import open_tables

import allocation as a
import train_portfolio as train

HERE = Path(__file__).resolve().parent
LOCK = HERE / "selections_v1.json"
ARMS = (*train.ARMS, "HE")


def version():
    return {
        "code": train.code(),
        "material": md.version(),
        "this": e.digest(Path(__file__)),
        "evaluation": e.digest(Path(scoring.__file__)),
        "distribution": e.digest(Path(ae.__file__)),
    }


def summarize(rec):
    hist = rec["training"]
    if (
        len(hist) != 17
        or [d["step"] for d in hist] != list(range(17))
        or rec["steps"] != 16
    ):
        raise ValueError("training length")
    keys = (
        "value",
        "supervision",
        "primary",
        "alternative",
        "alternative_value",
        "norm",
        "sensitive",
    )
    before, after = [{k: hist[i][k] for k in keys if k in hist[i]} for i in (0, -1)]
    value = np.array([d["value"] for d in hist])
    support = lambda d: json.dumps(d["final_support"], sort_keys=True)
    return {
        "allocation": rec["seconds"],
        "parent": rec["parent"],
        "file": rec["saved"]["file"],
        "parameters": rec["parameters"],
        "cpu": rec["cpu"],
        "wall": rec["elapsed"],
        "before": before,
        "after": after,
        "trajectory": value.tolist(),
        "decreases": int((np.diff(value) < -1e-13).sum()),
        "max_decrease": float(max(0.0, -np.diff(value).min())),
        "action_changes": sum(
            support(i) != support(j) for i, j in itertools.pairwise(hist)
        ),
        "max_gap": max(i["primary"]["gap"] for i in hist),
        "largest_norm": max(i["norm"] for i in hist[:-1]),
        "largest_replay": max(i["replay"] for i in hist[:-1]),
    }


def get_model(seed, arm, parent, meta, root, folder):
    if arm == "HE":
        return md.load_checkpoint(root, parent, str(seed) + "AHE"), None
    name = str(seed) + arm
    rec = json.loads((folder / name / "record.json").read_text())
    if (
        rec["code"] != train.code()
        or rec["name"] != name
        or rec["seed"] != seed
        or rec["arm"] != arm
        or rec["panel"] != meta["panel_sha256"]
    ):
        raise ValueError("incompatible fit")
    if rec["parent"] != parent["rules"][f"{seed}A{arm[0]}S"]["parent"]:
        raise ValueError("warm parent")
    report = summarize(rec)
    report["record"] = e.digest(folder / name / "record.json")
    return train.load(folder, rec), report


def material(stage, raw, const, plans, views, y, m, seed, arm):
    header = json.loads(
        (
            md.TRAIN if stage == "train" else md.HERE / f"materials_{stage}_v1.json"
        ).read_text()
    )
    bank = {}
    stamped = {}
    for mode in a.MODES:
        q, s, wires = md.table(m, mode, raw, const, plans, views, y)
        tag = {
            "grades": hashlib.sha256(q.tobytes() + s.tobytes()).hexdigest(),
            "streams": wires,
        }
        if arm == "HE":
            prior = header["models"][f"{seed}{mode}HE"]
            if prior["grades"] != tag["grades"] or prior["streams"] != wires:
                raise ArithmeticError("prior model replay")
        bank[mode] = q
        stamped[mode] = tag
    bank["B"] = bank["Z"]
    return bank, stamped


def packets(law, bank, spec=None):
    data = np.zeros((len(law.b), len(scoring.FIELDS)))
    mass = np.zeros(len(law.b))
    for b in pr.STATES:
        raw = spec[b]["policy"] if spec else [(("E", (0,)), op.TICK)]
        items = [(pr.parse(p), n) for p, n in raw]
        if (
            sum(k for _, k in items) != op.TICK
            or any(type(k) is not int or k <= 0 for _, k in items)
            or sum(k * pr.valid("joint", p) for p, k in items) > op.TICK * a.LIMIT
        ):
            raise ValueError("unfunded strategy")
        for z in pr.STATES:
            rows = np.flatnonzero((law.b == b) & (law.z == z))
            if len(rows):
                for p, k in items:
                    for event in pr.trace(p, z):
                        prob = (event.prob * k) / (pr.DEN * op.TICK)
                        data[rows] += prob * scoring.outcome(
                            bank[p[0]][rows], p, event, 1024
                        )
                        mass[rows] += prob
    if (
        not np.all(mass == 1)
        or not np.isfinite(data).all()
        or np.max(data[:, 4]) > a.LIMIT
        or np.any(data[:, 3] > data[:, 4])
        or np.max(data[:, 5]) > 8
    ):
        raise ArithmeticError("realized payments")
    np.testing.assert_array_equal(data[:, 8], data[:, 6] / 8)
    return data


def choose(cells, bank):
    moment = np.stack([np.exp(-4 * e.rewards(bank[k])[1]) for k in a.MODES], 1)
    v, _, _, items = a.adjoint(cells, moment)
    plans = [r["installed"] for r in items]
    gap = max(t["gap"] for t in plans)
    if gap >= 1e-9:
        raise ArithmeticError("quantization")
    return {
        "value": v,
        "gap": gap,
        "support": [len(row["policy"]) for row in plans],
        "roots": plans,
    }


def run(repo, root, books, folder):
    sources = version()
    _, parent, const, raw, meta, law = frozen_context(repo, root)
    _, plans = open_tables(books)
    views = md.captures(raw, const, plans)
    cells = a.Cells.from_law(law)
    y = labels(raw)
    draw = ae.draws(len(np.unique(law.actor)))[:8]
    out = {}
    for seed in tr.SEEDS:
        for arm in ARMS:
            name = str(seed) + arm
            model, report = get_model(seed, arm, parent, meta, root, folder)
            bank, stamp = material(
                "train", raw, const, plans, views, y, model, seed, arm
            )
            choice = choose(cells, bank)
            v = scoring.summary(law, packets(law, bank, choice["roots"]), draw)[1]
            stop = scoring.summary(law, packets(law, bank), draw)[1]
            out[name] = {
                "model": tr.stamp(model),
                "fit": report,
                "training": v,
                "immediate": stop,
                "choice": choice,
                "materials": stamp,
            }
            print(name, v["J"], stop["J"], choice["support"], flush=True)
        for arm in ("HS", "HD", "HO"):
            start = out[str(seed) + arm]["fit"]["before"]
            base = out[str(seed) + "HP"]["fit"]["before"]
            if any(start[k] != base[k] for k in ("value", "supervision", "primary")):
                raise ArithmeticError("mismatched initialization")
    if sources != version():
        raise ArithmeticError("changed sources")
    return {
        "sources": sources,
        "models": out,
        "requests": len(y),
        "panel": meta["panel_sha256"],
        "updates": len(train.ITEMS) * tr.MORE,
    }


def verified():
    result = json.loads(LOCK.read_text())
    if result["sources"] != version() or len(result["models"]) != 21:
        raise ValueError("changed selection")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ("repo", "root", "books", "folder"):
        parser.add_argument(label, type=Path)
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    record = run(**vars(parser.parse_args()))
    with LOCK.open("x") as f:
        f.write(tr.dumps(record))
