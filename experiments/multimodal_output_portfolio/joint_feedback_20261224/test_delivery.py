"""Brute-force check of the discrete conditional KL projection and viability."""
from itertools import combinations
from math import log
import random
from delivery import closest,decide,mass


def compositions(n):
    for split in combinations(range(1,16),n-1):
        yield tuple(b-a for a,b in zip((0,)+split,split+(16,)))


def test():
    rng = random.Random(17)
    laws = list(compositions(5))
    checks = 0
    for _ in range(12):
        p = rng.choice(laws)
        for flags in range(1,32):
            active = [(flags>>i)&1 for i in range(5)]
            fixed = closest(p,tuple(active))
            def kl(row):
                return sum(a*log(a/b) for a,b in zip(row,p) if a)/16
            possible = []
            for vec in compositions(sum(active)):
                it = iter(vec)
                possible.append(kl([next(it) if m else 0 for m in active]))
            assert abs(kl(fixed)-min(possible))<1e-14
            checks += 1
    orig = [(3,3,3,3,4)]*9
    for _ in range(1000):
        legal = [bool(rng.randrange(2)) for _ in range(73)]
        repaired,ok = decide(legal,orig)
        assert ok[0] == (legal[0] or any(ok[j] and ok[j+1] for j in (1,3,5,7)))
        if ok[0]:
            assert all(valid or not n for valid,n in zip(legal,mass(repaired)))
    assert not decide([False]*73,orig)[1][0]
    assert decide([True]*73,orig)[0]==orig
    print(dict(kl=checks,viability=1002))


if __name__=="__main__":
    test()
