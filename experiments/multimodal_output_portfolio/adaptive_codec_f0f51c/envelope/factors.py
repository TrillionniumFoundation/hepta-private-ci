"""Exact finite replacements of four content components and the action program."""

import argparse
import json
import math
import os
from pathlib import Path

import numpy as np
from blend_rule import SEEDS, sample_weights
from curves import FEE, GRID, MENU, risk
from encoder import PRICE, STATES
from market import CELL, policies, route
from select_rule import CORPORA, save, sha

from compare import read
from updates import HERE

FACTORS = ("text", "image", "audio", "video", "plan")
COUNT = len(FACTORS)
N = 1 << COUNT
COST = np.r_[0.0, FEE]
FRACTION = np.vstack(([0, 0], GRID))


def unpack(u, base):
    """Invert the strictly increasing quality score along each axis, checking all pairs."""
    moment = 1 - 4 * u
    gross = -np.log(moment) / 4 + COST
    np.testing.assert_allclose(
        gross[:, 0], base.sum(1) / 8 + base.min(1) / 2, rtol=0, atol=2e-15
    )
    quality = []
    for index in (1, 3):
        q = np.delete(base, index, axis=1)
        cap = q.min(1)[:, None]
        cols = [1 + MENU.index((k, 0) if index == 1 else (0, k)) for k in range(9)]
        residual = 8 * gross[:, cols] - q.sum(1)[:, None]
        values = np.where(residual < 5 * cap, residual / 5, residual - 4 * cap)
        if np.min(values) < -5e-13 or np.max(values) > 1 + 5e-13:
            raise ArithmeticError("impossible recovered score")
        values[:, 0] = base[:, index]
        quality.append(values.clip(0, 1))
    pair = np.stack(quality, axis=1)
    np.testing.assert_allclose(
        risk(base[:, [0, 2]], pair), moment[:, 1:], rtol=0, atol=3e-14
    )
    return base, pair


def grades(table, action):
    base, pair = table
    i, v = FRACTION[action].T
    row = np.arange(len(base))
    return np.column_stack((base[:, 0], pair[row, 0, i], base[:, 2], pair[row, 1, v]))


def shapley(value):
    if len(value) != N:
        raise ValueError("missing replacement")
    differences = np.stack(
        [
            sum(
                (value[k | 1 << j] - value[k])
                / (COUNT * math.comb(COUNT - 1, k.bit_count()))
                for k in range(N)
                if not k & (1 << j)
            )
            for j in range(COUNT)
        ]
    )
    np.testing.assert_allclose(
        differences.sum(0), value[-1] - value[0], rtol=0, atol=2e-15
    )
    return differences


def components(hist, tables, choices):
    prob = sample_weights(hist.actor)
    key = hist.b * STATES + hist.z
    mass = np.bincount(key, weights=prob, minlength=CELL)
    scores = []
    for action, width in choices:
        before, after = (grades(t, action) for t in tables)
        for mask in range(16):
            q = np.where((mask & (1 << np.arange(4))) > 0, after, before)
            net = q.sum(1) / 8 + q.min(1) / 2 - COST[action]
            u = -np.expm1(-4 * net) / 4
            s = np.bincount(key, weights=prob * u, minlength=CELL)
            term = np.divide(s * s, mass, out=np.zeros_like(s), where=mass > 0)
            scores.append(float((s - term).sum() - PRICE * (prob @ width)))
    return np.asarray(scores)


def run(dest, name, path):
    ref = json.loads(path.read_bytes())
    if ref["corpus"] != name:
        raise ValueError("wrong reference")
    out = {}
    for stage in ("train", "final"):
        rows = []
        common = None
        for seed in SEEDS:
            tables = []
            choices = []
            expected = []
            for arm in ("S", "E"):
                key = f"{name}-{seed}-{arm}"
                _, h, u, digest = read(dest, key, stage)
                item = ref["runs"][key]
                if item["panels"][int(stage == "final")] != digest:
                    raise ValueError("wrong bank")
                if common is None:
                    common = h
                for field in ("actor", "b", "z"):
                    np.testing.assert_array_equal(
                        getattr(h, field), getattr(common, field)
                    )
                with np.load(dest / f"{key}-{stage}.npz", allow_pickle=False) as bank:
                    tables.append(unpack(u, bank["grades"]))
                choices.append(route(policies(item["plan"]), h.panel(u)))
                expected.append(item["scores"]["deployed"]["J"])
            values = components(common, tables, choices)
            if stage == "final":
                np.testing.assert_allclose(
                    values[[0, -1]], expected, rtol=0, atol=1e-14
                )
            effect = shapley(values)
            matched = np.all(np.asarray(choices[0]) == np.asarray(choices[1]))
            if matched and effect[-1] != 0:
                raise ValueError("same program received credit")
            rows.append(
                {
                    "seed": seed,
                    "matched_actions": bool(matched),
                    "S": float(values[0]),
                    "E": float(values[-1]),
                    "change": float(values[-1] - values[0]),
                    "contributions": dict(zip(FACTORS, effect.tolist(), strict=True)),
                }
            )
        means = {
            k: float(np.mean([r["contributions"][k] for r in rows])) for k in FACTORS
        }
        out[stage] = {"runs": rows, "mean": means, "sum": sum(means.values())}
        print(name, stage, means, out[stage]["sum"], flush=True)
    return {"study": sha(path), "code": sha(HERE / "factors.py"), **out}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    p.add_argument("name", choices=CORPORA)
    p.add_argument("path", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    os.umask(0o077)
    save(a.out, run(a.dest, a.name, a.path))
