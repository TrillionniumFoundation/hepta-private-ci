"""Independent gradients, streaming and conservation, including non-rest input states."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from model import lif
from roll_bounds import report
from roll_cell import run, rest, table, invert, MODES
from roll_native import native, BASIC


def mass(d, p, s, r, t):
    x, a, j, c, l = t.unbind(-1)
    old = torch.cat([s[0][:, None], p[:, :-1]], 1)
    assert x.min() >= 0.1 and x.max() <= 0.3 and a.min() > 0.41 and (c >= 0).all()
    assert (l > 0).all() and (l <= 1).all() and (j >= 0).all() and (j <= a).all()
    _, u, v = s.unbind()
    entering = torch.cat([u[:, None], v[:, None], j], 1)[:, : j.size(1)]
    next_active = torch.cat([a[:, 1:], (1 - r[1] - r[2])[:, None]], 1)
    check = torch.cat([u[:, None], v[:, None], j], 1)[:, -2:].transpose(0, 1)
    assert torch.equal(check, r[1:]) and torch.equal(r[0], p[:, -1])
    z = run(d.new_zeros(1, 1, 1), trace=True)[2]
    center = 8 * z[..., 3] + 6 * (z[..., 4] - 1)
    expected = 0.35 * old + 0.65 * (8 * c + 6 * (l - 1) - center).tanh()
    err = max(
        float((expected - p).abs().max()), float((next_active - a + j - entering).abs().max())
    )
    assert err < 5e-14
    return err


def gradients(func, d, s, sizes, read, final):
    d = d.detach().requires_grad_()
    s = s.detach().requires_grad_()
    state = s
    rows = []
    for block in d.split(sizes, dim=1):
        y, state = func(block, state)
        rows.append(y)
    y = torch.cat(rows, dim=1)
    gd, gs = torch.autograd.grad((y, state), (d, s), (read, final))
    return [y.detach(), state.detach(), gd, gs]


def check_len(t, compiled):
    d = torch.randn(1, t, 3, dtype=torch.float64).clamp(-3, 3)
    s = torch.rand(3, 1, 3, dtype=torch.float64) * 0.18
    s[0] = 2 * s[0] - 0.2
    p, r, trace = run(d, s, trace=True)
    drift = mass(d, p, s, r, trace)
    rebuilt, end, k = invert(p.numpy(), s.numpy())
    error = abs(rebuilt - d.numpy()).max()
    assert error < 1e-11 and abs(end - r.numpy()).max() < 1e-13 and k == 0
    result = dict(frames=t, drift=drift, inverse=float(error))
    chunks = 1 if t == 1 else max(2, t // 7)
    read, final = torch.randn_like(d), torch.randn_like(s)
    ref = gradients(run, d, s, t, read, final)
    split = gradients(run, d, s, chunks, read, final)
    split_error = [float((a - b).abs().max()) for a, b in zip(ref, split)]
    # At a split, autograd sums the path and carry contributions in a different order.
    result["split64"] = split_error
    assert split_error[:2] == [0.0, 0.0] and max(split_error) < 64 * torch.finfo(d.dtype).eps
    if compiled:

        def test(n):
            return gradients(native, d.float(), s.float(), n, read.float(), final.float())

        a, b = test(t), test(chunks)
        assert all(torch.equal(x, y) for x, y in zip(a, b))
        errors = [float((x - y).abs().max()) for x, y in zip(ref, a)]
        result["native"] = errors
        assert max(errors) < 3e-4
    return result


def comparisons():
    err = {}
    for mode in (*MODES, *BASIC):
        d = torch.randn(3, 64, 5, requires_grad=True)
        w = torch.randn_like(d)
        if mode in MODES:
            ref = run(d, mode=mode)[0]
        elif mode == "lif":
            ref = lif(d)
        else:
            rows = []
            y = torch.zeros_like(d[:, 0])
            for x in d.unbind(1):
                y = 0.35 * y + 0.65 * x
                if mode == "tanh":
                    y = torch.tanh(y)
                rows.append(y)
            ref = torch.stack(rows, 1)
        out = native(d, mode=mode)[0]
        g, h = [torch.autograd.grad(z, d, w)[0] for z in (out, ref)]
        err[mode] = [float((out - ref).abs().max().detach()), float((g - h).abs().max())]
        assert max(err[mode]) < 2e-5
    return err


def checks(compiled=False):
    torch.manual_seed(73124)
    torch.set_num_threads(1)
    bounds = report()
    assert (
        bounds["reachable"]["dual"] < 3.3 and bounds["reachable"]["path_to_drive_over_cosh2"] < 167
    )
    if Path("roll_bounds.json").exists():
        saved = json.loads(Path("roll_bounds.json").read_text())
        for k in ("bounds", "reachable"):
            for j, v in bounds[k].items():
                assert abs(saved[k][j] - v) < 1e-9
    d = torch.randn(1, 5, 2, dtype=torch.float64, requires_grad=True)
    s = rest(d, table()).requires_grad_()
    assert torch.autograd.gradcheck(run, (d, s), atol=1e-7, rtol=2e-5)
    assert run(torch.zeros(1, 256, 3, dtype=torch.float64))[0].abs().max() < 1e-14
    for path in (np.full((1, 1, 1), np.nan), np.full((1, 1, 1), 2.0)):
        try:
            invert(path)
            raise AssertionError("invalid path accepted")
        except ValueError:
            pass
    return dict(
        lengths=[check_len(t, compiled) for t in (1, 8, 128, 4096)],
        arms=comparisons() if compiled else {},
        finite_difference=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", action="store_true")
    print(json.dumps(checks(parser.parse_args().native), indent=2, allow_nan=False))
