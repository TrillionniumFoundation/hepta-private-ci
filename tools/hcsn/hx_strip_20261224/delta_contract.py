"""End-to-end gradient checks for contract-dependent centered transport."""

import json
import torch
from torch.nn.functional import cross_entropy

from delta_flow import CenteredFlow, CenteredNetwork
from hepta_flow import HeptaContinuousSpiking, BoundaryFlow


def measure(fn, inputs, direction, ref):
    q = fn(*inputs)
    grads = torch.autograd.grad((q * direction).sum(), inputs)
    if ref is None:
        return q.detach(), grads
    a, b = ref
    return dict(
        score=float((q - a).abs().max().detach()),
        vjp=[
            float((g - h).norm() / h.norm().clamp_min(1e-12)) for g, h in zip(grads, b, strict=True)
        ],
    )


def compare(unit, base):
    records = []
    for scale in (0.0, 1e-4, 0.01, 0.7, 6.0):
        for f in (0.0, 0.01, 1.0, 4.0):
            x = (torch.randn(11, 8, 9) * scale).requires_grad_()
            c = (torch.randn(9, 2) * f).requires_grad_()
            direction = torch.randn_like(x)
            target = measure(
                lambda x, c: base(x, c).message,
                (x.double().detach().requires_grad_(), c.double().detach().requires_grad_()),
                direction,
                None,
            )
            diff = measure(lambda x, c: unit(x, c) + unit.message_zero, (x, c), direction, target)
            assert max(diff["score"], *diff["vjp"]) < 3e-5, diff
            d = unit(x, c)
            torch.testing.assert_close(d[:, :4], unit(x[:, :4], c), atol=0, rtol=0)
            if f == 0:
                torch.testing.assert_close(d, unit(x), atol=0, rtol=0)
            records.append(dict(drive=scale, contract=f, **diff))
    return records


def network(depth, scale):
    net = HeptaContinuousSpiking(12, 6, 17, depth)
    with torch.no_grad():
        net.contract_logit.normal_(std=1.2)
    ref = HeptaContinuousSpiking(12, 6, 17, depth, dtype=torch.double)
    with torch.no_grad():
        for u, v in zip(ref.parameters(), net.parameters(), strict=True):
            u.copy_(v)
    centered = CenteredNetwork(net)
    assert all(p is q for p, q in zip(centered.parameters(), net.parameters(), strict=True))
    x = (torch.randn(20, 8, 12) * scale).requires_grad_()
    direction = torch.randn(20, 6)
    refargs = (x.double().detach().requires_grad_(), *ref.parameters())
    args = (x, *net.parameters())
    exact = measure(lambda x, *p: ref(x), refargs, direction, None)
    first = measure(lambda x, *p: net(x), args, direction, exact)
    second = measure(lambda x, *p: centered(x), args, direction, exact)
    assert max(second["score"], *second["vjp"]) < 0.00025, second
    optimizer = torch.optim.AdamW(centered.parameters(), lr=0.004)
    before = net.contract_logit.detach().clone()
    original = centered(x)
    loss = cross_entropy(original, torch.arange(20) % 6)
    loss.backward()
    assert all(p.grad.isfinite().all() and p.grad.norm() > 0 for p in net.parameters())
    optimizer.step()
    assert not torch.equal(before, net.contract_logit)
    assert not torch.equal(original, centered(x))
    return dict(depth=depth, scale=scale, direct=first, centered=second)


def run():
    torch.set_num_threads(1)
    torch.manual_seed(3984)
    op = CenteredFlow()
    ref = BoundaryFlow(dtype=torch.double)
    rows = compare(op, ref)
    nets = [network(d, s) for d in (1, 2, 4) for s in (0.0001, 0.6)]
    for wrong in (torch.zeros(2, 1), torch.zeros(2, 2, dtype=torch.double), torch.zeros(4, 2)):
        try:
            op(torch.zeros(7, 8, 2), wrong)
        except ValueError:
            continue
        raise AssertionError("bad contract")
    for net in (
        HeptaContinuousSpiking(8, 10, whiten=False),
        HeptaContinuousSpiking(8, 10, dtype=torch.double),
    ):
        try:
            CenteredNetwork(net)
        except ValueError:
            continue
        raise AssertionError("wrong network calibration")
    return dict(unit=rows, network=nets)


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
