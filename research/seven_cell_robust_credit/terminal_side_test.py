"""Check the HIA terminal side gate and exact mixtures of terminal histories."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from scale_audit import check

PIN = "216f4a3bac41eb4958b100d0299e56f5397794b2568a0fce744042fc03734e5e"
S = 2**53
BAD = 2**64-1


def reference(a,l,h):
    if a>5 or h>S or l>h:
        return BAD
    if a<4 or l*2<=S<=h*2:
        return a
    return 4 if h*2<S else 5


def hit(a,p):
    check(a in (4,5))
    return p if a==5 else 1-p


def sweep(run):
    points = [0,1,S//2-1,S//2,S//2+1,S-1,S,S+1,BAD]
    for a,l,h in product([*range(7),BAD],points,points):
        run(a,l,h)
    counts = Counter()
    for i in range(65):
        p = F(i,64)
        for l,h,a in product(range(i+1),range(i,65),range(6)):
            b = run(a,l*(S//64),h*(S//64))
            if a<4:
                check(a==b)
                counts["protected"] += 1
            else:
                gain = 2*(hit(b,p)-hit(a,p))
                check(gain>=0 and (gain>0)==(a!=b))
                counts["strict" if gain>0 else "same"] += 1
    # Bounds of width a few ulps around fractions, including non-dyadic inputs.
    for den in range(1,129):
        for num in range(den+1):
            p = F(num,den)
            l = max(0,num*S//den-3)
            h = min(S,-(-num*S//den)+3)
            for a in (4,5):
                b = run(a,l,h)
                check(hit(b,p)==max(p,1-p))
                counts["rounded"] += 1
    return counts


def terminal(law,mass,a,p,cost,n):
    if a==0:
        law[-cost,n] += mass
    else:
        v = hit(a,p)
        law[1-cost,n] += mass*v
        law[-1-cost,n] += mass*(1-v)


def evaluate(law):
    check(sum(law.values())==1 and min(law.values())>=0)
    calls,dist = Counter(),Counter()
    for (x,n),mass in law.items():
        calls[n] += mass
        dist[x] += mass
    mean = sum(x*m for x,m in dist.items())
    risk = F()
    remaining = F(1,20)
    for x,m in sorted(dist.items()):
        use = min(m,remaining)
        remaining -= use
        risk -= 20*x*use
    check(remaining==0)
    return calls,dist,mean,risk


def mixtures(run):
    counts = Counter()
    for (a,b),(i,j),z in product(product((0,4,5),repeat=2),product(range(9),repeat=2),(1,4,7)):
        old,new = Counter(),Counter()
        predicted = F()
        for m,t,x,c,n in ((F(z,8),a,i,F(1,7),2),(1-F(z,8),b,j,F(2,5),5)):
            p = F(x,8)
            side = run(t,max(0,x*S//8-3),min(S,x*S//8+3))
            terminal(old,m,t,p,c,n)
            terminal(new,m,side,p,c,n)
            if t!=0 and t!=side:
                predicted += 2*m*abs(2*p-1)
        t0,d0,m0,r0 = evaluate(old)
        t1,d1,m1,r1 = evaluate(new)
        check(t0==t1 and m1-m0==predicted>=0 and r0>=r1)
        tail = 0
        for x in sorted(set(d0)|set(d1)):
            tail += d0[x]-d1[x]
            check(tail>=0)
        check(tail==0)
        counts["total"] += 1
        counts["strict_mean"] += int(m1>m0)
        counts["strict_tail"] += int(r1<r0)
    return counts


def negative(run):
    # At p=3/4 a flip is harmful if the interval is wrong. With exact
    # p, unequal side costs also break the guarantee.
    p = F(3,4)
    bad = run(5,0,S//4)
    check(hit(bad,p)-hit(5,p)==-F(1,2))
    expensive = run(4,3*S//4,3*S//4)
    check(2*(hit(expensive,p)-hit(4,p))-F(5,4)==-F(1,4))
    # A SUBMIT score rewrite that changes the stopping time can be worse.
    # Wait one step at cost 1/10 to learn the answer with certainty.
    old = (F(0),F(1,4),-1,-1,-1,-1)
    naive = (*old[:4],1-2*p,2*p-1)
    pick = lambda v: max(range(6),key=v.__getitem__)
    check(pick(old)==run(pick(old),3*S//4,3*S//4)==1 and pick(naive)==5)
    wait = 1-F(1,10)
    submit = 2*hit(pick(naive),p)-1
    check(submit-wait==-F(2,5))
    return dict(missing_coverage="-1",unequal_fees="-1/4",retiming="-2/5")


def main(lib):
    total = Counter()
    fds = []
    try:
        fn = mapped(lib,PIN,"terminal",fds)["choose_side"]
        def run(a,l,h):
            check(all(type(x)==int and 0<=x<=BAD for x in (a,l,h)))
            b = fn(a,l,h)
            check(b==reference(a,l,h))
            total["invalid" if b==BAD else "kept" if b==a else "flipped"] += 1
            return b
        return dict(sweep=sweep(run),mixtures=mixtures(run),negative=negative(run),calls=total)
    finally:
        while fds:
            os.close(fds.pop())


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2))
