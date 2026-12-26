"""Construction, exhaustive small games, independent randomization certificate."""
from fractions import Fraction as F
from itertools import permutations,product
from random import Random
import json
from ..direct_repeated.study import check
from ..direct_poll_rank.rank import Audit
from .price import formula
from .oracle import literal


def verify(data,gaps):
    f = formula(data,gaps)
    exact = literal(data,gaps)
    derived = literal(data,gaps,f)
    check(exact==derived==f["optimal"],"tree vs formula")
    fixed = Audit(data,gaps,[v[2:] for v in data])
    check(fixed.exact[1]<=exact<=fixed.universal_cap,"prior bounds")
    return exact


def small():
    table = {}
    rates = ((F(1,2),)*3,(F(1,4),F(1,3),F(1,2)),(F(1),F(0),F(2,3)))
    for prior in rates:
        for shapes in product((0,1,2),repeat=3):
            case = [(p,1,int(w==1),int(w==2)) for p,w in zip(prior,shapes,strict=True)]
            for gaps in product((69,70),repeat=3):
                regret = verify(case,gaps)
                table[regret] = table.get(regret,0)+1
    rng = Random(20261225)
    other = {}
    for j in range(120):
        n = 2+j%3
        states = [(F(rng.randrange(11),10),1,rng.randrange(2),rng.randrange(2)) for i in range(n)]
        gaps = [rng.choice((1,70)) for i in states]
        value = verify(states,gaps)
        other[value] = other.get(value,0)+1
    return dict(grid=table,sampled=other)


def prices():
    out = []
    for data,gaps in (
        ([(0,1,1,0),(2,2,7,0)],[1,1]),
        ([(51,56,32,0),(7,44,48,0),(129,198,39,0)],[1,70,70]),
        ([(45,69,1,0),(52,102,39,0),(7,133,43,0)],[1,1,70])):
        entry = formula(data,gaps)
        test = Audit(data,gaps,[v[2:] for v in data])
        out.append(dict(inputs=data,gaps=gaps,formula=entry,previous_bounds=[test.exact[1],test.universal_cap]))
    check(verify(out[0]["inputs"],out[0]["gaps"])==3,"priority")
    check(out[1]["previous_bounds"]==[6,8] and out[1]["formula"]["optimal"]==7,"strict")
    check(out[2]["formula"]["all_low"]>out[2]["formula"]["first_high"],"last")
    return out


def lottery(k):
    # Once the first high reply appears all further excess can be avoided.
    M = max(F(k-1),F(k+1,2))
    p = M/(M+1)
    values = []
    worst = F()
    for flags in product((0,1),repeat=k):
        if any(flags):
            stops = [next(j for j,i in enumerate(order,1) if flags[i]) for order in permutations(range(k))]
            loss = (1-p)*F(sum(stops),len(stops))
        else:
            # c upper endpoints are lower than the actual score of t.
            loss = max(p*max(1-c,0)+(1-p)*max(c-1,0) for c in range(k+1))
        worst = max(worst,loss)
        values.append(loss)
    check(worst==p,"upper")
    # Under the prior over hard worlds the lower bound holds for
    # every point at which the pivot would be polled on an all-low path.
    for j in range(k+1):
        low = int(j<k)
        if M==k-1:
            high = k-1 if j==k else j
        else:
            high = F(sum(min(v,j) for v in range(1,k+1)),k)
        check(p*low+(1-p)*high>=p,"lower")
    return dict(weak=k,worst=str(worst),profiles=len(values))


def run():
    return dict(games=small(),examples=prices(),queries=[lottery(k) for k in range(1,8)])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
