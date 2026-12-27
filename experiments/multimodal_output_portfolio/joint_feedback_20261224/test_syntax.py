"""Differentiation, factor support and exact decision tests. No labeled recording is needed."""
import itertools
import numpy as np
import torch
from scipy.special import logsumexp as lse

from resource_opt import require
from syntax_data import MODES, BODIES, mask, anchor, prepare
from syntax_law import grammar, laws, marginal, decide, nll, factors, SPANS, DIMS, spell
from syntax_model import Net


def test_compilation():
    g = grammar()
    rng = np.random.default_rng(61111)
    n = len(g.prefixes)
    z = torch.randn(n, 4, sum(DIMS), dtype=torch.float64, requires_grad=True)
    first = []
    target = []
    ok = np.zeros((n, 4), bool)
    for i, (v, (word, colors)) in enumerate(g.prefixes.items()):
        values, flags = g.visible(np.array([v]))
        require(values[0] == word and set(np.flatnonzero(flags[0])) == colors, "visibility")
        first.append(word)
        ok[i] = flags[0]
        choice = (rng.choice(sorted(colors)), rng.integers(4), rng.integers(25), rng.integers(10))
        target.append(g.lookup[word][choice])
    selected = torch.tensor(np.stack([g.blocks[k][v] for k, v in zip(first, target)]))
    legal = torch.tensor(np.broadcast_to(ok[:, None], (n, 4, 4)).copy())
    log = nll(z, legal, selected)
    grad = torch.autograd.grad(log.sum(), z)[0].numpy()
    raw = z.detach().numpy()
    p = factors(raw, legal.numpy())
    worst = derivative = 0.
    for i, word in enumerate(first):
        dist = laws(word, p[i])
        marg = marginal(word, dist)
        pick = decide(word, dist, marg)
        # Brute-force all four-slot sequences, including impossible colors.
        joint = np.einsum("bi,bj,bk,bl->bijkl", *[p[i, :, l:r] for l, r in SPANS])
        for t in range(4):
            expected = np.bincount(g.lookup[word].ravel(), joint[t].ravel(), minlength=len(g.keys[word]))
            worst = max(worst, float(abs(dist[t]-expected).max()))
            mass = dist[t, target[i]]
            require(abs(log[i, t].item()+np.log(mass)) < 1.e-11, "exact likelihood")
            filt = joint[t]*(g.lookup[word] == target[i])/mass
            conditional = np.concatenate([filt.sum(axis=tuple(j for j in range(4) if j != a)) for a in range(4)])
            derivative = max(derivative, float(abs(p[i, t]-conditional-grad[i, t]).max()))
            for k in ("legal", "mixed", "exact"):
                j = g.index[word][tuple(pick[k][t])]
                require(dist[t, j] > 0., "support")
    require(worst < 1.e-12 and derivative < 1.e-11, "gradient")
    return worst, derivative


def test_causal():
    rng = np.random.default_rng(51399)
    d = dict(x=rng.random((8, 8, 179)).astype(np.float32), y=rng.random((8, 144)).astype(np.float32),
             w=np.ones(8)/8.)
    stats = prepare(d)
    for body, mode in itertools.product(BODIES, MODES):
        net = Net(body, mode, 6101, stats)
        raw = torch.from_numpy(d["x"])
        y = net(raw)
        bad = raw.clone()
        bad[:, :, ~mask(mode)] = 30.
        require(all(torch.equal(a, b) for a, b in zip(y, net(bad))), "disabled sensor")
        for i, t in enumerate((4, 5, 6, 8)):
            v = net(raw[:, :t])
            require(all(abs(a[:, i]-b[:, -1]).max() < 1.e-12 for a, b in zip(y, v)), "one-way")
        with torch.no_grad():
            net.content.weight.zero_()
            zero = net(raw)[1].numpy()
            ref = anchor(d["x"].astype(float), np.array(stats["prior"]), net.has_vision)
            require(abs(zero-ref).max() < 1.e-12, "anchor")


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.manual_seed(8831)
    print(test_compilation())
    test_causal()
    print("valid grammars and disabled sensors")
