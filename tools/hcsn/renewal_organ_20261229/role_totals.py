"""Count complete-queue Q24 deferrals exactly. No upstream code or Farey table.
For D=1..Q, S=0..D, U=0, F=D-S, strict retry iff S/D>x.
All figures are counts of integer pairs at a fee, not empirical frequencies.
"""
import argparse
from fractions import Fraction as F
from math import gcd
import json

Q=1<<24

def check(ok,description):
    if not ok:
        raise ArithmeticError(description)

def exponential(z,terms=32):
    # Positive Taylor sum and geometric majorant for the omitted tail.
    check(0<=z<=1,'series argument')
    term=total=F(1)
    for i in range(1,terms+1):
        term=term*z/i
        total+=term
    first=term*z/(terms+1)
    return total,total+first/(1-z/(terms+2))

def bounds(t):
    check(type(t) is int and 0<=t<=16,'fee')
    if t in (0,16):
        return F(t,16),F(t,16)
    al,ah=exponential(F(t,16))
    bl,bh=exponential(F(1))
    lo=(1-1/al)/(1-1/bh)
    hi=(1-1/ah)/(1-1/bl)
    check(0<lo<hi<1,'interior bounds')
    return lo,hi

def lattice(n,a,b):
    """Sum floor(d*a/b), d=1..n. Uses integer rectangle reciprocity."""
    if not n or not a:
        return 0
    q,r=divmod(a,b)
    whole=q*n*(n+1)//2
    if not r:
        return whole
    k=n*r//b
    # Boundary r*d=b*j belongs to both closed regions.
    edge=k*gcd(b,r)//r
    return whole+n*k-lattice(k,b,r)+edge

def count(t,q=Q):
    lo,hi=bounds(t)
    L,H=(lo*q)//1,-((-hi*q)//1)
    check((t in (0,16) and L==H==q*t//16) or
          (0<t<16 and H==L+1 and L<lo*q<=hi*q<H),'Q24 bin')
    lower=lattice(q,L,q)
    upper=lattice(q,H,q)
    middle=lattice(q,lo.numerator,lo.denominator)
    # Pointwise monotonicity: equal sums imply equal floors for every d.
    check(middle==lattice(q,hi.numerator,hi.denominator),'exact floor certificate')
    stop=middle-lower
    retry=upper-middle
    defer=upper-lower
    total=q*(q+3)//2
    check(min(stop,retry)>=0 and stop+retry==defer,'partition')
    check(2*defer==(H-L)*(q+1)+gcd(H,q)-gcd(L,q),'closed form')
    # L equality never deferred; H equality deferred only at interior fees.
    right_ties=gcd(H,q) if H!=L else 0
    check(right_ties<=retry,'upper-end equality')
    check(0<=q+lower<=q+middle<=q+upper<=total,'all old actions')
    return dict(t=t,L=L,H=H,deferred=defer,retry=retry,stop=stop,
                upper_ties_in_retry=right_ties,lower_ties_not_deferred=gcd(L,q),
                exact_stop_all=q+middle,exact_retry_all=total-q-middle)

def small_oracles():
    sums=0
    for b in range(1,50):
        for a in range(2*b+1):
            for n in (1,2,7,16,31,64):
                check(lattice(n,a,b)==sum(d*a//b for d in range(1,n+1)),'reciprocity')
                sums+=1
    pairs=0
    for q in (1,2,7,16,31,64,128):
        for t in range(17):
            r=count(t,q)
            lo,hi=bounds(t)
            retry=stop=0
            for d in range(1,q+1):
                for s in range(d+1):
                    pairs+=1
                    if r['L']*d < q*s <= r['H']*d:
                        if s*lo.denominator<=d*lo.numerator:
                            stop+=1
                        elif s*hi.denominator>d*hi.numerator:
                            retry+=1
                        else:
                            raise ArithmeticError('insufficient precision in small oracle')
            check((retry,stop)==(r['retry'],r['stop']),'direct count')
    return dict(rational_floor_sums=sums,small_queue_and_fee_cases=pairs)

def run():
    rows=[count(t) for t in range(17)]
    total={k:sum(r[k] for r in rows) for k in
           ('deferred','retry','stop','upper_ties_in_retry','lower_ties_not_deferred',
            'exact_stop_all','exact_retry_all')}
    check(total['retry']+total['stop']==total['deferred'],'all deferred')
    check(total['exact_stop_all']+total['exact_retry_all']==17*Q*(Q+3)//2,'all cases')
    check(rows[0]['exact_stop_all']==Q and rows[16]['exact_retry_all']==0,'fee endpoints')
    check(rows[8]['deferred']==Q//2,'half-cost Q24 cross-check')
    return dict(Q=Q,scope='complete counts only, prior to authorization or budgets',
                queue_pairs_per_fee=Q*(Q+3)//2,rows=rows,total=total,oracles=small_oracles())

def exhaustive(rows):
    # Optional independent streaming sum. Interior dyadic bounds use at
    # most 40 bits; d<=2^24 keeps every uint64 product below 2^64.
    import numpy as np
    refined=0
    tested=0
    for row in rows[1:-1]:
        xlo,xhi=bounds(row['t'])
        base=(xlo*(1<<40))//1
        check(base==(xhi*(1<<40))//1 and base+1<(1<<40),'dyadic envelope')
        lower=middle=upper=leftties=rightties=0
        for start in range(1,Q+1,1<<18):
            d=np.arange(start,start+(1<<18),dtype=np.uint64)
            tested+=len(d)
            L=d*row['L']
            H=d*row['H']
            lower+=int((L>>24).sum())
            upper+=int((H>>24).sum())
            leftties+=int(np.count_nonzero((L&(Q-1))==0))
            rightties+=int(np.count_nonzero((H&(Q-1))==0))
            l=(d*base)>>40
            h=(d*(base+1))>>40
            middle+=int(l.sum())
            for i in np.flatnonzero(l!=h):
                v=int(d[i])
                exact=(v*xlo)//1
                check(exact==(v*xhi)//1,'refined full denominator')
                middle+=exact-int(l[i])
                refined+=1
        check((middle-lower,upper-middle,leftties,rightties)==
             (row['stop'],row['retry'],row['lower_ties_not_deferred'],
              row['upper_ties_in_retry']),'exhaustive integer sum')
    return dict(interior_fee_denominators=tested,dyadic_refinements=refined)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--exhaustive',action='store_true',help='also scan all interior denominators, NumPy')
    args=parser.parse_args()
    result=run()
    if args.exhaustive:
        result['full_oracle']=exhaustive(result['rows'])
    print(json.dumps(result,indent=2,sort_keys=True))
