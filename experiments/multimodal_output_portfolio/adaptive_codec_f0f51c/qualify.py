"""Compare every QVI state coordinate and full VJP against the frozen NumPy implementation."""

import json
import math
import platform
import time
from pathlib import Path
import numpy as np
import torch
import qvi_batch as ref
from qvi_torch import QVI, flat, validate


def check(device):
    start = time.perf_counter()
    rng = np.random.default_rng(926035)
    results = []
    for n, length in [(3, 0), (4, 1), (12, 9), (20, 32), (6, 65)]:
        p = rng.normal(0, 0.32, 76)
        adapter = rng.normal(0, 0.55, (8, 6))
        x = rng.standard_normal((n, 5))
        terminal = ref.State(
            *(
                rng.normal(0, 0.12, size=y.shape)
                for y in ref.initial_state(p, x, adapter).arrays()
            )
        )
        trace = ref.rollout(p, x, length, adapter=adapter)
        pbar, xb, bar = ref.pullback(trace, np.zeros((length + 1, n, 8)), terminal)
        pi, xi, ai = ref.initial_pullback(p, x, adapter, trace.initial, bar)

        def t(v):
            return torch.tensor(v, device=device, dtype=torch.float64)

        m = QVI(t(p), t(adapter))
        inp = t(x).requires_grad_()
        state = m.begin(inp)
        final = m.advance(state, inp, length)
        mass_error = validate(final)
        out = flat(final)
        if out.device.type != device:
            raise AssertionError("wrong hardware")
        loss = (out * t(terminal.flat())).sum()
        gp, ga, gx = torch.autograd.grad(loss, (m.p, m.adapter, inp))
        # Perturb the graph independently of both adjoints.
        dirs = [rng.normal(size=v.shape) for v in (p, adapter, x)]
        step = 1e-5

        def directional(h):
            pp, aa, xx = [v + h * d for v, d in zip((p, adapter, x), dirs)]
            return (
                ref.rollout(pp, xx, length, adapter=aa).state(length).flat()
                * terminal.flat()
            ).sum()

        fd = (directional(step) - directional(-step)) / (2 * step)
        actual = sum(
            float((g * t(d)).sum().detach().cpu()) for g, d in zip((gp, ga, gx), dirs)
        )

        def delta(v, r):
            return float(np.max(np.abs(v.detach().cpu().numpy() - r)))

        errors = dict(
            state=delta(out, trace.state(length).flat()),
            p=delta(gp, pbar + pi),
            adapter=delta(ga, ai),
            input=delta(gx, xb.sum(0) + xi),
            mass=mass_error,
            directional=abs(fd - actual),
        )
        if not all(
            math.isfinite(e) and e < (1e-6 if k == "directional" else 2e-10)
            for k, e in errors.items()
        ):
            raise ArithmeticError(errors)
        results.append(dict(length=length, n=n, errors=errors))
    if device == "cuda":
        torch.cuda.synchronize()
    return dict(
        device=device,
        hardware=torch.cuda.get_device_name()
        if device == "cuda"
        else platform.machine(),
        torch=str(torch.__version__),
        numpy=np.__version__,
        python=platform.python_version(),
        wall_s=time.perf_counter() - start,
        cases=results,
    )


if __name__ == "__main__":
    Path("result.json").write_text(
        json.dumps(check("cuda"), indent=2, allow_nan=False) + "\n"
    )
