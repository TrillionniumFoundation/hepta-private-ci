"""Profile exact gradients on a fixed early training slice with identical weights and policy."""

import argparse
import hashlib
import itertools
import os
import time
from pathlib import Path

import numpy as np
import torch
from select_rule import save, sha

import nine_data as nd
import recursive_value as rv
import screen
from adjoint import fit_rule, replay
from generator import Generator
from losses import continuous
from train_nine import HERE, optimizer, update, version

KINDS = ("single", "two_dense", "two_sparse")


def early(study):
    rows = []
    for actor in range(1001, 1009):
        with np.load(screen.cache(study) / f"{actor}.npz", allow_pickle=False) as f:
            rows.append({k: f[k][:8] for k in ("frames", "wav", "actor", "script")})
    data = {k: np.concatenate([r[k] for r in rows]) for k in rows[0]}
    if len(data["actor"]) != 64:
        raise ValueError("wrong sample")
    return data


def step(model, batch, law, algorithm):
    model.zero_grad(set_to_none=True)
    start = time.perf_counter()
    n = len(law.b)
    if algorithm == "single":
        u, _ = continuous(model, batch)
        forward = time.perf_counter()
        table = rv.estimate(law, u.detach().numpy())
        value, plan = rv.solve(table)
        _, w = rv.adjoint(law, table, plan)
        solve = time.perf_counter()
        u.backward(-u.new_tensor(w))
        row = {
            "objective": value,
            "plan": [t.record() for t in plan],
            "forward_seconds": forward - start,
            "solve_seconds": solve - forward,
            "replay_seconds": time.perf_counter() - solve,
            "states_by_path": [n] * 5,
        }
    elif algorithm in KINDS:
        _, _, u, w, row = fit_rule(model, batch, law, "E", n)
        row.update(replay(model, batch, "E", w, u, n, algorithm == "two_dense"))
    else:
        raise ValueError("variant")
    row["seconds"] = time.perf_counter() - start
    vec = torch.cat(
        [
            torch.zeros_like(v).ravel() if v.grad is None else v.grad.ravel()
            for v in model.parameters()
        ]
    )
    return row, vec


def run(study):
    torch.set_num_threads(1)
    raw = early(study)
    batch = nd.batch(raw, nd.normal(raw))
    law = rv.history(raw, rv.thresholds(raw))
    fingerprint = hashlib.sha256()
    for k in sorted(raw):
        fingerprint.update(raw[k].tobytes())
    model = Generator("hepta", 903)
    opt = optimizer(model, 0.003)
    # A fixed six-step burn-in is only for this workload. No checkpoint is retained.
    for _ in range(6):
        opt.zero_grad(set_to_none=True)
        _, s = continuous(model, batch)
        s.mean().backward()
        update(model, opt)
    reference, grad = step(model, batch, law, "single")
    data = {}
    for kind in KINDS:
        scalars = []

        def record(t, saved=scalars):
            saved.append(t.numel() * t.element_size())
            return t

        with torch.autograd.graph.saved_tensors_hooks(record, lambda x: x):
            row, vec = step(model, batch, law, kind)
        if (
            reference["plan"] != row["plan"]
            or reference["objective"] != row["objective"]
        ):
            raise ArithmeticError("different optimum")
        torch.testing.assert_close(vec, grad, atol=2e-13, rtol=1e-9)
        data[kind] = {
            "gradient_max_abs": float(torch.max(torch.abs(vec - grad))),
            "save_events": len(scalars),
            "save_event_bytes": sum(scalars),
            "backward_states": row["states_by_path"],
            "timings": [],
        }
    for order in itertools.permutations(KINDS):
        for kind in order:
            row, vec = step(model, batch, law, kind)
            torch.testing.assert_close(vec, grad, atol=2e-13, rtol=1e-9)
            data[kind]["timings"].append(
                [
                    row[k]
                    for k in (
                        "forward_seconds",
                        "solve_seconds",
                        "replay_seconds",
                        "seconds",
                    )
                ]
            )
    for k, v in data.items():
        v["median"] = np.median(v["timings"], axis=0).tolist()
        print(
            k,
            v["median"],
            v["gradient_max_abs"],
            v["save_event_bytes"],
            v["backward_states"],
            flush=True,
        )
    return {
        "sample": fingerprint.hexdigest(),
        "n": len(law.b),
        "seed": 903,
        "code": {**version(), "measure.py": sha(HERE / "measure.py")},
        "torch": str(torch.__version__),
        "device": "cpu",
        "variants": data,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("study", type=Path)
    p.add_argument("out", type=Path)
    opt = p.parse_args()
    os.umask(0o077)
    save(opt.out, run(opt.study))
