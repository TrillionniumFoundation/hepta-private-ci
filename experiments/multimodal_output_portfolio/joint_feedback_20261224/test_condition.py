"""Check all factor levels, the common warm start and the recursive gradient."""
import numpy as np
import torch
from condition import Controlled, tasks
from dates_opt import Process
from joint_dates import D, Generator, backward, evaluate, reward
from resource_opt import require
from test_dates import synthetic
from test_joint_dates import recursion


def verify():
    torch.set_num_threads(1)
    rng = np.random.default_rng(779)
    n = 21
    data = synthetic(n, rng)
    law = Process(data)
    p = torch.tensor(rng.uniform(.01, .85, size=(n, 5, 171)))
    p[:, :, :27] /= p[:, :, :27].sum(2, keepdim=True)
    x = torch.tensor(rng.normal(size=(n, 8, 111)))
    s = torch.arange(n).remainder(2).reshape(-1, 1).to(D)
    y = torch.tensor(rng.uniform(size=(n, 171)))
    y[:, :27] /= y[:, :27].sum(1, keepdim=True)
    batch = x, p, s, y
    scale = [.07, .09, .04, .08]
    anchors = torch.tensor(rng.uniform(-3.5, 2., size=(2, 4, 4)))
    count, peak = 0, 0.
    for _, config in tasks():
        mode, start, body, risk, seed = config
        if seed != 6101 or risk != "forward":
            continue
        net = Controlled(config, scale)
        net.calibrate(anchors, batch, law.w, config)
        r = evaluate(net, batch, size=9)
        a, h = r[4], r[-1]
        base = Generator((body, risk, "ridge", seed), scale)
        old = evaluate(base, batch)
        if mode == "raw" and start == "flat":
            require(max(abs(u-v).max() for u, v in zip(r, old)) < 1.e-11, "raw")
        if mode == "scaled":
            first = old[-1][:, 0]
            mu = law.w @ first
            sd = np.sqrt(law.w @ (first-mu)**2).clip(.001, None)
            require(abs(h[:, 0]-((first-mu)/(2*sd)).clip(-2., 2.)).max() < 1.e-10, "readout")
        require(not a[1::2, :, 0].any(), "support")
        for t, right in enumerate([4, 5, 6]):
            other, bank = x.clone(), p.clone()
            other[:, right:] += 2.
            bank[:, t+1:4] = torch.roll(p[:, t+1:4], 1, dims=0)
            z = evaluate(net, (other, bank, s, y))
            require(max(abs(r[i][:, :t+1]-z[i][:, :t+1]).max() for i in (3, 4, 5, 6)) < 1.e-10,
                    "future input")
        value, g = law.value(r[0], risk)
        backward(net, batch, r[0], g, size=9)
        before = torch.cat([v.grad.ravel() for v in net.parameters()])
        net.zero_grad(set_to_none=True)
        out, action, *_ = net(x, p, s)
        check = recursion(data, reward(net, out, action, y)[0])
        (-check).backward()
        after = torch.cat([v.grad.ravel() for v in net.parameters()])
        peak = max(peak, float(abs(before-after).max()), abs(value-float(check.detach())))
        count += before.numel()
        if start == "table":
            with torch.no_grad():
                net.allocate.weight.zero_()
            plan = evaluate(net, batch)[4]
            expected = anchors[s[:, 0].long()].sigmoid().numpy()
            expected[1::2, :, 0] = 0.
            left, cash = np.ones((n, 4)), np.full(n, 15.)
            for t in range(4):
                unit = expected[:, t]*left
                take = unit*np.minimum(1., cash/(unit @ net.cost.numpy()))[:, None]
                require(abs(take-plan[:, t]).max() < 1.e-10, "anchor after mask and budget")
                left -= take
                cash = np.maximum(0., cash-take @ net.cost.numpy())
    require(count == 39448 and peak < 1.e-10, "gradient")
    print(count, peak)


if __name__ == "__main__":
    verify()
