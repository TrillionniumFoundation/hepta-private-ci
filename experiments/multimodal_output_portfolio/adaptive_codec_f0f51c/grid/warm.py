"""Train the common GRID parents. Never load a development or final recording here."""

import argparse
import hashlib
import json
import math
import os
import time
from dataclasses import fields
from pathlib import Path

import numpy as np
import torch

import catalogue as c
import features as ft
import forward_grid as fg
import roster_grid as rg

HERE = Path(__file__).resolve().parent
SEEDS = (17, 71, 131)
KINDS = "HFR"
RUNS = tuple((s, k) for k in KINDS for s in SEEDS)
STEPS = 768
SIZE = 96


def dump(obj):
    return (
        json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False) + "\n"
    )


def stamp(model, common=False):
    h = hashlib.sha256()
    for name, t in model.state_dict().items():
        if common and name.startswith("core."):
            continue
        h.update(name.encode())
        h.update(t.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()


def check():
    return {
        **rg.signature(),
        **{
            name: rg.sha(HERE / name)
            for name in (
                "check_grid.py",
                "causal_v1.json",
                "WARM_ZH.md",
                "TRIAL_ZH.md",
                "warm.py",
                "features.py",
                "forward_grid.py",
            )
        },
        **{
            name: rg.sha(HERE.parent / r)
            for name, r in (
                ("boundary.py", "initial/boundary.py"),
                ("qvi_torch.py", "qvi_torch.py"),
                ("media.py", "speech/media.py"),
            )
        },
    }


def save(model, out):
    with out.open("xb") as f:
        np.savez(f, **{k: v.detach().numpy() for k, v in model.state_dict().items()})
    if stamp(load(out, model.kind)) != stamp(model):
        raise ArithmeticError("save/load")
    return rg.sha(out)


def load(path, kind):
    m = fg.Grid(kind, 0)
    with np.load(path, allow_pickle=False) as d:
        m.load_state_dict({k: torch.from_numpy(d[k]) for k in d.files}, strict=True)
    return m.eval()


def training(home, work):
    raw, info, _ = rg.roster(home, work, c.GROUPS["train"])
    if info["usable"] != 2176 or info["omitted"]:
        raise ValueError("need full training group")
    norm = ft.fit(raw)
    data = ft.dataset(norm, raw)
    info["constants"] = hashlib.sha256(
        b"".join(getattr(norm, f.name).tobytes() for f in fields(norm))
    ).hexdigest()
    info["features"] = {
        k: hashlib.sha256(v.numpy().tobytes()).hexdigest() for k, v in data.items()
    }
    return data, info


def sequence(seed, n):
    rng = np.random.default_rng([seed, 3871])
    return [
        torch.from_numpy(rng.integers(r, size=(STEPS, SIZE), dtype=np.int64))
        for r in (n, 2, 4)
    ]


def forward(m, d, i, q, s):
    out = m(d["x"][i], d["y"][i], q, s)
    parts = fg.loss_parts(out, d, i, q, s)
    return out, parts


def update(m, opt, loss):
    if not torch.isfinite(loss):
        raise ArithmeticError("loss")
    opt.zero_grad(set_to_none=True)
    loss.backward()
    norm = torch.nn.utils.clip_grad_norm_(
        m.parameters(), max_norm=2, error_if_nonfinite=True
    )
    opt.step()
    return norm.item()


def schedule(j, steps=STEPS, base=0.002):
    return base * (0.55 + 0.45 * math.cos(math.pi * j / (steps - 1)))


def run_one(data, info, directory, seed, kind):
    code = check()
    root = directory / f"{seed}{kind}"
    path = root / "record.json"
    weights = root / "model.npz"
    if path.exists():
        d = json.loads(path.read_text())
        if (
            d["code"] != code
            or d["panel"] != info
            or d["file"] != rg.sha(weights)
            or d["trained"] != stamp(load(weights, kind))
        ):
            raise ValueError("stale parent")
        return d
    root.mkdir(mode=0o700)
    model = fg.Grid(kind, seed)
    initial = stamp(model)
    common = stamp(model, True)
    opt = torch.optim.AdamW(
        model.parameters(), lr=0.002, weight_decay=0.001, foreach=False
    )
    series = sequence(seed, len(data["x"]))
    tape = hashlib.sha256(b"".join(t.numpy().tobytes() for t in series)).hexdigest()
    track = []
    t0 = time.perf_counter()
    cpu = time.process_time()
    record = np.zeros((4, 7))
    for j, (i, q, s) in enumerate(zip(*series, strict=True)):
        opt.param_groups[0]["lr"] = schedule(j)
        out, parts = forward(model, data, i, q, s)
        loss = fg.supervised(parts)
        norm = update(model, opt, loss.mean())
        with torch.no_grad():
            acc = out.logits.argmax(1) == data["labels"][i, q]
            quality = fg.probability(parts)
            metrics = torch.stack(
                (
                    torch.ones_like(loss),
                    loss,
                    acc.double(),
                    parts[2],
                    quality[:, 1],
                    quality[:, 3],
                    torch.full_like(loss, norm),
                ),
                1,
            )
            record += (
                torch.zeros((4, 7), dtype=torch.float64)
                .index_add_(0, s, metrics)
                .numpy()
            )
        if (j + 1) % 32 == 0:
            track.append(
                {
                    "step": j + 1,
                    "counts": record[:, 0].astype(int).tolist(),
                    "means": (record[:, 1:] / record[:, :1]).tolist(),
                }
            )
            if (j + 1) % 128 == 0 or j == 31:
                print(
                    seed,
                    kind,
                    j + 1,
                    round(time.perf_counter() - t0, 2),
                    np.round(record[:, 2] / record[:, 0], 4),
                    flush=True,
                )
            record[:] = 0
    elapsed = time.perf_counter() - t0
    user = time.process_time() - cpu
    if check() != code:
        raise ValueError("changed source")
    result = {
        "seed": seed,
        "kind": kind,
        "parameters": sum(t.numel() for t in model.parameters()),
        "code": code,
        "panel": info,
        "cpu": user,
        "wall": elapsed,
        "initial": initial,
        "shared": common,
        "tape": tape,
        "trained": stamp(model),
        "file": save(model, weights),
        "track": track,
    }
    with path.open("x") as f:
        f.write(dump(result))
    return result


def finalize(records):
    methods = {}
    for r in records:
        k = str(r["seed"]) + r["kind"]
        methods[k] = {x: y for x, y in r.items() if x not in ("code", "panel")}
    if len(methods) != 9 or any(v["panel"] != records[0]["panel"] for v in records):
        raise ValueError("incomplete panel")
    for seed in SEEDS:
        for f in ("shared", "tape"):
            if len({methods[f"{seed}{k}"][f] for k in KINDS}) != 1:
                raise ValueError("unpaired")
    with (HERE / "warm_v1.json").open("x") as f:
        f.write(
            dump({"models": methods, "panel": records[0]["panel"], "code": check()})
        )


def run(home, work, directory, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    directory.mkdir(exist_ok=True)
    data, info = training(home, work)
    records = [run_one(data, info, directory, s, k) for s, k in RUNS if seed in (s, 0)]
    if not seed:
        finalize(records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for field in ("home", "work", "directory"):
        p.add_argument(field, type=Path)
    p.add_argument("seed", type=int, choices=(0, *SEEDS))
    os.umask(0o077)
    run(**vars(p.parse_args()))
