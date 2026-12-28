"""Follow-up cost study. One contraction, no Jacobian or pair-feature tensor materialization."""
import run
import time
from pathlib import Path
import sys

import numpy as np
from numpy.linalg import norm
from scipy.special import expit

from price import Archive, require
from fit import Space


def response(sp):
    # Each pair residual supplies four signed accumulations. Contract once with the hidden state.
    pairs = sp.pairs
    centered = sp.z - (sp.h @ sp.bt).reshape(sp.z.shape)
    target = 2. - pairs.margin(centered)
    co = pairs.transpose(pairs.weights * target)
    b = co.ravel() @ sp.h
    return sp.at, b * (sp.r3 / norm(b)) if norm(b) else np.zeros_like(b)


def short_train(sp, steps):
    """Matrix-free projected descent started at the stored source. Fixed unit step."""
    u, v = sp.at, sp.bt
    for _ in range(steps):
        _, grad = sp.backprop(u, v, "square")
        candidate = v - grad
        v = candidate * min(1., sp.r3 / max(norm(candidate), 1e-200))
    return u, v


def quality(sp, u, v):
    z = sp.forward(u, v)[0]
    m = sp.pairs.margin(z)
    def upper(deriv):
        g = sp.pairs.transpose(sp.pairs.weights * deriv).ravel() @ sp.h
        return max(0., g @ v + sp.r3*norm(g))
    return dict(pair_loss=sp.pairs.loss(z), pair_gap=upper(-expit(-m)),
                sq_loss=.5*sp.pairs.weights @ (m-2.)**2, sq_gap=upper(m-2.))


def measure(a, out):
    rng = np.random.default_rng(18126)
    trials, summary = [], []
    for support in ("row64", "row768"):
        for scale in (1, 64, 256):
            sp = Space(a, support, scale)
            menu = dict(fast=lambda: response(sp), direct=sp.direct, pgd=sp.pgd,
                        pgd1=lambda: short_train(sp, 1), pgd4=lambda: short_train(sp, 4),
                        adam=lambda: sp.adam("pair", .005 if support == "row64" else .05))
            if scale > 1:
                menu = {k: menu[k] for k in ("fast", "direct")}
            rounds = 9 if scale == 1 else 1
            results = {}
            if scale == 1:
                for fn in menu.values():
                    fn()
            for i in range(rounds):
                for j, k in enumerate(rng.permutation(list(menu))):
                    t0 = time.perf_counter_ns()
                    u, v = menu[k]()
                    ns = time.perf_counter_ns() - t0
                    if k in results:
                        require(np.array_equal(results[k][1], v), "nondeterministic edit")
                    results[k] = (u, v)
                    trials.append(dict(support=support, scale=scale, trial=i, position=j,
                                       method=k, ns=ns))
            for method, (u, v) in results.items():
                t = [r["ns"] for r in trials if r["support"] == support and r["scale"] == scale
                     and r["method"] == method]
                z, meta = a.preview(*sp.expand(u, v), a.r3*scale)
                qual = quality(sp, u, v)
                rz = run.score(a, z, a.day > a.days[2])
                summary.append(dict(support=support, scale=scale, method=method, rounds=rounds,
                                    median_ms=np.median(t)/1e6, low_ms=min(t)/1e6, high_ms=max(t)/1e6,
                                    to_direct=norm(v-results["direct"][1]), **qual,
                                    stored_test_pair=rz["pair"], stored_test_nll=rz["raw_nll"],
                                    candidate=meta["candidate"]))
    require(a.nundo == len(summary), "preview count")
    run.dump(out/"fast.csv", summary)
    run.dump(out/"fast_trials.csv", trials)


if __name__ == "__main__":
    measure(Archive(Path(sys.argv[1])), Path(sys.argv[2]))
