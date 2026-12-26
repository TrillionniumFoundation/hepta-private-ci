"""Training-only comparison using the frozen nine-sentence models. No change to the delivery protocol."""

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
from adjoint import fit_rule, replay
from blend_rule import SEEDS
from freeze_nine import digest, verify
from generator import Generator
from nine_data import batch
from outcome import evaluate
from qvi_torch import LOW, SPAN
from recursive_value import history
from screen import load
from select_rule import save, sha
from torch.nn import functional as F
from train_nine import key, restore

from short import Flight, Short


class Reduced(Generator):
    def __init__(self, net):
        torch.nn.Module.__init__(self)
        if net.kind != "hepta":
            raise ValueError("physical network required")
        self.net = net
        self.dynamics = Short(self.net.physical)

    def step(self, x, grant, mask, previous=None):
        flags = torch.stack((mask & 1, mask >> 1), 1)
        h = self.net.encoder(torch.cat((x, F.one_hot(grant, 3).to(x), flags.to(x)), 1))
        u = self.net.drive(h).tanh()
        if previous is None:
            if mask.any() or grant.any():
                raise ValueError("invalid start")
            before = self.dynamics.start(u)
        else:
            if (grant < 1).any() or (grant > 2).any() or ((grant & mask) == 0).any():
                raise ValueError("unknown acquisition")
            width = previous[-1].shape[2]
            if width not in (3, 7):
                raise ValueError("unknown horizon")
            before = Flight(11 - width, *previous)
        state = self.dynamics.advance(before, u, 4)
        code = 2 * (state.b - LOW) / SPAN - 1
        y = self.net.join(torch.cat((h, code), 1))
        return (state.b, state.moments, state.wait, state.left), (
            self.net.text(y),
            F.softplus(self.net.sound(y)).view(-1, 4, 16),
            0.12 * self.net.pixels(y).tanh().view(-1, 5, 8, 8),
        )


def gradients(net, dataset, law, arm):
    net.zero_grad(set_to_none=True)
    t = time.process_time()
    _, plan, u, w, summary = fit_rule(net, dataset, law, arm)
    rec = replay(net, dataset, arm, w, u)
    elapsed = time.process_time() - t
    vector = torch.cat([p.grad.flatten() for p in net.parameters()])
    if vector.numel() != 62538 or not torch.isfinite(vector).all():
        raise ValueError("missing gradient")
    return plan, u, w, vector, summary["objective"], rec["states_by_path"], elapsed


def experiment(repo, study, dest, primary):
    main = json.loads(primary.read_bytes())
    groups, stats, cut, _ = verify(study, repo, dest, main)
    raw, _ = load(study, "train", groups)
    dataset = batch(raw, stats)
    law = history(raw, cut)
    report = {}
    for seed in SEEDS:
        for arm in ("E", "S"):
            name = key("hepta", seed, arm)
            trial, net = restore(dest, "hepta", seed, arm)
            reduced = Reduced(net)
            a = gradients(net, dataset, law, arm)
            b = gradients(reduced, dataset, law, arm)
            errors = {
                "terminal": float(np.max(abs(a[1] - b[1]))),
                "weights": float(np.max(abs(a[2] - b[2]))),
                "gradient": float(torch.max(abs(a[3] - b[3]))),
                "objective": abs(a[4] - b[4]),
                "reference": abs(a[4] - trial["steps"][-1]["objective"]),
            }
            if max(errors.values()) > 1e-12 or a[0] != b[0] or a[5] != b[5]:
                raise ArithmeticError((name, errors))
            model = main["rules"][name]
            prev = np.load(
                dest / "training-grades" / (name + ".npy"), allow_pickle=False
            )
            if digest(prev) != model["grades"]:
                raise ValueError("changed panel")
            grades = evaluate(raw, reduced, stats)
            changes = np.count_nonzero(prev != grades, axis=(0, 1)).tolist()
            report[name] = {
                "errors": errors,
                "grade_changes": changes,
                "precision": float(np.max(abs(prev - grades))),
                "grade_digest": digest(grades),
                "base_digest": model["grades"],
                "gradient_norm": float(a[3].norm()),
                "states": a[5],
                "cpu": [a[6], b[6]],
                "objective": a[4],
            }
            print(name, errors, changes, a[6], b[6], flush=True)
    return {
        "primary": sha(primary),
        "training_requests": len(law.b),
        "code": {
            f: sha(Path(__file__).with_name(f)) for f in ("short.py", "trained.py")
        },
        "results": report,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "out"):
        p.add_argument(k, type=Path)
    args = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    out = args.pop("out")
    save(out, experiment(**args))
