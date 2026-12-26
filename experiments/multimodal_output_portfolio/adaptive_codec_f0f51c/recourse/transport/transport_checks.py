"""CPU and CUDA checks for fresh twelve-step boundaries and their adjoints."""

import json
import math
import statistics
import time
from pathlib import Path

import torch
from qvi_torch import QVI, validate

from short import MAX, Short

F64 = torch.float64


def generate_case(device, seed, n, scale):
    g = torch.Generator().manual_seed(seed)

    def draw(*shape):
        return torch.randn(*shape, dtype=F64, generator=g).to(device)

    net = QVI(scale * draw(76), scale * draw(8, 6))
    x = draw(MAX + 1, n, 5).tanh().requires_grad_(True)
    return net, x, draw(MAX + 1, n, 8)


def delta(x, y):
    err = (x - y).abs().max().detach().item()
    if not math.isfinite(err):
        raise ArithmeticError("nan")
    return err


def parity(device, seed, n, scale):
    net, x, weight = generate_case(device, seed, n, scale)
    reduced = Short(net)
    states = net.begin(x[0])
    s = reduced.start(x[0])
    boundary = []
    other = []
    sizes = []
    errors = {
        "boundary": 0.0,
        "mass": 0.0,
        "frontier": 0.0,
        "moments": 0.0,
        "wait": 0.0,
        "gradient": 0.0,
    }

    def check(k, v):
        errors[k] = max(errors[k], v)

    for t in range(MAX + 1):
        if t:
            states = net.advance(states, x[t], 1)
            s = reduced.advance(s, x[t], 1)
        check("mass", validate(states))
        b, a, w, e = states
        if e.count_nonzero().item() or (t < 11 and w[:, :, 0].count_nonzero().item()):
            raise ArithmeticError("unexpected exit")
        boundary.append(b)
        other.append(s.b)
        sizes.append(s.size())
        check("boundary", delta(s.b, b))
        if t < MAX:
            check("moments", delta(s.moments, a @ reduced.map))
            check("wait", delta(s.wait, w @ net.waiting))
            if t < MAX - 1:
                check("frontier", delta(s.left, a[:, :, : MAX - 1 - t]))
    if sizes != [8 * (17 - t) for t in range(12)] + [8]:
        raise ArithmeticError("shape mismatch")
    params = (net.p, net.adapter, x)

    def objective(a):
        return (torch.stack(a) * weight).sum() / math.sqrt(n)

    u = objective(boundary)
    v = objective(other)
    du = torch.autograd.grad(u, params)
    dv = torch.autograd.grad(v, params)
    for left, right in zip(du, dv, strict=True):
        check("gradient", delta(left, right))
    if max(errors.values()) > 2e-11:
        raise ArithmeticError(errors)
    try:
        reduced.advance(s, x[-1], 1)
    except ValueError:
        pass
    else:
        raise ArithmeticError("horizon overrun")
    return {
        "n": n,
        "scale": scale,
        "seed": seed,
        "sizes": sizes,
        "errors": errors,
        "value": u.item(),
        "gradient_norms": [item.norm().item() for item in du],
    }


def rollout(net, short, x, mode):
    if mode == "compact":
        s = short.start(x[0])
    elif mode == "physical":
        s = net.begin(x[0])
    else:
        raise ValueError("method")
    values = []
    for t in (1, 5, 9):
        if mode == "compact":
            s = short.advance(s, x[t], 4)
            values.append(s.b)
        else:
            s = net.advance(s, x[t], 4)
            values.append(s[0])
    return torch.stack(values)


def measure(device, n, training, repeat):
    net, x, w = generate_case(device, 918 + n, n, 0.7)
    short = Short(net)
    modes = ("physical", "compact")
    params = (net.p, net.adapter, x)
    gpu = device == "cuda"

    def once(which):
        with torch.set_grad_enabled(training):
            y = rollout(net, short, x, which)
            value = (y * w[:3]).sum() / math.sqrt(n)
            if training:
                extra = torch.autograd.grad(value, params)
                return (value.detach(), *extra)
            return (value,)

    res = [once(method) for method in modes]
    err = max(delta(a, b) for a, b in zip(*res, strict=True))
    if err > 1e-10:
        raise ArithmeticError("bad block")
    check = res[0][0].item()
    del res
    if gpu:
        torch.cuda.synchronize()
    stats = {m: [] for m in modes}
    peaks = {m: [] for m in modes}
    for i in range(repeat):
        for m in modes[:: 1 if i % 2 == 0 else -1]:
            if gpu:
                torch.cuda.synchronize()
                start = torch.cuda.memory_allocated()
                torch.cuda.reset_peak_memory_stats()
            t = time.perf_counter()
            result = once(m)
            if gpu:
                torch.cuda.synchronize()
            elapsed = time.perf_counter() - t
            if gpu:
                peaks[m].append(torch.cuda.max_memory_allocated() - start)
            stats[m].append(elapsed)
            if abs(result[0].item() - check) > 1e-10:
                raise ArithmeticError("value drift")
            del result
    medians = {m: statistics.median(t) for m, t in stats.items()}
    return {
        "batch": n,
        "train": training,
        "absolute_error": err,
        "seconds": stats,
        "median": medians,
        "compact_over_physical": medians["compact"] / medians["physical"],
        "peak_extra": peaks,
        "value": check,
    }


def run(device, sz, repeat):
    torch.set_num_threads(1)
    result = {
        "device": device,
        "torch": str(torch.__version__),
        "sizes": sz,
        "repeat": repeat,
    }
    if device == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA required")
        result["gpu"] = torch.cuda.get_device_name()
        if "T4" not in result["gpu"]:
            raise RuntimeError("unexpected device")
        result["cuda"] = torch.version.cuda
    v = [
        parity(device, 19471 + i, n, s)
        for i, (n, s) in enumerate(
            ((7, 0.1), (47, 0.5), (113, 2.0), (33, 10.0), (16, 50.0))
        )
    ]
    result["parity"] = v
    result["profiles"] = [
        measure(device, n, f, repeat) for n in sz for f in (False, True)
    ]
    return result


if __name__ == "__main__":
    data = run("cuda", [64, 512, 2048, 8192], 8)
    with Path("result.json").open("x") as out:
        out.write(
            json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":"))
            + "\n"
        )
