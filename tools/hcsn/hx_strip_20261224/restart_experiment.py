"""Build with restart_package.py before execution. Full-path weight regression, device-resident."""

import ctypes as ct
from pathlib import Path
from time import perf_counter as clock
from statistics import median
import json
import random
import subprocess
import tempfile
import torch

# SOURCE_STUB


class Stream(Kernel):
    def __init__(self, device):
        super().__init__(device, torch.float32)
        if device.type == "cuda":
            self.context = PTR()
            checked(self.driver.cuCtxGetCurrent(ct.byref(self.context)), "primary context")
            if not self.context.value:
                raise RuntimeError("expected a materialized CUDA context")
        self.coeff = torch.cat(
            (
                torch.tensor(CONTRACT, dtype=torch.float64),
                torch.tensor(TABLE, dtype=torch.float64).flatten() / 2**32,
            )
        ).to(device=device, dtype=torch.float32)

    def run(self, x, op, tape=None):
        if self.device.type != "cuda":
            return self._run(x, op, tape)
        # A backward worker may start without the CUDA context that owns the module.
        cur = PTR()
        checked(self.driver.cuCtxGetCurrent(ct.byref(cur)), "query thread context")
        if cur.value == self.context.value:
            return self._run(x, op, tape)
        checked(self.driver.cuCtxPushCurrent_v2(self.context), "enter module context")
        try:
            return self._run(x, op, tape)
        finally:
            previous = PTR()
            checked(self.driver.cuCtxPopCurrent_v2(ct.byref(previous)), "restore thread context")
            if previous.value != self.context.value:
                raise RuntimeError("unexpected CUDA context change")

    def _run(self, x, op, tape=None):
        if (
            x.ndim != 3
            or x.device != self.device
            or x.dtype != torch.float32
            or x.layout != torch.strided
            or not 0 < x.numel() < 2**29
        ):
            raise ValueError("expect a nonempty dense BTD on the configured device")
        if op not in range(4):
            raise ValueError("unknown action")
        x = x.contiguous()
        out = torch.empty_like(x)
        t = x.shape[1]
        n = x.numel() // t
        if op == 1:
            tape = x.new_empty((3, *x.shape))
        if op in (1, 3):
            if (
                tape is None
                or tape.shape != (3, *x.shape)
                or not tape.is_contiguous()
                or tape.dtype != x.dtype
                or tape.device != self.device
            ):
                raise ValueError("tape must have three matching planes")
        args = [
            x.data_ptr(),
            self.coeff.data_ptr(),
            None if tape is None else tape.data_ptr(),
            out.data_ptr(),
            n,
            t,
            x.shape[2],
            op,
        ]
        # INVOKE_STUB
        return (out, tape) if op == 1 else out

    def __call__(self, x):
        if x.requires_grad and torch.is_grad_enabled():
            return PathFunction.apply(self, x)
        return self.run(x, 0)


class PathFunction(torch.autograd.Function):
    @staticmethod
    def forward(ctx, unit, x):
        out, tape = unit.run(x, 1)
        ctx.unit = unit
        ctx.save_for_backward(tape)
        return out

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, grad):
        return None, ctx.unit.run(grad, 3, ctx.saved_tensors[0])


def reference(x):
    # Separate tensor formulas, retaining the Q32 table in double.
    b, center, L, lo, y0, h, edge = CONTRACT
    tab = x.new_tensor(TABLE) / 2**32
    m = fb = 0.0
    result = []
    for v in x.unbind(1):
        d = v + fb
        t = d.tanh()
        a = 0.011 + 0.010 * t
        u = a.clamp_max(edge)
        y = 2 * u / (1 + (1 - 2 * b * u / 0.012).sqrt())
        z = torch.where(a < edge, (0.5 * y.square() / 0.012 - center) / L, t)
        one = torch.zeros_like(t)
        left = h * (
            0.6931471805599453
            - torch.logaddexp(one, -2 * d)
            + torch.log((0.010 / (center - lo)) * (y + y0) / (0.024 - b * (y + y0)))
        )
        right = torch.logaddexp(one, 2 * d) - 0.6931471805599453
        q = torch.where(
            d >= 0, right, torch.where(a < edge, left, h * torch.log1p(t.clamp_min(-0.3) / h))
        )
        result.append(q)
        r = z * 64 + 32
        index = r.floor().long().clamp(0, 95)
        s = (r - index).unsqueeze(-1)
        l0, l1 = tab[index], tab[index + 1]
        cp = (
            (1 + 2 * s) * (1 - s).square() * l0[..., :2]
            + s * (1 - s).square() * l0[..., 2:] / 64
            + s.square() * (3 - 2 * s) * l1[..., :2]
            - s.square() * (1 - s) * l1[..., 2:] / 64
        )
        c, p = cp.unbind(-1)
        m = 0.875 * m + 0.125 * c
        fb = 0.24 * p - 0.25 * m
    return torch.stack(result, 1)


def check(unit):
    g = torch.Generator().manual_seed(12317)
    u = (
        torch.randn(7, 19, 23, generator=g)
        * torch.tensor([0.01, 0.2, 1.0, 2.0, 4.0, 16.0, 128.0])[:, None, None]
    )
    v = torch.randn(*u.shape, generator=g)
    y = u.to(unit.device).detach().requires_grad_()
    y0 = u.double().detach().requires_grad_()
    a = unit(y)
    b = reference(y0)
    ga = torch.autograd.grad(a, y, v.to(y))[0].cpu()
    gb = torch.autograd.grad(b, y0, v.to(y0))[0]
    out = float((a.detach().cpu() - b.detach()).abs().max())
    grad = float((ga - gb).abs().max())
    inv = float((unit.run(a.detach(), 2).cpu() - u).abs().max())
    match = float((unit(y.detach()) - a.detach()).abs().max())
    assert max(out, grad, inv) < 0.0004 and match < 0.00001, (out, grad, inv, match)
    return dict(output=out, gradient=grad, inverse=inv, match=match)


def sync(unit):
    if unit.device.type == "cuda":
        torch.cuda.synchronize(unit.device)
    return clock()


def basis(x):
    # Normalized right factors from a double-precision tall Gram, cast after factorization.
    z = x.double()
    g = torch.linalg.cholesky(z.T @ z)
    eye = torch.eye(g.shape[0], device=g.device, dtype=g.dtype)
    h = torch.linalg.solve_triangular(g.T, eye, upper=True)
    return (z @ h).float(), h.float()


def fit(unit, q, right, target, key, steps):
    n, t, k = target.shape
    if key == "inverse":
        coef = q.T @ unit.run(target, 2).view(n * t, k)
    elif key == "literal":
        coef = q.T @ target.view(n * t, k)
    else:
        prev = coef = q.new_zeros((q.shape[1], k))
        for _ in range(steps):
            if key == "forward":
                r = unit((q @ coef).view(n, t, k)) - target
                new = coef - 0.573835 * (q.T @ r.view(n * t, k))
            else:
                tmp = (coef + 0.48 * (coef - prev)) if key == "momentum" else coef
                v = tmp.detach().requires_grad_()
                r = unit((q @ v).view(n, t, k)) - target
                grad = torch.autograd.grad(r, v, r.detach())[0]
                new = tmp - 0.23 * grad
            prev, coef = coef, new
    return right @ coef


METHODS = ["inverse", "literal", "forward", "bp", "momentum"]


def run_case(unit, seed, t, smoke):
    n, d, k = (32, 12, 8) if smoke else (1024, 64, 32)
    gen = torch.Generator(device=unit.device).manual_seed(seed + t)

    def rand(*shape):
        return torch.randn(*shape, generator=gen, device=unit.device)

    x = rand(n * t, d)
    truth = rand(d, k) / d**0.5
    base = unit((x @ truth).view(n, t, k))
    noise = 0.35 * rand(n, t, k)
    start = sync(unit)
    q, right = basis(x)
    setup = sync(unit) - start
    ident = float((q.T @ q - torch.eye(d, device=q.device)).abs().max())
    assert ident < 0.001
    jobs = [(a, f) for a in ("realizable", "noisy") for f in METHODS]
    rng = random.Random(seed + t)
    repeats = 1 if smoke else 5
    log = {job: [] for job in jobs}
    answers = {}
    for rep in range(repeats + 1):
        rng.shuffle(jobs)
        for a, f in jobs:
            target = base if a == "realizable" else base + noise
            start = sync(unit)
            w = fit(unit, q, right, target, f, 12)
            duration = sync(unit) - start
            if rep:
                log[(a, f)].append(duration)
                answers[(a, f)] = w
    rows = []
    for (a, f), times in log.items():
        w = answers[a, f]
        y = unit((x @ w).view(n, t, k))
        r = y - base
        if a == "noisy":
            r = r - noise
        weight = float((w - truth).norm() / truth.norm())
        error = float(r.norm() / base.norm())
        normalized = float(r.norm() / noise.norm())
        projected = float((q.T @ r.view(n * t, k)).norm() / base.norm())
        if a == "realizable" and f == "inverse":
            assert weight < 0.001 and error < 0.001
        if f == "forward":
            assert projected < 0.004 and (normalized < 1.218 if a == "noisy" else weight < 0.004)
        rows.append(
            dict(
                seed=seed,
                steps=t,
                n=n,
                inputs=d,
                outputs=k,
                kind=a,
                fit=f,
                seconds=times,
                median=median(times),
                setup=setup,
                orthogonal=ident,
                weight=weight,
                noise=normalized,
                error=error,
                projected=projected,
            )
        )
        print(seed, t, a, f, round(1000 * median(times), 4), error, flush=True)
    return rows


def experiment(smoke=False):
    if smoke:
        torch.set_num_threads(1)
    device = torch.device("cpu" if smoke else "cuda:0")
    start = clock()
    if not smoke:
        # Materialize the primary context before loading the NVRTC module via the driver.
        torch.zeros(1, device=device)
        torch.cuda.synchronize(device)
    unit = Stream(device)
    compile_time = sync(unit) - start
    checks = check(unit)
    # Preheat decomposition, operator and autograd on the same device.
    run_case(unit, 113, 8, True)
    warm = sync(unit) - start - compile_time
    print(compile_time, checks, warm, flush=True)
    cases = [(seed, t) for seed in ([73] if smoke else [73, 143, 193]) for t in (8, 32, 128)]
    random.Random(33009).shuffle(cases)
    rows = []
    for seed, t in cases:
        rows += run_case(unit, seed, t, smoke)
    return dict(
        device="cpu" if smoke else torch.cuda.get_device_name(),
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        compile=compile_time,
        warm=warm,
        check=checks,
        results=rows,
    )


if __name__ == "__main__":
    with open("restart_gpu.json", "w") as f:
        json.dump(experiment(), f, allow_nan=False, separators=(",", ":"))
