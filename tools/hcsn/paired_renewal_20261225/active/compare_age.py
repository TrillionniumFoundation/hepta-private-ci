"""Independent comparison of materialized two-wire BP and a collapsed direct reverse sweep."""

from pathlib import Path
import json, time
import numpy as np
import torch
from device_age import SHAPES, inputs, oracle, compare
from paired import CURVE, kernel, speed
from maturity import packet, receiver
from age_bounds import direct, stream


def run():
    torch.set_num_threads(1)
    out = []
    table = np.array(CURVE["pieces"], dtype=np.float32)
    for b, t in SHAPES:
        x, g = inputs(b, t)
        ref, delta = oracle(x, g, table)
        result = {"b": b, "t": t}
        for dtype in [torch.float32, torch.float64]:
            u = torch.tensor(x, dtype=dtype, requires_grad=True)
            z = torch.tensor(g, dtype=dtype)
            start = time.perf_counter()
            v = speed(u, torch.tensor(table, dtype=dtype))
            k = kernel(t, v)
            p = receiver(packet(v, "hybrid", k), "hybrid")
            (grad,) = torch.autograd.grad(p, u, z)
            r = dict(
                observed=time.perf_counter() - start,
                primal=compare(p.detach().numpy(), ref),
                adjoint=compare(grad.detach().numpy(), delta),
            )
            if not r["primal"]["max"] < 1.0e-5 or not r["adjoint"]["max"] < 1.0e-4:
                raise ArithmeticError(r)
            if dtype == torch.float64:
                wire, _ = direct(v.detach(), mode="hybrid")
                raw, _ = stream(wire, mode="hybrid")
                r["direct"] = compare(raw.numpy(), ref)
                assert r["direct"]["max"] < 1.0e-10 and r["adjoint"]["max"] < 1.0e-9
            result[str(dtype)] = r
        out.append(result)
    return out


if __name__ == "__main__":
    data = run()
    Path("compare_age.json").write_text(
        json.dumps(data, indent=1, allow_nan=False) + "\n"
    )
