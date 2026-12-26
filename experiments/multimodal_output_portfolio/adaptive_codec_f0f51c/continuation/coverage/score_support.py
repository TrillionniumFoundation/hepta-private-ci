"""Paired evaluation with the original integer solver, repeated on fixed actors."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import assess_ieo as ieo
import assessment as ae
import numpy as np
import recursive_value as rv
import torch
import training_ieo as tr
from build_inputs import labels
from material_ieo import read
from quantize_ieo import evaluate

from flow import MODES
from train_coverage import HERE, PARENT, code, frozen_context, read_model

LOCK = HERE / "support_lock_v1.json"


def opened():
    lock = json.loads(LOCK.read_text())
    names = {str(s) + mode for s in tr.SEEDS for mode in MODES}
    if (
        lock["code"] != code()
        or lock["parent"] != tr.digest(PARENT)
        or set(lock["models"]) != names
        or lock["updates"] != len(names) * tr.MORE
    ):
        raise ValueError("different lock")
    return lock


def panel(root, name, stage):
    path = root / "coverage" / name / (stage + ".npz")
    with np.load(path, allow_pickle=False) as z:
        return z["grades"], z["sentences"]


def original(root, s, arm, stage):
    path = ieo.basepath(root) / ("panel-" + stage) / (str(s) + "AH" + arm + ".npz")
    with np.load(path, allow_pickle=False) as z:
        return z["grades"], z["sentences"]


def run(repo, root):
    bank, parent, const, _, meta, _ = frozen_context(repo, root)
    lock = opened()
    if lock["roster"] != json.loads(tr.dumps(meta)):
        raise ValueError("training groups")
    report = {}
    for stage in ("train", "validation", "final"):
        print(stage, flush=True)
        raw, info = read(root, bank, stage)
        old = json.loads((HERE.parent / ("eval_" + stage + "_v1.json")).read_text())
        if old["lock"] != lock["parent"] or old["meta"] != json.loads(tr.dumps(info)):
            raise ValueError("wrong baseline data")
        law = rv.history(raw, parent["cut"])
        y = labels(raw)
        n = len(np.unique(law.actor))
        w = ae.draws(n) if stage == "final" else None
        roots = {}
        results = {}
        for seed in tr.SEEDS:
            for mode in ("S", "E", *MODES):
                name = str(seed) + mode
                oldname = str(seed) + "AH" + mode
                if mode in MODES:
                    item = lock["models"][name]
                    if (
                        item["parent"] != parent["rules"][str(seed) + "AHE"]["parent"]
                        or item["arm"] != mode
                        or item["seed"] != seed
                    ):
                        raise ArithmeticError("unpaired")
                    model = read_model(root, name, item)
                    q, sent = evaluate(raw, model, const, "A")
                    if stage == "train":
                        if (
                            hashlib.sha256(q.tobytes() + sent.tobytes()).hexdigest()
                            != item["grades"]
                            or ae.fit(law, q) != item["plans"]
                        ):
                            raise ValueError("training mismatch")
                    else:
                        np.savez(
                            root / "coverage" / name / (stage + ".npz"),
                            grades=q,
                            sentences=sent,
                        )
                else:
                    item = parent["rules"][oldname]
                    q, sent = original(root, seed, mode, stage)
                record = ieo.bits(law, q, sent, y, item["plans"])
                results[oldname] = record
                if mode not in MODES and record != old["observed"][oldname]:
                    raise ArithmeticError("original did not replay")
                if w is not None:
                    basis = ae.by_actor(law, q, ae.plan_for(item["plans"], "flex"))
                    roots[name] = np.concatenate(
                        [ae.nonlinear(basis, a) for a in np.array_split(w, 8)]
                    )
                    if abs(roots[name][0] - record["flex"]["J"]) > 1e-13:
                        raise ArithmeticError("direct and grouped differ")
        report[stage] = {
            "meta": info,
            "average": ieo.summarize(results),
            "individual": {
                k: {m: r[m]["J"] for m in ae.MODES} for k, r in results.items()
            },
        }
        if w is not None:
            tests = {
                mode + "-" + other: (mode, other)
                for mode in MODES
                for other in ("E", "S")
            }
            report[stage]["comparisons"] = ieo.contrasts(roots, n, tests)
        print(
            stage,
            {k: r["flex"]["J"] for k, r in report[stage]["average"].items()},
            flush=True,
        )
    return {
        "lock": tr.digest(LOCK),
        "script": tr.digest(Path(__file__)),
        "panels": report,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo", type=Path)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = run(a.repo, a.root)
    with (HERE / "support_result_v1.json").open("x") as fp:
        fp.write(tr.dumps(data))
