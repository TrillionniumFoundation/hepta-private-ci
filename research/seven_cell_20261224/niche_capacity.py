"""Post-score finite allocation and conditional randomization. No learning admission."""
from collections import Counter
from fractions import Fraction as F
from math import comb
from pathlib import Path
import sys

from room_data import check,encode
from site_data import HERE,read
from site_native import Q
from bikes_native import pin
from niche_native import P,parts,kt
from niche_stream import children,marginal


def shapes(hour):
    a,b = children(hour)
    return [(hour,)]+[i+j for i in ((a,),children(a)) for j in ((b,),children(b))]


def brier(p,n,s):
    return n*p*p-2*s*p*P+s*P*P


def count_future(paths,y):
    events = [[0,0] for _ in range(168)]
    for path,t in zip(paths,y,strict=True):
        for k in path:
            events[k][0] += 1
            events[k][1] += t
    return events


def conditional(training,events):
    # Fix the observed sizes and the total successes in each (hour, working-day) stratum.
    actual = expected = 0
    expected = F()
    var = F()
    common = matched = empty = novel = shifted = more = 0
    hit = []
    for k in range(24,72):
        left,right = children(k)
        n,s = parts(training[k])
        a,x = parts(training[left])
        b,z = parts(training[right])
        check(a+b==n and x+z==s,"support")
        counts = {}
        for j in range(max(0,s-b),min(s,a)+1):
            cost = brier(kt(a+(j<<32)),*events[left])+brier(kt(b+((s-j)<<32)),*events[right])
            counts[j]=(cost,comb(a,j)*comb(b,s-j))
        den = comb(n,s)
        check(sum(w for c,w in counts.values())==den,"hypergeometric")
        avg = F(sum(c*w for c,w in counts.values()),den)
        actual += counts[x][0]
        expected += avg
        var += F(sum(w*c*c for c,w in counts.values()),den)-avg**2
        common += brier(kt(training[k]),*events[k])
        match = ((s+1)*P+(n+2)//2)//(n+2)
        matched += brier(match,*events[k])
        for i,child in enumerate((left,right)):
            ni,si = parts(training[child])
            m,r = events[child]
            if ni==0 and m>0:
                empty += 1
                novel += m
                more += r
                shifted += brier(kt(training[k]),m,r)-brier(kt(training[child]),m,r)
        if counts[x][0]!=avg:
            hit.append(int(counts[x][0]<avg))
    norm = 350*P**2
    return dict(parent=common/norm,matched_mass=matched/norm,expected_permuted=float(expected/norm),
                full=actual/norm,conditional_gain=float((expected-actual)/norm),
                exact_conditional_gain=str((expected-actual)/norm),
                permutation_sd=float(var/norm**2)**.5,different=len(hit),better=sum(hit),
                unseen_keys=empty,unseen_windows=novel,unseen_hits=more,
                unseen_gain=shifted/norm,seen_gain=(common-actual-shifted)/norm)


def frontier(lock,outcome):
    words = lock["training"]["words"]
    active = set(lock["training"]["active"])
    events = count_future(lock["paths"],outcome["outcomes"])
    costs = [brier(kt(w),n,s) for w,(n,s) in zip(words,events,strict=True)]
    # Each entry stores an optimum and a reproducible representative. One uses future labels.
    oracle = {0:(0,())}
    trained = {0:(F(1),())}
    greedy = []
    table = []
    for h in range(24):
        variants = shapes(h)
        terms = []
        for j,v in enumerate(variants):
            loss = sum(costs[k] for k in v)
            mass = F(1,2 if j==0 else 8)
            for k in v:
                mass *= marginal(*parts(words[k]))
            if set(v).issubset(active):
                greedy.append(j)
            terms.append((len(v),loss,mass))
        table.append(terms)
        new_a,new_b = {},{}
        for budget in oracle:
            for j,(size,loss,mass) in enumerate(terms):
                key = budget+size
                ca,pa = oracle[budget]
                cb,pb = trained[budget]
                a,b = (ca+loss,pa+(j,)),(cb*mass,pb+(j,))
                if key not in new_a or a<new_a[key]:
                    new_a[key]=a
                if key not in new_b or b[0]>new_b[key][0] or (b[0]==new_b[key][0] and b[1]<new_b[key][1]):
                    new_b[key]=b
        oracle,trained = new_a,new_b
    check(len(greedy)==24 and set(oracle)==set(trained)==set(range(24,97)),"complete choices")
    denom = len(lock["paths"])*P**2
    def loss_of(seq):
        return sum(table[h][j][1] for h,j in enumerate(seq))
    def choose(chosen):
        return dict(leaves=sum(table[h][j][0] for h,j in enumerate(chosen)),
                    brier=loss_of(chosen)/denom,choices=list(chosen))
    for name,policy in [("hour",[0]*24),("day",[1]*24),("full",[4]*24),("hard",greedy)]:
        j = lock["arms"].index(name)
        cost = sum((row[0][j]-t*P)**2 for row,t in zip(lock["streams"],outcome["outcomes"],strict=True))
        check(cost==loss_of(policy),"published integer score")
    trend = outcome["controls"]["trend"]["q48"]
    best = min(oracle,key=lambda k:oracle[k][0])
    best_map = max(trained,key=lambda k:trained[k][0])
    def first(cost):
        return next((k for k in sorted(oracle) if cost(k)*(Q//P)**2<trend),None)
    report = []
    for k in sorted(oracle):
        a,u = oracle[k]
        b,v = trained[k]
        check(a==loss_of(u)<=loss_of(v),"allocation optimum")
        report.append([k,a,loss_of(v),"".join(map(str,u)),"".join(map(str,v))])
    return dict(freeze=pin(lock),outcome=pin(outcome),comparison=conditional(words,events),
                greedy=choose(greedy),oracle=choose(oracle[best][1]),map=choose(trained[best_map][1]),
                matched_map=choose(trained[len(active)][1]),same_size_oracle=choose(oracle[len(active)][1]),
                first_below_trend_oracle=first(lambda k:oracle[k][0]),
                first_below_trend_map=first(lambda k:loss_of(trained[k][1])),
                denominator=denom,frontier=report)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(frontier(read(HERE/"niche_freeze.json"),read(HERE/"bikes_results.json"))))
