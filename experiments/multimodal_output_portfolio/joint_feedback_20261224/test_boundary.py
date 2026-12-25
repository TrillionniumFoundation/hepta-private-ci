"""Boundary values, chain rule, prefix state and price inversion on a deterministic fixture."""
import torch
from boundary_model import installed, process, fast, restart_log, CODES
from resource_opt import require


def run():
    torch.set_num_threads(1)
    print(installed()["commit"])
    torch.manual_seed(7512)
    x = torch.randn(24, 8, 13, dtype=torch.double)*1.4
    x.requires_grad_(True)
    v = torch.randn_like(x)
    price = restart_log.transmit(x)
    q = process(x, "q")
    d1, = torch.autograd.grad(price, x, v)
    d2, = torch.autograd.grad(q, x, v)
    err = (price-q).abs().max().item()
    jac = (d1-d2).abs().max().item()
    require(err < 1.e-6 and jac < 1.e-5, "direct price formula")
    a, carry = fast.run(x[:, :5])
    b, _ = fast.run(x[:, 5:], state=carry)
    y = torch.cat((a, b), 1)
    grad, = torch.autograd.grad(y, x, v)
    require(torch.equal(q, y) and (grad-d2).abs().max() < 1.e-11, "stream")
    with torch.no_grad():
        inv = (fast.run(q, "read")[0]-x).abs().max().item()
        require(inv < 1.e-10, "linear drive recovery")
    direction = torch.randn_like(x)
    largest = 0.
    for code in CODES:
        p = process(x, code)
        d, = torch.autograd.grad(p, x, v)
        h = 1.e-6
        with torch.no_grad():
            approx = ((process(x+h*direction, code)-process(x-h*direction, code))*v).sum()/(2.*h)
        relative = abs(float((d*direction).sum()-approx))
        largest = max(largest, relative)
    print("formula, Jacobian, recovery, finite differences", err, jac, inv, largest)
    require(largest < 2.e-6, "VJP")


if __name__ == "__main__":
    run()
