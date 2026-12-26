"""Matched full-menu VJPs on supplied gradients. CUDA runs use no external inputs."""

import itertools
import json
import time
from pathlib import Path

import numpy as np
import torch
from generator import Generator, ancestors
from losses import continuous
from policy_tree import MENU

import retained

METHODS = ("full", "replay", "predict")
SITUATIONS = ("start", "audio", "one_eighth", "switch", "wide")
KEYS = ("forward_ms", "backward_ms", "elapsed_ms", "host_ms")


def fixture(n, device):
    rng = np.random.default_rng(22017)
    tile = rng.normal(0, 0.04, (n, 2, 5, 8, 8))
    mse = (tile**2).mean((3, 4)) + rng.uniform(0.0002, 0.005, (n, 2, 5))
    arrays = {
        "x": rng.standard_normal((n, 4, 260)),
        "tile": tile,
        "mse": mse,
        "allowed": np.ones((n, 9), dtype=bool),
        "target": rng.uniform(0.0, 2.0, (n, 4, 16)),
        "label": rng.integers(0, 9, n, dtype=np.int64),
    }
    return {key: torch.as_tensor(a, device=device) for key, a in arrays.items()}


def make_weights(n, j):
    w = np.zeros((n, len(MENU)))
    w[:, j] = 1 / n
    return w


def covers(n, case):
    w = make_weights(n, 5)
    w[::2, 10] = 0.25 / n
    w[::2, 5] = 0.75 / n
    keep = ancestors(w)
    if case == "start":
        w = make_weights(n, 0)
        keep = ancestors(w)
    elif case == "audio":
        pass
    elif case == "one_eighth":
        w[::8, 69] = 0.5 / n
        w[::8, 5] -= 0.5 / n
    elif case == "switch":
        w = make_weights(n, 20)
    elif case == "wide":
        w = 0.5 * (make_weights(n, 31) + make_weights(n, 43))
        keep = ancestors(w)
    else:
        raise ValueError("unknown support")
    return keep, w


def sync(cuda):
    if cuda:
        torch.cuda.synchronize()


def apply(model, batch, keep, w, method):
    cuda = batch["x"].is_cuda
    model.zero_grad(set_to_none=True)
    sync(cuda)
    if cuda:
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated()
    start = time.perf_counter()
    clock = time.process_time()
    if method == "full":
        u, _ = continuous(model, batch)
    elif method == "replay":
        with torch.no_grad():
            u, _ = continuous(model, batch)
    elif method == "predict":
        u = retained.retained(model, batch, keep)
    else:
        raise ValueError("method")
    sync(cuda)
    pivot = time.perf_counter()
    err = 0.0
    calls = np.zeros(5, dtype=int)
    active = np.ones_like(keep)
    if method == "full":
        u.backward(-u.new_tensor(w))
    elif method == "replay":
        active = ancestors(w)
        calls = active.sum(0)
        v, _ = continuous(model, batch, active)
        r, j = np.nonzero(w)
        err = (u[r, j] - v.detach()[r, j]).abs().max().item()
        v.backward(-v.new_tensor(w))
    else:
        active = keep
        stats = retained.backward(model, batch, keep, u, w)
        err = stats["deviation"]
        calls = np.asarray(stats["extra_states"])
    retained.explicit_zeros(model)
    sync(cuda)
    end = time.perf_counter()
    cost = time.process_time() - clock
    data = {
        "time": [1000 * x for x in (pivot - start, end - pivot, end - start, cost)],
        "replay_error": err,
        "extra": calls.tolist(),
        "with_graph": active.sum(0).tolist(),
        "peak_extra_bytes": torch.cuda.max_memory_allocated() - base if cuda else None,
    }
    if method == "predict":
        data["with_graph"] = (active.sum(0) + calls).tolist()
    if not err <= 1e-12:
        raise ArithmeticError("incorrect replay")
    gradient = torch.cat([p.grad.ravel() for p in model.parameters()])
    return u.detach().clone(), gradient.detach(), data


def matched(model, batch, keep, w):
    initial, grad, _ = apply(model, batch, keep, w, "full")
    result = {}
    for method in METHODS:
        out, v, entry = apply(model, batch, keep, w, method)
        torch.testing.assert_close(out, initial, atol=1e-12, rtol=1e-12)
        torch.testing.assert_close(v, grad, atol=2e-13, rtol=1e-9)
        result[method] = {
            **entry,
            "time": [],
            "delta_u": (out - initial).abs().max().item(),
            "delta_grad": (v - grad).abs().max().item(),
        }
    for order in itertools.permutations(METHODS):
        for method in order:
            out, v, data = apply(model, batch, keep, w, method)
            item = result[method]
            torch.testing.assert_close(out, initial, atol=1e-12, rtol=1e-12)
            torch.testing.assert_close(v, grad, atol=2e-13, rtol=1e-9)
            item["time"].append(data["time"])
            item["delta_grad"] = max(item["delta_grad"], (v - grad).abs().max().item())
            if data["peak_extra_bytes"] is not None:
                item["peak_extra_bytes"] = max(
                    data["peak_extra_bytes"], item["peak_extra_bytes"]
                )
    for item in result.values():
        item["median"] = np.median(item["time"], axis=0).tolist()
    return result


def run(device):
    torch.set_num_threads(1)
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    start = time.perf_counter()
    models = {k: Generator(k, 17).to(device) for k in ("hepta", "direct")}
    data = {}
    for size in (128, 1024):
        batch = fixture(size, device)
        for name, model in models.items():
            if next(model.parameters()).device.type != device:
                raise ValueError("device")
            for case in SITUATIONS:
                key = f"{name}-{size}-{case}"
                keep, w = covers(size, case)
                data[key] = matched(model, batch, keep, w)
    return {
        "synthetic": True,
        "torch": str(torch.__version__),
        "device": device,
        "hardware": torch.cuda.get_device_name() if device == "cuda" else "CPU",
        "keys": KEYS,
        "runs": data,
        "wall": time.perf_counter() - start,
    }


if __name__ == "__main__":
    Path("result.json").write_text(json.dumps(run("cuda"), allow_nan=False) + "\n")
