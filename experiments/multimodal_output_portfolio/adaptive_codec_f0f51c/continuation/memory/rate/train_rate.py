"""Fit visual codebooks using only the public training split. Store private arrays locally."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import training_ieo as tr
from blend_rule import sample_weights
from material_ieo import catalog, read

import allocate
import wire_rate
from allocate import CODES, Plan, fit, learn_basis

HERE = Path(__file__).resolve().parent
LOCK = HERE / "allocation_v1.json"
FIELDS = ("fixed", "basis", "index", "widths", "clip")


def versions():
    return {
        file.name: tr.digest(file)
        for file in (
            HERE / "PLAN_ZH.md",
            Path(allocate.__file__),
            Path(wire_rate.__file__),
            Path(__file__),
        )
    }


def stamp(plan):
    h = hashlib.sha256()
    h.update(f"{plan.kind}-{plan.budget}".encode())
    used = 0
    for name in FIELDS:
        v = getattr(plan, name)
        h.update(f"{name}-{v.shape}-{v.dtype.str}".encode())
        h.update(v.tobytes())
        used += v.nbytes
    return h.hexdigest(), used


def open_tables(path):
    lock = json.loads(LOCK.read_text())
    if lock["versions"] != versions():
        raise ValueError("changed training program")
    plans = {}
    for item in lock["records"]:
        kind = item["kind"]
        b = item["budget"]
        with np.load(path / f"{kind}{b}.npz", allow_pickle=False) as f:
            p = Plan(kind, b, **{k: f[k] for k in FIELDS})
        tag, size = stamp(p)
        if item["sha256"] != tag or item["bytes"] != size:
            raise ValueError("wrong book")
        plans[kind, b] = p
    if len(plans) != 6:
        raise ValueError("incomplete menu")
    return lock, plans


def run(repo, root, dest):
    data, info = read(root, catalog(repo), "train")
    frames = data["frames"][:, 11]
    w = sample_weights(data["actor"])
    fixed, basis = learn_basis(frames, w)
    results = []
    plans = {}
    for mode in CODES:
        for p, d in fit(frames, w, mode, fixed, basis):
            book, size = stamp(p)
            results.append(
                {**d, "kind": mode, "budget": p.budget, "sha256": book, "bytes": size}
            )
            bits, rgb, errors = wire_rate.reconstruct(p, frames)
            if bits.shape != (len(frames), p.budget) or rgb.dtype != np.uint8:
                raise ArithmeticError("format mismatch")
            if abs(w @ errors - d["rounded_mse"]) > 1e-12:
                raise ArithmeticError("wire reconstruction differs")
            path = dest / f"{mode}{p.budget}.npz"
            with path.open("xb") as fp:
                np.savez(fp, **{k: getattr(p, k) for k in FIELDS})
            plans[mode, p.budget] = p
            print(
                mode,
                p.budget,
                d["active"],
                d["unclipped_mse"],
                d["rounded_mse"],
                size,
                flush=True,
            )
    fixed_k = min(
        (item for item in results if item["budget"] == 384),
        key=lambda r: r["rounded_mse"],
    )["kind"]
    bits = wire_rate.visual(plans, frames, "route")
    pixels, sel = wire_rate.restore(plans, bits, "route")
    score = np.square(pixels.astype(float) - frames).mean((1, 2, 3))
    return {
        "versions": versions(),
        "train": info,
        "records": results,
        "fixed": fixed_k,
        "routed_mse": float(w @ score),
        "routed_counts": np.bincount(sel, minlength=4).tolist(),
        "route_bytes": sum(item["bytes"] for item in results if item["budget"] == 382)
        - 2 * fixed.nbytes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for field in ("repo", "root", "books"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    data = run(args.repo, args.root, args.books)
    with LOCK.open("x") as f:
        print(json.dumps(data, allow_nan=False, indent=2, sort_keys=True), file=f)
    open_tables(args.books)
