"""Matched continuation from frozen A H parents. No validation or final reads."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import adjoint
import assess_ieo as ieo
import assessment as ae
import numpy as np
import recursive_value as rv
import torch
import training_ieo as tr
from build_inputs import batch
from material_ieo import catalog, read
from quantize_ieo import evaluate

import flow

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "policies_v1.json"


def code():
    return {
        k: tr.digest(HERE / k)
        for k in ("PLAN_ZH.md", "train_coverage.py", "flow.py", "soft_dispatch.py")
    }


def frozen_context(repo, root):
    bank = catalog(repo)
    parent, const = ieo.verified(root, bank, PARENT)
    train, meta = read(root, bank, "train")
    law = rv.history(train, parent["cut"])
    return bank, parent, const, train, meta, law


def state(parent, seed, root):
    key = f"{seed}AH"
    d = ieo.basepath(root) / key
    spec = json.loads((d / "record.json").read_text())
    m = tr.load(d, spec, "parent")
    for a in ("S", "E"):
        if tr.stamp(m) != parent["rules"][key + a]["parent"]:
            raise ValueError("wrong warm start")
    return m.train()


def fit(model, arm, law, data):
    opt = tr.optimizer(model, 0.001)
    temperature, floor = flow.MODES[arm]
    reports = []
    for i in range(tr.MORE + 1):
        start = time.perf_counter()
        u, sup = adjoint.forward_table(model, data)
        observed = time.perf_counter()
        w, metrics = flow.apply(law, u, temperature, floor)
        hard, _ = rv.solve(rv.estimate(law, u))
        if not hard + 1e-11 >= metrics["soft"]:
            raise ArithmeticError("exceeds hard optimum")
        metrics.update(
            index=i,
            supervised=sup,
            hard=hard,
            forward=observed - start,
            solve=time.perf_counter() - observed,
        )
        if i < tr.MORE:
            opt.zero_grad(set_to_none=True)
            metrics.update(adjoint.replay(model, data, "E", w, u))
            metrics["norm"] = tr.step(model, opt)
        reports.append(metrics)
    return reports


def summarize(history):
    wt = np.asarray([m["source_weight"] for m in history[:-1]])
    fields = ("soft", "hard", "supervised", "ancestral_buy_probability")
    return {
        "first": {k: history[0][k] for k in fields},
        "last": {k: history[-1][k] for k in fields},
        "active": np.sum([r["states_by_path"] for r in history[:-1]], 0).tolist(),
        "min_scaled": min(r["min_scaled_weight"] for r in history[:-1]),
        "min_mass": min(r["min_mass"] for r in history[:-1]),
        "min_actions": min(r["positive"] for r in history[:-1]),
        "replay_gap": max(r["replay_deviation"] for r in history[:-1]),
        "mean_source_weight": wt.mean(0).tolist(),
        "timing": {
            k: sum(r[k] for r in history[:-1])
            for k in ("forward", "solve", "replay_seconds")
        },
    }


def read_model(root, name, item):
    folder = root / "coverage" / name
    path = folder / "last.pt"
    if (
        tr.digest(path) != item["file"]
        or tr.digest(folder / "history.json") != item["record"]
    ):
        raise ValueError("changed candidate")
    model = tr.Process("H", item["seed"])
    model.load_state_dict(
        torch.load(path, map_location="cpu", weights_only=True), strict=True
    )
    if tr.stamp(model) != item["state"]:
        raise ArithmeticError("weight mismatch")
    return model.eval()


def run(repo, root, lock_path):
    _, parent, const, train, meta, law = frozen_context(repo, root)
    data = batch(train, const, "A")
    base = root / "coverage"
    entries = {}
    signature = code()
    keys = list(flow.MODES)
    for i, seed in enumerate(tr.SEEDS):
        for arm in keys[i:] + keys[:i]:
            name = str(seed) + arm
            folder = base / name
            folder.mkdir(mode=0o700, parents=True)
            m = state(parent, seed, root)
            original = tr.stamp(m)
            start = time.perf_counter()
            history = fit(m, arm, law, data)
            elapsed = time.perf_counter() - start
            summary = summarize(history)
            if (
                abs(summary["first"]["hard"] - parent["rules"][f"{seed}AHE"]["soft"][0])
                > 1e-13
                or summary["active"] != [tr.MORE * len(law.z)] * 5
                or code() != signature
            ):
                raise ArithmeticError("invalid study or trajectory")
            (folder / "history.json").write_text(tr.dumps(history))
            item = {
                "seed": seed,
                "arm": arm,
                "parent": original,
                "training": summary,
                "seconds": elapsed,
                "record": tr.digest(folder / "history.json"),
                **tr.save(m, folder, "last"),
            }
            restored = read_model(root, name, item)
            q, pred = evaluate(train, restored, const, "A")
            item.update(
                plans=ae.fit(law, q),
                grades=hashlib.sha256(q.tobytes() + pred.tobytes()).hexdigest(),
            )
            np.savez(folder / "train.npz", grades=q, sentences=pred)
            (folder / "item.json").write_text(tr.dumps(item))
            entries[name] = item
            print(
                name,
                elapsed,
                summary["min_scaled"],
                item["plans"]["flex"]["J"],
                item["plans"]["flex"]["J"] - item["plans"]["now"]["J"],
                flush=True,
            )
    if len(entries) != 12:
        raise ArithmeticError("all fits needed")
    record = {
        "code": signature,
        "parent": tr.digest(PARENT),
        "roster": meta,
        "models": entries,
        "updates": len(entries) * tr.MORE,
    }
    with lock_path.open("x") as fp:
        fp.write(tr.dumps(record))
    print(lock_path, tr.digest(lock_path))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "root", "lock_path"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(a.repo, a.root, a.lock_path)
