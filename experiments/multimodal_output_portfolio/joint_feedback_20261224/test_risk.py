"""Public tests of the finite-state recursive utility and its complete noise basis."""
from math import exp, fsum, log

import numpy as np
from delivery import mass
from risk_value import ARMS, evaluate, martingale
from saved import check


def test():
    rng = np.random.default_rng(20261224)
    err = 0.
    for trial in range(256):
        counts = 1+rng.multinomial(11,[.2]*5,size=9)
        p = np.array(mass(counts))/1024
        v = rng.uniform(-.3,.9,73)
        flat = [p@v, -log(p@np.exp(-v))]
        # Larger conditional risk has lower value for a fixed payment law.
        prev = 1.
        for j,name in enumerate(ARMS):
            u, stats = evaluate(counts/16,v,name)
            check(u<=prev+1e-13, "conditional risk ordering")
            prev = u
            if j<2:
                err = max(err,abs(u-flat[j]))
            shift,_ = evaluate(counts/16,v+.1,name)
            check(abs(shift-u-.1)<1e-12,"translation")
            # Independent implementation by summing terminal probabilities only.
            if j==2:
                w = p[0]*exp(-v[0])
                for i in range(1,9):
                    eta = 1+(8+(4,8,8,16)[(i-1)//2])/40
                    idx = [i]+list(range(8*i+1,8*i+9))
                    t = p[idx].sum()
                    w += t*(fsum(p[k]*exp(-eta*v[k]) for k in idx)/t)**(1/eta)
                err = max(err,abs(u+log(w)))
        check(err<1e-12,"terminal reconstruction")
    for p in ([1.]+[0.]*8, [1e-12]+[(1-1e-12)/8]*8, [1/9]*8, [.11]*9):
        try:
            martingale(p,[1.]*9,1.)
        except ValueError:
            continue
        raise AssertionError("invalid support or mass")
    print(dict(trees=256,profiles=3,solves=256*3*2*9,rejections=4,max_error=err))


if __name__=="__main__":
    test()
