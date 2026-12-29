"""Post-hoc conditioning analysis of C04. Never feeds the Rust gate."""
from decimal import Decimal, localcontext
from fractions import Fraction
import json
import math

H = Fraction(1,4096)
D = Fraction(16,2**24)
Y = Fraction(-4080,2**24)
TOL = Fraction(1,10**10)*(1+abs(Y))
RHO2 = 2/(2+H*H)
PQ = (1-RHO2)/4
K = 1 << 160


def must(ok):
    if not ok:
        raise ArithmeticError("inconsistent certificate")


def eigenbounds(k):
    # Bound each exact eigenvalue by inclusive integer multiples of 1/k.
    n = math.isqrt(RHO2.numerator*k*k//RHO2.denominator)
    must(n*n <= RHO2*k*k < (n+1)**2)
    p = (k+n)//2, (k+n+2)//2
    q = k-p[1], k-p[0]
    must(0 < q[0] < q[1] < p[0] < p[1] < k)
    return p,q


def mult(x,y,k):
    return x[0]*y[0]//k,(x[1]*y[1]+k-1)//k


def power(x,t,k):
    if t<0:
        raise ValueError("negative exponent")
    z = k,k
    while t:
        if t&1:
            z = mult(z,x,k)
        x = mult(x,x,k)
        t >>= 1
    return z


def bounds(t,k=K):
    p,q = (power(x,t,k) for x in eigenbounds(k))
    return p[0]+q[0],p[1]+q[1]


def compare(t,threshold,k):
    lo,hi = bounds(t,k)
    if hi < threshold*k:
        return True
    if lo > threshold*k:
        return False
    raise ArithmeticError("increase precision or check equality")


def crossing(threshold,offset=0,k=K):
    if not 0<threshold<1 or offset not in (0,1):
        raise ValueError("domain")
    left,right = 0,1
    while not compare(right+offset,threshold,k):
        left,right = right,2*right
    while right-left>1:
        mid = (left+right)//2
        if compare(mid+offset,threshold,k):
            right = mid
        else:
            left = mid
    must(not compare(left+offset,threshold,k))
    must(compare(right+offset,threshold,k))
    return dict(first=right,threshold=str(threshold),offset=offset,
                before=bounds(left+offset,k),after=bounds(right+offset,k))


def exact_short(t):
    # S_0 = 2, S_1 = 1. Work over integer numerators, denominator v**i.
    if t<0:
        raise ValueError("negative exponent")
    u,v = PQ.numerator,PQ.denominator
    x,y = 2,v
    for _ in range(t):
        x,y = y,v*(y-u*x)
    return x,v**t


def decimal_shortcut(t):
    with localcontext() as ctx:
        ctx.prec = 75
        rho = (Decimal(RHO2.numerator)/Decimal(RHO2.denominator)).sqrt()
        return ((1+rho)/2)**t + ((1-rho)/2)**t


def solve():
    t = 4096
    n,d = exact_short(t)
    a,b = bounds(t)
    must(a*d <= n*K <= b*d and n*D > 2*TOL*d)
    gate = crossing(2*TOL/D)
    words = crossing(Fraction(1,32),1)
    for check in (gate,words):
        u = check["first"]+check["offset"]
        for i,side in ((u-1,"before"),(u,"after")):
            a,b = check[side]
            must(a <= Fraction(decimal_shortcut(i))*K <= b)
    ratio = (1+math.sqrt(float(RHO2)))**2 / float(1-RHO2)
    return dict(analysis="C04_real_arithmetic_v1",scale=K,rho_squared=str(RHO2),
                pq=str(PQ),condition_nonzero_approx=ratio,
                raw_tolerance=str(TOL),raw_at_limit_approx=float(D*n/(2*d)),
                normalized_sum_at_4096=bounds(t),word_gate_alone=words,raw_gate=gate,
                observed_rust_updates=t,late_floating_iteration_prediction=False,
                new_training_trial=False)


if __name__ == "__main__":
    print(json.dumps(solve(),sort_keys=True,indent=2))
