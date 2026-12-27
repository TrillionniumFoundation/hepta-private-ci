"""All reachable vectors with the actual float32 actor and exact dyadic input words."""
import json
from fractions import Fraction as F
import numpy as np
from count16 import ALL, EXTREME, best_local, invert, weights
from saved import check


def quantize(p):
    p = [F(float(x)) for x in p]
    q = [x*11/sum(p) for x in p]
    k = [int(x) for x in q]
    for i in sorted(range(5), key=lambda j: k[j]-q[j])[:11-sum(k)]:
        k[i] += 1
    return tuple(i+1 for i in k)


def verify():
    import torch
    torch.set_num_threads(1)
    check((len(ALL), len(EXTREME)) == (1320,50), "number of actions")
    y = torch.tensor(np.stack([invert(k) for k in ALL]))
    for p, k in zip(torch.softmax(1.5*torch.tanh(y), 1), ALL):
        check(quantize(p.tolist()) == k, "one-vector realization")
    for k, a in enumerate(ALL):
        b = a
        w, bias = map(torch.from_numpy, weights(a,b))
        for j, target in enumerate([a,b]):
            x = torch.tensor([2.5]*16+[1-j/2,j/2]+[1.]*4)
            p = torch.softmax(1.5*torch.tanh(torch.nn.functional.linear(x,w,bias)),0)
            check(quantize(p.tolist()) == target, "joint realization")
    z = np.random.default_rng(20261224).integers(-50,51,(5000,5))
    check(np.array_equal((np.array(ALL)@z.T).min(0),
                         np.array([np.dot(best_local(s),s) for s in z])), "minimizer")
    print(json.dumps(dict(vectors=len(ALL), vertices=len(EXTREME), extrema_checked=len(z),
                          budget_checks=2*len(ALL), max_abs_precursor=float(y.abs().max()),
                          torch=torch.__version__)))


if __name__ == "__main__":
    verify()
