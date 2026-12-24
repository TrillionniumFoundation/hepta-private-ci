"""Isolate the precision of population, message link and inverse using identical FP32 inputs."""

import json
import torch
from datasets import load
from moment_editor import moments, fit_moments
from boundary_decoder import LocalDecoder


def variants(c64, c32, u):
    ref = c64.operator(u.double())
    low = c32.operator(u)
    b = c64.base
    yield "double", ref - b, c64.J
    yield "wire", ref.float().double() - b.float().double(), c64.J
    yield "decode", (ref - b).float(), c32.J
    yield "population", (low - c32.base).double(), c64.J
    yield "low", low - c32.base, c32.J


@torch.no_grad()
def trial(extra=None):
    x, y, e, z, key = load("digits")
    p = fit_moments(moments(x, y), 11, 8)
    h = e.double() @ p.transform + p.bias
    target = h.flatten(1) @ p.coef + p.intercept
    pred = target.argmax(-1)
    c64 = LocalDecoder()
    c32 = LocalDecoder(dtype=torch.float32)
    report = []
    for g in [0.0001, 0.001, 0.005, 0.02, 0.20]:
        u = (h * g).float()
        pairs = list(variants(c64, c32, u))
        if extra is not None:
            pairs.extend(extra(c64, c32, u))
        ref = pairs[0][1]
        for k, b, J in pairs:
            gap = b.double() - ref
            decoded = torch.linalg.solve_triangular(J, b, upper=False).double() / g
            scores = decoded.flatten(1) @ p.coef + p.intercept
            if k == "double":
                expected = scores
            rms = lambda a: float(a.square().mean().sqrt())
            report.append(
                dict(
                    gain=g,
                    mode=k,
                    flips=int((scores.argmax(-1) != pred).sum()),
                    wire=rms(gap),
                    score=rms(scores - target),
                    extra=rms(scores - expected),
                )
            )
    return dict(source=key, results=report)


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(json.dumps(trial(), indent=1, allow_nan=False))
