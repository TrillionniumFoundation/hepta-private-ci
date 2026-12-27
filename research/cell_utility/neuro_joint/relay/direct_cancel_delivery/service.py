"""Marginal purchase decisions with bounded, possibly selective service."""
from fractions import Fraction as F
from math import ceil
from struct import Struct
from ..direct_repeated.study import check
from ..direct_cancel_gate.gate import policy
from ..direct_cancel_cells.model import LABELS,loss

D = 4096
UNIT = D*D
ROW = Struct("<BBBBHHI")
S = (16,15,12,8)
MODES = (0,1,2)


def params(r,p,rho,mode):
    check(1<=r and p>=0 and 0<rho<=1 and mode in MODES,"contract")
    u = p/rho
    if mode==0:
        return u,u,F(1)
    return p,u,rho if mode==1 else max(F(0),r*rho-(r-1))


def exact(prior,base,r,p,rho,mode):
    A,U,M = params(r,p,rho,mode)
    k = 2 if base else 3
    if r==1:
        return min(loss(prior,y) for y in LABELS)>U,F(0)
    a = F(k,k-1)
    gap = M*loss(prior,LABELS[0])+(r-1)*U-r*A
    d = min(prior[0],max(F(0),gap/(2*a*(r-1))))
    return a*d*(2*prior[0]-d)>U,d


def rounded(prior):
    v = [t*D for t in prior]
    a = [int(t) for t in v]
    for i in sorted(range(3),key=lambda i:a[i]-v[i])[:D-sum(a)]:
        a[i] += 1
    return tuple(F(t,D) for t in a)


def frame(prior,base,r,p,s,mode):
    u,n,c = (int(t*D) for t in rounded(prior))
    check(0<=p and p+F(6,D)<=2 and u+n+c==D,"conversion")
    return ROW.pack(r,2 if base else 3,s,mode,u,n,ceil((p+F(6,D))*UNIT))


def reference(b,room=8):
    if len(b)!=ROW.size or room<8:
        return 102,None
    r,k,s,mode,u,n,f = ROW.unpack(b)
    if not (1<=r<=8 and k in (2,3) and 1<=s<=16 and mode in MODES and
            u+n<=D and (k==3 or n==0) and f<=2*UNIT):
        return 100,None
    v = u,n,D-u-n
    A,U,M = params(r,F(f),F(s,16),mode)
    A,U = ceil(A),ceil(U)
    if U>2*UNIT:
        return 1,None
    prior = tuple(F(t,D) for t in v)
    if r==1:
        return (0,0) if min(loss(prior,y) for y in LABELS)*UNIT>U else (1,None)
    K = int(M*loss(prior,LABELS[0])*UNIT)+(r-1)*U-r*A
    if K<=0:
        return 1,None
    Y = 2*(r-1)*k
    W = min((k-1)*K,Y*D*u)
    d = F(W,Y*UNIT)
    if F(k,k-1)*d*(2*prior[0]-d)*UNIT<=U:
        return 1,None
    return 0,W


def worst(gains,rho,mode):
    """Minimum expected gross improvement for a fixed assignment."""
    if mode==0:
        mean = sum(gains)/len(gains)
        return min(mean,rho*mean)
    if mode==1:
        return sum(min(g,rho*g) for g in gains)/len(gains)
    required = rho*len(gains)
    total = F(0)
    for g in sorted(gains):
        mass = F(1) if g<=0 else max(F(0),min(F(1),required))
        total += mass*g
        required -= mass
    return total/len(gains)


def certificate(prior,base,r,p,rho,mode,act):
    """Verify any shift on the relevant extreme counts with exact pre-read losses."""
    if r==1:
        values = ((0,0),(2 if base else 1,1),(2,2))
        return min(rho*(loss(prior,LABELS[y])-loss(act[i],LABELS[y])) for y,i in values)-p
    # For general rounded forecasts we enumerate every count triple.
    floor = None
    for a in range(r+1):
        for b in range(r-a+1):
            c = r-a-b
            y = LABELS[0 if a else 2 if base or c else 1]
            scores = [loss(prior,y)-loss(act[i],y) for i in range(3)]
            v = worst([scores[0]]*a+[scores[1]]*b+[scores[2]]*c,rho,mode)-p
            if floor is None or v<floor:
                floor = v
    return floor


def native_action(prior,base,r,wire):
    status,w = reference(wire)
    check(status in (0,1),"gate input")
    if status==1:
        return None
    k = 2 if base else 3
    shift = F(w,2*(r-1)*k*UNIT) if r>1 else F(0)
    return policy(rounded(prior),base,r,shift)
