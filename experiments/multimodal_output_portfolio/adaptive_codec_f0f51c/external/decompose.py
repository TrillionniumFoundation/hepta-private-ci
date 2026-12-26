"""Post-study attribution at fixed prices. Do not tune a policy on these splits."""

import argparse
import json
import os
from pathlib import Path

import backward
import learn
import numpy as np
import torch
from portfolio import IV, MASK, SEEDS, at, columns, read, select

import confirm
import fit
import freeze
import segments
from evidence import ce, cluster

CAP = 6
NAMES = (
    "initial",
    "IV",
    "CC",
    "CF",
    "FC",
    "FF",
    "prior_IV",
    "first_fixed_oracle",
    "IV_or_initial_oracle",
    "full_oracle",
)


def switch(law, x, grant, observe):
    """Choose the terminal package after an imposed first decision."""
    out = np.zeros(len(grant), dtype=int)
    for g in (1, 2):
        use = np.flatnonzero(grant == g)
        if not len(use):
            continue
        root = x[use, 0]
        if observe:

            def buy(which, take=use, h=3 - g):
                return x[take[which], h]

            out[use] = backward.tail(law.one[g], law.two, root, g, x[use, g], buy, CAP)
        else:
            out[use] = select(law.start(root), columns(CAP, g))
    if (
        not np.isin(grant, [0, 1, 2]).all()
        or not np.isin(out, columns(CAP)).all()
        or not ((MASK[out] & grant) == grant).all()
    ):
        raise ValueError("inadmissible purchase")
    return out


def pieces(law, data, m):
    z = data.x
    cc = law.plan(z[:, 0], CAP, False)
    ff, first = law.execute(z, CAP)
    c = MASK[cc]
    # Both grants leave no money to revise. The original root never chose this
    # dominated path in either study. Refuse to quietly change a root that did.
    if (c == 3).any():
        raise ValueError("commitment chose a double grant")
    np.testing.assert_array_equal(switch(law, z, c, False), cc)
    np.testing.assert_array_equal(switch(law, z, first, True), ff)
    cf = switch(law, z, c, True)
    fc = switch(law, z, first, False)
    prior = np.where(first == 2, IV, fc)
    feasible = columns(CAP)
    best = np.where(
        MASK[feasible][None, :] & first[:, None] == first[:, None],
        m[:, feasible],
        np.inf,
    ).min(1)
    best = np.where(first == 0, m[:, 0], best)
    matrix = np.column_stack(
        (
            m[:, 0],
            m[:, IV],
            at(m, cc),
            at(m, cf),
            at(m, fc),
            at(m, ff),
            at(m, prior),
            best,
            np.minimum(m[:, IV], m[:, 0]),
            m[:, feasible].min(1),
        )
    )
    if not (
        (best <= matrix[:, 5]) & (best <= matrix[:, 4]) & (matrix[:, -1] <= best)
    ).all():
        raise ArithmeticError("inconsistent ceilings")
    routes = np.column_stack((c, first, cc, cf, fc, ff, prior))
    return matrix, routes, data.group


def components(v):
    initial, iv, cc, cf, fc, ff, prior, ceil, unseen, full = np.moveaxis(v, -1, 0)
    purchase = ((fc - cc) + (ff - cf)) / 2
    allocation = ((cf - cc) + (ff - fc)) / 2
    np.testing.assert_allclose(purchase + allocation, ff - cc, rtol=0, atol=1e-15)
    return {
        "total": ff - cc,
        "purchase": purchase,
        "allocation": allocation,
        "tail_feedback_first": ff - fc,
        "tail_commit_first": cf - cc,
        "feedback_vs_prior_IV": ff - prior,
        "prior_IV_vs_initial": prior - initial,
        "prior_IV_vs_IV": prior - iv,
        "fixed_purchase_oracle_room": ceil - ff,
        "root_timing_oracle_room_over_static": unseen - np.maximum(initial, iv),
        "all_oracle_room": full - ff,
    }


def summary(items, original):
    y, decisions, actors = (np.concatenate(parts) for parts in zip(*items, strict=True))
    means = cluster(y, actors)
    v = ce(means)
    np.testing.assert_allclose(v[[0, 1, 2, 5]], original, rtol=0, atol=1e-14)
    draws = np.random.default_rng(3141592).integers(
        0, len(means), size=(32768, len(means))
    )
    samples = np.vstack(
        [ce(means[index].transpose(1, 0, 2)) for index in np.array_split(draws, 16)]
    )
    intervals = components(samples)
    c, f, cc, cf, fc, ff, prior = decisions.T
    return {
        "rows": len(y),
        "people": len(means),
        "ce": dict(zip(NAMES, v.tolist(), strict=True)),
        "effects": {
            k: [float(val), *np.quantile(intervals[k], [0.025, 0.975]).tolist()]
            for k, val in components(v).items()
        },
        "different": {
            "first": int((c != f).sum()),
            "end": int((cc != ff).sum()),
            "same_first_different_end": int(((c == f) & (cc != ff)).sum()),
            "after_c": int((cf != cc).sum()),
            "after_f": int((ff != fc).sum()),
            "versus_prior": int((prior != ff).sum()),
        },
    }


def crema(study):
    seal = json.loads(Path("lock_v1.json").read_text())
    freeze.verify(study, seal)
    verified = json.loads(Path("final_v1.json").read_text())
    old = verified["models"]["supervised"]
    raw, screen = segments.load(study / "bins", "final")
    if freeze.canonical(screen) != freeze.canonical(verified["screen"]):
        raise ValueError("unbound data")
    x = freeze.presentation(raw, study)
    parts = []
    for seed in SEEDS:
        key = f"supervised-{seed}"
        _, model = fit.recover(study, "supervised", seed)
        law = freeze.restore_law(study, key, seal["controller"][key])
        data, m, q = freeze.infer(raw, x, model)
        choices, first = confirm.choose(law, data.x, old["static"])
        if confirm.digest(choices, first, q) != old["seed"][str(seed)]["trace"]:
            raise ValueError("stale decisions")
        parts.append(pieces(law, data, m))
    return summary(
        parts, [old["ce"][k] for k in ("initial", "fixed_iv", "commit", "feedback")]
    )


def rav(folder):
    ref = json.loads(Path("../content/score_v1.json").read_text())
    expected = json.loads(Path("../content/shared/portfolio_v1.json").read_text())[
        "diagnostic"
    ]["supervised"]["6"]
    items = []
    for seed in SEEDS:
        key = f"supervised-{seed}"
        tr, _, _ = read(folder, "train", key, ref)
        test, m, _ = read(folder, "diagnostic", key, ref)
        items.append(pieces(backward.learn(tr), test, m))
    return summary(
        items, [expected[k]["ce"] for k in ("initial", "iv", "commit", "feedback")]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("study", "bank", "output"):
        parser.add_argument(arg, type=Path)
    a = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    result = {
        "external": learn.sha(Path("final_v1.json")),
        "development": learn.sha(Path("../content/shared/portfolio_v1.json")),
        "crema": crema(a.study),
        "rav": rav(a.bank),
    }
    freeze.write(a.output, result)
