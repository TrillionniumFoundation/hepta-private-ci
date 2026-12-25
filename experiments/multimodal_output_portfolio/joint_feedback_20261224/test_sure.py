"""Independent rational rounding and explicit worst completions on finite alphabets."""
from fractions import Fraction
import itertools

import numpy as np

from sure_math import Q, layout, order, bound, decide


def verify():
    count = tested = 0
    rng = np.random.default_rng(90731)
    for n in (1,2,3):
        for lo,hi in ((-3,1),(0,4)):
            ys = np.array(list(itertools.product(range(lo,hi+1), repeat=n)))
            for _ in range(25):
                a, b = rng.integers(lo, hi+1, (2,n))
                base = ((a-ys)**2).sum(1)
                for unit in (3,8,19):
                    costs = []
                    for k in range(unit+1):
                        z = np.array([round(Fraction(int(x*(unit-k)+y*k),unit)) for x,y in zip(a,b)])
                        worst = int((((z-ys)**2).sum(1)-base).max())
                        assert worst == bound(a, z-a, lo, hi)
                        costs.append(worst)
                        count += len(ys)
                    assert costs == sorted(costs)
                    for budget in sorted(set([0]+costs+[v-1 for v in costs if v])):
                        share, price, d = order(a, b, lo, hi, budget, unit)
                        assert share == max(j for j,v in enumerate(costs) if v <= budget)
                        assert price == costs[share]
                        if budget == 0:
                            assert not d.any()
                        tested += 1
    for mask in layout():
        a = np.full(len(mask), -32768, np.int64)
        b = np.full(mask.sum(), 32767, np.int64)
        credit, result = decide(a, -a[~mask]-1, mask, {"x":b}, -32768, 32767)
        assert credit == int((~mask).sum())*65535**2
        assert result["x"][0] == Q and result["x"][1] <= credit
        share, cost, d = order(a[mask], b, -32768, 32767, 0)
        assert 0 < share < Q and cost == 0 and not d.any()
    print(count, "worst outcomes examined,", tested, "maximal integer positions and full span checks")


if __name__ == "__main__":
    verify()
