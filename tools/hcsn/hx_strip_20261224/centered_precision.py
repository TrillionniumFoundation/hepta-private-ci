"""Check the same FP32 signal after moving the population computation to differences."""

import json
import torch

from boundary_decoder import LocalDecoder
from delta_flow import CenteredFlow
from roundoff import trial


def extra(operator):
    def generate(ref, low, u):
        y = operator(u)
        yield "centered", y, low.J
        v = torch.linalg.solve_triangular(low.J, y, upper=False)
        # Supply equivalent messages so the same scorer decodes all three cases.
        for i in range(2):
            v = v + torch.linalg.solve_triangular(low.J, y - operator(v), upper=False)
            yield f"correction{i+1}", low.J @ v, low.J

    return generate


def check(op):
    torch.manual_seed(328)
    ref = LocalDecoder()
    legacy = LocalDecoder(dtype=torch.float)
    probes = []
    for a in [0, 0.0001, 0.001, 0.01, 0.2, 0.85, 6.0]:
        x = (a * torch.randn(13, 8, 4)).requires_grad_()
        v = x.double().detach().requires_grad_()
        u = op(x)
        y = ref.operator(v) - ref.base
        other = legacy.operator(x) - legacy.base
        torch.testing.assert_close(op(x[:, :5]), u[:, :5], rtol=0, atol=0)
        b = torch.randn_like(x)
        diff = lambda a: float((a - y).detach().abs().max())

        def grad(q, t):
            return torch.autograd.grad((q * b).sum(), t)[0]

        t = grad(y, v)
        relative = lambda z: float((t - grad(z, x)).norm() / t.norm())
        row = dict(
            scale=a,
            delta=diff(u),
            direct=diff(other),
            gradient=relative(u),
            direct_gradient=relative(other),
        )
        if a == 0:
            assert not u.count_nonzero()
        assert row["delta"] < 1e-5 and row["gradient"] < 1e-5
        probes.append(row)
    for x in [torch.zeros(1, 8, 1, dtype=torch.double), torch.zeros(2, 9, 2), torch.empty(2, 0, 1)]:
        try:
            op(x)
        except ValueError:
            continue
        raise AssertionError("invalid input")
    return probes


if __name__ == "__main__":
    torch.set_num_threads(1)
    op = CenteredFlow()
    checkup = check(op)
    data = trial(extra(op))
    data["checks"] = checkup
    print(json.dumps(data, indent=1, allow_nan=False))
