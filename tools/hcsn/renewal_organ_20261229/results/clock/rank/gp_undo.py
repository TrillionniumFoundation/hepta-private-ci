"""Recover a colex stream only on demand, without auxiliary per-event state.
Use authenticated 24 exact integer masses. Reversibility does not authenticate input.
"""
from gp_lite import Fast
import gp_port as ref
from clock_bayes import _tables
from math import comb

def positive(a,b):
    ref.require(type(a) is int and type(b) is int and a>0 and b>0,'positive integer masses')

def reverse_one(P,M):
    """Only clock 8. Return sign and previous exact P,M."""
    positive(P,M)
    if P>M:
        s=1; a,r=divmod(7*P-19*M,3648); b,t=divmod(133*M-P,3648)
    else:
        s=-1; a,r=divmod(133*P-M,3648); b,t=divmod(7*M-19*P,3648)
    ref.require(not (r or t) and a>0 and b>0,'invalid clock 8')
    return s,a,b

def unroll(t,P,M):
    ref.require(type(t) is int and 0<=t<=96,'time')
    positive(P,M)
    signs=[0]*t
    for i in range(t-1,-1,-1):
        signs[i],P,M=reverse_one(P,M)
    ref.require(P==M==1,'clock 8 root')
    return signs

def cursor(P,M):
    """Only static clock 3. Return time and #positive at a trusted prefix."""
    positive(P,M)
    i=P.bit_length()-1; j=M.bit_length()-1
    t=(i+j)//16; c=(i-7*t)//2
    ref.require(0<=c<=t<=96 and i==7*t+2*c and j==9*t-2*c and
                P==1<<i and M==1<<j,'clock 3')
    return t,c

def undo24(n,p,m):
    """Rewind a trusted prefix of declared horizon n. Exact word and all prior 24 masses."""
    t,c=cursor(p[3],m[3])
    ref.require(n in (32,96) and len(p)==len(m)==12 and 0<t<=n,'horizon')
    sign,_,_=reverse_one(p[8],m[8])
    a=[];b=[]
    for (u,v,w,z),P,M in zip(_tables(n)[t-1][int(sign==1)],p,m):
        positive(P,M)
        det=u*z-v*w
        ref.require(det!=0,'singular')
        x,r=divmod(z*P-v*M,det)
        y,s=divmod(u*M-w*P,det)
        ref.require(r==s==0 and min(x,y)>0,'non-integral preimage')
        a.append(x);b.append(y)
    ref.require(cursor(a[3],b[3])==(t-1,c-int(sign==1)),'previous cursor')
    return sign,a,b

class Terminal(Fast):
    def end(self,n,policy,base,fee,p,m):
        """No other state from the old stream. Trusted provenance must be checked upstream."""
        ref.shapes(n,policy)
        ref.require(base in (-1,1) and fee in (8,16) and len(p)==len(m)==12,'input')
        pos=ref.count(n,p,m)
        u,v=(sum(p),sum(m)) if base>0 else (sum(m),sum(p))
        k=n-pos if base>0 else pos
        if 2*k>=n or 64*(v-u)<=fee*u or comb(n,k)<512:
            return base,(0,0,0,-1,0)
        gate=ref.RankGate(n,policy)
        for s in unroll(n,p[8],m[8]):gate.feed(s)
        return self.finish(gate,base,fee,p,m)
