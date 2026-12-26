"""Paired supervised and recursive-utility updates on IEO training actors only."""

import argparse
import copy
import hashlib
import json
import os
import time
from pathlib import Path

import adjoint
import numpy as np
import recursive_value as rv
import torch
from losses import continuous
from nine_data import piece

from build_inputs import batch, fit
from material_ieo import catalog, read
from process import Process

HERE = Path(__file__).resolve().parent
SEEDS = (17, 71, 131)
KINDS = ("H", "R", "F")
STATES = ("B", "A")
ARMS = ("S", "E")
WARM, MORE, BATCH = 128, 16, 96


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lock():
    import adjoint
    import blend_rule
    import boundary
    import generator
    import losses
    import market
    import media
    import nine_data
    import policy_tree
    import qvi_torch
    import segments

    paths = [
        HERE / s
        for s in (
            "training_ieo.py",
            "build_inputs.py",
            "process.py",
            "material_ieo.py",
            "PROTOCOL_ZH.md",
            "MATERIAL_ZH.md",
        )
    ]
    paths.extend(
        Path(m.__file__)
        for m in (
            adjoint,
            rv,
            losses,
            generator,
            nine_data,
            policy_tree,
            qvi_torch,
            boundary,
            media,
            segments,
            market,
            blend_rule,
        )
    )
    return {p.name: digest(p) for p in paths}


def identifier():
    return hashlib.sha256(json.dumps(lock(), sort_keys=True).encode()).hexdigest()


def stamp(model):
    h = hashlib.sha256()
    for k, t in sorted(model.state_dict().items()):
        h.update(k.encode() + b"\0")
        h.update(t.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()


def save(model, directory, arm):
    target = directory / f"{arm}.pt"
    temp = target.with_suffix(".pending")
    torch.save(model.state_dict(), temp)
    temp.replace(target)
    return {"file": digest(target), "state": stamp(model)}


def load(directory, spec, arm):
    if spec["code"] != identifier() or arm not in (*ARMS, "parent"):
        raise ValueError("training version")
    model = Process(spec["kind"], spec["seed"])
    path = directory / f"{arm}.pt"
    if spec[arm]["file"] != digest(path):
        raise ValueError("checkpoint digest")
    model.load_state_dict(
        torch.load(path, weights_only=True, map_location="cpu"), strict=True
    )
    if spec[arm]["state"] != stamp(model):
        raise ValueError("parameter replay")
    return model.eval()


def optimizer(model, lr):
    return torch.optim.AdamW(
        model.parameters(), lr=lr, weight_decay=0.001, foreach=False
    )


def step(model, opt):
    norm = torch.nn.utils.clip_grad_norm_(
        model.parameters(), 2.0, foreach=False, error_if_nonfinite=True
    )
    opt.step()
    return float(norm)


def samples(seed, data, steps):
    return torch.multinomial(
        data["prob"],
        steps * BATCH,
        replacement=True,
        generator=torch.Generator().manual_seed(40039 + seed),
    ).view(steps, BATCH)


def trial(data, law, seed, state, kind, directory, warm=WARM, more=MORE):
    t = time.perf_counter()
    model = Process(kind, seed)
    opt = optimizer(model, 0.004)
    draws = samples(seed, data, warm)
    spec = {
        "code": identifier(),
        "kind": kind,
        "seed": seed,
        "representation": state,
        "parameters": sum(p.numel() for p in model.parameters()),
        "draws": hashlib.sha256(draws.numpy().tobytes()).hexdigest(),
        "start": stamp(model),
    }
    norms = []
    for rows in draws:
        opt.zero_grad(set_to_none=True)
        _, s = continuous(model, piece(data, rows))
        loss = s.mean()
        loss.backward()
        norms.append(step(model, opt))
    parent = save(model, directory, "parent")
    parent.update(
        seconds=time.perf_counter() - t,
        steps=warm,
        maximum=max(norms),
        last_norm=norms[-1],
    )
    spec["parent"] = parent
    for arm in ARMS:
        clone = copy.deepcopy(model)
        opt = optimizer(clone, 0.001)
        history = []
        for i in range(more + 1):
            _, _, u, w, report = adjoint.fit_rule(clone, data, law, arm)
            report["index"] = i
            if i < more:
                opt.zero_grad(set_to_none=True)
                report.update(adjoint.replay(clone, data, arm, w, u))
                report["norm"] = step(clone, opt)
            history.append(report)
        spec[arm] = save(clone, directory, arm)
        spec[arm]["history"] = history
    if spec["S"]["history"][0]["objective"] != spec["E"]["history"][0]["objective"]:
        raise ArithmeticError("different parents")
    spec["seconds"] = time.perf_counter() - t
    return spec


def dumps(data):
    return (
        json.dumps(
            data,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    )


def run(repo, root, offset, workers):
    if not 0 <= offset < workers:
        raise ValueError("worker index")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    raw, meta = read(root, catalog(repo), "train")
    cut = rv.thresholds(raw)
    law = rv.history(raw, cut)
    const = fit(raw)
    version = identifier()
    base = root / ("fit-" + version)
    base.mkdir(exist_ok=True)
    print(version, meta, flush=True)
    batches = {k: batch(raw, const, k) for k in STATES}
    for i, seed in enumerate(SEEDS):
        for j in range(3):
            kind = KINDS[(i + j) % 3]
            for k, state in enumerate(STATES):
                if (i * 6 + j * 2 + k) % workers != offset:
                    continue
                d = base / f"{seed}{state}{kind}"
                d.mkdir(exist_ok=True)
                output = d / "record.json"
                if output.exists():
                    saved = json.loads(output.read_text())
                    if saved["train"] != meta or saved["code"] != version:
                        raise ValueError("stale fit")
                    for arm in (*ARMS, "parent"):
                        load(d, saved, arm)
                    continue
                spec = trial(batches[state], law, seed, state, kind, d)
                spec.update(
                    train=meta,
                    thresholds=cut,
                    torch=torch.__version__,
                    numpy=np.__version__,
                )
                if spec["code"] != version or identifier() != version:
                    raise ValueError("training changed")
                for arm in (*ARMS, "parent"):
                    load(d, spec, arm)
                text = dumps(spec)
                with output.open("x") as f:
                    f.write(text)
                print(
                    d.name,
                    spec["seconds"],
                    *[spec[a]["history"][-1]["objective"] for a in ARMS],
                    flush=True,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    os.umask(0o077)
    run(a.repo, a.root, a.offset, a.workers)
