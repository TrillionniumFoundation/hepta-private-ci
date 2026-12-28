"""Every cost cap and rank on the actual legal law. No model files required."""
from collections import Counter
from itertools import combinations
from lazy import choose, legal, request
from saved import PRICE, charge, check


def test():
    for args in [(-1,72),(1024,72),(True,72),(12,32),(0,33.0)]:
        try:
            request(*args)
        except ValueError:
            continue
        raise AssertionError("invalid request")
    laws = [tuple(b-a for a,b in zip((0,)+p,p+(16,))) for p in combinations(range(1,16),4)]
    stages = {(0,32)} | {(1,40+c) for c in PRICE}
    checks = 0
    for k in laws:
        for step, spent in stages:
            for cap in range(spent+1,73):
                v = legal(k,spent,step,cap)
                got = Counter(choose(v,i) for i in range(16))
                check([got[j] for j in range(5)] == list(v), "rank law")
                check(v[4] > 0 and all(bool(v[j]) == (spent+c+(0 if step else 9)<=cap)
                                        for j,c in enumerate(PRICE)), "admission")
                if cap == 72:
                    check(v == k,"unrestricted")
                checks += 1
    check(max(charge(i) for i in range(73))*256 == 72,"maximum")
    print(dict(laws=len(laws), budget_states=checks, rank_tests=16*checks))


if __name__ == "__main__":
    test()
