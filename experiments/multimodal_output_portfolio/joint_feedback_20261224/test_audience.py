"""End-to-end gradients, exact conditional voting risk, and suffix independence."""
import numpy as np
import torch
from audience_utility import project, evaluate, deliver, gram
from audience_network import network, batch, calibrate, backward, BODIES
from audience_network import evaluate as run
from av_data import weights
from dates_opt import Process, Allocation
from dates_data import SIG
from joint_dates import D
from resource_opt import require


def example():
    rng = np.random.default_rng(4819)
    n = 48
    p = project(rng.uniform(.03, .19, (n*5, 378))).reshape(n, 5, -1)
    truth = project(rng.uniform(.1, .4, (n, 378)))
    truth[:, :216] = np.eye(27)[rng.integers(0, 27, (n, 8))].reshape(n, 216)
    hist = (np.arange(n)%16)[:, None]//np.array([8, 4, 2, 1])
    s = np.array([.3, .15, .11])
    data = dict(w=weights(np.arange(n)%7), q=gram(p, truth, s), **{k: hist for k in SIG})
    args = batch(dict(x=rng.normal(size=(n, 8, 111)), lookup=p, y=truth,
                      matched=rng.integers(0, 2, (n, 4))))
    return args, data, s


def verify():
    torch.set_num_threads(1)
    args, d, s = example()
    x, p, match, y = args
    worst = np.zeros(4)
    law = Process(d)
    rng = torch.Generator().manual_seed(811)
    total = 0
    for name in BODIES:
        net = network((name, "fixed", 6101), s, np.full((4, 4), .09))
        calibrate(net, args, d["w"])
        v, out, a, u, h = run(net, args)
        z = evaluate(y.numpy(), out, a, s)[0]
        check = deliver(np.concatenate([u, p[:, 4:].numpy()], 1), a)
        worst[0] = max(worst[0], abs(v-z).max(), abs(check-out).max())
        for t, stop in enumerate((4, 5, 6)):
            x2, p2, m2 = x.clone(), p.clone(), match.clone()
            x2[:, stop:] += .8
            p2[:, t+1:4] = 0.
            m2[:, t+1:] = 1.-m2[:, t+1:]
            zz = run(net, (x2, p2, m2, y))
            for f, reference in zip(zz, (v, out, a, u, h), strict=True):
                require(np.array_equal(f[:, :t+1], reference[:, :t+1]), "future observations")
        for risk in ("fixed", "forward"):
            _, w = law.value(v, risk)
            net.zero_grad(set_to_none=True)
            backward(net, args, v, w, size=13)
            gradients = [z.grad.clone() for z in net.parameters()]
            total += sum(g.numel() for g in gradients)
            net.zero_grad(set_to_none=True)
            backward(net, args, v, w, size=48)
            worst[1] = max(worst[1], *(float(abs(z.grad-g).max())
                           for z, g in zip(net.parameters(), gradients)))
            direction = [torch.randn(t.shape, generator=rng, dtype=D)*.01 for t in net.parameters()]
            initial = [t.detach().clone() for t in net.parameters()]
            grad = sum(float((v*g).sum()) for v, g in zip(direction, gradients))
            with torch.no_grad():
                def at(delta):
                    for param, old, dx in zip(net.parameters(), initial, direction):
                        param.copy_(old+dx*delta)
                    return -law.value(run(net, args)[0], risk)[0]
                eps = 1.e-6
                diff = (at(eps)-at(-eps))/(2.*eps)
                at(0.)
            worst[2] = max(worst[2], abs(grad-diff))
    opt = Allocation(d, "ordinary", "forward", "dist", "feedback")
    theta = opt.project(np.full(opt.d, .06))
    a = opt.increments(theta)
    base = evaluate(y.numpy(), deliver(p.numpy(), a), a, s)[0]
    worst[3] = abs(opt.value(theta)[5]-base).max()
    require((worst < [1.e-10, 1.e-10, 1.e-6, 1.e-10]).all(), "audience tests")
    print(total, worst)


if __name__ == "__main__":
    verify()
