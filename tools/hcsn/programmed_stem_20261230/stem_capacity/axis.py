"""Independent rational brackets for the ideal two-step source response."""
from fractions import Fraction as Q
import math,json
S=10**32
class I:
    def __init__(self,l,h=None):
        if h is None:h=l
        self.l=Q(math.floor(Q(l)*S),S)
        self.h=Q(math.ceil(Q(h)*S),S)
        assert self.l<=self.h
    def __add__(self,o):
        o=iv(o)
        return I(self.l+o.l,self.h+o.h)
    __radd__=__add__
    def __neg__(self):return I(-self.h,-self.l)
    def __sub__(self,o):return self+(-iv(o))
    def __rsub__(self,o):return -self+o
    def __mul__(self,o):
        o=iv(o)
        p=[x*y for x in (self.l,self.h) for y in (o.l,o.h)]
        return I(min(p),max(p))
    __rmul__=__mul__
    def inverse(self):
        assert self.l*self.h>0
        return I(1/self.h,1/self.l)
    def __truediv__(self,o):return self*iv(o).inverse()
    def __rtruediv__(self,o):return self.inverse()*o
    def exact(self):return [int(self.l*S),int(self.h*S)]
def iv(x):return x if type(x)==I else I(x)
def negative(x):
    x=iv(x)
    assert 0<=x.l<=x.h<=3
    def poly(a,m):
        return sum((-a)**i/math.factorial(i) for i in range(m+1))
    return I(poly(x.h,61),poly(x.l,60))
def move(operand,b,a):
    dt=I(Q(7,20))
    y=I(Q(33,40))-operand
    r=negative(y)
    d=1-r
    c=d*d*(Q(469,2474)*(2+r)+Q(2944,11133)*(3+2*r+r*r))+Q(640,3711)*(y*r*r*r*r-d)
    p=(1+3*y)*negative(3*y)
    assert 0<c.l<c.h<1 and 0<p.l<p.h<1
    h=(Q(5,8)+y/2)*r*r
    l=Q(1,2)+h
    eq=1/(2*l)
    steady=(3*c+9*p+4*eq*h)/16
    db=negative(dt*3/4)
    da=negative(dt*l)
    g=3*h/16*(da-db)/(Q(3,4)-l)
    return db*b+(1-db)*steady+g*(a-eq),da*a+(1-da)*eq
def proof():
    v=[]
    for x in (Q(0),Q(4,5)):
        b,a=move(x,I(Q(1,2)),I(Q(1,2)))
        b,a=move(Q(0),b,a)
        v.append(6*(b-Q(3,8)))
    assert Q(17,100)<v[0].l<v[0].h<Q(18,100)
    assert Q(56,100)<v[1].l<v[1].h<Q(57,100)
    return dict(denominator=S,off=v[0].exact(),on=v[1].exact())
if __name__=='__main__':print(json.dumps(proof(),sort_keys=True,indent=1))
