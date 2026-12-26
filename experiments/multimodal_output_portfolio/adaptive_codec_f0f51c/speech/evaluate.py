"""Tune on four speakers, then evaluate a sealed rule on eight other speakers.

No fit is run on any validation or test recording. Only aggregate outcomes
and model/source digests are public. The evaluation roster is checked globally.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch
from control import T, payoffs
from fit import ARMS, BATCH, RATE, SEEDS, STEPS, recover
from media import evaluate_panel, load, roster, train_expert
from metrics import ce, comparisons, summarize
from regression import baseline, net
from train_data import read

from policy import pooled

COMPARATORS = (
    "train_static",
    "direct",
    "direct_plain",
    "open",
    "fixed",
    "neutral",
    "qvi_plain",
    "root_ridge",
    "feedback_ridge",
)
CANDIDATES = (
    "train_static",
    "root_ridge",
    "feedback_ridge",
    "direct",
    "direct_plain",
    "qvi",
)
PENALTIES = (4.0, 1.0, 0.25, 0.0625)
HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    paths = [
        HERE / f"{k}.py"
        for k in (
            "evaluate",
            "metrics",
            "fit",
            "media",
            "control",
            "train_data",
            "regression",
            "improve",
            "information",
            "delivery",
            "prepare",
        )
    ]
    paths += [HERE.parent / "qvi_torch.py", HERE.parent / "policy.py"]
    return {p.name: sha(p) for p in paths}


def fixed_choice(q):
    moments = np.exp(-4 * net(q)).mean(0)
    return int(moments.argmin()), ce(moments).tolist()


def inventory(folder):
    records = {}
    for arm, config in ARMS.items():
        for seed in SEEDS:
            key = f"{arm}-{seed}"
            row = json.loads((folder / (key + ".json")).read_bytes())
            if (
                row["arm"],
                row["seed"],
                row["steps"],
                row["batch"],
                row["rate"],
                tuple(row["config"]),
            ) != (arm, seed, STEPS, BATCH, RATE, config):
                raise ValueError("fit contract")
            if row["checkpoint_sha256"] != sha(folder / (key + ".pt")):
                raise ValueError("weights changed")
            records[key] = row
    return records


def load_model(folder, records, arm, seed):
    key = f"{arm}-{seed}"
    return recover(
        arm,
        seed,
        (folder / (key + ".pt")).read_bytes(),
        records[key]["checkpoint_sha256"],
    )


@torch.no_grad()
def neural(model, x, q):
    # q is used only by the evaluator, never as a policy input.
    actions = []
    laws = []
    design = torch.as_tensor(x, dtype=T)
    for piece in design.split(96):
        actions.append(model.greedy(piece))
        laws.append(model(piece))
    law = torch.cat(laws)
    reward = payoffs(torch.as_tensor(q, dtype=T))
    return torch.cat(actions).numpy(), float(pooled(law, reward, 4))


def assess(root, stage, seal=None):
    torch.set_num_threads(1)
    started = time.perf_counter()
    if stage not in ("tune", "held") or (stage == "held") != (seal is not None):
        raise ValueError("invalid evaluation phase")
    train = root / "train1.npz"
    folder = root / "fits"
    bank = root / "rav"
    records = inventory(folder)
    td = sha(train)
    if {r["train_sha256"] for r in records.values()} != {td}:
        raise ValueError("training data changed")
    identity = {
        "source": sources(),
        "training": td,
        "weights": {k: r["checkpoint_sha256"] for k, r in records.items()},
        "family": list(COMPARATORS),
        "candidates": list(CANDIDATES),
        "penalty": list(PENALTIES),
    }
    if seal is not None and (seal["stage"] != "tune" or seal["identity"] != identity):
        raise ValueError("checkpoint or source mismatch")
    x, q, extra, panel_seconds = read(train)
    constant, choice_scores = fixed_choice(q)
    if seal is not None and constant != seal["constant"]:
        raise ValueError("changed fixed baseline")
    train_data = load(bank, range(1, 13))
    experts = [train_expert(train_data, m) for m in range(4)]
    people = range(13, 17) if stage == "tune" else range(17, 25)
    coverage = roster(bank, range(1, people.stop))
    raw = load(bank, people)
    tx, tq = evaluate_panel(experts, raw)
    costs = {
        "preparation_s": time.perf_counter() - started,
        "train_panel_s": panel_seconds,
    }
    groups = {}
    reports = {}

    def add(name, routes):
        reports[name], groups[name] = summarize(tq, routes, len(people))

    for i in range(4):
        add(f"static_{i}", np.full(len(tx), i, dtype=int))
    add("train_static", np.full(len(tx), constant, dtype=int))
    add("oracle_infeasible", net(tq).argmax(1))
    penalties = {}
    validation = {}
    for dynamic, name in ((False, "root_ridge"), (True, "feedback_ridge")):
        choices = PENALTIES if seal is None else (seal["penalties"][name],)
        if not set(choices).issubset(PENALTIES):
            raise ValueError("new penalty")
        tic = time.perf_counter()
        trials = []
        for c in choices:
            rule = baseline(x, q, extra, 4, c, dynamic)
            routes = rule.routes(tx)
            row, _ = summarize(tq, routes, len(people))
            trials.append((row["ce"], c, routes))
        costs[name + "_s"] = time.perf_counter() - tic
        _, best, routes = max(trials, key=lambda z: (z[0], z[1]))
        penalties[name] = best
        validation[name] = [
            {"penalty": penalty, "ce": value} for value, penalty, _ in trials
        ]
        add(name, routes)
    for arm in ARMS:
        tic = time.perf_counter()
        scores = [
            neural(load_model(folder, records, arm, seed), tx, tq) for seed in SEEDS
        ]
        routes, soft = zip(*scores, strict=True)
        add(arm, np.asarray(routes))
        reports[arm]["soft_ce"] = float(ce(np.exp(-4 * np.asarray(soft)).mean()))
        costs[arm + "_s"] = time.perf_counter() - tic
    deploy = (
        max(CANDIDATES, key=lambda x: reports[x]["ce"])
        if seal is None
        else seal["deploy"]
    )
    if deploy not in CANDIDATES:
        raise ValueError("unknown selection")
    out = {
        "stage": stage,
        "speakers": len(people),
        "recordings": len(raw["actor"]),
        "roster_to_date": coverage,
        "identity": identity,
        "constant": constant,
        "train_static_ce": choice_scores,
        "penalties": penalties,
        "deploy": deploy,
        "scores": reports,
        "cost": costs,
    }
    if seal is None:
        out["penalty_trials"] = validation
        out["fits"] = records
    else:
        out["comparisons_qvi_minus"] = comparisons(groups, "qvi", COMPARATORS)
        out["supplemental_deploy_minus_static"] = (
            comparisons(groups, deploy, ("train_static",))["train_static"]
            if deploy != "train_static"
            else {"delta_ce": 0.0}
        )
    costs["wall_s"] = time.perf_counter() - started
    return out


def read_seal(path, expected):
    raw = path.read_bytes()
    if not expected or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("invalid tuning seal")
    return json.loads(raw)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("work", type=Path)
    a.add_argument("stage", choices=("tune", "held"))
    a.add_argument("output", type=Path)
    a.add_argument("--seal", type=Path)
    a.add_argument("--digest")
    args = a.parse_args()
    if args.output.exists():
        raise ValueError("cannot overwrite existing result")
    seal = read_seal(args.seal, args.digest) if args.seal else None
    result = assess(args.work, args.stage, seal)
    if seal:
        result["seal_sha256"] = args.digest
    with args.output.open("x") as out:
        print(json.dumps(result, indent=2, allow_nan=False), file=out)
    print(args.stage, result["deploy"], result["penalties"], sha(args.output))
    for name, row in result["scores"].items():
        print(name, round(row["ce"], 7), row["route_counts"])
