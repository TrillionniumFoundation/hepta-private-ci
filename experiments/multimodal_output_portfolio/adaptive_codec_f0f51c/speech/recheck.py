"""Preserve the sealed run and recheck ties with exact *sums* of shared moments.

The utilities and exponentials are still binary64. Reduce every terminal atom
only once. Convert binary64 values to an integer common scale before grouping
or differencing. The sign test has no tolerance and no repeated floating sum.
"""

import argparse
import json
from itertools import product
from pathlib import Path

import numpy as np
import torch
from control import T
from evaluate import COMPARATORS, inventory, load_model, read_seal, sha, sources
from media import evaluate_panel, load, roster, train_expert
from metrics import comparisons, summarize
from regression import baseline, net
from train_data import read

SCALE = 1 << 64


def units(x):
    num, den = float(x).as_integer_ratio()
    if SCALE % den or num <= 0:
        raise ValueError("moment outside scale")
    return num * (SCALE // den)


def canonical(r, paths):
    actions = np.atleast_2d(paths)
    if actions.shape[0] not in (1, 3) or actions.shape[1] != len(r):
        raise ValueError("invalid replication law")
    masks = actions.clip(max=3)
    atoms = np.exp(-4 * r)
    moments = np.array([[units(v) for v in row] for row in atoms], dtype=object)
    chosen = moments[np.arange(len(r)), masks]
    total = chosen.reshape(len(actions), 2, -1, 60).sum((0, 1, 3)) * (3 // len(actions))
    return [int(n) for n in total]


def signed(left, right):
    diff = [b - a for a, b in zip(left, right, strict=True)]
    observed = sum(diff)
    ge = sum(
        sum(x * t for x, t in zip(diff, s, strict=True)) >= observed
        for s in product((-1, 1), repeat=len(diff))
    )
    return {
        "p_sign": ge / 2 ** len(diff),
        "wins": sum(t > 0 for t in diff),
        "ties": diff.count(0),
        "losses": sum(t < 0 for t in diff),
    }


def route_effect(r, paths):
    mask = np.atleast_2d(paths).clip(max=3)
    chosen = r[np.arange(len(r)), mask]
    delta = chosen - r[:, 3]
    paid = (3 - mask) / 64
    rows = []
    for k in range(4):
        select = mask == k
        if select.any():
            rows.append(
                {
                    "terminal_mask": k,
                    "n": int(select.sum()),
                    "better": int((delta[select] > 0).sum()),
                    "worse": int((delta[select] < 0).sum()),
                    "same": int((delta[select] == 0).sum()),
                    "mean_fee_saved": float(paid[select].mean()),
                    "mean_quality_delta": float((delta - paid)[select].mean()),
                    "mean_net_delta": float(delta[select].mean()),
                }
            )
    return rows


@torch.no_grad()
def check(root, seal, raw):
    torch.set_num_threads(1)
    bank = root / "rav"
    fits = root / "fits"
    records = inventory(fits)
    identity = raw["identity"]
    if (
        seal["identity"] != identity
        or identity["source"] != sources()
        or sha(root / "train1.npz") != identity["training"]
        or {k: v["checkpoint_sha256"] for k, v in records.items()}
        != identity["weights"]
    ):
        raise ValueError("wrong frozen run")
    roster(bank, range(1, 25))
    tr = load(bank, range(1, 13))
    experts = [train_expert(tr, i) for i in range(4)]
    tx, tq = evaluate_panel(experts, load(bank, range(17, 25)))
    x, q, extra, _ = read(root / "train1.npz")
    r = net(tq)
    groups = {}
    totals = {}
    effects = {}
    errors = []
    for name in ("qvi", *COMPARATORS):
        if name == "train_static":
            paths = np.full((1, len(tx)), seal["constant"])
        elif name.endswith("_ridge"):
            rule = baseline(
                x, q, extra, 4, seal["penalties"][name], name == "feedback_ridge"
            )
            paths = rule.routes(tx)[None, :]
        else:
            actions = []
            for seed in (17, 71, 131):
                model = load_model(fits, records, name, seed)
                actions.append(
                    torch.cat(
                        [
                            model.greedy(batch)
                            for batch in torch.as_tensor(tx, dtype=T).split(96)
                        ]
                    ).numpy()
                )
            paths = np.stack(actions)
        row, _ = summarize(tq, paths, 8)
        if row["route_counts"] != raw["scores"][name]["route_counts"]:
            raise ValueError("routes differ")
        totals[name] = canonical(r, paths)
        groups[name] = np.array([v / (SCALE * 360) for v in totals[name]])
        delta = abs(float(-np.log(groups[name].mean()) / 4) - raw["scores"][name]["ce"])
        if delta > 1e-12:
            raise ValueError("point estimate changed")
        errors.append(delta)
        effects[name] = route_effect(r, paths)
    if not totals["train_static"] == totals["fixed"] == totals["root_ridge"]:
        raise ValueError("equal terminal policies must agree")
    updated = comparisons(groups, "qvi", COMPARATORS)
    changes = []
    for name, row in updated.items():
        exact = signed(totals["qvi"], totals[name])
        for k, value in exact.items():
            if row[k] != value:
                raise ValueError("exact versus canonical inference")
            old = raw["comparisons_qvi_minus"][name][k]
            if old != value:
                changes.append([name, k, old, value])
    deploy = seal["deploy"]
    pair = comparisons(groups, deploy, ["train_static"])["train_static"]
    if any(
        pair[k] != v for k, v in signed(totals[deploy], totals["train_static"]).items()
    ):
        raise ValueError("deployment check failed")
    return {
        "stage": "post_seal_arithmetic_check",
        "common_binary_scale": SCALE,
        "max_abs_ce_change": max(errors),
        "changes": changes,
        "comparisons_qvi_minus": updated,
        "supplemental_deploy_minus_static": pair,
        "observed_deltas_vs_both": effects,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("seal", type=Path)
    p.add_argument("held", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    raw = read_seal(
        args.held, "94ed6908a9b598de6e45c4c06068cf5e9b6c0c4f1d2d854ffcfdfc7b6113a86e"
    )
    result = check(args.root, read_seal(args.seal, raw["seal_sha256"]), raw)
    result["raw_sha256"] = sha(args.held)
    with args.output.open("x") as out:
        print(json.dumps(result, indent=2, allow_nan=False), file=out)
    print(result["changes"], result["max_abs_ce_change"])
