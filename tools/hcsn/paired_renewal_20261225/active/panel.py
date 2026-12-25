"""Re-fit all methods, including their validation search, on one CPU with no external teacher."""

import hashlib
import json
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch

from bench import SEEDS, build, fit
from block_write import evaluate, train
from fisher_eval import fit_fisher
from sensors import data

ARMS = [
    "hx",
    "flat",
    "sigmoid",
    "restart",
    "fisher",
    "hx_bp",
    "lif",
    "attention",
    "linear",
]
WRITES = ARMS[:4]


def create(name, seed):
    kind = "hx_write" if name in ["restart", "fisher"] else name
    return build(kind, seed, "cpu")


def learn(name, seed, xy, val, small=False):
    net = create(name, seed)
    x, t = xy
    if small:
        xy, val = (x[:256], t[:256]), tuple(u[:128] for u in val)
    start = time.perf_counter()
    cpu = time.process_time()
    if name in WRITES:
        with torch.inference_mode():
            result = train(net, xy, val, mode=name, select_penalty=0.001)
    elif name == "fisher":
        result = fit_fisher(net, xy, val)
    else:
        result = fit(net, name, xy, val, seed, 1 if small else 16)
    result["process"] = time.process_time() - cpu
    result["wall"] = time.perf_counter() - start
    result["arm"] = name
    result["seed"] = seed
    result["parameters"] = sum(p.numel() for p in net.parameters())
    result["backward"] = name in ["hx_bp", "lif", "attention"]
    if not result["backward"] and any(p.grad is not None for p in net.parameters()):
        raise ValueError("unexpected gradients")
    return net.eval(), result


@torch.no_grad()
def predictions(model, arm, x):
    logits = evaluate(model, x, "restart") if arm == "restart" else model(x)
    if not torch.isfinite(logits).all():
        raise ArithmeticError(arm)
    return logits.argmax(-1)


def save(net, path):
    values = {k: p.detach().tolist() for k, p in net.named_parameters()}
    path.write_text(json.dumps(values, allow_nan=False, separators=(",", ":")) + "\n")


def restore(path):
    net = create("hx", 0)
    params = json.loads(path.read_text())
    if set(params) != set(dict(net.named_parameters())):
        raise ValueError("parameter names")
    net.load_state_dict(
        dict(
            table=net.table,
            **{
                k: torch.tensor(value, dtype=torch.float32)
                for k, value in params.items()
            },
        ),
        strict=True,
    )
    if not all(torch.isfinite(p).all() for p in net.parameters()):
        raise ValueError("parameter values")
    return net.eval()


def run(archive, output, weights):
    torch.set_num_threads(1)
    t0 = time.perf_counter()
    xy, val, (test, target), people = data("cpu", Path(archive).read_bytes())
    report = dict(
        preparation=time.perf_counter() - t0, torch=torch.__version__, records=[]
    )
    t0 = time.perf_counter()
    for name in ARMS:
        learn(name, 53, xy, val, True)
    report["warmup"] = time.perf_counter() - t0
    for seed in SEEDS[:3]:
        order = ARMS.copy()
        random.Random(seed + 266).shuffle(order)
        for name in order:
            model, r = learn(name, seed, xy, val)
            v = predictions(model, name, val[0])
            if abs(float((v == val[1]).double().mean()) - r["validation"]) > 1e-6:
                raise ValueError((name, "validation drift"))
            pred = predictions(model, name, test)
            if name == "hx":
                if seed == 113:
                    save(model, Path(weights))
                cold = restore(Path(weights))
                if not torch.equal(predictions(cold, name, test), pred):
                    raise ValueError("cold replay")
                if any(
                    not torch.equal(a, b)
                    for a, b in zip(cold.parameters(), model.parameters(), strict=True)
                ):
                    raise ValueError("checkpoint differs across repeats")
                r["checkpoint"] = hashlib.sha256(Path(weights).read_bytes()).hexdigest()
            hits = (pred == target).numpy()
            r.update(
                correct=int(hits.sum()),
                test=float(hits.mean()),
                predictions="".join(map(str, pred.tolist())),
                by_person=[
                    [int(hits[people == p].sum()), int((people == p).sum())]
                    for p in np.unique(people)
                ],
            )
            report["records"].append(r)
            print(
                seed,
                name,
                round(r["wall"], 3),
                round(r["validation"], 4),
                round(r["test"], 4),
                flush=True,
            )
            Path(output).write_text(
                json.dumps(report, separators=(",", ":"), allow_nan=False) + "\n"
            )


if __name__ == "__main__":
    run(*sys.argv[1:])
