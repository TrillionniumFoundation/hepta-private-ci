"""Dyadic lower bounds for all dispatch calendars. Floating point only in captured operands."""
from fractions import Fraction as F
from functools import lru_cache
import numpy as np
from q_core import W,need
S=1<<52
L=1<<26
P=1<<100
def floor(t):return t.numerator//t.denominator
def ceil(t):return -floor(-t)
def prod(x,y):
    return sum((F(float(a))*F(float(b)) for a,b in zip(x,y,strict=True)if b),F())
def expbox(t):
    # Alternating Taylor at t/512, followed by nine outward squarings.
    need(t>=0,'time')
    if t>=80:return 0,1
    f=t/512;num,den=f.numerator,f.denominator
    lo=hi=P
    for k in range(24,0,-1):
        d=den*k
        lo,hi=P-(hi*num+d-1)//d,P-(lo*num)//d
    # Degree 24 partial sum is high; tail is < one grid unit.
    lo-=1
    for _ in range(9):lo,hi=(lo*lo)//P,(hi*hi+P-1)//P
    return lo,hi
def mult(c,y):
    # Signed floor(c*y/2^52) via radix 2^26; both operands have magnitude <=2^53.
    dh=c>>26;dl=c&(L-1)
    sh=y>>26;sl=y&(L-1)
    return dh*sh+((dh*sl+sh*dl+((dl*sl)>>26))>>26)
class Analytic:
    def __init__(self,m):
        self.m=m
        self.rates=[F(float(z))for z in m.rates]
        self.weights=[F(float(z))for z in m.weights]
        self.total=sum(self.weights,F())
        need(min(self.weights)>0 and min(self.rates)>0 and self.total<1+F(1,100),'kernel')
        self.rows={}
        for d in range(1,9):
            size=1<<d
            y=m.Y[size-2:2*size-2];x=m.F[size-2:2*size-2,:64]
            U=m.rows[d-1];n=2*d
            need(U.min()>0 and U.max()<1 and abs(x).max()<4,'observables')
            A=np.empty((size,2),dtype='i8')
            D=np.empty((n,size,2),dtype='i8')
            for i in range(size):
                for j,w in enumerate(W):
                    z=[prod(b,w[64:68])for b in [[.5]*4,*U[i]]]
                    base=prod(x[i],w[:64])+F(float(w[-1]))+2*(self.total*z[-1]-z[0])
                    sign=int(y[i,j])
                    A[i,j]=floor(S*sign*base)
                    D[:,i,j]=[floor(2*S*sign*(a-b))for a,b in zip(z,z[1:])]
            need(abs(A).max()<S and abs(D).max()<S//32,'integer range')
            self.rows[d]=A,D
    @lru_cache(maxsize=None)
    def kernel(self,t,k=0):
        a=b=F()
        for r,w in zip(self.rates,self.weights):
            lo,hi=expbox(r*t)
            a+=lo*w*r**k;b+=hi*w*r**k
        answer=(floor(a*S/P),ceil(b*S/P))
        need(answer[1]-answer[0]<=2 and 0<=answer[0] and answer[1]<2*S,'kernel bounds')
        return answer
    def queue_table(self,r,C):
        # t=(n-j)+r*(debt_end-debt_j). Infeasible pairs are never on a terminal path.
        out=np.empty((17,C+1,C+1,2),dtype='i8')
        for h in range(17):
            for a in range(C+1):
                for b in range(C+1):
                    out[h,a,b]=self.kernel(max(F(),h+r*(a-b)))
        return out
    def term(self,D,box):
        c=D[None,None,:,:]
        return mult(c,np.where(c>=0,box[:,:,0,None,None],box[:,:,1,None,None]))
