"""Exact widening of the coupled HIA drive, unchanged Q24 precision and one rounding."""
from itertools import product

from coupled_int import Q, H, exact
from evaluate import require
from replay import same


def split_drive(u):
    require(abs(u)<=12*Q,"wide drive exceeds proven range")
    q=(max(0,abs(u)-4*Q)+1023)//1024
    shift=q if u>=0 else -q
    return u-1024*shift,shift


def one(api,x,y,u,a,b):
    r,h=split_drive(u)
    out=api(x,y,r,(1024-a-b)*h,a,b)
    same(out,exact(x,y,u,0,a,b),"one-rounding identity")
    return out


def advance(seq,m,api):
    a,b,c,d=m
    x=y=seq[0]
    require(abs(x)<=12*Q,"initial")
    states=[(x,y)]
    for u in seq[1:]:
        x,y=one(api,x,y,u,a,b),one(api,x,y,u,c,d)
        require(max(abs(x),abs(y))<=12*Q,"state")
        states.append((x,y))
    return states


def check(api):
    values=[-12*Q,-12*Q+1,-4*Q-1,-4*Q,-1,0,1,4*Q,4*Q+1,12*Q-1,12*Q]
    history=[-H,-12*Q,-3,0,7,12*Q,H]
    n=0
    for x,y,u,a,b in product(history,history,values,(0,1,33,384,895,896),(0,1,64,128,896)):
        if a+b<=896:
            one(api,x,y,u,a,b)
            n+=1
    # Complete residue classes on both sides, at both extremes.
    for i in range(1024):
        for s in (-1,1):
            for v in (4*Q+1+i,12*Q-i):
                for a in (0,1,315,895,896):
                    one(api,11*Q,-11*Q,s*v,a,0)
                    n+=1
    return n
