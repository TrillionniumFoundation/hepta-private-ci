"""A disclosed mark can separate a grouped Bellman recursion from an unrestricted history policy."""
from pathlib import Path
from fractions import Fraction as F
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from marked_test import sqrt_bounds,show,raw,ROUND_FLOOR
from marked_order import certify,check
beta=F(6,5)
def first_stage(lo,hi,low_mark):
    # actual postmark continuation, same high-cost continuation in both alternatives
    a,b=low_mark,F(-2)
    m,n=(F(9,10)*x+(a+b)/20 for x in [lo,hi])
    check(n<0,'negative law')
    L=F(9,10)*hi*hi+(a*a+b*b)/20-m*m
    U=F(9,10)*lo*lo+(a*a+b*b)/20-n*n
    lower=(m-F(7,4)-beta*(sqrt_bounds(1+U)[1]-1))/3
    upper=(n-F(7,4)-beta*(sqrt_bounds(1+L)[0]-1))/3
    return lower,upper

def main():
    cert=certify(1,beta,1,[(F(1,10),1,2)])
    check(cert['all_steps'] and F(7,4)+F(1,10)+beta*(sqrt_bounds(F(6,5))[1]-1)<2,'row valid')
    l,u=sqrt_bounds(F(11,10))
    left=(-1-F(7,4)-beta*(u-1))/3
    right=(-1-F(7,4)-beta*(l-1))/3
    best=first_stage(left,right,F(0))
    alternative=first_stage(left,right,F(-1,20))
    gain=alternative[0]-best[1]
    check(gain>F(1,100000),'history strictly improves')
    return dict(grouped_row=cert,first_continuation=show(left),markov=show(best[0]),
                history=show(alternative[0]),gain_lower=show(gain,ROUND_FLOOR))
if __name__=='__main__':print(raw(main()))
