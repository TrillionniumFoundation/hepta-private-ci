"""Independent pricing, stability, pulse memory, gradient and chunking checks."""
import json
import math

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq, minimize_scalar
import torch

from cell import B, ALPHA, A, U, W, K, RECOVERY, D1, D2, GAIN, Encoder, flow, channels, contract


def price(x):
    # Independent half-line Green integral for equity and first-hit density for debt.
    def loss(y):
        if y == 0:
            return D2 - RECOVERY
        def integrand(t):
            density = y / math.sqrt(4 * math.pi * t**3) * math.exp(-y*y/(4*t))
            return density * math.exp(-9*t) * (D2-RECOVERY + 4*t*(D1-RECOVERY))
        # Resolve the narrow O(y²) hit-time mode next to the wall in log time.
        return quad(lambda v: integrand(math.exp(v)) * math.exp(v),
                    2*math.log(y)-9, 5, epsabs=1e-14, epsrel=1e-12)[0]

    def green(y):
        h = (math.exp(-2*abs(x-y)) - math.exp(-2*(x+y))) / 4
        return h * (3*B*math.exp(y) - K - 2*loss(y))
    e = sum(quad(green, lo, hi, epsabs=2e-12, epsrel=1e-11)[0] for lo, hi in [(0, x), (x, 50)])
    return e / (B*math.exp(x)), loss(x)/(D2-RECOVERY)


def stats(x):
    y = max(x, 0.)
    z = math.exp(-y)
    c = 1 + (-K*z/4 + A*z**3 + (U+W*y)*z**4)/B
    dc = (K*z/4 - 3*A*z**3 + (W - 4*(U+W*y))*z**4)/B
    p, dp = (1+3*y)*z**3, -9*y*z**3
    f = (0.625+0.5*x)*z*z if x >= 0 else 1-0.375*math.exp(2*x)
    df = -(0.75+y)*math.exp(-2*abs(x))
    r = 0.5/(0.5+f)
    t = (3*c+9*p+4*r*f)/16
    dt = (3*dc+9*dp+4*r*r*df)/16
    partial = (3*dc+9*dp+4*r*df)/16
    return t, dt, r, f, df, partial


def folds(g=3.0):
    critical = minimize_scalar(lambda x: stats(x)[1], bounds=(0, 1.2), method="bounded")
    stationary = lambda x: x + g * stats(x)[0]
    d = lambda x: 1 + g * stats(x)[1]
    a, b = brentq(d, -2, critical.x), brentq(d, critical.x, 4)
    offset = (stationary(a) + stationary(b))/2
    roots = []
    for lo, hi in [(-4,a),(a,b),(b,4)]:
        x = brentq(lambda v: stationary(v) - offset, lo, hi)
        t, _, r, f, df, partial = stats(x)
        jac = [[0.25-0.75*g*partial, 0.75*f/4], [g*r*df, 0.5-f]]
        roots.append(dict(margin=x, boundary=t, ready=r, radius=max(abs(np.linalg.eigvals(jac)))))
    assert [r["radius"] < 1 for r in roots] == [True, False, True]
    drive = torch.full((2049,), 0.825-offset, dtype=torch.double)
    drive[1:6] += 3
    drive[1025:1030] -= 3
    state = tuple(torch.tensor(roots[-1][k], dtype=torch.double) for k in ("boundary", "ready"))
    bs, _, js = flow(drive, state, g)
    assert abs(bs[1024]-roots[0]["boundary"]) < 1e-11
    assert abs(bs[-1]-roots[-1]["boundary"]) < 1e-11
    return dict(g=g, critical_local=-1/critical.fun, offset=offset, roots=roots,
                pulse_readback=bs[[0,6,1024,1030,-1]].tolist(), peak_event=float(js.max()))


def check():
    torch.set_num_threads(1)
    torch.manual_seed(17)
    assert 0 < ALPHA < 1 and min(A,U,W) > 0 and 4*U > W
    x = torch.tensor([.05,.2,.4,.8,1.6,3.2], dtype=torch.double)
    ref = np.array([price(z) for z in x.tolist()])
    error = float(np.max(abs(ref - torch.stack(channels(x)[:2], dim=1).numpy())))
    assert error < 1e-9, error
    at = torch.tensor(0., dtype=torch.double, requires_grad=True)
    slopes = [torch.autograd.grad(s, at, retain_graph=True)[0].item() for s in channels(at)]
    assert np.allclose(slopes, (0.,0.,-0.75), atol=1e-14)
    d = torch.randn(6, 2, 3, dtype=torch.double, requires_grad=True)
    assert torch.autograd.gradcheck(lambda v: flow(v)[0], (d,))
    model = Encoder(3, 4).double()
    example = torch.randn(9, 3, 3, dtype=torch.double)
    y = model(example)[0]
    first, state = model(example[:3])
    last = model(example[3:], state)[0]
    torch.testing.assert_close(torch.cat([first, last]), y)
    loss = y.square().mean()
    params = list(model.parameters())
    gradients = torch.autograd.grad(loss, params)
    differences = []
    with torch.no_grad():
        for p, grad in zip(params, gradients):
            for i in range(p.numel()):
                cell = p.view(-1)
                v = cell[i].item()
                def value(delta):
                    cell[i] = v + delta
                    return model(example)[0].square().mean().item()
                g = (value(1e-6)-value(-1e-6))/2e-6
                cell[i] = v
                differences.append(abs(g-grad.flatten()[i].item()))
    assert max(differences) < 2e-8
    return dict(contract=[str(c) for c in contract()], alpha=ALPHA,
                price_error=error, contact_slopes=slopes, temporal_gradcheck=True,
                stacked_parameters=len(differences), max_gradient_error=max(differences),
                chunk_error=float((torch.cat([first,last])-y).abs().max().detach()),
                stable_sup_bound=max(.5+.75*GAIN,.25+.75*(.25+GAIN*(9*3/math.e+3)/16)),
                bistability=folds())


if __name__ == "__main__":
    print(json.dumps(check(), allow_nan=False, indent=2))
