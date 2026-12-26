"""Exploratory swap of frozen generators and controllers, with whole-person pairing."""

import argparse
import json
import os
from pathlib import Path

import assessment as ev
import numpy as np
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest, verify
from recursive_value import history
from screen import load
from select_rule import save, sha
from train_nine import key

BLOCK = ("hepta", "direct")


def compare(repo, study, dest, primary, final):
    locked = json.loads(primary.read_bytes())
    grades = json.loads(final.read_bytes())
    if grades["stage"] != "final" or grades["lock"] != sha(primary):
        raise ValueError("wrong study")
    group, _stats, cut, known = verify(study, repo, dest, locked)
    raw, meta = load(study, "final", group)
    if canonical(meta) != canonical(locked["integrity"]["final"]) or known & set(
        raw["actor"]
    ):
        raise ValueError("wrong data")
    law = history(raw, cut)
    n = len(np.unique(law.actor))
    draws = ev.draws(n)
    cache = {}
    summaries = {}
    seed_level = {}

    def evaluate(kind, content, control, mode="flex"):
        label = f"{kind}-{content}-{control}-{mode}"
        if label not in summaries:
            vals = []
            for s in SEEDS:
                name = key(kind, s, content)
                policy = key(kind, s, control)
                ident = (name, policy, mode)
                if ident not in cache:
                    arr = np.load(
                        dest / "final-grades" / (name + ".npy"), allow_pickle=False
                    )
                    if digest(arr) != grades["grade_digests"][name]:
                        raise ValueError("changed table")
                    plan = ev.plan_for(locked["rules"][policy]["plans"], mode)
                    a = ev.by_actor(law, arr, plan)
                    result = np.concatenate(
                        [ev.nonlinear(a, w) for w in np.array_split(draws, 8)]
                    )
                    if (
                        content == control
                        and abs(result[0] - grades["details"][name][mode]["J"]) > 1e-14
                    ):
                        raise ArithmeticError("base value mismatch")
                    cache[ident] = result
                vals.append(cache[ident])
            seed_level[label] = [float(t[0]) for t in vals]
            summaries[label] = np.mean(vals, axis=0)
        return summaries[label]

    def desc(v):
        return {
            "gain": float(v[0]),
            "paired_interval": np.quantile(v[n + 1 :], [0.025, 0.975]).tolist(),
            "leave_one_range": [float(v[1 : n + 1].min()), float(v[1 : n + 1].max())],
        }

    pieces = {}
    totals = []
    for kind in BLOCK:
        ee = evaluate(kind, "E", "E")
        es = evaluate(kind, "E", "S")
        se = evaluate(kind, "S", "E")
        ss = evaluate(kind, "S", "S")
        content = (ee - se + es - ss) / 2
        policy = (ee - es + se - ss) / 2
        np.testing.assert_allclose(content + policy, ee - ss, rtol=0, atol=2e-16)
        pieces[kind] = {
            k: desc(v)
            for k, v in {
                "total": ee - ss,
                "content": content,
                "policy": policy,
                "interaction": ee - es - se + ss,
                "same_E_tree": ee - se,
                "same_S_tree": es - ss,
                "always_stop": evaluate(kind, "E", "E", "now")
                - evaluate(kind, "S", "S", "now"),
                "commit_both": evaluate(kind, "E", "E", "commit")
                - evaluate(kind, "S", "S", "commit"),
                "E_minus_immediate": ee - evaluate(kind, "E", "E", "now"),
                "S_minus_immediate": ss - evaluate(kind, "S", "S", "now"),
                "S_feedback": ss - evaluate(kind, "S", "S", "commit"),
                "E_minus_H": ee - evaluate(kind, "H", "H"),
                "E_minus_W": ee - evaluate(kind, "W", "W"),
            }.items()
        }
        totals.append(ee - ss)
    if (
        abs(pieces["hepta"]["total"]["gain"] - grades["contrasts"]["training"]["gain"])
        > 1e-14
    ):
        raise ArithmeticError("training mismatch")
    reference = evaluate("hepta", "E", "E")
    controls = {
        f"E_minus_{k}": desc(reference - evaluate("hepta", k, k)) for k in ("L", "C")
    }
    controls["interaction"] = desc(totals[0] - totals[1])
    controls["hepta_minus_direct_S"] = desc(
        evaluate("hepta", "S", "S") - evaluate("direct", "S", "S")
    )
    return {
        "source": sha(final),
        "primary": sha(primary),
        "code": sha(Path(__file__)),
        "seeds": list(SEEDS),
        "people": n,
        "draws": ev.DRAWS,
        "by_seed": seed_level,
        "values": {k: float(v[0]) for k, v in summaries.items()},
        "effects": pieces,
        "control": controls,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "final", "out"):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    path = a.pop("out")
    save(path, compare(**a))
