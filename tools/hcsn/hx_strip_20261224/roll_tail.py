"""Saturation-safe boundary transmission, complete current inversion, and matrix recovery."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from roll_memory import design
from roll_phase import run, chart, unchart, constants, array_step
from roll_phase_box import Q, K, tone, tail_chart, memory, burst


def proof():
    t = tone(3 * K)

    def prime(z):
        v = 1 + (1 + t) * (z - 3)
        return (1 - t * t) / (v * v)

    top = Q("10.31")
    finish = tail_chart(top)
    # Include rounding to FP32 when inverting. The corrected inverse derivative
    # is (1-h)/[(1+h)(1-|m|)^2] beyond the two joins.
    far = finish + Q(1, 2**25)
    jac = (1 - t) / ((1 + t) * (1 - far) * (1 - far))
    assert jac.h < 25000 * K
    assert finish.h < (1 - Q(1, 4096)).l
    assert prime(Q("3.69")).h < Q(".0025").l
    assert prime(top).l > Q(1, 25000).h
    regions = memory(True)
    data = {}
    for w in (1, 2, 5):
        rows = burst(width=w, tail=True)
        assert len(rows) == (43 if w == 1 else 59)
        if w == 1:
            assert max(z[0][1] for z in rows) < 0.074
        else:
            assert min(z[0][0] for z in rows[1:9]) > 0.1
            assert min(z[4][0] for z in rows[3:7]) > 0.1
            assert rows[11][0][1] < 0 and max(z[0][1] for z in rows[12:]) < -0.1
        data[str(w)] = len(rows)
    return dict(
        upper=finish.h / K,
        inv_slope=jac.h / K,
        write_slope=prime(Q("3.69")).h / K,
        regions=regions,
        durations=data,
    )


def trajectory():
    g = torch.Generator().manual_seed(5147)
    x = torch.rand(2, 36, 1, dtype=torch.double, generator=g) * 0.5 - 0.25
    for t in (0, 8, 23, 28):
        x[:, t : t + 4] += 7 if t in (0, 23) else -7
    return x


def compare():
    z = torch.linspace(-10.31, 10.31, 4097, dtype=torch.double)
    z = torch.cat([z, torch.tensor([-3.0, 0.0, 3.0], dtype=torch.double)]).requires_grad_()
    m = chart(z, True)
    inv = unchart(m, True)
    g = torch.autograd.grad(inv.sum(), z)[0]
    assert (g - 1).abs().max() < 1e-10 and (z - inv).abs().max() < 1e-10
    out = {}
    for tail in (False, True):
        x = trajectory()
        real = run(x, tail=tail)[0]
        measurements = {}
        for dtype in (torch.float64, torch.float32, torch.float16, torch.bfloat16, None):
            name = str(dtype) if dtype else "native32"
            m = real.to(dtype).double() if dtype else run(x.float(), tail=tail)[0]
            saturated = int((m.abs() == 1).sum())
            err = None
            if not saturated:
                inv = run(m, tail=tail, inverse=True)[0]
                err = float((inv.double() - x).abs().max())
            measurements[name] = dict(saturated=saturated, error=err)
        out["tail" if tail else "standard"] = measurements
    assert out["tail"]["torch.float32"]["error"] < (25000 + 25.3) * 2**-25
    assert out["tail"]["native32"]["saturated"] == 0
    return out


def recover():
    bits, drive, ids, true = design()
    test = np.setdiff1d(np.arange(256), ids)
    # The operator receives these inputs and the quantized messages, never true weights.
    rot = np.linalg.qr(np.random.default_rng(7026).normal(size=(8, 8)))[0]
    x = bits @ rot
    cases = {}
    for tail, amp, steps, label in [
        (False, 1.0, 4, "standard"),
        (True, 1.0, 4, "tail"),
        (True, 1 / 7, 1, "pilot"),
    ]:
        d = torch.from_numpy(drive[ids] * amp)[:, None, :].expand(-1, steps, -1)
        exact = run(d, tail=tail)[0]
        for dtype in (torch.float64, torch.float32, torch.float16, torch.bfloat16):
            key = label + "_" + str(dtype).split(".")[1]
            m = exact.to(dtype).double()
            bad = int((m.abs() >= 1).sum())
            if bad:
                cases[key] = dict(saturated=bad)
                continue
            target = run(m, inverse=True, tail=tail)[0].mean(1).numpy()
            W = np.linalg.solve(amp * x[ids], target)
            current = x[test] @ W
            delta = float(abs(current - drive[test]).max())
            pred = run(torch.from_numpy(current)[:, None, :].expand(-1, 4, -1), tail=tail)[0]
            ref = run(torch.from_numpy(drive[test])[:, None, :].expand(-1, 4, -1), tail=tail)[0]
            item = dict(
                saturated=0,
                weight=float(abs(W - true).max()),
                drive=delta,
                message=float((pred - ref).abs().max()),
                matrix=W.tolist(),
            )
            if dtype in (torch.float32, torch.bfloat16, torch.float16):
                item["recall"] = delayed(current, bits[test], tail)
            cases[key] = item
    return cases


def delayed(current, sign, tail):
    rng = np.random.default_rng(9157)
    center = np.zeros_like(current)
    q = constants()[-1]
    z = (center, center + q, center + q, center)
    for t in range(4100):
        d = (current if t < 4 else 0.0) + rng.uniform(-0.2, 0.2, current.shape)
        m, z = array_step(d, z, tail=tail)
    return dict(right=int((m * sign > 0).all(1).sum()), margin=float((m * sign).min()))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    result = dict(proof=proof(), observations=compare(), weights=recover())
    print(result["observations"])
    for key, v in result["weights"].items():
        print(key, {k: w for k, w in v.items() if k != "matrix"})
    if args.save:
        args.save.write_text(json.dumps(result, allow_nan=False) + "\n")
    else:
        from check_roll_phase import compare as match

        match(result, json.loads(Path("roll_tail.json").read_text()))
