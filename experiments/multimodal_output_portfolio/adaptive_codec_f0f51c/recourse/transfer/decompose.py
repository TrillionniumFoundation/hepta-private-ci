"""Separate surrogate rendering, deployment rule selection and sample effects."""

import itertools

import numpy as np
import recursive_value as rv
import torch
from blend_rule import SEEDS
from freeze_nine import digest
from losses import actions, qualities
from nine_data import piece
from outcome import utility
from train_nine import key

HEADS = ("text", "image", "audio", "video")


def shapley(table):
    x = np.asarray(table)
    if x.shape != (16,) or not np.isfinite(x).all():
        raise ValueError("bad set function")
    credits = np.zeros(4)
    for seq in itertools.permutations(range(4)):
        m = 0
        for j in seq:
            updated = m | (1 << j)
            credits[j] += x[updated] - x[m]
            m = updated
    share = credits / 24
    if abs(share.sum() - (x[-1] - x[0])) > 1.0e-13:
        raise ArithmeticError("incomplete decomposition")
    return dict(zip(HEADS, share.tolist(), strict=True))


@torch.no_grad()
def proxy(batch, model):
    rows = []
    for i in range(0, len(batch["x"]), 256):
        part = piece(batch, slice(i, i + 256))
        q, _ = qualities(model(part["x"]), part)
        rows.append(q.numpy())
    return np.concatenate(rows)


def evaluate(law, soft, rendered, first, target, fitting):
    if (
        np.shape(soft) != np.shape(rendered)
        or np.shape(rendered) != (len(law.b), 5, 4)
        or not np.isin(rendered[:, :, 0], [0, 1]).all()
    ):
        raise ValueError("quality shape")
    values = {"fixed": [], "trained_media": []}
    if fitting:
        values["resolved"] = []
    for m in range(16):
        take = (m & (1 << np.arange(4))) != 0
        scores = np.where(take, rendered, soft)
        u = actions(torch.from_numpy(scores)).numpy()
        if m == 15:
            np.testing.assert_allclose(u, utility(rendered), rtol=0, atol=1e-15)
        table = rv.estimate(law, u, rv.TAU if fitting else 0)
        values["fixed"].append(rv.branch(table, first)[0])
        values["trained_media"].append(rv.branch(table, target)[0])
        if fitting:
            optimum = rv.solve(table)[0]
            values["resolved"].append(optimum)
            if optimum + rv.ERROR + 1e-14 < max(
                values[k][-1] for k in ("fixed", "trained_media")
            ):
                raise ArithmeticError("optimality bound")
    if (
        fitting
        and max(
            abs(values["fixed"][0] - values["resolved"][0]),
            abs(values["trained_media"][-1] - values["resolved"][-1]),
        )
        > rv.ERROR + 1.0e-14
    ):
        raise ArithmeticError("unexplained plan")
    return {
        "values": values,
        "credits": {k: shapley(tab) for k, tab in values.items()},
        "replan": values["trained_media"][-1] - values["fixed"][-1],
        "proxy": digest(soft),
        "actual": digest(rendered),
    }


def models():
    for seed in SEEDS:
        for kind in ("hepta", "direct"):
            for arm in ("E", "S"):
                yield kind, seed, arm


def reconcile(analysis, kind):
    rows = []
    for seed in SEEDS:
        pair = []
        for arm in ("E", "S"):
            block = analysis[key(kind, seed, arm)]
            train = block["train"]
            final = block["final"]
            first = train["values"]["fixed"][0]
            deployed = final["values"]["trained_media"][-1]
            attribution = {
                "training": first,
                **train["credits"]["fixed"],
                "replan": train["replan"],
                "distribution": deployed - train["values"]["trained_media"][-1],
            }
            if abs(sum(attribution.values()) - deployed) > 1e-13:
                raise ArithmeticError("inexact transfer")
            pair.append({**attribution, "final": deployed})
        rows.append({k: pair[0][k] - pair[1][k] for k in pair[0]})
    return {
        "by_seed": rows,
        "mean": {k: float(np.mean([x[k] for x in rows])) for k in rows[0]},
    }
