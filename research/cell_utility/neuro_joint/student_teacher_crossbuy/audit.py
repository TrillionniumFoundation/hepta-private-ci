"""A second certificate via all oriented relabellings and recursive moment propagation."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import combinations,permutations
import json
from math import gcd
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crossshift.flip import terms,check
from ..student_teacher_crossvalue.review import losses

HOME = Path(__file__).parent
PAIRS = tuple(combinations(range(4),2))
FEE = F(2,25)
ROOT = (1,)*6
LAST = 12
ROTATIONS = tuple(tuple(PAIRS.index(tuple(sorted((p[i],p[j])))) for i,j in PAIRS)
                  for p in permutations(range(4)))
ORIENTED = tuple(w for choice in ROTATIONS for w in (choice, choice[::-1]))
check(len(set(ORIENTED))==48)


@lru_cache(None)
def reduce(v):
    d = gcd(*v)
    options = (tuple(v[i]//d for i in t) for t in ORIENTED)
    return min(options,key=lambda e:(e[0],e[5],e[1],e[4],e[2],e[3]))


@lru_cache(None)
def stop(v,r):
    d,n = r.denominator,r.numerator
    mix = [(d-n)*v[j]+n*v[5-j] for j in range(6)]
    bank = Counter()
    for p in ORIENTED:
        if mix[p[0]]:
            bank[tuple(mix[i] for i in p)] += mix[p[0]]
    check(sum(bank.values())==8*d*sum(v))
    first,weak = terms(bank)
    return losses(first,weak,None)


@lru_cache(None)
def edges(v,active):
    out=[]
    for i in range(4):
        # Observable masses. Neutral and a definitive sign have probability
        # 1/4 each in the true world. Weak true/false have 3/8 and 1/8.
        weights=Counter({v:2*sum(v)})
        for sign in (False,True):
            agrees=tuple((i in p)==sign for p in PAIRS)
            for confirmed in (False,True):
                next_v=tuple(weight*(2*match+int(not confirmed))
                             for weight,match in zip(v,agrees,strict=True))
                if sum(next_v):
                    weights[reduce(next_v)] += sum(next_v)
        check(sum(weights.values())==8*sum(v))
        out.append(weights)
    return out if active else [sum(out,Counter())]


def evaluate(r,active,levels,record):
    table = {}
    perfect = stop((1,0,0,0,0,0),r)[0]

    @lru_cache(None)
    def visit(t,v):
        low, high = stop(v,r)
        ends = low, high, low if t<LAST else perfect
        halted = (F(1),)+(F(0),)*(LAST-t)
        if t==LAST:
            return ends,halted,low,high
        alternatives = []
        for counts in edges(v,active):
            weight = sum(counts.values())
            items = [(F(count,weight), visit(t+1,y)) for y,count in counts.items()]
            value = tuple(FEE+sum(q*res[0][j] for q,res in items) for j in range(3))
            times = (F(0),)+tuple(sum(q*res[1][i] for q,res in items) for i in range(LAST-t))
            alternatives.append((value,times,*[sum(q*res[i] for q,res in items) for i in (2,3)]))
        indices = [min(range(len(alternatives)),key=lambda k:alternatives[k][0][j])
                   for j in range(3)]
        forced = tuple(alternatives[j][0][i] for i,j in enumerate(indices))
        use = [j if forced[i]<ends[i] else -1 for i,j in enumerate(indices)]
        table[t,v] = use
        best = tuple(min(a,b) for a,b in zip(ends,forced,strict=True)) if t else forced
        if t and use[1]<0:
            return best,halted,low,high
        return best,*alternatives[indices[1]][1:]

    (a,b,c),time,x,y = visit(0,ROOT)
    L,H = stop(ROOT,r)
    count = sum(i*q for i,q in enumerate(time))
    paid = count*FEE
    check(sum(time)==1 and b==paid+y)
    check(record["rows"]==len(table)==sum(levels[:-1]))
    packed = [[t,v,*table[t,v]] for t,v in sorted(table,key=lambda k:(-k[0],k[1]))]
    check(record["actions_sha256"]==sha256(json.dumps(packed,separators=(",",":")).encode()).hexdigest())
    net = (L-b,H-a)
    check(tuple(map(F,record["forced_optimum"]))==net)
    check(tuple(map(F,record["optimal_including_stop"]))==tuple(max(0,i) for i in net))
    check(F(record["unlimited_forced_upper"])==H-c)
    forced = record["forced_conservative"]
    check(tuple(map(F,forced["losses"]))==(x,y))
    check(tuple(map(F,forced["net"]))==(L-b,H-x-paid))
    check(tuple(map(F,forced["stop"]))==time)
    check(F(forced["count"])==count and F(forced["paid"])==paid)
    check(F(forced["extra_per_query"])==(L-b)/count)
    size = visit.cache_info().currsize
    check(size==sum(levels))
    return size


def run():
    tick = process_time_ns(),perf_counter_ns()
    raw = (HOME/"results.json").read_bytes()
    data = json.loads(raw)
    check(F(data["fee"])==FEE and data["depth"]==LAST)
    check(set(data["profiles"])=={"0","1/20","1/10","1/4","1/2"})
    calls = 0
    for r,group in data["profiles"].items():
        check(set(group)=={"random","targeted"})
        for name,record in group.items():
            calls += evaluate(F(r),name=="targeted",data["nodes"],record)
    return dict(source=sha256(raw).hexdigest(),cases=10,decisions_including_terminal=calls,
                orientations=len(ORIENTED)),dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    output,times=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(output,sort_keys=True,indent=2))
