"""Execute exactly the frozen procedure. No selection on validation or final rows."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from select_rule import save, sha

import assessment as ev
import recursive_value as rv
import screen
from freeze_nine import canonical, code, digest, verify
from outcome import evaluate
from train_nine import key, restore


def assess(repo, study, dest, path, stage):
    torch.set_num_threads(1)
    lock = json.loads(path.read_bytes())
    group, stats, cut, known = verify(study, repo, dest, lock)
    if stage not in ("validation", "final"):
        raise ValueError("not an evaluation split")
    raw, integrity = screen.load(study, stage, group)
    if known & set(raw["actor"]) or canonical(integrity) != canonical(
        lock["integrity"][stage]
    ):
        raise ValueError("unexpected evaluation data")
    law = rv.history(raw, cut)
    folder = dest / (stage + "-grades")
    folder.mkdir(mode=0o700, exist_ok=True)
    panels = {}
    details = {}
    for model_id in ev.names():
        name = key(*model_id)
        trial = lock["rules"][name]
        report, model = restore(dest, *model_id)
        if trial["training"]["weight"] != report["weight"]:
            raise ValueError("model replacement")
        grades = evaluate(raw, model, stats)
        panels[name] = grades
        f = folder / (name + ".npy")
        if not f.exists():
            with f.open("xb") as file:
                np.save(file, grades, allow_pickle=False)
        np.testing.assert_array_equal(np.load(f, allow_pickle=False), grades)
        details[name] = ev.split_summary(law, grades, trial["plans"])
        print(name, round(details[name]["flex"]["J"], 9), flush=True)
    if lock["code"] != code() or lock != json.loads(path.read_bytes()):
        raise ValueError("protocol changed during scoring")
    tests = ev.comparisons(law, panels, lock["rules"], details)
    print(stage, tests, flush=True)
    return {
        "lock": sha(path),
        "stage": stage,
        "models": len(panels),
        "rows_per_model": len(law.actor),
        "people": len(np.unique(law.actor)),
        "details": details,
        "means": ev.means(details),
        "contrasts": tests,
        "replicates": ev.DRAWS,
        "draw_seed": ev.DRAW_SEED,
        "grade_digests": {k: digest(v) for k, v in panels.items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "path", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("stage", choices=("validation", "final"))
    a = vars(p.parse_args())
    os.umask(0o077)
    f = a.pop("out")
    save(f, assess(**a))
