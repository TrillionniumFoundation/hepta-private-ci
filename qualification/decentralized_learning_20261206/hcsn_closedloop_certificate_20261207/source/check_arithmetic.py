"""Independent Fraction analytic checks of dyadic transcendental enclosures.

This is an implementation check at declared points, not a proof by sampling.
The proof for all admitted calls is the range-reduced Taylor remainder.
"""
from fractions import Fraction as F
import json,pathlib,time
from intervals import I,S,BITS,exp_positive_point,tanh_point,bernoulli_point

def exact_exp_bounds(x):
    assert x>=0
    m=0
    while x/(2**m)>F(1,8):m+=1
    y=x/(2**m)
    term,total=F(1),F(1)
    for k in range(1,81):
        term=term*y/k
        total+=term
    next_term=term*y/81
    lo,hi=total,total+next_term/(1-y/82)
    for _ in range(m):
        lo*=lo;hi*=hi
    return lo,hi

def contains(interval,lo,hi):
    assert F(interval.lo,S)<=lo<=hi<=F(interval.hi,S)

def main():
    started=time.perf_counter_ns()
    points=[F(0),F(1,2**121),F(1,2**120),F(1,2**119),F(1,2**40),
            F(1,16),F(1,8),F(1,3),F(1),F(3,2),F(5),F(15),F(16)]
    count=0
    for original in points:
        # The admitted point is exactly the downward dyadic endpoint.
        q=original.numerator*S//original.denominator
        x=F(q,S)
        lo,hi=exact_exp_bounds(x)
        contains(exp_positive_point(q),lo,hi);count+=1
        two_lo,two_hi=exact_exp_bounds(2*x)
        tlo,thi=(two_lo-1)/(two_lo+1),(two_hi-1)/(two_hi+1)
        contains(tanh_point(q),tlo,thi);count+=1
        contains(tanh_point(-q),-thi,-tlo);count+=1
        if x:
            blo,bhi=x/(hi-1),x/(lo-1)
        else:blo=bhi=F(1)
        contains(bernoulli_point(q),blo,bhi);count+=1
        contains(bernoulli_point(-q),blo+x,bhi+x);count+=1
    # Interval arithmetic corner checks include both signs and non-dyadic values.
    cases=[(I(-7,11),I(3,19)),(I(-S,2*S),I(-4*S,-S)),(I(1,S+1),I(7,13))]
    primitive=0
    for x,y in cases:
        for a in (F(x.lo,S),F(x.hi,S)):
            for b in (F(y.lo,S),F(y.hi,S)):
                contains(x+y,a+b,a+b);primitive+=1
                contains(x-y,a-b,a-b);primitive+=1
                contains(x*y,a*b,a*b);primitive+=1
                contains(x.divide(y),a/b,a/b);primitive+=1
    result={"transcendental_enclosure_comparisons":count,"rational_interval_corner_checks":primitive,
            "all_passed":True,"elapsed_ns":time.perf_counter_ns()-started,
            "scope":"Independent higher-order exact Fraction enclosures at fixed mathematical points; no source model/data or fresh execution",
            "not_an_all_inputs_formal_proof":True}
    print(json.dumps(result),flush=True)

if __name__=="__main__":main()
