"""Constrained 16-step training from a frozen W with rollout cache accounting."""

import argparse
import copy
import json
import os
import time
from pathlib import Path

import torch
from adjoint import fit_rule
from blend_rule import SEEDS
from freeze_nine import digest
from select_rule import save, sha
from train_nine import restore, training

import readout as rd

HERE = Path(__file__).resolve().parent


def code():
    return {
        p: sha(HERE / p)
        for p in ("PLAN_ZH.md", "train_readout.py", "readout.py", "test_readout.py")
    }


def label(seed, arm):
    if seed not in SEEDS or arm not in ("E", "S"):
        raise ValueError("unknown trial")
    return f"head-{seed}-{arm}"


def recover(folder, dest, seed, arm):
    name = label(seed, arm)
    report = json.loads((folder / (name + ".json")).read_bytes())
    parent, model = restore(dest, "hepta", seed, "W")
    f = folder / (name + ".pt")
    if (
        report["name"] != name
        or report["weight"] != sha(f)
        or report["rule"] != code()
        or report["parent"] != parent["weight"]
    ):
        raise ValueError("stale checkpoint")
    candidate = copy.deepcopy(model)
    candidate.load_state_dict(
        torch.load(f, weights_only=True, map_location="cpu"), strict=True
    )
    if (
        rd.check(model, candidate) != report["changed"]
        or rd.identity(candidate) != report["after"]
        or rd.identity(model) != report["before"]
    ):
        raise ValueError("candidate out of scope")
    return report, candidate.eval()


def run(repo, study, dest, folder):
    folder.mkdir(mode=0o700, exist_ok=True)
    batch, law, meta = training(repo, study, dest)
    version = code()
    for seed in SEEDS:
        parent, model = restore(dest, "hepta", seed, "W", meta)
        started = time.perf_counter()
        cached = rd.cache(model, batch)
        seconds = time.perf_counter() - started
        h = digest(cached["x"].numpy())
        for arm in ("E", "S"):
            name = label(seed, arm)
            record = folder / (name + ".json")
            if not record.exists():
                candidate = copy.deepcopy(model)
                module = rd.restricted(candidate)
                result = rd.learn(module, cached, law, arm)
                start = result["steps"][0]
                end = result["steps"][-1]
                *_, fresh = fit_rule(candidate, batch, law, arm)
                for a, b in ((parent["steps"][0], start), (end, fresh)):
                    if a["plan"] != b["plan"] or any(
                        abs(a[k] - b[k]) > 1e-13 for k in ("supervised", "objective")
                    ):
                        raise ArithmeticError("cache discrepancy")
                changed = rd.check(model, candidate)
                if version != code():
                    raise ValueError("training code changed")
                path = record.with_suffix(".pt")
                with path.open("xb") as f:
                    torch.save(candidate.state_dict(), f)
                save(
                    record,
                    {
                        **result,
                        "name": name,
                        "rule": version,
                        "cache_wall": seconds,
                        "cache": h,
                        "cache_bytes": cached["x"].numel() * 8,
                        "weight": sha(path),
                        "parent": parent["weight"],
                        "before": rd.identity(model),
                        "after": rd.identity(candidate),
                        "changed": changed,
                    },
                )
            saved, _ = recover(folder, dest, seed, arm)
            if saved["cache"] != h:
                raise ValueError("cache mismatch")
            print(
                name,
                saved["steps"][-1]["objective"],
                len(saved["changed"]),
                saved["cache_wall"],
                saved["wall"],
                flush=True,
            )
        del cached


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "folder"):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    run(**a)
