"""The two signed queues, conditional utility and end-to-end gradients have independent checks."""
import numpy as np
import torch
from audience_network import batch, forecast
from audience_transport import Coupling
from audience_utility import project
from av_opt import ETA
from bilateral import BODIES, model
from bilateral_price import Objective, replay
from clock_game import Calendar
from debit import UNIT
from exit_fit import dates
from joint_dates import D
from resource_opt import require


def run():
    torch.set_num_threads(1)
    rng = np.random.default_rng(391754)
    n = 32
    ids = np.repeat(np.arange(4), 8)
    law = Coupling(rng.integers(1, 8, (n, 3, 6)), np.full(n, 1./n))
    h = (np.arange(n)%16)[:, None] >> np.arange(3, -1, -1)
    target = project(rng.random((n, 378)))
    offers = project(rng.random((n*5, 378))).reshape(n, 5, 378)
    d = dict(x=rng.normal(size=(n, 8, 111)), y=target, matched=(h%2).astype(float), lookup=offers)
    inputs = batch(d)
    scale = [.7, .8, .3]
    init = None
    errors = np.zeros(7)
    for name in BODIES:
        net = model((name, "adaptive", "joint", 6101), scale, np.full((4, 4), .075))
        params = torch.cat([v.detach().flatten() for v in net.parameters()])
        if init is None:
            init = params
        require(torch.equal(init, params), "matched learned parameters")
        x = inputs[0]
        drive = net.encoder(x)
        hidden, state = net.dynamics(drive, None)
        _, old = net.dynamics(drive[:, :4], None)
        part = net.dynamics(drive[:, 4:], old)[0]
        errors[0] = max(errors[0], float((part-hidden).abs().max().detach()))
        if name in ("bilateral", "centered"):
            rev, reverse = net.dynamics(-drive, None)
            errors[1] = max(errors[1], float((rev+hidden).abs().max().detach()))
            for start in (1, 4):
                other = 5-start
                require((state[start+1]+state[start+2]).max() < 1. and
                        all(torch.equal(state[start+k], reverse[other+k]) for k in range(3)), "paired mass")
        out, a = [z.detach().numpy() for z in forecast(net, *inputs[:3])[:2]]
        qty = np.floor(a*UNIT).astype(np.int64)
        old = dates(law, out, qty, target, scale)[0]
        for adaptive in (False, True):
            score = Objective(law, h, ids, target, scale, adaptive)
            raw = score.scores(torch.tensor(out), torch.tensor(qty/UNIT)).numpy()
            errors[2] = max(errors[2], abs(old-np.exp(-ETA*raw)).max())
            base = Calendar(law, h, [old], ids, True, adaptive=adaptive)
            true = base.policy(base.moments(law.means))[0]
            v, w = score.price(raw, True)
            errors[3] = max(errors[3], abs(-np.log(.5*(true.min()+true[-1]))/ETA-v["ce"]))
            direction = rng.normal(size=raw.shape)
            eps = 1.e-5
            def shift(r):
                return score.price(raw+r*direction, True, v["choice"])[0]["ce"]
            errors[4] = max(errors[4], abs((shift(eps)-shift(-eps))/(2.*eps)-(w*direction).sum()))
        # Perturb a normalized mixture of all network coordinates within a fixed selected branch.
        v, grad = score.adjoint(out, a, True)
        replay(net, inputs, grad, (out, a), batch=13)
        require(all(p.grad is not None and p.grad.isfinite().all() for p in net.parameters()), "gradients")
        direction = [torch.tensor(rng.normal(size=p.shape), dtype=D) for p in net.parameters()]
        expected = -sum(float((p.grad*z).sum()) for p, z in zip(net.parameters(), direction, strict=True))
        def check(s):
            with torch.no_grad():
                for p, z in zip(net.parameters(), direction, strict=True):
                    p.add_(s*z)
                pred, order = forecast(net, *inputs[:3])[:2]
                values = score.scores(pred, order).numpy()
                for p, z in zip(net.parameters(), direction, strict=True):
                    p.sub_(s*z)
            return score.price(values, True, v["choice"])[0]["ce"]
        eps = 3.e-7
        diff = (check(eps)-check(-eps))/(2*eps)
        errors[5] = max(errors[5], abs(diff-expected))
        # No future inputs may change drafts before the corresponding date.
        for k, t in enumerate((4, 5, 6)):
            shifted = [u.clone() for u in inputs[:3]]
            shifted[0][:, t:] += 2.
            shifted[1][:, k+1:4] = .25
            shifted[2][:, k+1:] = 0.
            first = forecast(net, *shifted)[0].detach().numpy()
            errors[6] = max(errors[6], abs(first[:, :k+1]-out[:, :k+1]).max())
    print(errors)
    require(errors.max() < 1.e-6, "gradient and timing")


if __name__ == "__main__":
    run()
