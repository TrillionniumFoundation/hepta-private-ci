"""Freeze, then score the historical cross-teacher trial. No action authority."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from sklearn.neural_network import MLPClassifier

from moments import contract, fit, matrix, quantize, score, solve
from prefix import ACTIONS, DOMAINS, encoded, root, rows, split

ROLES = ("parent", "reference", "candidate")
COSTS = ("training_cpu_ns", "evaluation_cpu_ns", "serving_p95_ns", "transferred_bytes",
         "resident_bytes", "retained_byte_seconds")


def training(archive, domain):
    tasks, gpt = rows(archive, domain, "gpt", True)
    other, claude = rows(archive, domain, "claude", True)
    if other != tasks:
        raise ValueError("inconsistent tasks")
    return tasks, gpt, claude


def prepare(archive, build, cache):
    weights, summary = {}, {}
    exposure = []
    for d in DOMAINS:
        tasks, gpt, claude = training(archive, d)
        exposure += split(tasks)[0]  # Conservatively charge even unsuccessful tasks.
        both = gpt + claude
        arms = {"parent": gpt, "reference": both,
                "after_user": [s for s in both if not s.x[0]],
                "after_tool": [s for s in both if s.x[0]]}
        summary[d] = dict(training_tasks=len(split(tasks)[0]), gpt=len(gpt), claude=len(claude),
                          parallel_reductions=sum(s.parallel for s in both), heads={})
        weights[d] = {}
        for arm, data in arms.items():
            w, audit = fit(build / "head_contract_merge", d, data)
            _, digest = score(build / "replay", d, w, data[:1])
            weights[d][arm] = w
            summary[d]["heads"][arm] = dict(audit, head=digest)
    routes = {"parent": ["parent"], "reference": ["reference"],
              "candidate": ["after_user", "after_tool"]}
    models = {role: root({"readout": "hepta-cell-q24-v1", "route": keys,
                          "domains": {d: [contract(d), *[summary[d]["heads"][key]["head"]
                                                          for key in keys]] for d in DOMAINS}})
              for role, keys in routes.items()}
    freeze = dict(models=models, exposure=dict(training=sorted(exposure), calibration=[]),
                  weights=root(weights), audit=summary)
    cache.mkdir(exist_ok=True, parents=True)
    (cache / "weights.json").write_bytes(encoded(weights))
    (cache / "freeze.json").write_text(json.dumps(freeze, sort_keys=True, indent=2) + "\n")
    return root(freeze)


def controls(gpt, claude, data, domain):
    rng = np.random.default_rng(241224)
    size = min(len(gpt), len(claude)) // 2
    mix = [s for part in (claude, gpt) for s in rng.permutation(part)[:size]]
    a = len(ACTIONS[domain])
    x_eval, _ = matrix(data, a)
    predictions = {"reply": np.zeros(len(data), dtype=int)}
    for name, steps in (("claude", claude), ("mixed_equal_count", mix),
                        ("gpt_equal_count", gpt[:2*size]), ("permuted", gpt + claude)):
        x, y = matrix(steps, a)
        if name == "permuted":
            y = rng.permutation(y)
        q = quantize(solve(x.T @ x, x.T @ y))
        predictions[name] = np.argmax(x_eval @ np.array(q).T, axis=1)
    x, y = matrix(gpt + claude, a)
    nn = MLPClassifier(hidden_layer_sizes=(48,), max_iter=100, random_state=241224,
                       learning_rate_init=0.005, n_iter_no_change=10)
    nn.fit(x[:, :-1], y.argmax(1))
    predictions["mlp"] = nn.predict(x_eval[:, :-1])
    return predictions


def summarize(data, pred, target):
    result = {}
    groups = np.array([s.source for s in data])
    for label, mask in (("all", np.ones(len(data), dtype=bool)),
                        ("successful", np.array([s.success for s in data])),
                        ("tool_targets", target != 0)):
        keys = sorted(set(groups[mask]))
        grouped = [np.flatnonzero(mask & (groups == key)) for key in keys]
        acc = {name: np.array([np.mean(p[g] == target[g]) for g in grouped])
               for name, p in pred.items()}
        result[label] = dict(steps=int(mask.sum()), tasks=len(keys),
                             task_macro={k: float(v.mean()) for k, v in acc.items()},
                             comparisons={})
        for name, v in acc.items():
            if name == "candidate":
                continue
            diff = acc["candidate"] - v
            result[label]["comparisons"][name] = dict(
                delta=float(diff.mean()), wins=int((diff > 0).sum()),
                ties=int((diff == 0).sum()), losses=int((diff < 0).sum()))
    return result


def evaluate(archive, build, cache, expected):
    weights = json.loads((cache / "weights.json").read_bytes())
    freeze = json.loads((cache / "freeze.json").read_bytes())
    if root(freeze) != expected or root(weights) != freeze["weights"]:
        raise ValueError("frozen artifact mismatch")
    panel = dict(schema="hepta.cell-panel.v1", models=freeze["models"], **freeze["exposure"],
                 costs=dict.fromkeys(COSTS), groups=[])
    summary = {}
    for d, stratum in zip(DOMAINS, ("gain", "retain"), strict=True):
        tasks, gpt, claude = training(archive, d)
        other, steps = rows(archive, d, "o4", False)
        if tasks != other or set(split(tasks)[1]) != {s.source for s in steps}:
            raise ValueError("missing or altered evaluation groups")
        if not set(split(tasks)[0]) <= set(panel["training"]):
            raise ValueError("missing exposure")
        pred = {}
        for name, w in weights[d].items():
            pred[name], head = score(build / "replay", d, w, steps)
            if head != freeze["audit"][d]["heads"][name]["head"]:
                raise ValueError("native head changed")
        pred["candidate"] = np.where([s.x[0] for s in steps], pred.pop("after_tool"),
                                     pred.pop("after_user"))
        pred.update(controls(gpt, claude, steps, d))
        target = np.array([s.y for s in steps])
        summary[d] = summarize(steps, pred, target)
        summary[d]["parallel_reductions"] = sum(s.parallel for s in steps)
        for key in split(tasks)[1]:
            ids = [i for i, s in enumerate(steps) if s.source == key]
            panel["groups"].append(dict(source=key, stratum=stratum, target=target[ids].tolist(),
                                        **{k: pred[k][ids].tolist() for k in ROLES}))
    if set(panel["training"]) & {g["source"] for g in panel["groups"]}:
        raise ValueError("task overlap")
    challenge = sorted(({k: g[k] for k in ("source", "stratum", "target")}
                        for g in panel["groups"]), key=lambda g: g["source"])
    pins = dict(panel=root(panel), models=root(freeze["models"]),
                exposure=root(freeze["exposure"]), groups=root(challenge))
    (cache / "panel.json").write_bytes(encoded(panel))
    report = dict(freeze=expected, pins=pins, summary=summary)
    (cache / "transfer_results.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return pins


DENIALS = ("execution_authenticated", "independence_authenticated", "freeze_order_authenticated",
           "durable_trial_committed", "adoption_authorized", "reward_authorized",
           "consensus_work_admitted", "production_activation")


def require_replay(receipt, pins, decision):
    if (type(receipt) is not dict or receipt.get("schema") != "chain.cell-panel-replay.v1"
            or set(pins) != {"panel", "models", "groups", "exposure"}
            or receipt.get("roots") != pins or receipt.get("matched_pins") != sorted(pins)
            or decision not in ("Aborted", "NoUpdate") or receipt.get("gate_decision") != decision
            or receipt.get("replay_only") is not True
            or any(receipt.get(k) is not False for k in DENIALS)):
        raise ValueError("unexpected replay receipt")


def verify(chain, cache, pins):
    verify_script = chain / "qualification/trajectory-useful-learning/replay_cell_panel.py"
    argv = [sys.executable, str(verify_script), str(cache / "panel.json")]
    for key, value in pins.items():
        argv.extend([f"--{key}-root", value])
    result = subprocess.run(argv, capture_output=True, check=True, timeout=60)
    receipt = json.loads(result.stdout)
    require_replay(receipt, pins, "Aborted")
    if (set(receipt["missing_costs"]) != set(COSTS)
            or set(receipt["blocked"]) != {"incomplete_costs", "no_external_caps"}):
        raise ValueError("unexpected qualification scope")
    (cache / "chain_replay.json").write_bytes(result.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("build", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--evaluate", metavar="FROZEN_SHA256")
    parser.add_argument("--chain", type=Path)
    args = parser.parse_args()
    if args.evaluate:
        pins = evaluate(args.archive, args.build, args.cache, args.evaluate)
        if args.chain:
            verify(args.chain, args.cache, pins)
        print(pins)
    else:
        print(prepare(args.archive, args.build, args.cache))
