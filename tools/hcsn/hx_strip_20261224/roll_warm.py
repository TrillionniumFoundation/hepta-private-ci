"""Repeat only the temperature-dependent paths. Compare validation-only calibration separately."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch
import torch.nn.functional as F

from roll_cross import division, whole, warm
from roll_har import load, info, output, SEEDS
from roll_extend import calibrate, iterate, slope
from roll_paired import direct, payload, restore


@torch.no_grad()
def validation(data, previous):
    net, _ = direct(data, "roll")
    assert sha256(payload(net)).hexdigest() == previous["sha"]
    (_, _), (v, z), (e, h) = data
    temp = slope(output(net, v), z)
    aux = deepcopy(net)
    local = calibrate(aux, v, z)
    aux.fold()
    measured = {}
    for key, c in (("local", aux), ("joint", net)):
        b = payload(c)
        scores = output(restore(b), e).double()
        if key == "joint":
            scores = F.log_softmax(scores * temp["t"], 1)
        measured[key] = dict(
            nll=float(F.nll_loss(scores, h)),
            brier=float((scores.exp() - F.one_hot(h, 6)).square().sum(1).mean()),
            sha=sha256(b).hexdigest(),
            **info(scores, h),
        )
        if key == "joint" and temp["t"] > 0:
            assert measured[key]["guesses"] == previous["guesses"]
    return dict(joint=temp, local=local, results=measured)


def evaluate(corpus, k, seed):
    data = load()[:3] if k == 10 else division(corpus, k)[0]
    old = json.loads(Path(f"roll_paired_{k}.json").read_text())["rows"]
    previous = next(r for r in old if r["seed"] == seed and r["key"] == "write_roll")
    result = iterate(data, seed, True, previous)
    post = validation(data, previous)
    return dict(fold=k, seed=seed, new=result, post=post)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("tasks", type=int, nargs="+", choices=range(15))
    args = p.parse_args()
    warm()
    corpus = whole()
    for j in args.tasks:
        result = evaluate(corpus, min(j, 10), SEEDS[j % 5])
        Path(f"roll_warm_{j}.json").write_text(json.dumps(result, allow_nan=False) + "\n")
