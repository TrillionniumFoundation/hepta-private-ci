"""Six independent parents times three continuation objectives without held-out selection."""

import argparse
import io
import json
import os
from pathlib import Path

import torch
from adjoint import forward_table
from blend_rule import SEEDS
from freeze_nine import canonical, verify
from select_rule import save, sha
from train_nine import STEPS, key, restore, training
from trained import Reduced

import guard as gd

HERE = Path(__file__).resolve().parent


def code():
    return {
        n: sha(HERE / n)
        for n in (
            "guard.py",
            "test_guard.py",
            "train_guard.py",
            "TRAIN_ZH.md",
            "DESIGN_ZH.md",
            "../transport/trained.py",
            "../transport/short.py",
        )
    }


def tasks():
    for seed in SEEDS:
        for kind in ("hepta", "direct"):
            for arm in gd.METHODS:
                yield kind, seed, arm


def name(kind, seed, arm):
    if (kind, seed, arm) not in tasks():
        raise ValueError("foreign trial")
    return f"{kind}-{seed}-{arm}"


def recover(dest, folder, primary, kind, seed, arm):
    label = name(kind, seed, arm)
    path = folder / (label + ".pt")
    report = json.loads(path.with_suffix(".json").read_bytes())
    base, model = restore(dest, kind, seed, "W")
    if (
        report["trial"] != label
        or report["weight"] != sha(path)
        or report["parent"] != base["weight"]
        or report["code"] != code()
        or report["primary"] != sha(primary)
        or len(report["history"]) != STEPS + 1
    ):
        raise ValueError("different experiment")
    model.load_state_dict(
        torch.load(
            io.BytesIO(path.read_bytes()), weights_only=True, map_location="cpu"
        ),
        strict=True,
    )
    if any(not torch.isfinite(p).all() for p in model.parameters()):
        raise ArithmeticError("nonfinite")
    return report, model.eval()


def run(repo, study, dest, primary, folder):
    current = code()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = json.loads(primary.read_bytes())
    verify(study, repo, dest, lock)
    batch, law, meta = training(repo, study, dest)
    if canonical(meta["training"]) != canonical(lock["integrity"]["train"]):
        raise ValueError("split")
    for kind, seed, arm in tasks():
        label = name(kind, seed, arm)
        path = folder / (label + ".pt")
        record = path.with_suffix(".json")
        if not record.exists():
            parent, net = restore(dest, kind, seed, "W")
            if (
                parent["weight"]
                != lock["rules"][key(kind, seed, "W")]["training"]["weight"]
            ):
                raise ArithmeticError("parent")
            report = gd.learn(Reduced(net) if kind == "hepta" else net, batch, law, arm)
            u, _ = forward_table(net, batch)
            deviation = []
            for p, k in [(0.0, "online"), (1.0, "offline"), (0.25, "stress")]:
                deviation.append(abs(gd.mix(law, u, p)[0] - report["history"][-1][k]))
            if max(deviation) > 1.2e-12 or current != code():
                raise ArithmeticError("full physical replay")
            with path.open("xb") as f:
                torch.save(net.state_dict(), f)
            save(
                record,
                {
                    **report,
                    "trial": label,
                    "code": current,
                    "primary": sha(primary),
                    "parent": parent["weight"],
                    "weight": sha(path),
                    "deviation": deviation,
                },
            )
        report, _ = recover(dest, folder, primary, kind, seed, arm)
        log = report["history"]
        print(
            label,
            *(
                round((log[-1][k] - log[0][k]) * 1e6, 4)
                for k in ("online", "offline", "stress")
            ),
            round(report["cpu"], 1),
            sum(v.get("scale") == 0 for v in log),
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "folder"):
        p.add_argument(k, type=Path)
    os.umask(0o077)
    torch.set_num_threads(1)
    run(**vars(p.parse_args()))
