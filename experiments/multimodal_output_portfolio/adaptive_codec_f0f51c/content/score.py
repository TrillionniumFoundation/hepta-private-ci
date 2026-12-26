"""Score real quantized predictions and choose within-model static comparisons."""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from media import load, roster, scores

from joint import FEES, T, alternatives, continuous, decide, expected_score
from learn import ARMS, SEEDS, STEPS, restore, sha
from panel import GROUPS, design, normalize, paired, render, training_terms, visible


def ce(r):
    return float(-np.log(np.exp(-4 * r).mean()) / 4)


def quality(q):
    return q.sum(-1) / 8 + q.min(-1) / 2


def terminal(q):
    # Explicit construction so no floating interpolation can change a tie.
    v = np.repeat(q[:, 0, None], 11, axis=1)
    for grant in (1, 2):
        for j in range(4):
            v[:, 2 + (grant - 1) * 5 + j, j] = q[:, grant, j]
    return v


def scoring_target(data):
    # The speech metric reads slots 16..20 on the supplied grid.
    return {
        "script": data["script"],
        "frames": data["frames"][:, 4:],
        "wav": data["wav"][:, 4:],
    }


def features_from_fit(raw, panel):
    with np.load(panel, allow_pickle=False) as prec:
        x = normalize(design(raw), prec["mean"], prec["sd"])
    return paired(x, raw["script"])


def body_inputs(raw, panel):
    real = features_from_fit(raw, panel)
    terms = {
        k: torch.as_tensor(np.concatenate((v, v)), dtype=T)
        for k, v in training_terms(raw).items()
    }
    terms["x"] = torch.as_tensor(real, dtype=T)
    return terms


def predictions(model, x):
    a = []
    b = []
    content = [[], [], []]
    for piece in x.split(96):
        root, child, out = model(piece)
        a.append(root)
        b.append(child)
        for dest, y in zip(content, out, strict=True):
            dest.append(y)
    return torch.cat(a), torch.cat(b), tuple(torch.cat(y) for y in content)


def render_rows(raw, obs, grant, pred):
    n = len(raw["script"])
    rows = []
    for k in (0, 1):
        index = slice(n * k, n * (k + 1))
        rows.append(
            render(
                visible(raw, grant),
                grant,
                obs[index, grant, -1].numpy(),
                *(t[index, grant].numpy() for t in pred),
            )
        )
    return rows


def forms(raw, batch, content):
    target = scoring_target(raw)
    return np.stack(
        [
            np.concatenate(
                [scores(y, target) for y in render_rows(raw, batch["x"], i, content)]
            )
            for i in range(3)
        ],
        axis=1,
    )


def get_models(root):
    fits = root / "content_fits"
    sha_train = sha(root / "content_panel.npz")
    for arm in ARMS:
        for seed in SEEDS:
            key = f"{arm}-{seed}"
            record = json.loads((fits / (key + ".json")).read_bytes())
            if (record["arm"], record["seed"], record["steps"], record["panel"]) != (
                arm,
                seed,
                STEPS,
                sha_train,
            ):
                raise ValueError("unexpected fitting manifest")
            model = restore(fits / (key + ".pt"), arm, seed, record["weight"])
            yield record, model


def record_values(v, routes):
    y = v[np.arange(len(v)), routes]
    cost = np.asarray(FEES)[routes]
    reward = quality(y) - cost
    return {
        "ce": ce(reward),
        "gross": float(quality(y).mean()),
        "fees": float(cost.mean()),
        "means": y.mean(0).tolist(),
        "counts": np.bincount(routes, minlength=11).tolist(),
    }


@torch.no_grad()
def evaluate(raw, batch, model, static=None):
    begin = time.perf_counter()
    r, c, pred = predictions(model, batch["x"])
    continuous_q, _ = continuous(pred, batch)
    generated = forms(raw, batch, pred)
    v = terminal(generated)
    if not np.isfinite(v).all() or v.min() < 0 or v.max() > 1:
        raise ValueError("bad realized score")
    rewards = quality(v) - np.asarray(FEES)
    fixed_ce = -np.log(np.exp(-4 * rewards).mean(0)) / 4
    if static is None:
        static = int(fixed_ce.argmax())
    if type(static) is not int or static not in range(11):
        raise ValueError("invalid fixed path")
    n = len(r)
    choice = decide(r, c).numpy() if model.kind != "supervised" else np.full(n, static)
    idx = np.arange(n)
    hard = record_values(v, choice)
    before = continuous_q.clone()
    before[:, :, 0] = torch.as_tensor(generated[:, :, 0], dtype=T)
    ideal = terminal(before.numpy())[idx, choice]
    np.testing.assert_allclose(
        v, alternatives(torch.as_tensor(generated, dtype=T)).numpy(), atol=2e-16, rtol=0
    )
    diff = np.abs(ideal - v[idx, choice])
    return {
        "fixed_route": static,
        "all_fixed_ce": fixed_ce.tolist(),
        "fixed": record_values(v, np.full(n, static)),
        "base": record_values(v, np.zeros(n, dtype=int)),
        "chosen": hard,
        "soft_training_approx": float(expected_score(r, c, continuous_q))
        if model.kind != "supervised"
        else None,
        "before_quantization_hard_ce": ce(quality(ideal) - np.asarray(FEES)[choice]),
        "conversion_mae": diff.mean(0).tolist(),
        "conversion_max": diff.max(0).tolist(),
        "clairvoyant_ce": ce(rewards.max(1)),
        "inference_all_branches_s": time.perf_counter() - begin,
    }


def combine(rows):
    out = {}
    for arm in ARMS:
        group = [rows[f"{arm}-{seed}"] for seed in SEEDS]
        stats = {}
        for role in ("base", "fixed", "chosen"):
            block = [x[role] for x in group]
            stats[role] = {
                "ce": ce(np.asarray([y["ce"] for y in block])),
                "fees": float(np.mean([y["fees"] for y in block])),
                "means": np.mean([y["means"] for y in block], axis=0).tolist(),
                "counts": np.sum([y["counts"] for y in block], axis=0).tolist(),
            }
        stats["gain_vs_own_fixed"] = stats["chosen"]["ce"] - stats["fixed"]["ce"]
        stats["gain_vs_own_base"] = stats["chosen"]["ce"] - stats["base"]["ce"]
        stats["oracle_ce"] = ce(np.asarray([x["clairvoyant_ce"] for x in group]))
        out[arm] = stats
    return out


def score(root):
    torch.set_num_threads(1)
    bank = root / "rav"
    path = root / "content_panel.npz"
    coverage = roster(bank, range(1, 25))
    results = {"development_only": True, "coverage": coverage, "fits": {}}
    for stage in ("validation", "diagnostic"):
        raw = load(bank, GROUPS[stage])
        batch = body_inputs(raw, path)
        rows = {}
        for rec, model in get_models(root):
            key = rec["arm"] + "-" + str(rec["seed"])
            if stage == "validation":
                results["fits"][key] = rec
                route = None
            else:
                if rec != results["fits"][key]:
                    raise ValueError("changed model")
                route = results["validation"][key]["fixed_route"]
            row = evaluate(raw, batch, model, route)
            print(stage, key, row["chosen"]["ce"], row["fixed"]["ce"], flush=True)
            rows[key] = row
        results[stage] = rows
        results[stage + "_summary"] = combine(rows)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("result exists")
    report = score(args.work)
    with args.output.open("x") as f:
        print(json.dumps(report, indent=2, allow_nan=False), file=f)
