"""Small observed-group exercise using only the first eight training people."""

import argparse
import os
from pathlib import Path

import assessment
import freeze_public as fp
import numpy as np
import product as pr
import torch
from freeze_nine import digest, normal
from measure import early
from outcome import evaluate, utility
from recursive_value import history
from score_public import aggregate, dispatch
from screen import groups, load
from select_rule import save, sha
from train_nine import restore

import run_grouped as rg
from grouped import Bound


def trial(repo, study, dest, build, work):
    stats, cut, source = normal(dest)
    raw, info = load(study, "train", groups(repo))
    if info["panel_sha256"] != source:
        raise ValueError("training")
    tr = history(raw, cut)
    q = pr.threshold(raw)
    classes = pr.observed(raw, q)
    report, model = restore(dest, "hepta", 17, "E")
    scores = evaluate(raw, model, stats)
    u = utility(scores)
    base = assessment.fit(tr, scores)
    refined = fp.fit(tr, u, classes, base)
    selected = refined["loud-flex"]
    ctrl = Bound(work, "training", selected, pr.split(tr, u, classes["loud"]))
    small = early(study)
    logs, proof = rg.stream(small, model, stats, cut, q, ctrl, build)
    law = history(small, cut)
    targets = evaluate(small, model, stats)
    actions = dispatch(law, pr.observed(small, q), base, refined)
    expected, _ = aggregate(law, targets, np.ones((8, 8)) / 8, actions)
    verified = rg.check(law, actions[rg.METHOD], expected[rg.METHOD], targets, logs)
    return {
        **verified,
        **proof,
        "rule_J": selected["J"],
        "weights": report["weight"],
        "panel": digest(scores),
        "code": {
            k: sha(Path(k))
            for k in (
                "grouped.py",
                "run_grouped.py",
                "check_grouped.py",
                "build_v1.json",
            )
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "build", "work", "out"):
        p.add_argument(k, type=Path)
    args = vars(p.parse_args())
    os.umask(0o077)
    torch.set_num_threads(1)
    target = args.pop("out")
    save(target, trial(**args))
