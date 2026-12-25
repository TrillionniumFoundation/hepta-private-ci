"""Compare output margins with a worst-case envelope for the two Q26 state layers."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import torch

from data import audio_bank, split
from native import compile_op, forward
from quantization import validate
from study import Classifier, write


@torch.no_grad()
def check(task, fold, bank, op, local):
    fit, _, (x, y) = split(task, fold, bank)
    net = Classifier(fit[0].shape[-1], "dual")
    write(net, *fit)
    net.double()
    x = x.double()
    ref = net(x)
    got, calls, clips = forward(op, net, x)
    if clips:
        raise ValueError("drive clipping invalidates this bound")
    error = torch.zeros_like(x[0])
    for layer in net.layers:
        # Exact projection weights; bound the effect of previous message error.
        change = error @ layer.weight.abs().T
        state = torch.zeros_like(change[0])
        seq = []
        for delta in change:
            state = 0.7625 * state + 0.75 * delta + local
            seq.append(6 * state)
        error = torch.stack(seq)
    budget = net.head.weight.abs() @ error.flatten()
    diff = (ref - got).abs()
    if not (diff <= budget).all():
        raise ArithmeticError("rounding budget exceeded")
    win = got.argmax(1)
    lower = (got - budget).gather(1, win[:, None])[:, 0]
    challengers = got + budget
    challengers.scatter_(1, win[:, None], -torch.inf)
    safe = lower > challengers.amax(1)
    flips = win != ref.argmax(1)
    if (safe & flips).any():
        raise ArithmeticError("unexpected prediction change")
    return dict(
        task=task,
        fold=fold,
        n=len(y),
        calls=calls,
        clips=clips,
        covered=int(safe.sum()),
        flips=int(flips.sum()),
        maximum_budget=float(budget.max()),
        maximum_error=float(diff.max()),
        max_ratio=float((diff / budget).max()),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    bank = audio_bank(sys.argv[1])
    local = validate()["one_step_with_rounded_input"]
    with TemporaryDirectory() as tmp:
        op, info = compile_op(Path(tmp))
        results = [
            check(task, k, bank, op, local)
            for task in ("digits", "pen", "audio")
            for k in range(6)
        ]
        print(
            json.dumps(
                dict(object_sha256=info["object_sha256"], results=results),
                indent=2,
                allow_nan=False,
            )
        )
