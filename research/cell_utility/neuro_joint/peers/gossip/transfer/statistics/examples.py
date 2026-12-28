"""Check the analytic statements using small distributions and the real packet."""
from itertools import product
from math import comb

import numpy as np

from ..compact.fields import D, INDEX, N
from ..directions.reduce import pooled
from ..selector import check
from .wire import replay, same


def binomial(ns, theta=.3):
    n = np.array(ns)
    k = np.array(list(product(*(range(int(x)+1) for x in n))))
    mass = np.array([np.prod([comb(int(t), int(s))*theta**s*(1-theta)**(t-s)
                              for t, s in zip(n, trial, strict=True)]) for trial in k])
    check(abs(float(mass.sum()) - 1) < 1e-12, "binomial mass")
    risks = {}
    for key, weights in (("equal", np.ones(len(ns))/len(ns)), ("counts", n/n.sum())):
        risk = float(mass @ (((k/n) @ weights - theta)**2))
        check(abs(risk - theta*(1-theta)*np.sum(weights**2/n)) < 1e-12, "binomial variance")
        risks[key] = risk
    return dict(ns=ns, theta=theta, risks=risks)


def world(same_sign):
    a, b = INDEX[[0, 40]]
    counts = np.zeros((N, 2, D), dtype=np.int64)
    counts[0, :, a] = 8, 7
    counts[1:, 0, a] = counts[1:, 0, b] = 8
    counts[1:, 1, a] = [7]*23 + [1]*23 + [4]
    counts[1:, 1, b] = counts[1:, 1, a] if same_sign else 8-counts[1:, 1, a]
    priors = np.stack([pooled(c) for c in counts])
    msg, _ = replay(priors, counts, "joint")
    # Select the nearest peer using only the anchor. All minimizers
    # have the same unseen coordinate in a fixed world.
    peer = 1 + np.argmin(np.abs(priors[1:, a] - priors[0, a]))
    return msg, priors[0], float(priors[peer, b])


def examples():
    first, p, high = world(True)
    second, q, low = world(False)
    check(same(first, second) and np.array_equal(p, q), "distinguishable worlds")
    check(high > .5 > low, "lost direction")
    return dict(symmetric=binomial([4, 4, 4]), unequal=binomial([2, 4, 6]),
                asymmetric=dict(matching_marginals=True, forecasts=[high, low],
                                target=[1, 0], selector_risk=((1-high)**2 + low**2)/2,
                                summary_minimum=.25))
