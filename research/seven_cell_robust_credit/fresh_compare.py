"""Enclose mixed reward, call and CVaR gains. Use world pairs for population bounds."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import gzip
from pathlib import Path
import sys

from fresh_splice import ARMS,COHORTS,LAWS,PAIRS,protocol,wire,pin
from scale_audit import check

GRID = 2**72
PAIRED = 77
PAIRS_TO_TEST = [(k,"E6") for k in ARMS[1:]] + [
    ("interval","Q46"),("interval","B17"),("interval","composed"),
    ("parent_interval","B17"),("interval","parent_interval")]
LABELS = ("mean","risk_reduction","calls_reduction","J")


def decode(rows):
    reward,calls = Counter(),Counter()
    for x,n,p in rows:
        x,p = F(x),F(p)
        check(-3<=x<=1 and 0<p<=1 and type(n)==int and 1<=n<=7)
        reward[x] += p
        calls[n] += p
    check(sum(reward.values())==sum(calls.values())==1)
    return reward,calls


def integral(hist):
    return sum(x*m for x,m in hist.items())


def shortfall(parent,child):
    # Area where the child's reward CDF is higher, equal to the positive
    # loss under the monotone coupling. This is zero for weak dominance.
    v = sorted(parent.keys()|child.keys())
    difference,total = F(),F()
    for left,right in zip(v,v[1:]):
        difference += child[left]-parent[left]
        total += max(0,difference)*(right-left)
    check(0<=total<=4)
    return total


def metrics(reward,calls,total):
    check(sum(reward.values())==sum(calls.values())==total)
    m,n = integral(reward)/F(total),integral(calls)/F(total)
    xs = sorted(reward)
    left = total
    tail = F()
    for x in xs:
        filled = min(20*reward[x],left)
        tail += x*filled
        left -= filled
        if left==0:
            break
    check(left==0)
    r = -tail/total
    return (m,-r,-n,m-r/4-n/100)


class Aggregate:
    def __init__(self):
        self.n = 0
        self.r,self.c = Counter(),Counter()

    def add(self,p):
        self.n += 1
        for target,source in zip((self.r,self.c),p,strict=True):
            for x,v in source.items():
                target[x] += v*GRID//1

    def bounds(self):
        mass = self.n*GRID
        def extend(h,x):
            out = h.copy()
            out[x] += mass-sum(h.values())
            check(out[x]>=0)
            return out
        lo = metrics(extend(self.r,-3),extend(self.c,7),mass)
        hi = metrics(extend(self.r,1),extend(self.c,1),mass)
        check(all(a<=b and b-a<F(1,10**12) for a,b in zip(lo,hi,strict=True)))
        return lo,hi


class Compare:
    def __init__(self):
        self.n = 0
        self.rows = Counter()
        self.damage = 0

    def add(self,c,p,m,v,same_joint):
        self.n += 1
        loss = shortfall(p[0],c[0])
        self.damage += -(-loss*GRID//1)
        self.rows["equal_joint"] += int(same_joint)
        self.rows["equal_payoff"] += int(p[0]==c[0])
        self.rows["equal_calls"] += int(p[1]==c[1])
        self.rows["dominates_or_equal"] += int(loss==0)
        self.rows["component_decline"] += int(any(x<y for x,y in zip(m,v,strict=True)))
        self.rows["j_positive"] += int(m[-1]>v[-1])
        self.rows["j_negative"] += int(m[-1]<v[-1])

    def report(self,c,p,population):
        lower = [a-b for a,b in zip(c[0],p[1],strict=True)]
        upper = [a-b for a,b in zip(c[1],p[0],strict=True)]
        def zero(j):
            check(lower[j]<=0<=upper[j])
            lower[j] = upper[j] = F()
        if self.rows["equal_payoff"]==self.n:
            zero(0)
            zero(1)
        if self.rows["equal_calls"]==self.n:
            zero(2)
        # Pointwise stochastic dominance also survives uniform mixing.
        if self.rows["dominates_or_equal"]==self.n:
            lower[0],lower[1] = max(F(),lower[0]),max(F(),lower[1])
        for v in (lower,upper):
            v[3] = v[0]+v[1]/4+v[2]/100
        check(all(type(a) is F and type(b) is F and a<=b for a,b in zip(lower,upper,strict=True)))
        passed = all(v>=0 for v in lower) and lower[3]>0
        def units(v,sign):
            return [sign*(sign*x*10**15//1) for x in v]
        out = dict(lo_1e15=units(lower,1),hi_1e15=units(upper,-1),group=self.n,rows=self.rows,
                   empirical=passed,strict_decline=any(v<0 for v in upper))
        if population:
            eps = F(PAIRED,1000)
            check(PAIRS==512 and 2*PAIRS*eps**2>=6)
            m = lower[0]-8*eps
            risk = -min(F(4),20*(F(self.damage,self.n*GRID)+4*eps))
            calls = lower[2]-6*eps
            j = m+risk/4+calls/100
            out.update(population_lower_1e15=units((m,risk,calls,j),1),
                       population=(min(m,risk,calls)>=0 and j>0))
        return out


def evaluate(dest):
    receipt = json.loads((dest/"complete").read_bytes())
    seal = (dest/"seal").read_bytes()
    check(seal==wire(protocol()) and pin(seal)==receipt["seal"])
    check(pin((dest/"entropy").read_bytes())==receipt["entropy"])
    groups = list(product((*COHORTS,"pooled"),LAWS))
    data = {(g,k):Aggregate() for g in groups for k in ARMS}
    compare = {(g,k,p):Compare() for g in groups for k,p in PAIRS_TO_TEST}
    cover = Counter()
    signatures = set()
    trace = sha256()
    for i in range(PAIRS):
        raw = gzip.decompress((dest/f"{i:04d}.gz").read_bytes())
        rows = json.loads(raw)
        check(wire(rows)==raw)
        trace.update(raw)
        for d,row in zip(COHORTS,rows,strict=True):
            check(row["index"]==i and row["split"]==d)
            signatures.add(row["signature"])
            for case,values in row["coverage"].items():
                for term,x in values.items():
                    cover[d+"/"+case+"/"+term] += x
            for law in LAWS:
                arms = row["laws"][law]
                check(set(arms)==set(ARMS))
                pmfs = {k:decode(x) for k,x in arms.items()}
                scores = {k:metrics(*v,F(1)) for k,v in pmfs.items()}
                for g in ((d,law),("pooled",law)):
                    for k,v in pmfs.items():
                        data[g,k].add(v)
                    for k,p in PAIRS_TO_TEST:
                        compare[g,k,p].add(pmfs[k],pmfs[p],scores[k],scores[p],arms[k]==arms[p])
    check(receipt["signature_count"]==len(signatures))
    results = {}
    passed = True
    accepted = True
    for g in groups:
        values = {k:data[g,k].bounds() for k in ARMS}
        rows = {}
        for k,p in PAIRS_TO_TEST:
            primary = (k,p)==("interval","E6")
            z = compare[g,k,p].report(values[k],values[p],primary)
            rows[k+"-"+p] = z
            if primary:
                passed = passed and z["empirical"]
                accepted = accepted and z["population"]
        results["/".join(g)] = rows
    return dict(trace=trace.hexdigest(),coverage=cover,groups=results,primary_empirical=passed,
                primary_population=accepted,labels=list(LABELS),pairs=PAIRS,grid=GRID,
                fresh_worlds=2*PAIRS,pmfs=2*PAIRS*len(LAWS)*len(ARMS),signatures=len(signatures),
                seal=pin(seal),tape=receipt["entropy"])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(evaluate(Path(sys.argv[1]))))
