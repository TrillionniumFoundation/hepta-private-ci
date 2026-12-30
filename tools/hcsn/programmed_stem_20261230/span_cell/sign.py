"""Enclose exact real impulse responses with rational, outward rounded endpoints."""
from fractions import Fraction as F
import json
S=10**70

def need(z):
    if not z:raise ArithmeticError()

class I:
    def __init__(self,a,b=None):
        if b is None:b=a
        need(type(a) in (int,F) and type(b) in (int,F) and a<=b)
        self.a=F(int((a*S)//1),S)
        self.b=F(-int((-b*S)//1),S)
    def __neg__(self):return I(-self.b,-self.a)
    def __add__(self,q):
        t=iv(q)
        return I(self.a+t.a,self.b+t.b)
    __radd__=__add__
    def __sub__(self,q):return self+-iv(q)
    def __rsub__(self,q):return iv(q)+-self
    def __mul__(self,q):
        t=iv(q)
        z=[u*v for u in (self.a,self.b) for v in (t.a,t.b)]
        return I(min(z),max(z))
    __rmul__=__mul__
    def __truediv__(self,q):
        t=iv(q)
        need(t.a>0)
        return self*I(1/t.b,1/t.a)
    def __rtruediv__(self,q):return iv(q)/self
    def bounds(self):return [int(self.a*S),int(self.b*S)]

def iv(x):return x if isinstance(x,I) else I(x)

def neg_exp(x):
    # Reciprocal of the positive series. After term n all later ratios <= x/(n+1).
    x=iv(x)
    need(0<=x.a<=x.b<=5)
    v=I(1)
    out=I(1)
    for i in range(1,97):
        v=v*x/i
        out+=v
    h=x/97
    tail=v*h/(1-h)
    return 1/I(out.a,out.b+tail.b)

G=I(F(3,4))
T=I(F(27,100))
def first(u):
    y=I(max(F(0),F(33,40)-u))
    r=neg_exp(y)
    d=1-r
    call=d*d*(F(469,2474)*(2+r)+F(2944,11133)*(3+2*r+r*r))
    call+=F(640,3711)*(y*r*r*r*r-d)
    need((u==1 and call.a==call.b==0) or 0<call.a<=call.b<1)
    put=(1+3*y)*neg_exp(3*y)
    h=(F(5,8)+y/2)*r*r if not u else 1-F(3,8)*neg_exp(F(7,20))
    rate=F(1,2)+h
    eq=F(1,2)/rate
    steady=(3*call+9*put+4*eq*h)/16
    eb=neg_exp(G*T)
    ea=neg_exp(rate*T)
    mix=(ea-eb)/(G-rate) if not u else (eb-ea)/(rate-G)
    b=F(3,8)*eb+(1-eb)*steady+F(3,16)*h*mix*(1-eq)
    a=ea+(1-ea)*eq
    return b,a,h,rate,eb,ea

def check():
    b,a,h,l,eb,ea=first(0)
    x,y,*_=first(1)
    B=x-b
    A=y-a
    L=G-l
    C=-F(3,16)*h*A/L
    need(B.a>0 and A.b<0 and L.a>0 and C.a>B.b and eb.b<ea.a<ea.b<1)
    p=q=I(1)
    picks={}
    for i in range(257):
        b=((B+C)*p-C*q)*4
        fast=(b/(4*B)+q)/2
        need(b.a>0 if i<=47 else b.b<0)
        need(fast.a>0 if i<=231 else fast.b<0)
        if i in (0,1,47,48,53,128,231,232,256):picks[i]=[b.bounds(),fast.bounds()]
        p=p*eb
        q=q*ea
    return dict(scale=S,baseline_rate=l.bounds(),boundary_delta=B.bounds(),ready_delta=A.bounds(),
        C=C.bounds(),C_over_B=(C/B).bounds(),kernel_samples=picks,
        boundary_first_negative=48,normalized_mean_first_negative=232)

if __name__=='__main__':
    print(json.dumps(check(),indent=1,sort_keys=True))
