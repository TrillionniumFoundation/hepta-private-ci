"""Train paired full batches from the same 128-step parent; never load evaluation records."""

import argparse
import json
import os
import time
from pathlib import Path

import assess_ieo as ieo
import curve
import empirical
import freeze
import numpy as np
import pricing_check
import reservation
import torch
import training_ieo as tr
from process import Process
from train_coverage import PARENT, frozen_context
from train_rate import LOCK, open_tables

import allocation as a
import content_loss as cl

HERE = Path(__file__).resolve().parent
ARMS = ("HP", "HS", "HD", "HO", "FP", "RP")
ITEMS = tuple(
    (seed, arm)
    for j in range(len(ARMS))
    for i, seed in enumerate(tr.SEEDS)
    for arm in [ARMS[(i + j) % len(ARMS)]]
)


def code():
    files = [
        Path(m.__file__)
        for m in (tr, curve, pricing_check, freeze, reservation, a, cl, empirical)
    ]
    files.extend(
        [
            PARENT,
            LOCK,
            Path(__file__),
            HERE / "PLAN_ZH.md",
            HERE / "derivatives_v1.json",
            HERE / "check_allocation.py",
        ]
    )
    return {p.name: tr.digest(p) for p in files}


def start(parent, seed, kind, root):
    key = f"{seed}A{kind}"
    d = ieo.basepath(root) / key
    spec = json.loads((d / "record.json").read_text())
    m = tr.load(d, spec, "parent")
    if any(tr.stamp(m) != parent["rules"][key + s]["parent"] for s in "SE"):
        raise ValueError("different start")
    return m.train()


def load(folder, record):
    path = folder / record["name"] / "latest.pt"
    if tr.digest(path) != record["saved"]["file"]:
        raise ValueError("checkpoint")
    m = Process(record["arm"][0], record["seed"])
    m.load_state_dict(
        torch.load(path, weights_only=True, map_location="cpu"), strict=True
    )
    if tr.stamp(m) != record["saved"]["state"]:
        raise ValueError("weights")
    return m.eval()


def summary(records, cells):
    return {
        "support": [len(r["policy"]) for r in records],
        "reserve": float(
            cells.mass.sum(1) @ np.array([r["reserved"] for r in records])
        ),
        "success": float(cells.mass.sum(1) @ np.array([r["success"] for r in records])),
        "gap": max(r["installed"]["gap"] if r["installed"] else 0.0 for r in records),
    }


def train(model, arm, batch, cells):
    opt = tr.optimizer(model, 0.001)
    history = []
    totals = {k: 0.0 for k in ("forward", "price", "alternative", "backward")}
    for i in range(tr.MORE + 1):
        tic = time.perf_counter()
        m, s = cl.materials(model, batch)
        t1 = time.perf_counter()
        markets = cells.tables(m)
        v, j, _, records = a.adjoint(cells, m, markets=markets)
        entry = {
            "step": i,
            "value": v,
            "supervision": s,
            "primary": summary(records, cells),
        }
        t2 = time.perf_counter()
        if arm[1] in "DO":
            alt, j, _, records = a.adjoint(cells, m, arm[1], markets=markets)
            entry["alternative"] = summary(records, cells)
            entry["alternative_value"] = alt
        elif arm[1] == "S":
            entry["alternative_value"] = -s
        entry["sensitive"] = int((j != 0).sum())
        entry["final_support"] = [x["policy"] for x in records]
        t3 = time.perf_counter()
        if i < tr.MORE:
            opt.zero_grad(set_to_none=True)
            entry["replay"] = cl.replay(model, batch, j, m, arm[1] == "S")
            entry["norm"] = tr.step(model, opt)
        history.append(entry)
        for name, dt in zip(
            totals, (t1 - tic, t2 - t1, t3 - t2, time.perf_counter() - t3), strict=True
        ):
            totals[name] += dt
    return history, totals


def run(repo, root, books, folder, offset, workers):
    if not 0 <= offset < workers:
        raise ValueError("workers")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    version = code()
    _, parent, const, raw, meta, law = frozen_context(repo, root)
    _, plans = open_tables(books)
    cells = a.Cells.from_law(law)
    batch = cl.batch(raw, const, plans)
    for seed, arm in ITEMS[offset::workers]:
        name = str(seed) + arm
        out = folder / name
        out.mkdir(parents=True, exist_ok=True)
        receipt = out / "record.json"
        m = start(parent, seed, arm[0], root)
        before = tr.stamp(m)
        if receipt.exists():
            rec = json.loads(receipt.read_text())
            if rec["code"] != version or rec["name"] != name or rec["parent"] != before:
                raise ValueError("stale result")
            load(folder, rec)
            continue
        if (out / "latest.pt").exists():
            raise ValueError("missing terminal record")
        print("start", name, flush=True)
        t = time.perf_counter()
        cpu = time.process_time()
        history, timing = train(m, arm, batch, cells)
        if code() != version:
            raise ValueError("source changed")
        saved = tr.save(m, out, "latest")
        rec = {
            "code": version,
            "name": name,
            "arm": arm,
            "seed": seed,
            "parent": before,
            "saved": saved,
            "panel": meta["panel_sha256"],
            "training": history,
            "seconds": timing,
            "elapsed": time.perf_counter() - t,
            "cpu": time.process_time() - cpu,
            "steps": tr.MORE,
            "parameters": sum(p.numel() for p in m.parameters()),
        }
        load(folder, rec)
        with receipt.open("x") as f:
            f.write(tr.dumps(rec))
        print(
            "complete",
            name,
            history[0]["value"],
            history[-1]["value"],
            rec["cpu"],
            rec["elapsed"],
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ("repo", "root", "books", "folder"):
        parser.add_argument(label, type=Path)
    for label in ("offset", "workers"):
        parser.add_argument(label, type=int)
    os.umask(0o077)
    run(**vars(parser.parse_args()))
