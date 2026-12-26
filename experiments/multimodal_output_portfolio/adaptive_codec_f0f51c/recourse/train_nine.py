"""Deterministic paired training for short-horizon multimodal recourse. All weights stay private."""

import argparse
import copy
import io
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
from blend_rule import SEEDS
from select_rule import save, sha

import nine_data as nd
import recursive_value as rv
import screen
from adjoint import fit_rule, replay
from generator import Generator
from losses import continuous

HERE = Path(__file__).resolve().parent
SCHEMES = {"hepta": ("W", "S", "E", "H", "C", "L"), "direct": ("W", "S", "E", "H")}
WARM = 256
BATCH = 48
STEPS = 16
RATE = 0.0003


def version():
    return {
        name: sha(HERE / name)
        for name in (
            "TRAINING_ZH.md",
            "ROSTER_ZH.md",
            "screen.py",
            "roster.py",
            "nine_data.py",
            "generator.py",
            "losses.py",
            "adjoint.py",
            "train_nine.py",
            "recursive_value.py",
            "policy_tree.py",
            "../qvi_torch.py",
            "../external/segments.py",
            "../speech/media.py",
        )
    }


def key(kind, seed, arm):
    if kind not in SCHEMES or seed not in SEEDS or arm not in SCHEMES[kind]:
        raise ValueError("unknown model")
    return f"{kind}-{seed}-{arm}"


def training(repo, study, dest):
    raw, screening = screen.load(study, "train", screen.groups(repo))
    stats = nd.normal(raw)
    part = nd.batch(raw, stats)
    cut = rv.thresholds(raw)
    law = rv.history(raw, cut)
    path = dest / "normalization.npz"
    arrays = {
        "mean": stats[0],
        "sd": stats[1],
        "cut": np.array(cut),
        "source": np.asarray(screening["panel_sha256"]),
    }
    if not path.exists():
        with path.open("xb") as f:
            np.savez(f, **arrays)
    with np.load(path, allow_pickle=False) as z:
        for k, v in arrays.items():
            np.testing.assert_array_equal(z[k], v)
    return (
        part,
        law,
        {
            "normalization": sha(path),
            "code": version(),
            "training": screening,
            "torch": str(torch.__version__),
        },
    )


def schedule(n, seed):
    rng = torch.Generator().manual_seed(143500 + seed)
    pool = torch.cat(
        [torch.randperm(n, generator=rng) for _ in range((WARM * BATCH + n - 1) // n)]
    )
    for row in pool[: WARM * BATCH].view(WARM, BATCH):
        yield torch.cat((row, row + n))


def optimizer(model, rate):
    return torch.optim.AdamW(model.parameters(), lr=rate, weight_decay=0.002)


def update(model, opt):
    grad = torch.nn.utils.clip_grad_norm_(
        model.parameters(), 1.0, error_if_nonfinite=True
    )
    opt.step()
    return float(grad)


def initial(model, part, seed):
    opt = optimizer(model, 0.003)
    log = []
    n = len(part["x"]) // 2
    start = time.perf_counter()
    for k, ids in enumerate(schedule(n, seed)):
        piece = nd.piece(part, ids)
        opt.zero_grad(set_to_none=True)
        _, sup = continuous(model, piece)
        loss = sup.mean()
        loss.backward()
        grad = update(model, opt)
        if k == 0 or (k + 1) % 32 == 0:
            log.append([k + 1, float(loss.detach()), grad])
    return {"updates": WARM, "time": time.perf_counter() - start, "steps": log}


def gradients(model):
    names = {
        "encoder": model.encoder[0].weight,
        "drive": model.drive.weight,
        "join": model.join[0].weight,
        "text": model.text.weight,
        "audio": model.sound.weight,
    }
    if model.kind == "hepta":
        names["initial"] = model.physical.adapter
        names["physical"] = model.physical.p
    else:
        names["initial"] = model.start.weight
        names["update"] = model.update.weight
    norms = {k: float(p.grad.norm()) for k, p in names.items()}
    grad = model.pixels.weight.grad
    return {**norms, "image": float(grad[:64].norm()), "video": float(grad[64:].norm())}


def improve(model, batch, law, arm):
    opt = optimizer(model, RATE)
    log = []
    last = None
    sizes = {}
    chi = 0.0 if arm == "L" else 1.0
    start = time.perf_counter()
    steps = 0 if arm == "W" else STEPS
    for j in range(steps + 1):
        opt.zero_grad(set_to_none=True)
        tab, plan, u, w, row = fit_rule(model, batch, law, arm)
        row["step"] = j
        row["switched"] = last is not None and plan != last
        if last is not None:
            old = rv.branch(tab, last, chi)[0]
            if row["objective"] < old - rv.ERROR - 1e-14:
                raise ArithmeticError("inner optimizer bound")
            row["on_old_rule"] = old
            row["certificate"] = old - log[-1]["objective"] > rv.ERROR + 1e-14
        last = plan
        if j < steps:
            row.update(replay(model, batch, arm, w, u))
            if j == 0:
                sizes = gradients(model)
            row["grad"] = update(model, opt)
        log.append(row)
    return {
        "updates": steps,
        "time": time.perf_counter() - start,
        "steps": log,
        "first_gradient": sizes,
    }


def restore(dest, kind, seed, arm, meta=None):
    name = key(kind, seed, arm)
    report = json.loads((dest / (name + ".json")).read_bytes())
    path = dest / (name + ".pt")
    if (
        report["name"] != name
        or report["code"] != version()
        or sha(path) != report["weight"]
        or sha(dest / "normalization.npz") != report["normalization"]
        or report["updates"] != (0 if arm == "W" else STEPS)
    ):
        raise ValueError("stale fit")
    if meta is not None and any(
        report[k] != json.loads(json.dumps(v)) for k, v in meta.items()
    ):
        raise ValueError("foreign training inputs")
    if arm != "W":
        origin = dest / (key(kind, seed, "W") + ".pt")
        if sha(origin) != report["origin"]:
            raise ValueError("wrong origin")
    model = Generator(kind, seed)
    model.load_state_dict(
        torch.load(
            io.BytesIO(path.read_bytes()), weights_only=True, map_location="cpu"
        ),
        strict=True,
    )
    if any(not torch.isfinite(p).all() for p in model.parameters()):
        raise FloatingPointError("nonfinite fit")
    return report, model.eval()


def run(repo, study, dest, kinds, seeds):
    torch.set_num_threads(1)
    dest.mkdir(mode=0o700, exist_ok=True)
    batch, law, meta = training(repo, study, dest)
    print(
        "train",
        len(law.b),
        len(np.unique(law.actor)),
        meta["normalization"],
        flush=True,
    )
    for seed in seeds:
        for kind in kinds:
            base = None
            origin = None
            for arm in SCHEMES[kind]:
                name = key(kind, seed, arm)
                path = dest / (name + ".json")
                if not path.exists():
                    if arm == "W":
                        model = Generator(kind, seed)
                        pre = initial(model, batch, seed)
                    else:
                        model = copy.deepcopy(base)
                        pre = None
                    info = improve(model, batch, law, arm)
                    weight = path.with_suffix(".pt")
                    with weight.open("xb") as f:
                        torch.save(model.state_dict(), f)
                    save(
                        path,
                        {
                            **meta,
                            **info,
                            "name": name,
                            "origin": origin,
                            "weight": sha(weight),
                            "pretraining": pre,
                        },
                    )
                report, loaded = restore(dest, kind, seed, arm, meta)
                if arm == "W":
                    base = loaded
                    origin = report["weight"]
                rows = report["steps"]
                print(
                    name,
                    *[round(t["objective"], 9) for t in (rows[0], rows[-1])],
                    sum(t["switched"] for t in rows),
                    round(report["time"], 2),
                    flush=True,
                )


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for f in ("repo", "study", "dest"):
        a.add_argument(f, type=Path)
    a.add_argument("--kinds", nargs="+", choices=SCHEMES, default=list(SCHEMES))
    a.add_argument("--seeds", nargs="+", type=int, choices=SEEDS, default=SEEDS)
    os.umask(0o077)
    run(**vars(a.parse_args()))
