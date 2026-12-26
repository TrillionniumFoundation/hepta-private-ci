"""Enumerate legal task sets then row subsets. Never read a test or training archive."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
import json

from .moments import calculations


def draws(table, i, b):
    m,s = table[i]
    return [sum(j < s for j in picked) for picked in combinations(range(m),b)]


def schedules(a,b,k,narrow):
    n = k//2
    tasks = range(len(a))
    if b is None:
        block = 2 if narrow else 1
        for chosen in combinations(tasks,k//block):
            yield [draws(a,i,block) for i in chosen]
    else:
        for left in combinations(tasks,n):
            pool = [i for i in tasks if i not in left]
            for right in ([left] if narrow else combinations(pool,n)):
                yield [draws(a,i,1) for i in left]+[draws(b,i,1) for i in right]


def enumerate_law(a,b,k,narrow):
    mean, second = F(0),F(0)
    task_sets = outcomes = 0
    for choices in schedules(a,b,k,narrow):
        # All task sets have equal weight. The number of legal row subsets may vary by set.
        total = squares = count = 0
        for rows in product(*choices):
            numerator = 1+sum(rows)
            total += numerator
            squares += numerator*numerator
            count += 1
        mean += F(total,count*(k+2))
        second += F(squares,count*(k+2)**2)
        task_sets += 1
        outcomes += count
    return mean/task_sets,second/task_sets,outcomes


def verify(a,b,k):
    count,signs = 0,{}
    for name,pair in calculations(a,b,k).items():
        x = b if name == "odd" else a
        y = b if name == "cross" else None
        views = []
        for narrow,law in ((True,pair.narrow),(False,pair.wide)):
            mu,m2,n = enumerate_law(x,y,k,narrow)
            if law.p != mu or law.variance != m2-mu*mu:
                raise ValueError("moment mismatch")
            views.append((m2, 1-2*mu+m2))
            count += n
        if not all(v-w == pair.gain for v,w in zip(*views)):
            raise ValueError("endpoint risk")
        signs[name] = "positive" if pair.gain > 0 else "negative" if pair.gain < 0 else "zero"
    return count,signs


def exercise():
    counts = Counter()
    signs = {k: Counter() for k in ("even","odd","cross")}
    for pattern in product(range(3),repeat=8):
        a = [(2,s) for s in pattern[:4]]
        b = [(2,s) for s in pattern[4:]]
        count, found = verify(a,b,4)
        counts.update(configurations=1,outcomes=count)
        for k,v in found.items():
            signs[k][v] += 1
    a = [(2,0),(3,1),(4,3),(2,1),(5,2)]
    b = [(3,3),(4,1),(2,1),(3,0),(2,2)]
    extra,_ = verify(a,b,4)
    return dict(equal=counts,signs=signs, unequal_outcomes=extra, exact=True)


if __name__ == "__main__":
    print(json.dumps(exercise(),indent=1,sort_keys=True))
