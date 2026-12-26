"""Condition on true radii only after establishing the prefix bounds and all predictions."""

import argparse
import hashlib
import json
from pathlib import Path

import compare_memory as base
import media
import numpy as np
import packet
import recursive_value as rv
import state_mux as mux
import test_corpus as ext
import torch
import training_ieo as tr
from blend_rule import sample_weights
from build_inputs import labels
from quantize_ieo import render, target
from train_coverage import frozen_context
from train_rate import open_tables

import cap
from calibrate import FILE, HERE, baseline, realized

REFERENCE = HERE.parent / "mux_v1.json"


def transform(x):
    return -np.expm1(-4 * x) / 4


def gain(incumbent, increase):
    return np.exp(-4 * incumbent) * transform(increase)


def welfare(law, p, u):
    if (u < 0).any() or (u > 0.25).any():
        raise ValueError("terminal domain")
    idx = 4 * law.b + law.z
    m = np.bincount(idx, weights=p, minlength=16).reshape(4, 4)
    total = np.bincount(idx, weights=p * u, minlength=16).reshape(4, 4)
    q = total / np.where(m == 0, 1, m)
    counts = m.sum(1)
    inner = (m * q * (1 - q)).sum(1) / np.where(counts == 0, 1, counts)
    return float(counts @ (inner * (1 - inner)))


def advantage(i, v, headroom=1.0):
    delta = (i + v) / 8 + np.minimum(headroom, np.maximum(i, v)) / 2
    return delta.max(1)


def prebound(moments, d):
    i, v = moments
    upper_i = cap.bounds(i, d)[1]
    upper_v = cap.bounds(v, d)[1]

    def worst(values):
        a2, l2, k, _ = values
        dist = np.sqrt(np.maximum(a2[:, 0] + l2[:, 0] + 2 * k[:, 0], 0.0))
        return cap.A / (cap.A + np.minimum(dist + d, 255) ** 2)

    min_reward = (worst(i) + worst(v)) / 8
    return gain(min_reward, advantage(upper_i, upper_v))


def observation(moments, allq, chosen, radii):
    interval = [cap.bounds(g, d) for g, d in zip(moments, radii, strict=True)]
    width = max(float((h - l).max()) for l, h, _ in interval)
    di, dv = interval
    for j, (_, hi, _) in zip((1, 3), interval, strict=True):
        if (allq[:, :, j] - chosen[:, None, j] > hi + 2e-10).any():
            raise ArithmeticError("directional improvement")
    r = mux.gross(chosen)
    budget = (chosen[:, (0, 2)].min(1) - chosen.min(1))[:, None]
    coarse = advantage(di[2], dv[2])
    geometric = advantage(di[1], dv[1])
    refined = advantage(di[1], dv[1], budget)
    perfect = mux.gross(allq).max(1)
    if (perfect - r > refined + 2e-10).any():
        raise ArithmeticError("weakest quality")
    return np.column_stack(
        (
            transform(r),
            transform(perfect),
            gain(r, coarse),
            gain(r, geometric),
            gain(r, refined),
        )
    ), width


@torch.inference_mode()
def assess(model, design, const, plans, raw, candidates, law, limit):
    codes, which = candidates
    n = len(which)
    bound = np.empty((2 * n, 6))
    covered = np.empty(2 * n, dtype=bool)
    y = labels(raw)
    width = 0.0
    digest = hashlib.sha256()
    for start in range(0, 2 * n, 96):
        pos = np.arange(start, min(2 * n, start + 96))
        idx = pos % n
        selection = which[idx]
        b = packet.start(model, design[pos])
        wire = mux.write(b, selection, codes[idx, selection])
        digest.update(b"".join(wire))
        restored, image, _ = mux.read(plans, wire)
        pred = packet.heads(model, restored)
        chosen = render(pred, const.template, image)
        out = []
        for j in range(4):
            alternate = mux.images(
                plans, np.full(len(pos), j, dtype="u1"), codes[idx, j]
            )
            out.append(render(pred, const.template, alternate))
        anchor = raw["frames"][idx, 11]
        moments = (
            cap.moments(anchor, chosen.image, np.stack([v.image for v in out], 1)),
            cap.moments(
                np.repeat(anchor[:, None], 4, axis=1),
                chosen.video,
                np.stack([v.video for v in out], 1),
            ),
        )
        bound[pos, 5] = prebound(moments, limit[idx])
        truth = target(raw, idx, y[pos])
        d0, dv = realized(truth["frames"])
        covered[pos] = np.maximum(d0, dv) <= limit[idx]
        qualities = np.stack([media.scores(v, truth) for v in out], 1)
        q = qualities[np.arange(len(pos)), selection]
        records, span = observation(moments, qualities, q, (d0, dv))
        bound[pos, :5] = records
        width = max(width, span)
    p = sample_weights(law.actor)
    u, oracle, old, geo, tight, prior = bound.T
    if (
        not np.isfinite(bound).all()
        or (oracle - u > tight + 2e-10).any()
        or (oracle - u > prior + 2e-10)[covered].any()
    ):
        raise ArithmeticError("envelope failure")
    base_value = welfare(law, p, u)
    possible = welfare(law, p, oracle) - base_value
    tightened = welfare(law, p, np.minimum(transform(1.0), u + tight)) - base_value
    restored_limit = np.where(covered, prior, transform(1.0))
    if (
        not -1e-14 <= possible <= tightened + 2e-10
        or possible > p @ restored_limit + 2e-10
    ):
        raise ArithmeticError("aggregate interval")
    return {
        "wire": digest.hexdigest(),
        "max_width": width,
        "value": base_value,
        "oracle_gain": possible,
        "basic": float(p @ old),
        "cap": float(p @ geo),
        "headroom": float(p @ tight),
        "nested": tightened,
        "prefix_conditional": float(p @ prior),
        "prefix_repaired": float(p @ restored_limit),
        "actual_zero": float(p @ (oracle == u)),
        "cap_zero": float(p @ (tight == 0)),
        "prefix_zero": float(p @ (prior == 0)),
        "covered": int(covered.sum()),
        "covered_actors": int(
            sum(covered[law.actor == s].all() for s in np.unique(law.actor))
        ),
        "weighted_coverage": float(p @ covered),
    }


def run(repo, root, rav, books):
    radius = json.loads(FILE.read_text())
    for k, digest in radius["sources"].items():
        if tr.digest(HERE / k) != digest:
            raise ValueError("changed calibration")
    index, parent, const, *_ = frozen_context(repo, root)
    _, plans = open_tables(books)
    old = json.loads(REFERENCE.read_text())
    results = {}
    for name, raw, n in base.sources(root, index, rav):
        ref = old["panels"][name]
        design = ext.design(raw, const)
        codes, _, which = mux.encode_images(plans, raw["frames"][:, 11])
        limit = np.minimum(255, radius["factor"] * baseline(raw["frames"][:, 8:12]))
        law = rv.history(raw, parent["cut"])
        panel = {}
        for seed in tr.SEEDS:
            model = base.check_parent(root, parent, str(seed) + "AHE")
            row = assess(model, design, const, plans, raw, (codes, which), law, limit)
            tag = str(seed)
            test = ref["diagnostic"][tag]
            check = (
                row["wire"] == ref["wire"][tag + "mux"]
                and abs(row["value"] - ref["metrics"][tag + "mux"]["J"]) < 1e-13
                and abs(row["basic"] - test["certificate"]) < 1e-13
                and abs(row["oracle_gain"] - test["gap"]) < 1e-13
            )
            if not check:
                raise ArithmeticError("mismatch with published baseline")
            panel[tag] = row
            print(name, seed, row["nested"], row["covered_actors"], flush=True)
        results[name] = {
            "actors": n,
            "requests": len(design),
            "all": panel,
            "mean": {
                k: float(np.mean([v[k] for v in panel.values()]))
                for k in row
                if k != "wire"
            },
        }
    return {
        "implementation": tr.digest(Path(__file__)),
        "calibration": tr.digest(FILE),
        "comparison": tr.digest(REFERENCE),
        "panels": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("repo", "root", "rav", "books"):
        parser.add_argument(k, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    report = run(args.repo, args.root, args.rav, args.books)
    with (HERE / "results_v1.json").open("x") as f:
        print(json.dumps(report, allow_nan=False, indent=2, sort_keys=True), file=f)
