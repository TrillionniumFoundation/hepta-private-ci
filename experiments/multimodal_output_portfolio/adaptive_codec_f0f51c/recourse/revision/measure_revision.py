"""Training, replay and whole-person recomputation for the revised information contract."""

import argparse
import json
import os
from pathlib import Path

import assessment as ev
import numpy as np
import torch
from blend_rule import SEEDS, sample_weights
from freeze_nine import canonical, digest, verify
from nine_data import paired
from outcome import SENTENCES, utility
from policy_tree import PRICE
from recursive_value import history
from score_public import aggregate
from screen import load
from select_rule import sha
from study import generate
from train_nine import key, restore

import priced as pr

HERE = Path(__file__).resolve().parent
PAIRS = {
    "after": ("reuse", "all"),
    "after_public": ("public-reuse", "public"),
    "combined": ("choose", "all"),
    "optional": ("choose", "before"),
    "initial": ("choose", "public-reuse"),
    "no_charge": ("billing", "all"),
    "singleton": ("public", "all"),
    "before": ("before", "public"),
    "forced_both": ("both", "public-reuse"),
}


def code():
    return {
        f: sha(HERE / f)
        for f in (
            "priced.py",
            "test_priced.py",
            "measure_revision.py",
            "PLAN_ZH.md",
            "../calibration/study.py",
            "../cohort/score_public.py",
        )
    }


def verify_content(sig, logits, allowed, grades, label):
    if len(set(SENTENCES)) != 9:
        raise ValueError("ambiguous encoding")
    old, new = [pr.prior(logits[:, node], allowed)[2] for node in (0, 1)]
    eq = np.array([SENTENCES[a] == SENTENCES[b] for a, b in zip(old, new, strict=True)])
    np.testing.assert_array_equal(eq, sig.same)
    for i, v in enumerate((old, new)):
        np.testing.assert_array_equal(grades[:, i, 0], v == label)


def summary(law, grades, w, sig, rules):
    selected = {name: pr.fixed(law.b, sig, name) for name in pr.FIXED}
    selected.update({name: pr.route(law.b, sig, plan) for name, plan in rules.items()})
    stats, vectors = aggregate(law, grades, w, selected)
    p = sample_weights(law.actor)
    for method, (j, bits) in selected.items():
        change = j == 5
        old = grades[:, 0, 0]
        new = grades[:, 1, 0]
        stats[method].update(
            revise=float(p @ change),
            corrected=float(p @ (change & (new > old))),
            harmed=float(p @ (change & (new < old))),
            identical_revisions=float(p @ (change & sig.same)),
            charged_bit_cost=float(PRICE * (p @ bits)),
        )
        if not np.isclose(
            stats[method]["mean_credits"], 2 * (p @ (j > 0)) + p @ change
        ):
            raise ArithmeticError("incorrect charge")
    for x, y in (("reuse", "all"), ("public-reuse", "public"), ("billing", "all")):
        np.testing.assert_array_equal(stats[x]["quality"], stats[y]["quality"])
    # Independent reconstruction of the exact H movement due to paid reuse.
    u = utility(grades)
    score = []
    for j, bits in (selected["all"], selected["reuse"]):
        value = u[np.arange(len(j)), j]
        cells = law.b * 4 + law.z
        mass = np.bincount(cells, p, minlength=16)
        summed = np.bincount(cells, p * value, minlength=16)
        net = summed - np.divide(
            summed**2, mass, where=mass > 0, out=np.zeros_like(mass)
        )
        roots = mass.reshape(4, 4).sum(1)
        h = (
            net.reshape(4, 4).sum(1) - PRICE * np.bincount(law.b, p * bits, minlength=4)
        ) / roots
        score.append(h)
    before, after = score
    piece = after - before
    gain = roots @ ((1 - 2 * before) * piece - piece**2)
    if abs(gain - (vectors["reuse"][0] - vectors["all"][0])) > 1e-14:
        raise ArithmeticError("wrong fee effect")
    return (
        stats,
        vectors,
        {
            "same": float(p @ sig.same),
            "singleton": float(p @ ~sig.eligible),
            "root_changes": piece.tolist(),
            "charged_gain": float(gain),
        },
    )


def estimates(vectors, details, n):
    avg = {name: np.mean([r[name] for r in vectors], axis=0) for name in vectors[0]}
    means = {
        name: {
            k: np.mean([q[name][k] for q in details], axis=0).tolist()
            for k in details[0][name]
            if k != "first"
        }
        for name in avg
    }
    tests = {}
    for label, (a, b) in PAIRS.items():
        d = avg[a] - avg[b]
        tests[label] = {
            "gain": float(d[0]),
            "paired_interval": np.quantile(d[1 + n :], [0.025, 0.975]).tolist(),
            "leave_one_range": [float(d[1 : n + 1].min()), float(d[1 : n + 1].max())],
        }
    return {"means": means, "contrasts": tests}


def run(repo, study, dest, primary, reference, freeze):
    lock = json.loads(primary.read_bytes())
    initial = code()
    group, stats, cut, known = verify(study, repo, dest, lock)
    answer = {"primary": sha(primary), "code": initial, "models": {}}
    if reference is None and freeze is None:
        stage = "train"
    elif reference is not None and freeze is not None:
        policy = json.loads(freeze.read_bytes())
        score = json.loads(reference.read_bytes())
        stage = score["stage"]
        if (
            stage not in ("validation", "final")
            or policy["stage"] != "train"
            or policy["primary"] != sha(primary)
            or score["lock"] != sha(primary)
            or policy["code"] != initial
        ):
            raise ValueError("invalid split")
        answer.update(
            reference=sha(reference), frozen=sha(freeze), pairs=PAIRS, summary={}
        )
    else:
        raise ValueError("both reference and training rules needed")
    raw, meta = load(study, stage, group)
    if canonical(meta) != canonical(lock["integrity"][stage]) or (
        stage != "train" and known & set(raw["actor"])
    ):
        raise ValueError("unexpected inputs")
    x, allowed = paired(raw, stats)
    law = history(raw, cut)
    n = len(np.unique(law.actor))
    answer.update(stage=stage, people=n, requests=len(law.b))
    if stage != "train":
        w = ev.draws(n)
    for kind in ("hepta", "direct"):
        block = []
        details = []
        for seed in SEEDS:
            name = key(kind, seed, "E")
            trial = lock["rules"][name]
            if trial["plans"]["flex"]["nodes"] != [[1, False, [[5, False, []]]]] * 4:
                raise ValueError("unexpected original")
            _, model = restore(dest, kind, seed, "E")
            logits = generate(model, x)
            signal = pr.signals(logits, allowed)
            folder = "training" if stage == "train" else stage
            g = np.load(
                dest / (folder + "-grades") / (name + ".npy"), allow_pickle=False
            )
            if digest(g) != (
                trial["grades"] if stage == "train" else score["grade_digests"][name]
            ):
                raise ValueError("unknown candidate")
            verify_content(signal, logits, allowed, g, np.tile(raw["script"], 2))
            if stage == "train":
                answer["models"][name] = {
                    "rules": pr.fit(law, g, signal),
                    "logits": digest(logits),
                }
            else:
                rules = policy["models"][name]["rules"]
                results, vectors, checks = summary(law, g, w, signal, rules)
                if (
                    abs(results["all"]["J"] - score["details"][name]["flex"]["J"])
                    > 1e-14
                ):
                    raise ValueError("incorrect cost baseline")
                details.append(results)
                block.append(vectors)
                answer["models"][name] = {
                    "checks": checks,
                    "results": results,
                    "logits": digest(logits),
                }
            print(stage, name, flush=True)
        if stage != "train":
            answer["summary"][kind] = estimates(block, details, n)
    if initial != code():
        raise ValueError("protocol changed")
    return answer


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--reference", type=Path)
    p.add_argument("--freeze", type=Path)
    a = vars(p.parse_args())
    os.umask(0o077)
    torch.set_num_threads(1)
    out = a.pop("out")
    report = run(**a)
    with out.open("x") as f:
        f.write(
            json.dumps(report, sort_keys=True, allow_nan=False, separators=(",", ":"))
            + "\n"
        )
