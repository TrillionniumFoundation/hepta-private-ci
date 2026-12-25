"""Independent dense replay with two genuine repriced-boundary handoffs."""

import json, sys, math
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F
from paired import propagate, decode, CURVE, speed, invert_speed
from quotes import Q0, DQ, boundary, recover, velocity
from sparse_write import BYTE_CAP, COEFF_BYTES, Table, predict
from sparse_panel import build, stamp


DT = torch.float64


def signed(bits):
    return 2 * ((bits.unsqueeze(-1) >> torch.arange(7)) & 1).to(DT) - 1


def matrix(net):
    c = torch.from_numpy(net.codes.astype(np.int64))
    n = c >> 28
    bit = signed((c[:, None] >> (7 * torch.arange(4))) & 127)
    rows = (bit * (torch.arange(4) < n[:, None]).unsqueeze(-1)).flatten(1)
    head = torch.zeros((len(rows), 128), dtype=DT)
    ids = np.repeat(np.arange(len(rows)), np.diff(net.ptr).astype(np.int64))
    head[ids, torch.tensor(net.labels.astype(np.int64))] = torch.tensor(
        net.values, dtype=DT
    )
    return rows, 7 * n, head, torch.tensor(net.bias, dtype=DT)


def move(v, physical):
    y = propagate(v)[0]
    if physical:
        quotes = boundary(Q0 + DQ * y)
        out = recover(quotes)
    else:
        out = decode(y)
    return out


def invert(v):
    a = torch.full_like(v, -2)
    b = torch.full_like(v, 2)
    for _ in range(57):
        x = (a + b) / 2
        l = velocity(x, x.new_tensor(Q0)) < v
        a, b = torch.where(l, x, a), torch.where(l, b, x)
    return (a + b) / 2


def logits(params, input_drive, height, physical=True, renorm=True, piecewise=False):
    w, l, h, bias = params
    table = torch.tensor(CURVE["pieces"], dtype=input_drive.dtype)

    def omega(u):
        return speed(u, table) if piecewise else velocity(u, u.new_tensor(Q0))

    high = (
        height.new_tensor(2.0)
        if height.item() == 1
        else (invert_speed(height, table) if piecewise else invert(height))
    )
    # Layer 1. Only the two repriced coordinates, no raw token, are delivered.
    recovered = (2 * move(omega(input_drive), physical) - 1) / 0.8
    pad = F.pad(recovered, (0, 0, 3, 0))
    drive = torch.cat(
        [pad[:, 3 - j : 3 - j + input_drive.size(1)] for j in range(4)], -1
    )
    dist = l - drive @ w.T
    # Layer 2. Current impulses are again recovered by adjacent boundary pairs.
    v = move(omega(high - 3 * dist), physical)
    return F.log_softmax(bias + (v / (height if renorm else 1)) @ h, -1)


def test(path):
    torch.set_num_threads(1)
    _, table, panels, info = build(path)
    compact = Table.unpack(table.under(BYTE_CAP - COEFF_BYTES, "yield").pack())
    params = matrix(compact)
    info = {"rows": len(compact.codes), "cases": []}
    x, y = (a[:1] for a in panels["confirmation"])
    target = signed(x) * 0.4 + 0.5
    u = invert(target)
    h0 = invert(torch.tensor(0.5, dtype=DT))
    h = h0.detach().requires_grad_()
    centergrad = torch.autograd.grad(velocity(h, h.new_tensor(Q0)), h)[0]
    info.update(
        center=float(h0),
        derivative=float(centergrad),
        codes=invert(torch.tensor([0.1, 0.9], dtype=DT)).tolist(),
    )
    pred = predict(compact, x.numpy().ravel())
    for height, normalize in [(1.0, True), (0.999, False), (0.5, True)]:
        ref = pred if normalize else predict(compact, x.numpy().ravel(), height)
        stamp0 = stamp()
        q = torch.tensor(height, dtype=DT)
        logp = logits(params, u, q, renorm=normalize)
        err = float(np.max(abs(logp.numpy()[0] - ref)))
        if err > 1.0e-7:
            raise ArithmeticError(err)
        info["cases"].append(
            dict(
                height=height,
                normalized=normalize,
                time=(stamp() - stamp0).tolist(),
                words=2 * (7 + len(compact.codes)) * u.size(1),
                max_log_error=err,
                bpb=float(F.nll_loss(logp[0], y[0]) / math.log(2)),
            )
        )
    table = torch.tensor(CURVE["pieces"], dtype=DT)
    for dtype, tag in ((torch.float32, "table32"), (torch.float64, "table64")):
        c = tuple(t.to(dtype) for t in params)
        z = invert_speed(target, table).to(dtype)
        out = logits(c, z, z.new_tensor(0.5), physical=False, piecewise=True)
        info[tag] = dict(
            max_log_error=float(abs(out[0].numpy() - pred).max()),
            changes=int(np.sum(out[0].argmax(-1).numpy() != pred.argmax(-1))),
        )

    # BP through inverse coordinates. Compare with a true fixed-coupon oracle
    # which does bisection at both handoffs and has no autograd path.
    def loss(z, physical, height):
        logp = logits(params, z, z.new_tensor(height), physical=physical)
        return F.nll_loss(logp[0], y[0])

    z = u.detach().requires_grad_()
    g = torch.autograd.grad(loss(z, False, 0.5), z)[0]
    saturated = torch.autograd.grad(loss(z, False, 1.0), z)[0]
    d = g / g.norm()
    eps = 2.0e-6
    expected = float((g * d).sum())
    numerical = float(
        (loss(u + eps * d, True, 0.5) - loss(u - eps * d, True, 0.5)) / (2 * eps)
    )
    info.update(
        fd=numerical,
        backward=expected,
        saturated=float(saturated.norm()),
        relative=abs(numerical / expected - 1),
    )
    if not expected > 1e-6 or info["relative"] > 2e-5 or info["saturated"] != 0:
        raise ArithmeticError(info)
    return info


if __name__ == "__main__":
    result = test(sys.argv[1])
    print(result)
    Path("sparse_boundary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
