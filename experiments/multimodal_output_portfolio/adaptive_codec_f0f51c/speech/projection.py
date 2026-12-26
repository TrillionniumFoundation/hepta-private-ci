"""A deliberately narrow negative control for irrelevant root features.

In this manufactured distribution all root features are independent noise.
The optional first-action projection uses only the training logits. It makes
no use of the optimal route or any outcomes on the new evaluation noise.
"""

import argparse
import json
import time
from pathlib import Path

import torch
from control import decide
from improve import branch_risk, build, hard, targets
from information import data, optimum, values


def run(kind, seed):
    torch.set_num_threads(1)
    start = time.perf_counter()
    model = build(kind, seed, True)
    x, s = data(384, 451, "cpu")
    y = targets(s)
    opt = torch.optim.AdamW(model.parameters(), lr=0.025, weight_decay=0.002)
    for k in range(96):
        opt.zero_grad(set_to_none=True)
        r, c = model.logits(x)
        loss = branch_risk(c, y) if k < 32 else -values(r, c, s)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
        opt.step()
    with torch.no_grad():
        prior = model.begin(x[:, 0])[0].mean(0, keepdim=True)
        val, hidden = data(2048, 181922, "cpu")
        root, child = model.logits(val)
        if not torch.equal(root[::2], root[1::2]) or not torch.equal(
            child[::2, 1], child[1::2, 1]
        ):
            raise ValueError("filtration failure")

        def record(logits):
            action = decide(logits, child)
            actual = hard(logits, child, hidden)
            soft = float(values(logits, child, hidden))
            if max(actual, soft) > optimum()["adaptive"] + 1e-12:
                raise ValueError("impossible gain")
            return {
                "soft": soft,
                "greedy": actual,
                "optimal": int((action == 1 + 2 * hidden).sum()),
                "paths": torch.bincount(action, minlength=5).tolist(),
            }

        return {
            "kind": kind,
            "seed": seed,
            "updates": 96,
            "warmup": 32,
            "train_pairs": 192,
            "eval_pairs": 1024,
            "eval_noise": 181922,
            "synthetic": True,
            "cpu_torch": str(torch.__version__),
            "root_distribution": prior[0].softmax(0).tolist(),
            "raw": record(root),
            "projected": record(prior.expand_as(root)),
            "seconds": time.perf_counter() - start,
        }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("directory", type=Path)
    args = a.parse_args()
    args.directory.mkdir(exist_ok=False)
    for seed in (71, 17, 131):
        for kind in ("direct", "qvi"):
            result = run(kind, seed)
            with (args.directory / f"{kind}-{seed}.json").open("x") as stream:
                print(json.dumps(result, allow_nan=False), file=stream)
            print(kind, seed, result["raw"], result["projected"], flush=True)
