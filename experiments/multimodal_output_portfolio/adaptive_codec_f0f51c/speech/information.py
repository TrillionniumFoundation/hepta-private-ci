"""Manufactured, fully observed-after-A decision test with an exact NDU optimum.

No recordings or private features are needed. All four heads have equal quality
on each realized terminal, making the joint payoff exactly the tabulated one.
"""

import json
import time
from pathlib import Path

import torch
from control import Planner, T


def flow(value, price):
    # Delta = 1, f(y) = -0.025 tanh(y), marginal derivative in [.975, 1].
    return value - price - 0.025 * torch.tanh(value)


def data(n, seed, device):
    if n % 2:
        raise ValueError("paired law required")
    gen = torch.Generator().manual_seed(seed)
    root = 0.06 * torch.randn(n // 2, 259, dtype=T, generator=gen)
    root = root.repeat_interleave(2, 0)
    signal = torch.arange(n) % 2
    x = root[:, None, :].repeat(1, 4, 1)
    # A alone reveals the need for V. Neither root nor V can know it.
    x[:, 1, :16] = (2 * signal - 1)[:, None]
    x[:, 3, :16] = x[:, 1, :16]
    return x.to(device), signal.to(device)


def values(root, child, s):
    known = 0.95 - 0.35 * s.to(T)
    both = torch.full_like(known, 0.95)
    only_v = torch.full_like(known, 0.55)
    a, v = 1 / 64, 2 / 64
    after_a = torch.stack((known, flow(both, v)), 1)
    after_v = torch.stack((only_v, flow(both, a)), 1)
    leaf = torch.stack((after_a, after_v), 1)
    # Randomized child value is conditioned on the first result *before* applying
    # the previous nonlinear driver. Averaging over leaf drivers is different.
    carry = (child.softmax(2) * leaf).sum(2)
    offer = torch.stack(
        (torch.full_like(known, 0.1), flow(carry[:, 0], a), flow(carry[:, 1], v)), 1
    )
    return (root.softmax(1) * offer).sum(1).mean()


def optimum():
    f = lambda v, p: float(flow(torch.tensor(v, dtype=T), p))
    a, v = 1 / 64, 2 / 64
    precommit = [
        0.1,
        (f(0.95, a) + f(0.60, a)) / 2,
        f(0.55, v),
        f(f(0.95, v), a),
        f(f(0.95, a), v),
    ]
    adaptive = (f(max(0.95, f(0.95, v)), a) + f(max(0.60, f(0.95, v)), a)) / 2
    return {
        "fixed": max(precommit),
        "fixed_table": precommit,
        "adaptive": max(adaptive, *precommit),
        "strict_value": adaptive - max(precommit),
    }


def experiment(device):
    torch.set_num_threads(1)
    started = time.perf_counter()
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    x, s = data(384, 451, device)
    test, hidden = data(2048, 99077, device)
    bound = optimum()
    result = {
        "task": "observed-after-A-v1",
        "synthetic": True,
        "torch": str(torch.__version__),
        "device": device,
        "hardware": torch.cuda.get_device_name() if device == "cuda" else "CPU",
        "optimum": bound,
        "arms": {},
    }
    if bound["strict_value"] <= 0:
        raise AssertionError("no structural value")
    for name in ("open", "direct", "qvi"):
        m = Planner(name, 71).to(device)
        opt = torch.optim.AdamW(m.parameters(), lr=0.025, weight_decay=0.002)
        begin = time.perf_counter()
        for k in range(96):
            opt.zero_grad(set_to_none=True)
            value = values(*m.logits(x), s)
            (-value).backward()
            if k == 0:
                derivative = m.encoder.weight.grad.detach()
                direction = torch.sin(
                    torch.arange(derivative.numel(), device=device, dtype=T)
                ).reshape_as(derivative)
                direction = direction / direction.norm()
                predicted = float((derivative * direction).sum())
                sides = []
                with torch.no_grad():
                    saved = m.encoder.weight.clone()
                    for sign in (1.0, -1.0):
                        m.encoder.weight.copy_(saved + sign * 1e-4 * direction)
                        sides.append(float(-values(*m.logits(x), s)))
                    m.encoder.weight.copy_(saved)
                fd = abs((sides[0] - sides[1]) / 2e-4 - predicted)
                if not fd <= 1e-8:
                    raise AssertionError("driver gradient mismatch")
            torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0, error_if_nonfinite=True)
            opt.step()
        with torch.no_grad():
            r, c = m.logits(test)
            if r.device.type != device:
                raise AssertionError("wrong execution target")
            if not torch.equal(r[::2], r[1::2]) or not torch.equal(
                c[::2, 1], c[1::2, 1]
            ):
                raise AssertionError("future observation entered an earlier action")
            if name == "open" and not torch.equal(c[::2], c[1::2]):
                raise AssertionError("open loop saw information")
            score = float(values(r, c, hidden))
            fixed_or_opt = bound["fixed" if name == "open" else "adaptive"]
            if not score <= fixed_or_opt + 1.0e-12:
                raise AssertionError("ceiling exceeded")
            out = m.greedy(test)
            row = {
                "updates": 96,
                "new_pairs": len(test) // 2,
                "ndu": score,
                "gap_to_own_bound": fixed_or_opt - score,
                "first_directional_error": fd,
                "a_then_right_followup": int((out == 1 + 2 * hidden).sum()),
                "fit_and_eval_s": time.perf_counter() - begin,
            }
            result["arms"][name] = row
    result["wall_s"] = time.perf_counter() - started
    return result


if __name__ == "__main__":
    Path("result.json").write_text(
        json.dumps(experiment("cuda"), indent=2, allow_nan=False) + "\n"
    )
