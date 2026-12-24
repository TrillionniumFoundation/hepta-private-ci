"""Check end-to-end derivatives, clipping contacts, causality and solver failures."""

import json
import torch
from torch.func import functional_call

from model import CALL, PANIC, Encoder, Fields, flow
from write import inverse, solve


def check():
    torch.set_num_threads(1)
    torch.manual_seed(1224)
    torch.set_default_dtype(torch.float64)
    model = Encoder(3, steps=4, width=3)
    x = torch.randn(3, 4, 3)
    target = torch.randn(3, 10)
    params = dict(model.named_parameters())
    names = list(params)
    inputs = [v.detach().requires_grad_() for v in [x] + list(params.values())]

    def loss(*ts):
        y = functional_call(model, dict(zip(names, ts[1:])), ts[0])
        return (y * target).mean()

    derivatives = torch.autograd.grad(loss(*inputs), inputs)
    errors = {}
    with torch.no_grad():
        for k, t, g in zip(["input"] + names, inputs, derivatives):
            if not g.isfinite().all() or g.norm() == 0:
                raise AssertionError(k)
            num = torch.empty_like(t)
            for j in range(t.numel()):
                value = t.view(-1)[j].item()
                t.view(-1)[j] = value + 1e-6
                plus = loss(*inputs)
                t.view(-1)[j] = value - 1e-6
                minus = loss(*inputs)
                t.view(-1)[j] = value
                num.view(-1)[j] = (plus - minus) / 2e-6
            errors[k] = (g - num).abs().max().item()
    fields = Fields()
    # For the inverse, derivatives of each cubic are a convex combination of
    # its three consecutive ordinate differences times 3*n.
    q = fields.ctrl @ torch.tensor([CALL, PANIC])
    deriv = 3 * len(q) * q.diff(dim=1)[15:118]
    if not (deriv.max() < 0 and max(errors.values()) < 2e-7):
        raise AssertionError((deriv.max(), errors))
    code = torch.rand(10, 8, 24) * 0.096 - 0.048
    drive = inverse(fields, code)
    actual, last, _ = flow(fields, drive)
    torch.testing.assert_close(0.1 * actual, code, rtol=0, atol=1e-12)
    for bad in (code + 1, code - 1, torch.full_like(code, float("nan"))):
        try:
            inverse(fields, bad)
        except ValueError:
            pass
        else:
            raise AssertionError("accepted an unreachable target")
    prefix, state, _ = flow(fields, drive[:, :5])
    suffix, end, _ = flow(fields, drive[:, 5:], state=state)
    torch.testing.assert_close(torch.cat([prefix, suffix], 1), actual, atol=0, rtol=0)
    torch.testing.assert_close(last, end, atol=0, rtol=0)
    altered = drive.clone()
    altered[:, 5:] += 100
    torch.testing.assert_close(flow(fields, altered)[0][:, :5], prefix, rtol=0, atol=0)
    zeros = torch.zeros(1, requires_grad=True)
    contact = fields(zeros)
    for y in contact[0]:
        if torch.autograd.grad(y, zeros, retain_graph=True)[0].abs().max() != 0:
            raise AssertionError("contact slope")
    torch.testing.assert_close(contact, torch.tensor([[0.0, 1.0]]), rtol=0, atol=0)
    # A constant key with conflicting values cannot implement both requests.
    w, b = solve(torch.ones(2, 1), torch.tensor([[1.0], [-1.0]]), 0.01)
    if w.abs().max() + b.abs().max() != 0:
        raise AssertionError("wrong projection onto constant keys")
    return dict(
        coordinates=sum(t.numel() for t in inputs),
        max_errors=errors,
        inverse_derivative_bounds=[float(deriv.min()), float(deriv.max())],
        inverse_residual=float((0.1 * actual - code).abs().max()),
        contact_and_chunk_and_causality=True,
        unreachable_rejected=True,
    )


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
