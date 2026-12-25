"""Check the short native triangular tape against cohort autograd and explicit differences."""

import argparse
import json
from time import perf_counter
from pathlib import Path
import numpy as np
import torch

import nominal_native as fast
from nominal_flow import Flow, RATES


def run():
    torch.set_num_threads(1)
    torch.manual_seed(114006)
    start = perf_counter()
    fast.binary()
    elapsed = perf_counter() - start
    start = perf_counter()
    setup = {}
    for growth in RATES:
        for r in (0.0, 0.2, 0.5, 0.8):
            a, d, w = fast.response(growth, r)
            setup[f"{growth}:{r}"] = dict(
                condition=float(torch.linalg.cond(w)), min_diag=float(1 / d.diag().max())
            )
    grid_time = perf_counter() - start
    count = n = 0
    errors = np.zeros(3)
    for steps in (1, 4, 5, 6, 7, 8):
        for growth in RATES:
            for r in (0.0, 0.2, 0.5, 0.8, 1.0):
                ref = Flow(growth, r)
                x = (
                    torch.randn(2, 7, steps, dtype=torch.double)
                    .transpose(1, 2)
                    .requires_grad_(True)
                )
                with torch.no_grad():
                    x[0, :, 0] = torch.linspace(-12.0, 12.0, steps, dtype=x.dtype)
                goal = torch.randn_like(x) * 1000
                y = ref(x)[0]
                q = fast.increments(x, growth, r)
                g = torch.autograd.grad(y, x, goal)[0]
                h = torch.autograd.grad(q, x, goal)[0]
                v = torch.randn_like(x)
                with torch.no_grad():
                    step = 1e-5
                    left = fast.increments(x - step * v, growth, r)
                    right = fast.increments(x + step * v, growth, r)
                    fd = (((right - left) * goal).sum() / (2 * step) - (v * h).sum()).abs()
                    a = float((y - q).abs().max())
                    b = float((g - h).abs().max())
                    assert a < 1e-14 and b < 1e-9 and fd < 2e-7
                    errors = np.maximum(errors, [a, b, float(fd)])
                count += x.numel()
                n += 1
    z = torch.zeros(2, 8, 2, dtype=torch.double, requires_grad=True)
    layer = lambda x: fast.calibrated(fast.calibrated(x, 0.02, 0.5, True), -0.02, 0.5, True)
    v = torch.randn_like(z)
    identity = torch.autograd.grad(layer(z), z, v)[0]
    residue = float(abs(identity - v).max())
    assert residue < 1e-10
    for d, g, r in (
        (z[:, :0], 0.02, 0.5),
        (z, 0.0, 0.5),
        (z, 0.02, 1.1),
        (z, 0.02, -0.2),
        (z.long(), 0.02, 0.2),
        (z.new_zeros(1, 9, 3), -0.02, 0.2),
        (z.detach() + torch.nan, 0.02, 0.1),
    ):
        try:
            fast.increments(d, g, r)
        except ValueError:
            pass
        else:
            raise AssertionError("profile acceptance")
    return dict(
        binary_wall=elapsed,
        first_grid_response=grid_time,
        profiles=setup,
        cases=n,
        values=count,
        errors=errors.tolist(),
        inverse_chain=residue,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    p.add_argument("--native", action="store_true")
    args = p.parse_args()
    dest = Path("nominal_native.json")
    if args.save:
        doc = run()
        dest.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
        print(doc)
    else:
        doc = json.loads(dest.read_text())
        assert doc["cases"] == 60 and doc["values"] == 4340 and len(doc["profiles"]) == 8
        assert (
            np.all(np.array(doc["errors"]) < [1e-14, 1e-9, 2e-7]) and doc["inverse_chain"] < 1e-10
        )
        if args.native:
            current = run()
            for name, v in current["profiles"].items():
                assert abs(doc["profiles"][name]["condition"] - v["condition"]) < 1e-7
