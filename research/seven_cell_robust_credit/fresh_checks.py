"""Exact deterministic tests for enclosure and coupling, no samples or model calls."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
from fresh_compare import Aggregate,Compare,metrics,shortfall
from scale_audit import check


def make(i,n):
    return (Counter({F(-3):F(i,n),F(1):F(n-i,n)}),
            Counter({7:F(i,n),1:F(n-i,n)}))


def main():
    total = 0
    for n in (3,7,20,39):
        for i,j in product(range(n+1),repeat=2):
            m,q = make(i,n),make(j,n)
            check(shortfall(q[0],m[0])==4*max(0,F(i-j,n)))
            panel = []
            for k,x in ((i,m),(j,q)):
                agg = Aggregate()
                agg.add(x)
                exact = metrics(*x,F(1))
                check(exact[0]==1-4*F(k,n) and exact[1]==1-4*min(1,F(20*k,n)))
                bounds = agg.bounds()
                check(all(a<=b<=c for a,b,c in zip(bounds[0],exact,bounds[1],strict=True)))
                panel.append((bounds,exact))
            z = Compare()
            z.add(m,q,panel[0][1],panel[1][1],i==j)
            rec = z.report(panel[0][0],panel[1][0],True)
            check(rec["strict_decline"]==(i>j))
            if i==j:
                check(rec["lo_1e15"]==rec["hi_1e15"]==[0]*4)
            total += 1
    print("enclosure and coupling",total)


if __name__=="__main__":
    main()
