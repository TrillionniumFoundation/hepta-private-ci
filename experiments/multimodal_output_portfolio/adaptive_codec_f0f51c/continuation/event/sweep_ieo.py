"""Select a hard-output proposal on training actors, producing read-only gate inputs."""

import argparse
import os
import time
from pathlib import Path

import assess_ieo as data
import assessment as ae
import numpy as np
import recursive_value as rv
import torch
from build_inputs import inputs, labels
from material_ieo import catalog, read
from nine_data import T
from outcome import utility
from torch.nn import functional as F
from training_ieo import ARMS, SEEDS, digest, stamp

import axis
from apply_owned import make
from owner_patch import KERNEL, arguments, parent_stale, sha, wire, write

HERE = Path(__file__).resolve().parent
NAMES = tuple(f"{s}AH{a}" for s in SEEDS for a in ARMS)


class Separated(torch.nn.Linear):
    def forward(self, x):
        return F.linear(x, self.weight, None) + self.bias


def separate(model):
    state = stamp(model)
    new = Separated(64, 4, dtype=T)
    new.load_state_dict(model.text.state_dict(), strict=True)
    model.text = new
    if stamp(model) != state:
        raise ArithmeticError("different parameters")
    return model.eval()


@torch.no_grad()
def logits(raw, model, const, chunk=96):
    x = inputs(raw, const)
    out = np.full((len(x), 5, 4), np.nan)
    bias = model.text.bias.detach().cpu().numpy().copy()
    cache = []

    def observe(module, args, _output):
        cache.append(F.linear(args[0], module.weight, None).numpy())

    hook = model.text.register_forward_hook(observe)
    worst = 0.0
    try:
        for start in range(0, len(x), chunk):
            cache.clear()
            idx = np.arange(start, min(start + chunk, len(x)))
            block = model(torch.tensor(x[idx], dtype=T))
            for (rows, nodes, actual, _, _), pre in zip(block, cache, strict=True):
                expected = pre + bias
                worst = max(worst, float(np.max(np.abs(expected - actual.numpy()))))
                if not np.array_equal(expected.argmax(1), actual.numpy().argmax(1)):
                    raise ArithmeticError("separate final add changed a hard sentence")
                out[idx[rows], nodes] = pre
    finally:
        hook.remove()
    if not np.isfinite(out).all():
        raise ValueError("incomplete head")
    return out, bias, worst


def replace(grades, y, pre, bias):
    revised = grades.copy()
    pred = (pre + bias).argmax(2)
    revised[:, :, 0] = pred == y[:, None]
    return revised


def summarize(curve):
    return {
        "switches": curve["switches"],
        "changes": curve["changing_matches"],
        "plateaus": len(curve["point"]),
        "max": float(curve["objective"].max()),
        "digest": sha(
            b"".join(
                curve[k].tobytes() for k in ("lower", "upper", "point", "objective")
            )
        ),
    }


def compare(curves, pre, bias, law, grades, y):
    errors = []
    for k, c in enumerate(curves):
        n = len(c["point"])
        j = int(c["objective"].argmax())
        for i in sorted({0, n // 5, n // 2, 4 * n // 5, n - 1, j}):
            b = bias.copy()
            b[k] = axis.value(c["point"][i])
            tab = rv.estimate(law, utility(replace(grades, y, pre, b)))
            v, _ = rv.solve(tab)
            errors.append(float(abs(v - c["objective"][i])))
    if max(errors) > 1e-12:
        raise ArithmeticError("Bellman replay")
    return {"count": len(errors), "max_error": max(errors)}


def calls(name, before, after):
    outside = before.copy()
    outside[0] += 0.5
    a = before.astype("<f8").tobytes()
    b = after.astype("<f8").tobytes()
    far = outside.astype("<f8").tobytes()
    items = [
        make(name + "/" + tag, args)
        for tag, args in (
            ("stale", arguments(a, b, 0.25, parent_stale(a))),
            ("outside", arguments(a, far, 0.25)),
            ("forward", arguments(a, b, 0.25)),
            ("inverse", arguments(b, a, 0.25)),
        )
    ]
    if [u["status"] for u in items] != [5, 6, 0, 0]:
        raise ArithmeticError("contract")
    return items


def select(root, raw, const, law, y, name, record):
    start = time.perf_counter()
    model, _ = data.checkpoint(root, name)
    if stamp(model) != record["model"]:
        raise ValueError("different model")
    with np.load(
        data.basepath(root) / "panel-train" / (name + ".npz"), allow_pickle=False
    ) as z:
        q = z["grades"]
        sent = z["sentences"]
    if sha(q.tobytes() + sent.tobytes()) != record["grades"]:
        raise ValueError("different grades")
    pre, bias, error = logits(raw, model, const)
    if not np.array_equal((pre + bias).argmax(2), sent):
        raise ArithmeticError("changed text")
    prepared = time.perf_counter()
    curves = [axis.sweep(law, q, y, pre, bias, k) for k in range(3)]
    proposal, decision = axis.pick(curves, bias)
    decided = time.perf_counter()
    revised = replace(q, y, pre, proposal)
    plans = ae.fit(law, revised)
    chosen = plans["flex"]["J"]
    base = record["plans"]["flex"]["J"]
    if abs(decision["objective"] - chosen) > 1e-12 or chosen + 1e-12 < base:
        raise ArithmeticError("deployed optimum")
    info = {
        "state": record["model"],
        "original": base,
        "selected": chosen,
        "gain": chosen - base,
        "addition_gap": error,
        "matched": int(sent.size),
        "sentences_changed": int(np.sum((pre + proposal).argmax(2) != sent)),
        "changed_matches": int(np.sum(q[:, :, 0] != revised[:, :, 0])),
        "curves": list(map(summarize, curves)),
        "decision": decision,
        "plans": plans,
        "checks": compare(curves, pre, bias, law, q, y),
        "prepare_seconds": prepared - start,
        "search_seconds": decided - prepared,
        "check_seconds": time.perf_counter() - decided,
    }
    return info, calls(name, bias, proposal)


def code():
    return {
        name: digest(HERE / name)
        for name in (
            "axis.py",
            "sweep_ieo.py",
            "PLAN_ZH.md",
            "owner_patch.py",
            "apply_owned.py",
        )
    }


def run(repo, root, lock_path, private, public):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    bank = catalog(repo)
    policy, const = data.verified(root, bank, lock_path)
    raw, _ = read(root, bank, "train")
    y = labels(raw)
    law = rv.history(raw, policy["cut"])
    manifest = {
        "kernel": KERNEL,
        "lock": digest(lock_path),
        "code": code(),
        "calls": [],
    }
    specs = {}
    for name in NAMES:
        record, items = select(root, raw, const, law, y, name, policy["rules"][name])
        specs[name] = record
        manifest["calls"].extend(items)
        print(
            name,
            record["gain"],
            record["decision"]["distance"],
            record["checks"],
            flush=True,
        )
    manifest["decisions"] = sha(wire(specs))
    write(private, manifest)
    write(
        public,
        {
            "weights": digest(lock_path),
            "manifest": digest(private),
            "code": code(),
            "selection": specs,
            "radius": float(axis.RADIUS),
            "tolerance": axis.TOL,
            "calls": len(manifest["calls"]),
        },
    )
    print(public, digest(public))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "root", "lock_path", "private", "public"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    run(a.repo, a.root, a.lock_path, a.private, a.public)
