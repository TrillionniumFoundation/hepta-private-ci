"""Integer-only decisions after normalization. Track all unsigned intermediate widths."""
from math import lcm
from ..direct_repeated.study import check
from ..direct_cancel_delivery.service import params

D = 4096
LIMITS = (64,128,256,512)


def normalize(prior,base,r,p,s,mode):
    from fractions import Fraction as F
    v = params(r,p,F(s,16),mode)
    b = lcm(*(x.denominator for x in prior))
    L = lcm(*(x.denominator for x in v))
    q = tuple(x.numerator*(b//x.denominator) for x in prior)
    costs = tuple(x.numerator*(L//x.denominator) for x in v)
    check(sum(q)==b and min(q)>=0 and (not base or q[1]==0),"counts")
    return r,2 if base else 3,b,*q,L,*costs


def compare(k,Y,V,M,K,zB):
    """Compare with zB=z*Y*b² for the exact common-denominator contract."""
    coefficient = (k-1)*K
    W = min(coefficient,M)
    if not W or not K:
        return False,0,1,max(coefficient,M,V,zB)
    kw = k*W
    term = (k-1)*zB
    left = kw*(2*M-W)
    right = term*V
    return left>right,W,V,max(coefficient,kw,2*M,term,left,right,V)


def direct(x):
    r,k,b,u,n,c,L,a,z,h = x
    b2 = b*b
    cap = z*b2
    J = (b-u)*(b-u)+n*n+c*c
    peak = max(*x,b2,cap,J)
    if r==1:
        best = max(u,n,c)
        partial = b2+u*u+n*n+c*c
        least = L*(partial-2*b*best)
        return least>cap,0,1,max(peak,partial,least).bit_length()
    pos = h*J+(r-1)*cap
    neg = r*a*b2
    peak = max(peak,pos,neg)
    if pos<=neg:
        return False,0,1,peak.bit_length()
    Y = 2*k*(r-1)
    V = Y*L*b2
    M = Y*L*b*u
    accept,num,den,bound = compare(k,Y,V,M,pos-neg,z*Y*b2)
    return accept,num,den,max(peak,bound).bit_length()


def interval(x):
    r,k,b,u,n,c,L,a,z,h = x
    d2 = D*D
    floor,ceil = [],[]
    peak = max(*x,d2,a*d2,z*d2)
    for v in (u,n,c):
        q,rest = divmod(v*D,b)
        floor.append(q)
        ceil.append(q+int(bool(rest)))
        peak = max(peak,v*D)
    def ceildiv(v,d):
        q,f = divmod(v,d)
        return q+int(bool(f))
    def squared(i,low,high):
        return (D-high[i])**2+sum(t*t for j,t in enumerate(low) if j!=i)
    lo,hi = z*d2//L,ceildiv(z*d2,L)
    if r==1:
        lows = [squared(i,floor,ceil) for i in range(3)]
        highs = [squared(i,ceil,floor) for i in range(3)]
        result = True if min(lows)>hi else False if min(highs)<=lo else None
        return result,0,1,max(peak,*highs).bit_length()
    first = h*squared(0,floor,ceil)
    last = h*squared(0,ceil,floor)
    lower_pos = first//L+(r-1)*lo
    upper_pos = ceildiv(last,L)+(r-1)*hi
    upper_neg = r*ceildiv(a*d2,L)
    lower_neg = r*(a*d2//L)
    peak = max(peak,last,first,upper_pos,upper_neg,squared(0,ceil,floor))
    Y = 2*k*(r-1)
    V = Y*d2
    def side(u0,pos,neg,U):
        K = pos-neg if pos>neg else 0
        return compare(k,Y,V,Y*D*u0,K,U*Y)
    low,num,den,low_peak = side(floor[0],lower_pos,upper_neg,hi)
    if low:
        return True,num,den,max(peak,low_peak).bit_length()
    high,_,_,high_peak = side(ceil[0],upper_pos,lower_neg,lo)
    return (None if high else False),0,1,max(peak,low_peak,high_peak).bit_length()


def bounded(exact,enclosure,cap):
    if enclosure[3]<=cap and enclosure[0] is not None:
        return "interval",enclosure[0]
    if exact[3]<=cap:
        return "fallback",exact[0]
    return "unresolved",None
