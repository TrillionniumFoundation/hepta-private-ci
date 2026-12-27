"""Resolve four offers by integrating a second unresolved service group."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from math import comb,gcd
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import menu
from ..student_teacher_crossvalue import refine as r

b = menu.b
a = b.audit
check = b.check
HOME = Path(__file__).parent


@lru_cache(None)
def pulses(i,j):
    table = Counter()
    for left in a.WEAK:
        for right in a.WEAK:
            mass = tuple(left[int(i not in q)]*right[int(j not in q)] for q in a.MAPS)
            g = gcd(*mass)
            table[tuple(x//g for x in mass)] += g
    check(all(sum(x[k]*w for x,w in table.items())==6**24 for k in range(6)))
    return table.items()


@lru_cache(None)
def integrate(old,i,j):
    x,y,z,d,e,f = old
    return sum(w*a.error(x*A+y*B+z*C,d*D+e*E+f*G)
               for (A,B,C,D,E,G),w in pulses(i,j))


def averaged(old,m):
    # After averaging over the full relabelling group, unconfirmed cues
    # other than target zero are interchangeable. Cue 3 and then cue 2
    # are their representatives. For m=2 the last term is absent.
    extra = 3-m
    return (integrate(old,0,0)+extra*integrate(old,3,3)+
            2*extra*integrate(old,0,3)+
            (extra*(extra-1)*integrate(old,2,3) if extra>1 else 0))


@lru_cache(None)
def two(row):
    # At risk one half the posterior is symmetric within complementary pairs.
    bank = Counter(b.reorder(row,t) for t in b.TRANSFORMS)
    groups = [Counter() for _ in range(3)]
    for v,n in bank.items():
        for m in range(3):
            by_observation = {}
            pins = set(range(1,m+1))
            for i,pair in enumerate(a.MAPS):
                key = pair & pins
                by_observation.setdefault(key,[0]*6)[i] = v[i]
            for part in by_observation.values():
                if not sum(part[:3]) or not sum(part[3:]):
                    continue
                factor = gcd(*part)
                groups[m][tuple(x//factor for x in part)] += factor*n
    scale = 24*sum(row)*4*8**9*6**24
    return tuple(F(sum(averaged(k,m)*n for k,n in group.items()),scale*(4-m)**2)
                 for m,group in enumerate(groups))


def partition(v):
    x = tuple(a+b for a,b in zip(v,reversed(v),strict=True))
    g = gcd(*x)
    return tuple(i//g for i in x)


@lru_cache(None)
def exactly_two(m):
    q = (4-m)*(1-r.P)/4
    return sum((-1)**j*comb(3,m)*comb(m,j)*q*q/(1-(m-j*r.P)/4)**3
               for j in range(m+1))


def conditioned(row):
    raw,weak = b.profile(row,menu.RATE)
    later = two(partition(row))
    lower = upper = 0
    for m in range(3):
        none,one,remaining = r.weights(m,None)
        pair = exactly_two(m)
        check(0<=pair<=remaining and 0<=later[m]<=weak[m]<=raw[m])
        base = none*raw[m]+one*weak[m]
        lower += base+pair*later[m]
        upper += base+remaining*later[m]
    old_lo,old_hi = r.bracket((raw,weak),None)
    check(old_lo<=lower<=upper<=old_hi)
    return lower,upper


def optimize(levels,prices):
    ranks = menu.rank_mass(4)
    future = [{},{},{}]
    root = []
    policy = {}
    for t in reversed(range(13)):
        stage = [{},{},{}]
        for row in levels[t]:
            low,high = prices[row]
            if t==12:
                stage[0][row] = low
                stage[1][row] = high
                stage[2][row] = prices[b.representative(b.KNOWN)][0]
                continue
            edges = b.options(row,True)
            for j,cost in enumerate((low,high,low)):
                q,command = menu.request(edges,future[j],ranks)
                stage[j][row] = min(q,cost)
                if j==1:
                    policy[t,row] = command if not t or q<cost else ()
                if not t:
                    root.append(q)
        future = stage
    low,high = prices[b.ROOT]
    a,bound,relaxed = root
    stopped,n,_,_ = menu.evaluate(4,policy)
    return dict(positive=(low-bound,high-a),after_exit=(max(0,low-bound),max(0,high-a)),
                relaxed_upper=high-relaxed,commands=menu.digest(levels,policy),paid=n*b.FEE,
                mean=n,break_even_surplus_per_query=(low-bound)/n,stopped=stopped)


def run():
    tick = process_time_ns(),perf_counter_ns()
    raw = (HOME/"results.json").read_bytes()
    prior = json.loads(raw)
    check(prior["first_possible"]==4 and prior["first_certain"]==5)
    levels = b.tree()
    costs = {row:conditioned(row) for row in levels[-1]}
    solution = optimize(levels,costs)
    lo,hi = solution["positive"]
    first,last = prior["cases"]["4"]["positive_budget"]
    check(F(first,prior["grid"])<=lo<=hi<=F(last,prior["grid"]))
    frozen = sorted(costs.items())
    digest = sha256(json.dumps(frozen,default=str,separators=(",",":")).encode()).hexdigest()
    return dict(original=sha256(raw).hexdigest(),price_digest=digest,states=len(costs),
                pairs=[exactly_two(i) for i in range(3)],**solution),dict(
                total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]],
                partitions=two.cache_info().currsize,integrals=integrate.cache_info().currsize)


if __name__=="__main__":
    check(len(sys.argv)==2)
    answer,times = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(answer,default=str,sort_keys=True,indent=2))
