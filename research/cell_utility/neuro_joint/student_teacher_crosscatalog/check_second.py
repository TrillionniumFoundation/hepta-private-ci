"""Independent four-way check via one additional uniform cue and a transient chain."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from math import comb,gcd,lcm
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crossvalue.review import P,WEAK
from ..student_teacher_crossbuy import audit
from ..student_teacher_crossshift import flip
from . import review

check = review.check
HOME = Path(__file__).parent


@lru_cache(None)
def visits(m):
    entries = Counter({(0,0):F(1)})
    for n in range(m+1):
        for k in range(4):
            same = F(m,4)-(m-n)*P/4
            weak = (4-m)*(1-P)/4
            if k==3:
                same += weak
            value = entries[n,k]/(1-same)
            entries[n,k] = value
            if n<m:
                entries[n+1,k] += value*(m-n)*P/4
            if k<3:
                entries[n,k+1] += value*weak
    totals = tuple(comb(3,m)*entries[m,k] for k in range(4))
    check(sum(totals)==1/P)
    return totals


def mixed(row):
    merged = tuple(row[i]+row[5-i] for i in range(6))
    return tuple(x//gcd(*merged) for x in merged)


@lru_cache(None)
def losses(posterior):
    # Project to truth ++-- with target zero. The table of possible data is
    # invariant under all 48 orientations. One random new cue, allowing known
    # cues too, is drawn before invoking the exactly-one-weak-group routine.
    old = Counter()
    for perm in audit.ORIENTED:
        v = tuple(posterior[i] for i in perm)
        if v[0]:
            old[v] += v[0]
    first,once = flip.terms(old)
    law = Counter()
    for prior,n in old.items():
        for cue in range(4):
            for signal,w in WEAK.items():
                z = signal if cue<2 else -signal
                row = tuple(x*WEAK[z if cue in pair else -z]
                            for x,pair in zip(prior,audit.PAIRS,strict=True))
                check(row[0]==prior[0]*w)
                law[flip.normalize(row)] += n*w
    check(sum(law.values())==4*(6**12)*sum(old.values()))
    again,extended = flip.terms(law)
    low = high = 0
    for i in range(3):
        check(4*again[i]==i*first[i]+(4-i)*once[i])
        twice = (4*extended[i]-i*once[i])/(4-i)
        check(0<=twice<=once[i]<=first[i])
        a,b,c,d = visits(i)
        lower = a*first[i]+b*once[i]+c*twice
        low += lower
        high += lower+d*twice
    return low,high


def run():
    tick = process_time_ns(),perf_counter_ns()
    data = (HOME/"second.json").read_bytes()
    record = json.loads(data)
    check(sha256((HOME/"results.json").read_bytes()).hexdigest()==record["original"])
    layers = review.states()
    prices = {v:losses(mixed(v)) for v in layers[-1]}
    raw = json.dumps(sorted(prices.items()),separators=(",",":"),default=str).encode()
    check(sha256(raw).hexdigest()==record["price_digest"])
    check(tuple(map(F,record["pairs"]))==tuple(visits(m)[2] for m in range(3)))
    unit = 25
    for costs in prices.values():
        unit = lcm(unit,*(q.denominator for q in costs))
    exact = prices[audit.reduce(review.FULL)][0]
    table = {v:tuple(int(cost*unit*sum(v)) for cost in (*amount,exact))
             for v,amount in prices.items()}
    (low,high,free),policy = review.choose(12,4,layers,table,unit,8*4**4)
    a,b = prices[review.ROOT]
    check(tuple(map(F,record["positive"]))==(a-high,b-low))
    check(tuple(map(F,record["after_exit"]))==(max(0,a-high),max(0,b-low)))
    check(F(record["relaxed_upper"])==b-free)
    stop,_,_,digest = review.forward(layers,4,policy,8*4**4)
    check(digest==record["commands"] and tuple(map(F,record["stopped"]))==tuple(stop))
    k = sum(i*q for i,q in enumerate(stop))
    check(F(record["mean"])==k and F(record["paid"])==k*review.FEE)
    check(F(record["break_even_surplus_per_query"])==(a-high)/k)
    return dict(states=len(prices),record=sha256(data).hexdigest(),
                verified_actions=sum(map(len,layers[:-1]))),dict(
                total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]],
                detail=flip.detail.cache_info()._asdict(),partitions=losses.cache_info().currsize)


if __name__=="__main__":
    check(len(sys.argv)==2)
    results,times = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(results,sort_keys=True,indent=2))
