"""Read all deployed output heads and re-estimate train/held-out value with fixed trees."""

import argparse
import json
import os
from pathlib import Path

import assess_ieo as data
import assessment as ae
import numpy as np
import recursive_value as rv
import torch
from build_inputs import labels
from material_ieo import catalog, read
from quantize_ieo import evaluate
from training_ieo import digest, stamp

from consumption import receipts, stages
from owner_patch import sha, write
from sweep_ieo import HERE, NAMES


def replay(root, work, bank, lock_path, policy, const, stage):
    choices, records = receipts(work, lock_path)
    raw, meta = read(root, bank, stage)
    law = rv.history(raw, policy["cut"])
    y = labels(raw)
    original = json.loads((HERE.parent / ("eval_" + stage + "_v1.json")).read_text())
    if original["lock"] != digest(lock_path) or original["stage"] != stage:
        raise ValueError("unbound parent")
    n = len(np.unique(law.actor))
    w = ae.draws(n) if stage == "final" else None
    panel = data.basepath(root) / ("panel-" + stage)
    results = {}
    paired = {}
    for name in NAMES:
        print(stage, name, flush=True)
        with np.load(panel / (name + ".npz"), allow_pickle=False) as z:
            q = z["grades"]
            sent = z["sentences"]
        chosen = choices[name]
        old = policy["rules"][name]["plans"]
        new = chosen["plans"]
        states = {}
        for label, model in stages(root, choices, records, name):
            state = stamp(model)
            grade, pred = evaluate(raw, model, const, "A")
            states[label] = {
                "state": state,
                "panel": sha(grade.tobytes() + pred.tobytes()),
            }
            if label != "candidate":
                if not np.array_equal(q, grade) or not np.array_equal(sent, pred):
                    raise ArithmeticError("baseline or rollback")
            else:
                if not np.array_equal(grade[:, :, 1:], q[:, :, 1:]):
                    raise ArithmeticError("nontext forecast drift")
                changed, word = grade, pred
        if stage == "train" and (
            new != ae.fit(law, changed)
            or chosen["sentences_changed"] != int((sent != word).sum())
        ):
            raise ArithmeticError("did not load the chosen candidate")
        counts = int((sent != word).sum())
        np.savez(panel / (name + "-edited.npz"), grades=changed, sentences=word)
        parent = original["observed"][name]["flex"]
        fixed = data.bits(law, changed, word, y, old)["flex"]
        candidate = data.bits(law, changed, word, y, new)["flex"]
        results[name] = {
            "states": states,
            "sentence_changes": counts,
            "comparisons": int(word.size),
            "old": parent,
            "fixed": fixed,
            "new": candidate,
            "content": fixed["J"] - parent["J"],
            "retargeting": candidate["J"] - fixed["J"],
            "total": candidate["J"] - parent["J"],
        }
        if w is not None:
            for suffix, score, plans, ref in (
                ("old", q, old, parent),
                ("edited", changed, new, candidate),
            ):
                parts = ae.by_actor(law, score, ae.plan_for(plans, "flex"))
                draws = np.concatenate(
                    [ae.nonlinear(parts, p) for p in np.array_split(w, 8)]
                )
                if abs(draws[0] - ref["J"]) > 1e-14:
                    raise ArithmeticError("different point estimate")
                paired[name + suffix] = draws
    tests = {a: ("AH" + a + "edited", "AH" + a + "old") for a in "SE"}
    return {
        "stage": stage,
        "meta": meta,
        "lock": digest(lock_path),
        "choices": digest(HERE / "choices_v1.json"),
        "owned": digest(HERE / "owned_v1.json"),
        "trajectories": results,
        "comparison": None if w is None else data.contrasts(paired, n, tests),
    }


def run(repo, root, work):
    lock_path = HERE.parent / "policies_v1.json"
    bank = catalog(repo)
    policy, const = data.verified(root, bank, lock_path)
    for stage in ("train", "validation", "final"):
        report = replay(root, work, bank, lock_path, policy, const, stage)
        write(HERE / (stage + "_transfer_v1.json"), report)
        print(stage, "ok", report["comparison"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "root", "work"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(a.repo, a.root, a.work)
