"""Paired supervision at a pre-readout or post-readout location."""

import argparse
import os
import time
from pathlib import Path

import forward_grid as fg
import frozen_grid as frozen
import numpy as np
import torch
import warm as w
from torch.nn import functional as F

import basis

HERE = Path(__file__).resolve().parent
STEPS = 512


def fingerprint():
    return {
        p.name: w.rg.sha(p)
        for p in (
            Path(__file__),
            Path(basis.__file__),
            Path(frozen.__file__),
            frozen.LOCK,
            HERE / "PLAN_ZH.md",
            HERE.parent / "parent_fit_v1.json",
        )
    }


def sequence(seed, n):
    rng = np.random.default_rng([313081, seed])
    return [
        torch.from_numpy(rng.integers(k, size=(STEPS, 48), dtype=np.int64))
        for k in (n, 4)
    ]


def study(d, m, frame, seq, tag):
    t0 = time.perf_counter()
    cpu = time.process_time()
    opt = torch.optim.AdamW(
        m.parameters(), lr=0.0015, weight_decay=0.001, foreach=False
    )
    m.train()
    q = torch.arange(96) % 2
    track = []
    block = np.zeros(6)
    for j, (ids, signal) in enumerate(zip(*seq, strict=True)):
        opt.param_groups[0]["lr"] = w.schedule(j, STEPS, 0.0015)
        i = ids.repeat_interleave(2)
        s = signal.repeat_interleave(2)
        b = m.begin(d["x"][i], d["y"][i], q, s)
        pred = m.emit(b, q)
        parts = fg.loss_parts(pred, d, i, q, s)
        want = d["labels"][i, q]
        aux = frame.logits(b, q)
        teach = F.cross_entropy(aux, want, reduction="none")
        extra = parts[0] if tag == "end" else teach
        loss = (fg.supervised(parts) + 0.5 * extra).mean()
        norm = w.update(m, opt, loss)
        with torch.no_grad():
            acc = (pred.logits.argmax(1) == want).reshape(-1, 2).double().mean(0)
            block += np.array(
                [
                    loss.item(),
                    parts[0].mean().item(),
                    teach.mean().item(),
                    *acc.tolist(),
                    norm,
                ]
            )
        if (j + 1) % 64 == 0:
            track.append((block / 64).tolist())
            block[:] = 0
            if (j + 1) % 128 == 0:
                print(m.kind, tag, j + 1, np.round(track[-1][3:5], 4), flush=True)
    return {
        "steps": STEPS,
        "cpu": time.process_time() - cpu,
        "wall": time.perf_counter() - t0,
        "trajectory": track,
    }


def run(home, work, parent, target, seed, kind, tag):
    start = fingerprint()
    lock = frozen.heads()
    target.mkdir(parents=True, exist_ok=True)
    name = str(seed) + kind
    dest = target / (name + "_" + tag)
    dest.mkdir(mode=0o700)
    d, info = w.training(home, work)
    if info != lock["panel"]:
        raise ValueError("wrong training panel")
    m = frozen.parent(lock, parent, name)
    b, checks = basis.estimate(m, d)
    seq = sequence(seed, len(d["x"]))
    import hashlib

    tape = hashlib.sha256(b"".join(a.numpy().tobytes() for a in seq)).hexdigest()
    training = study(d, m, b, seq, tag)
    m.eval()
    state = w.save(m, dest / "model.npz")
    grades = frozen.evaluate(m, d)
    scores = frozen.metrics(d["labels"].numpy(), grades)
    if start != fingerprint():
        raise RuntimeError("source drift")
    rec = {
        "name": name,
        "tag": tag,
        "source": start,
        "basis": checks,
        "training": training,
        "trained": w.stamp(m),
        "weights": state,
        "tape": tape,
        "results": scores,
    }
    with (dest / "record.json").open("x") as f:
        f.write(w.dump(rec))
    print(
        "done", name, tag, np.round(np.array(scores["means"])[:, :, 0], 4), flush=True
    )


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    for name in ("home", "work", "parent", "target"):
        args.add_argument(name, type=Path)
    args.add_argument("seed", type=int, choices=w.SEEDS)
    args.add_argument("kind", choices=list(w.KINDS))
    args.add_argument("tag", choices=("end", "start"))
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    os.umask(0o077)
    run(**vars(args.parse_args()))
