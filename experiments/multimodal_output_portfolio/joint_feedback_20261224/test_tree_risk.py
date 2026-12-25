"""Closed inverse, predictable composition, gradient identity and preference reversal."""
import itertools
import math
import numpy as np
import torch
from tree_risk import CENTER, WIDTH, Tree, explicit, transform, inverse, require


def marginal(y, b):
    return 1.-b*(y-CENTER)/math.hypot(WIDTH, y-CENTER)


def reference(y, tree):
    # Recursion over the set of possible indices, including the external expiry.
    c = tree.level.numpy()
    def direct(x, b):
        return x-b*(np.hypot(x-CENTER, WIDTH)-WIDTH)

    def price(ids, t):
        if t >= 0:
            h = 1./(4-t)
            b = c[ids[0], t]
            dx = np.zeros_like(y)
            u = h*direct(y[ids, t], b).mean()
            for i in ids:
                dx[i, t] = h*marginal(y[i, t], b)/len(ids)
        else:
            h, b, u, dx = 0., .45, 0., np.zeros_like(y)
        if t < 3:
            for g in np.unique(tree.raw[t+1][ids]):
                chosen = ids[tree.raw[t+1][ids] == g]
                val, gradient = price(chosen, t+1)
                p = (1.-h)*len(chosen)/len(ids)
                u += p*direct(val, b)
                dx += p*marginal(val, b)*gradient
        lo, hi = y.min()-1., y.max()+1.
        for _ in range(68):
            middle = (lo+hi)/2.
            if direct(middle, b) < u:
                lo = middle
            else:
                hi = middle
        v = (lo+hi)/2.
        return v, dx/marginal(v, b)
    return price(np.arange(len(y)), -1)


def test():
    torch.set_num_threads(1)
    rng = np.random.default_rng(271)
    y = torch.linspace(-400., 1., 65536, dtype=torch.double)
    err = max(float(abs(inverse(transform(y, b), b)-y).max()) for b in (.15, .45, .75))
    require(err < 1.e-12, "inverse")
    prices, gradients, flat = 0., 0., 0.
    for n in (1, 7, 32, 129):
        bits = rng.integers(2, size=(n, 4))
        tree = Tree(bits[:, :, None], bits, "cpu", torch.double)
        for _ in range(4):
            x = torch.tensor(1.-rng.lognormal(0., 1., (1, n, 4)), requires_grad=True)
            a = tree.aggregate(x)
            g, = torch.autograd.grad(a, x)
            z, jac = reference(x.detach()[0].numpy(), tree)
            prices = max(prices, abs(a.item()-z))
            gradients = max(gradients, float(np.max(abs(g.numpy()[0]-jac))))
            flat = max(flat, abs(tree.aggregate(x, False).item()-inverse(transform(x, .45).mean(), .45).item()))
    require(max(prices, gradients, flat) < 1.e-12, "recursive value and change of price")
    print("inverse, recursion, derivative, common collapse", err, prices, gradients, flat)
    code = np.zeros((4, 4, 1))
    code[2:, 0, 0] = 1.
    bits = np.ones((4, 4))
    bits[:, 0] = 0.
    tree = Tree(code, bits, "cpu", torch.double)
    draws = torch.full((2, 4, 4), .5, dtype=torch.double)
    draws[0, :, 3] = torch.tensor([0., 0., 1., 1.])
    draws[1, :, 3] = torch.tensor([0., 1., 0., 1.])
    z = tree.objectives(draws)
    require(abs(z[0, :3]-z[1, :3]).max() < 1.e-13 and abs(z[0, 3]-z[1, 3]) > .001, "revelation")
    better = int(z[:, 3].argmax())
    draws[better] -= 1.e-5
    changed = tree.objectives(draws)
    require(changed[better, 3] > changed[1-better, 3] and
            (changed[better, :3] < changed[1-better, :3]).all(), "strict ranking change")
    print("tie and reversal", z.tolist(), changed.tolist())


if __name__ == "__main__":
    test()
