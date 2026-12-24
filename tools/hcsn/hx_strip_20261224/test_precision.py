"""Affine surrogate score recovery from real boundary messages in two precisions."""

import json
import torch
from datasets import load
from moment_editor import moments, fit_moments
from boundary_decoder import LocalDecoder


def validation():
    torch.manual_seed(30)
    cell = LocalDecoder()
    signal = (0.03 * torch.randn(2, 8, 3, dtype=torch.double)).requires_grad_()
    message = cell.operator(signal)
    result = cell(message, 2)
    g = torch.autograd.grad(result.sum(), signal)[0]
    assert torch.isfinite(g).all() and float(g.abs().min()) > 0.5
    for steps in (0, 1, 2):
        u = message.detach().clone()
        u[:, 4:] += 0.02
        torch.testing.assert_close(
            cell(u, steps)[:, :4], cell(message.detach(), steps)[:, :4], rtol=0, atol=0
        )
    for a, b in [(message, -1), (message, 1.2), (message[:, :4], 1), (message.float(), 1)]:
        try:
            cell(a, b)
        except ValueError:
            continue
        raise AssertionError("invalid query accepted")
    print("decoder gradient, interfaces and prefix passed")


@torch.no_grad()
def precision():
    x, y, e, z, key = load("digits")
    p = fit_moments(moments(x, y), 11, 8)
    h = e.double() @ p.transform + p.bias
    target = h.flatten(1) @ p.coef + p.intercept
    pred = target.argmax(-1)
    rows = []
    for dtype in [torch.double, torch.float]:
        cell = LocalDecoder(dtype=dtype)
        for gain in [0.0001, 0.0005, 0.001, 0.0025, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.8]:
            message = cell.operator((gain * h).to(dtype))
            for i in range(3):
                restored = cell(message, i).double() / gain
                scores = restored.flatten(1) @ p.coef + p.intercept
                gap = scores - target
                actual = scores.argmax(-1)
                rows.append(
                    dict(
                        dtype=str(dtype),
                        gain=gain,
                        steps=i,
                        flips=int((actual != pred).sum()),
                        correct=int((actual == z).sum()),
                        drive=float((restored - h).norm() / h.norm()),
                        score=float(gap.square().mean().sqrt()),
                        max=float(gap.abs().max()),
                    )
                )
    return dict(
        source=key,
        seed=11,
        samples=len(z),
        baseline=int((pred == z).sum()),
        peak=float(h.abs().max()),
        results=rows,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(json.dumps(precision(), indent=1, allow_nan=False))
