"""Integer F1 takes its floor before expectation. Preserve small multi-target interactions exactly."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from sense_prepare import check,digest
from set_value_math import MASS,Q,parts

LOCK = "d400ce0d7028ca48f94e089bbbf2b7c473224ed57b3c254cf40f22917e267525"
BAD = (1<<64)-1


class Integer:
    def __init__(self,folder):
        self.fds = []
        try:
            self.term = mapped(folder,LOCK,"integer",self.fds)["integer_term"]
            self.terms = lru_cache(maxsize=32768)(self.checked)
        except BaseException:
            self.close()
            raise

    def checked(self,k,m,h,w):
        check(0<=h<=min(k,m) and max(k,m)<=12 and 0<=w<=MASS,"term domain")
        value = self.term(k,m,h,w)
        check(value==w*((20000*h)//(k+m) if k+m else 10000),"integer contribution")
        return value

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def nonempty(self,law,n,work):
        # For every multi-label truth, only the positions in support can contribute hits.
        eligible = (1<<n)-1
        support = 0
        multi = []
        for y,w in law.items():
            if y.bit_count()>1:
                support |= y&eligible
                multi.append((y,w))
        work["support_"+str(support.bit_count())] += 1
        scores = [law.get(1<<j,0) for j in range(n)]
        external = sorted(parts(eligible^support),key=lambda j:(-scores[j],j))
        prefixes = [(0,0)]
        for j in external:
            prev,weight = prefixes[-1]
            prefixes.append((prev|(1<<j),weight+scores[j]))
        inside = support
        winner = None
        while True:
            fixed = sum(scores[j] for j in parts(inside))
            for tail,added in prefixes:
                action = inside|tail
                if not action:
                    continue
                k = action.bit_count()
                value = self.terms(k,1,1,fixed+added)
                for y,w in multi:
                    value += self.terms(k,y.bit_count(),(inside&y).bit_count(),w)
                work["considered"] += 1
                key = (-value,k,parts(action))
                if winner is None or key<winner[0]:
                    winner = key,action
            if not inside:
                break
            inside = (inside-1)&support
        return (winner[1],-winner[0][0]) if winner else (0,0)


def check_domain(folder):
    kernel = Integer(folder)
    counts = Counter()
    try:
        for k,m,h,w in product([*range(14),BAD],repeat=4):
            # All small sizes and a bad high word, with independently verified totals.
            ok = max(k,m)<=12 and h<=min(k,m) and w<=MASS
            expect = (10000 if k+m==0 else 20000*h//(k+m))*w if ok else BAD
            check(kernel.term(k,m,h,w)==expect,"small grid")
            counts["valid" if ok else "invalid"] += 1
        for k,m,w in product(range(13),range(13),[Q-1,Q,Q+1,MASS//2,MASS-1,MASS,MASS+1,BAD]):
            for h in range(min(k,m)+1):
                target = (10000 if k+m==0 else 20000*h//(k+m))*w if w<=MASS else BAD
                check(kernel.term(k,m,h,w)==target,"weights")
                counts["valid" if w<=MASS else "invalid"] += 1
        return dict(source=digest(Path(__file__)),image=LOCK,counts=counts)
    finally:
        kernel.close()


if __name__=="__main__":
    print(json.dumps(check_domain(Path(sys.argv[1])),sort_keys=True,indent=2))
