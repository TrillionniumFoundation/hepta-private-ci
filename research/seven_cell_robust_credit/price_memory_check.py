"""Independent scalar design and exhaustive finite-action controls."""
from collections import Counter
from itertools import combinations,product
import json
from random import Random

import numpy as np

from price_memory import memory
from weekly_verify import require


def scalar(x,earlier,p,kind):
    results = []
    for i,value in enumerate(x):
        compatible = [k for k in range(28) if k%4==i%4 and (k//4 in (2,3))==(i//4 in (2,3))]
        pile = [x[k] for k in compatible if k!=i]
        if kind!="T":
            for j in range(0,len(earlier),28):
                for k in compatible:
                    pos = k if kind=="M" else 4*(k//4)+(k+3)%4
                    pile.append(earlier[j+pos])
        n = len(pile)
        diffs = [v-value for v in pile]
        a = list(map(abs,diffs))
        results.append([sum(a)/(n*p),sum(v>p for v in a)/n,sum(min(p,v) for v in a)/(n*p),
                        sum(min(4*p,v) for v in a)/(n*p),sum(max(0,v) for v in diffs)/(n*p),
                        -sum(min(0,v) for v in diffs)/(n*p),a.count(0)/n,sum(2*v<=p for v in a)/n,n])
    return np.asarray(results,dtype="<f4")


def verify():
    rnd = Random(265184)
    cases = Counter()
    for prev,p in product(range(5),(1,2,5,104)):
        for _ in range(24):
            x = [rnd.randint(0,p*7) for i in range(28)]
            past = [rnd.randint(0,p*7) for i in range(28*prev)]
            actual = memory(x,past,p)
            for key in ("T","M","W"):
                require(np.array_equal(actual[key],scalar(x,past,p,key)),"scalar")
                cases["vectors"] += 28
            if not prev:
                require(all(np.array_equal(actual["T"],v) for v in actual.values()),"initial")
            require(np.array_equal(actual["T"],memory(x,[],p)["T"]),"history")
    # Two equiprobable possible futures, including boundary errors d_i == p.
    for n in (4,5):
        for _ in range(100):
            forecasts = [[rnd.randrange(8) for i in range(n)] for j in range(2)]
            den = [28*3+sum(v) for v in forecasts]
            for coefficient,q in product((0,1),range(n+1)):
                scores = [sum(28*v[i]*den[1-j]+2*coefficient*(v[i]>3)*den[0]*den[1]
                              for j,v in enumerate(forecasts)) for i in range(n)]
                best = sorted(range(n),key=lambda i:-scores[i])[:q]
                def measure(action):
                    loss = 0
                    for j,d in enumerate(forecasts):
                        cash = sum(3 if i in action else v for i,v in enumerate(d))
                        hits = sum((i in action)==(v>3) for i,v in enumerate(d))
                        loss += 28*cash*den[1-j]-coefficient*hits*den[0]*den[1]
                    return loss
                require(measure(best)==min(measure(a) for a in combinations(range(n),q)),"utility")
                cases["action_problems"] += 1
    return cases


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True,indent=2))
