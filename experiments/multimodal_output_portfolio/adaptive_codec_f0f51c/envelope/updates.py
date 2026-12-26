"""Matched full-batch updates with a new policy search after each step."""

import argparse
import copy
import os
import time
from pathlib import Path

import fit
import freeze
import learn
import media
import numpy as np
import panel
import score
import segments
import torch
from blend_rule import SEEDS
from market import policies
from panels import document
from select_rule import CORPORA, save, sha

import content_value as cv
import recursion as rr

HERE = Path(__file__).resolve().parent
ARMS = ("W", "S", "C", "F", "L", "E")
STEPS = 16


def version():
    return {
        k: sha(HERE / k)
        for k in (
            "PLAN_ZH.md",
            "updates.py",
            "recursion.py",
            "content_value.py",
            "../formation/encoder.py",
            "../formation/market.py",
            "../formation/validate_rules.py",
            "../content/panel.py",
            "../content/joint.py",
            "../qvi_torch.py",
        )
    }


def get(study, legacy, name, stage):
    if name not in CORPORA or stage not in ("train", "final"):
        raise ValueError("unknown data")
    if name == "crema":
        raw, review = segments.load(study / "bins", stage)
        if stage == "train":
            expected = document("external/lock_v1.json")["integrity"]["train"]
        else:
            expected = document("external/final_v1.json")["screen"]
        if freeze.canonical(expected) != freeze.canonical(review):
            raise ValueError("changed screening")
        return raw, study / "training.npz"
    return media.load(
        legacy / "rav", panel.GROUPS["diagnostic" if stage == "final" else stage]
    ), legacy / "content_panel.npz"


def warm(study, legacy, name, seed):
    if name == "crema":
        return fit.recover(study, "supervised", seed)
    key = f"supervised-{seed}"
    info = document("content/score_v1.json")["fits"][key]
    return info, learn.restore(
        legacy / "content_fits" / (key + ".pt"), "supervised", seed, info["weight"]
    )


def content(raw, source):
    batch = score.body_inputs(raw, source)
    with np.load(source, allow_pickle=False) as f:
        for key, v in batch.items():
            expected = f[key] if key == "x" else np.concatenate([f[key], f[key]])
            np.testing.assert_array_equal(v.numpy(), expected)
    return cv.attach(batch, raw)


def first_gradient(model):
    groups = {
        "encoder": model.encoder[0].weight,
        "drive": model.drive.weight,
        "p": model.physical.p,
        "start": model.physical.adapter,
        "predict": model.predict[0].weight,
        "text": model.text.weight,
        "audio": model.acoustic.weight,
        "visual": model.visual.weight,
    }
    vals = {k: float(p.grad.norm()) for k, p in groups.items()}
    vals["image"] = float(groups["visual"].grad[:64].norm())
    vals["video"] = float(groups["visual"].grad[64:].norm())
    if min(vals.values()) <= 0:
        raise ArithmeticError("missing content gradient")
    if any(
        p.grad is not None
        for layer in (model.root, model.child)
        for p in layer.parameters()
    ):
        raise ArithmeticError("unused controllers")
    return vals


def improve(base, part, hist, arm, output, seed):
    model = copy.deepcopy(base)
    t = time.perf_counter()
    opt = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.002)
    chi = 0.0 if arm == "L" else 1.0
    mode = 0 if arm == "C" else "flex"
    last = None
    log = []
    steps = 0 if arm == "W" else STEPS
    sizes = {}
    for j in range(steps + 1):
        opt.zero_grad(set_to_none=True)
        with torch.set_grad_enabled(j < steps):
            utility, sup = cv.values(cv.generate(model, part["x"]), part)
        u = utility.detach().numpy()
        if last is None or arm != "F":
            plan = rr.policy(hist, u, chi, mode)
        else:
            plan = last
        value, adj = rr.branch(hist, u, plan, chi)
        previous = rr.branch(hist, u, last, chi)[0] if last is not None else value
        if value < previous - rr.GAP - 1e-14:
            raise ArithmeticError("search lost utility")
        row = {
            "step": j,
            "objective": value,
            "previous_branch": previous,
            "supervised": float(sup.detach()),
            "change": last is not None and plan != last,
            "active": int(np.count_nonzero(adj)),
            "certified": j > 0 and previous - log[-1]["objective"] > rr.GAP + 1e-14,
            "plan": [r.record() for r in plan],
        }
        if j < steps:
            if arm == "S":
                sup.backward()
            else:
                utility.backward(-torch.from_numpy(adj))
            if j == 0:
                sizes = first_gradient(model)
            row["grad"] = float(
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(), 1.0, error_if_nonfinite=True
                )
            )
            opt.step()
        log.append(row)
        last = plan
    duration = time.perf_counter() - t
    weight = output.with_suffix(".pt")
    with weight.open("xb") as f:
        torch.save(model.state_dict(), f)
    digest = sha(weight)
    restored = learn.restore(weight, "supervised", seed, digest)
    with torch.no_grad():
        second, _ = cv.values(cv.generate(restored, part["x"]), part)
        np.testing.assert_array_equal(second.numpy(), u)
    if policies(log[-1]["plan"]) != last:
        raise ValueError("plan serialization")
    return {"weight": digest, "log": log, "initial_grad": sizes, "seconds": duration}


def run(study, legacy, dest, name):
    torch.set_num_threads(1)
    raw, source = get(study, legacy, name, "train")
    part = content(raw, source)
    cut = rr.fit_cuts(raw)
    hist = rr.record(raw, cut)
    dest.mkdir(mode=0o700, exist_ok=True)
    for seed in SEEDS:
        info, base = warm(study, legacy, name, seed)
        if info["panel"] != sha(source):
            raise ValueError("initial conditions")
        for arm in ARMS:
            file = dest / f"{name}-{seed}-{arm}.json"
            if file.exists():
                raise ValueError("refusing to overwrite")
            res = improve(base, part, hist, arm, file, seed)
            save(
                file,
                {
                    "arm": arm,
                    "seed": seed,
                    "corpus": name,
                    "cut": cut,
                    "code": version(),
                    "origin": info["weight"],
                    "panel": info["panel"],
                    **res,
                },
            )
            log = res["log"]
            print(
                file.stem,
                round(res["seconds"], 2),
                *[round(x["objective"], 9) for x in (log[0], log[-1])],
                sum(x["certified"] for x in log),
                sum(x["change"] for x in log),
                flush=True,
            )


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for key in ("study", "legacy", "dest"):
        a.add_argument(key, type=Path)
    a.add_argument("name", choices=CORPORA)
    os.umask(0o077)
    run(**vars(a.parse_args()))
