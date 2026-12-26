"""Check the exact composite gradient against an independently assembled Torch recursion."""
import itertools
import numpy as np
import torch

from dates_opt import Process
from dates_data import SIG
from av_opt import ETA
from joint_dates import Generator, D, evaluate, backward, reward
from test_dates import synthetic
from resource_opt import require


def driver(y, p, lam):
    center = y @ p
    d = torch.relu(center-y)
    return center-lam*(torch.sqrt(.05**2 + p @ (d*d))-.05)


def recursion(data, y):
    w = torch.tensor(data["w"])
    def node(indices, t, pref):
        groups = {}
        for i in indices:
            key = tuple(data[k][i, t] for k in SIG)
            groups.setdefault(key, []).append(i)
        vals, ps = [], []
        for k, ids in groups.items():
            u = (pref+k[0]%2)/2
            lam = .08+.24*u
            ps.append(w[ids].sum())
            value = driver(y[ids, t], w[ids]/ps[-1], lam)
            if t < 3:
                h = 1./(4-t)
                after = node(ids, t+1, u)
                value = driver(torch.stack((value, after)), y.new_tensor([h, 1.-h]), lam)
            vals.append(value)
        m = torch.stack(ps)
        return driver(torch.stack(vals), m/m.sum(), .08+.24*pref)
    return node(range(len(w)), 0, .5)


def verify():
    torch.set_num_threads(1)
    rng = np.random.default_rng(1100)
    n = 19
    data = synthetic(n, rng)
    law = Process(data)
    x = torch.tensor(rng.normal(size=(n, 8, 111)))
    p = torch.tensor(rng.uniform(.03, .93, size=(n, 5, 171)))
    p[:, :, :27] /= p[:, :, :27].sum(2, keepdim=True)
    y = torch.tensor(rng.uniform(size=(n, 171)))
    y[:, :27] /= y[:, :27].sum(1, keepdim=True)
    flag = torch.arange(n).remainder(2).reshape(-1, 1).to(D)
    inputs = x, p, flag, y
    lift = np.zeros(4)
    count = 0
    for body, risk, stem in itertools.product(("leak", "hx"), ("fixed", "forward"),
                                              ("ridge", "prior")):
        model = Generator((body, risk, stem, 6101), [.15, .4, .6, .4])
        ref, _, _, out, a, _, _ = evaluate(model, inputs, size=7)
        expected, g = law.value(ref, risk)
        backward(model, inputs, ref, g, size=7)
        params = list(model.parameters())
        checked = torch.cat([t.grad.ravel() for t in params])
        model.zero_grad(set_to_none=True)
        direct, amt, *_ = model(x, p, flag)
        score = reward(model, direct, amt, y)[0]
        if risk == "forward":
            exact = recursion(data, score)
        else:
            prob = torch.tensor(data["w"])
            exact = -torch.log(prob @ torch.exp(-ETA*score).mean(1))/ETA
        (-exact).backward()
        true = torch.cat([t.grad.ravel() for t in params])
        with torch.no_grad():
            # Hidden rows of the expert bank and raw future cannot affect the current decisions.
            other, p2 = x.clone(), p.clone()
            other[:, 4:] *= -1.
            p2[:, 1:4] = torch.roll(p[:, 1:4], 1, dims=0)
            changed, controls, *_ = model(other, p2, flag)
            lift = np.maximum(lift, [abs(expected-float(exact)),
                                     float(abs(true-checked).max()),
                                     float(abs(direct[:, 0]-changed[:, 0]).max()),
                                     float(abs(amt[:, 0]-controls[:, 0]).max())])
            require((a[1::2, :, 0] == 0.).all() and torch.isfinite(true).all(), "admissible")
            count += len(checked)
    require(lift.max() < 1.e-10 and count == 8*4931, "composite derivative")
    print(count, lift)


if __name__ == "__main__":
    verify()
