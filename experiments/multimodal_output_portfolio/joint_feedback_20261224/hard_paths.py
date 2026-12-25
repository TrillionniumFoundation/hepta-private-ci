"""Rebuild the hard tree, retaining its 73 payoffs for nested repricing."""
import math

import numpy as np
import torch

from join_base import check
from join_eval import mass
from join_hard import graph, readout
from risk_value import evaluate
from saved import charge

FEES = np.array([float(charge(i)) for i in range(73)])


def pricing(law, qualities):
    weights = mass(law)
    q = np.array(qualities, dtype=float)
    check(q.shape == (73, 4) and np.isfinite(q).all(), "terminal qualities")
    r = q.sum(1)/8 + q.min(1)/2 - FEES
    a, b = [float(evaluate(law, r, name)[0]) for name in ("fixed", "budget")]
    check(abs(a+math.log(weights@np.exp(-r))) < 1.e-12 and b <= a+1.e-12, "nested")
    return dict(hard_fixed=a, hard_budget=b, hard_direct=float(r[0]), fee=float(weights@FEES),
                gross=float(weights@(r+FEES)), stop=float(weights[0]), quality=(weights@q).tolist(),
                worst_text=float(weights@(q[:, 0]-q.min(1))))


@torch.no_grad()
def hard(bundle, x, y):
    from neural_media_tree import integer_policy
    m, body, proj = bundle
    root = m.begin(x, torch.ones(4), body)
    law, scores = np.zeros((9, 5)), np.zeros((73, 4))
    def proposal(s, key, need=False):
        k, side = key//2, 2*(key%2)-1
        return readout(k, m.head(s, k, side), y[k], need)[:2]
    def probabilities(s):
        return np.asarray(integer_policy(m.policy(s))[0])/16
    law[0] = probabilities(root)
    for k in range(4):
        scores[0, k] = readout(k, m.head(root, k, 0), y[k], False)[0]
    for j in range(8):
        i, k = j+1, j//2
        scores[i] = scores[0]
        scores[i, k], feedback = proposal(root, j, True)
        s = m.observe(root, k, torch.tensor(feedback, dtype=torch.float64), body, proj,
                      kind="differentiable_feedback").state
        law[i] = probabilities(s)
        for v in range(8):
            t = 8*i+1+v
            scores[t] = scores[i]
            scores[t, v//2] = proposal(s, v)[0]
    result = pricing(law, scores)
    other, old_law = graph(bundle, x, y, True)
    check(np.array_equal(law, old_law) and
          all(abs(result[a]-other[b]) < 1.e-12 for a,b in [("hard_fixed","policy"),
              ("hard_direct","immediate"), ("gross","gross"), ("fee","fee"), ("stop","stop")]) and
          np.max(np.abs(result["quality"]-np.array(other["policy_components"][:4]))) < 1.e-12,
          "original hard path replay")
    return result, law, scores
