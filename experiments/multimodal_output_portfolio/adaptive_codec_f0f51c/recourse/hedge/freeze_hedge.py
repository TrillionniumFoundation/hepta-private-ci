"""Fit and certify shared-credit portfolios on measured training outcomes only."""

import argparse
import json
import os
from pathlib import Path

import freeze_guard as fg
import numpy as np
import scipy
import score_guard as sg
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest
from outcome import utility
from recursive_value import estimate, history
from screen import load
from select_rule import sha

from allocate import optimize
from certified import Auditor
from market_joint import ARMS, TASKS, Book, decode

HERE = Path(__file__).resolve().parent
KINDS = ("hepta", "direct")


def code():
    return {
        n: sha(HERE / n)
        for n in (
            "freeze_hedge.py",
            "market_joint.py",
            "allocate.py",
            "certified.py",
            "test_joint.py",
            "METHOD_ZH.md",
            "PLAN_ZH.md",
            "BENCHMARK_ZH.md",
            "../mixture/exact.py",
            "../reserve/score_guard.py",
            "score_hedge.py",
            "test_score_hedge.py",
        )
    }


def compact(path, data):
    with path.open("x") as file:
        print(
            json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")),
            file=file,
        )


def bind(study, repo, dest, primary, folder, new):
    lock = json.loads(new.read_bytes())
    index, stats, cut, used, main = sg.check(study, repo, dest, primary, folder, lock)
    raw, meta = load(study, "train", index)
    if canonical(meta) != canonical(main["integrity"]["train"]):
        raise ValueError("data")
    law = history(raw, cut)
    checks = {n: v["grades"] for l in (lock, main) for n, v in l["rules"].items()}
    return law, checks, (index, stats, cut, used, main)


def panel(dest, folder, stage, label, checks):
    base = dest if label.split("-")[-1] in ("S", "E") else folder
    g = fg.load_panel(base / (stage + "-grades") / (label + ".npy"))
    if digest(g) != checks[label]:
        raise ValueError("unbound outcomes")
    return g


def assemble(dest, folder, checks, law, model):
    tables = {}
    ids = {}
    for arm in ARMS:
        label = model + "-" + arm
        g = panel(dest, folder, "training", label, checks)
        tables[arm] = estimate(law, utility(g))
        ids[arm] = checks[label]
    m = tables["S"].mass
    if any(not np.array_equal(t.mass, m) for t in tables.values()):
        raise ArithmeticError("mismatched risk cells")
    q = {arm: t.q for arm, t in tables.items()}
    return Book(m, q), {
        "mass": digest(m),
        "utilities": {k: digest(x) for k, x in q.items()},
        "grades": ids,
        "distinct_grades": len(set(ids.values())),
    }


def certify(book, entry, task):
    if entry["task"] != task:
        raise ValueError("arm")
    result = Auditor(book).assess(entry)
    policy = decode(entry["lottery"], task)
    np.testing.assert_allclose(
        book.value(policy) - book.base, result["coefficients"], rtol=0, atol=3e-14
    )
    if abs(book.credit(policy) - result["credit"]) > 2e-14:
        raise ArithmeticError("credit")
    return result


def verify(dest, folder, checks, law, lock, primary, new):
    if (
        lock["code"] != code()
        or lock["primary"] != sha(primary)
        or lock["guard"] != sha(new)
    ):
        raise ValueError("wrong protocol")
    for kind in KINDS:
        for seed in SEEDS:
            model = f"{kind}-{seed}"
            book, info = assemble(dest, folder, checks, law, model)
            item = lock["models"][model]
            if item["inputs"] != info or set(item["plans"]) != set(TASKS):
                raise ValueError("incomplete grids")
            for task, plan in item["plans"].items():
                cert = certify(book, plan, task)
                if plan["certificate"] != cert:
                    raise ValueError("uncertified")


def run(repo, study, dest, primary, folder, new):
    result = {
        "primary": sha(primary),
        "guard": sha(new),
        "code": code(),
        "models": {},
        "scipy": scipy.__version__,
    }
    law, checks, _ = bind(study, repo, dest, primary, folder, new)
    for kind in KINDS:
        for seed in SEEDS:
            model = f"{kind}-{seed}"
            book, info = assemble(dest, folder, checks, law, model)
            plans = {}
            for task in TASKS:
                row = optimize(book, task)
                row.pop("gap_path")
                cert = certify(book, row, task)
                row["certificate"] = cert
                plans[task] = row
                print(
                    model,
                    task,
                    round(cert["witness_value"] * 1e6, 5),
                    round(cert["near_worst_p"], 6),
                    round(cert["credit"], 8),
                    "{:.3g}".format(cert["gap"]),
                    row["iterations"],
                    flush=True,
                )
            for larger, smaller in (
                ("C", "S"),
                ("R", "C"),
                ("T", "R"),
                ("N", "R"),
                ("N", "SN"),
                ("T", "ST"),
            ):
                # S has the trivial zero maximin value; C also contains the reference.
                if (
                    plans[larger]["certificate"]["upper_scaled"]
                    < plans[smaller]["certificate"]["lower_scaled"]
                ):
                    raise ArithmeticError("impossible ordering")
            result["models"][model] = {"inputs": info, "plans": plans}
    verify(dest, folder, checks, law, result, primary, new)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "folder", "new", "out"):
        p.add_argument(k, type=Path)
    args = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    compact(args.pop("out"), run(**args))
