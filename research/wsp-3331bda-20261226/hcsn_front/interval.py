"""Outward decimal intervals for the ideal recurrence. No finite differencing."""
from support import *
from decimal import Context,Decimal,ROUND_FLOOR,ROUND_CEILING,ROUND_HALF_EVEN
from itertools import combinations

PREC=100
DN=Context(prec=PREC,rounding=ROUND_FLOOR)
UP=Context(prec=PREC,rounding=ROUND_CEILING)
NEAR=Context(prec=PREC,rounding=ROUND_HALF_EVEN)


def dec(x):
    if isinstance(x,(float,np.floating)):return Decimal.from_float(float(x))
    return Decimal(x)


def iv(x):return x if isinstance(x,I)else I(x)


class I:
    __slots__=('a','b')
    def __init__(self,a,b=None):
        self.a=dec(a);self.b=self.a if b is None else dec(b)
        assert self.a<=self.b and self.a.is_finite()and self.b.is_finite()
    def __neg__(self):return I(self.b.copy_negate(),self.a.copy_negate())
    def __add__(self,x):
        q=iv(x)
        return I(DN.add(self.a,q.a),UP.add(self.b,q.b))
    __radd__=__add__
    def __sub__(self,x):return self+(-iv(x))
    def __rsub__(self,x):return iv(x)+(-self)
    def __mul__(self,x):
        q=iv(x)
        bounds=((self.a,q.a),(self.b,q.a),(self.a,q.b),(self.b,q.b))
        return I(min(DN.multiply(l,h)for l,h in bounds),max(UP.multiply(l,h)for l,h in bounds))
    __rmul__=__mul__
    def inv(self):
        assert self.a>0 or self.b<0
        return I(DN.divide(1,self.b),UP.divide(1,self.a))
    def __truediv__(self,x):return self*iv(x).inv()
    def __rtruediv__(self,x):return iv(x)*self.inv()
    def mono(self,g):
        # exp, ln and sqrt use correctly rounded nearest-even decimals.
        return I(NEAR.next_minus(g(self.a)),NEAR.next_plus(g(self.b)))
    def exp(self):return self.mono(NEAR.exp)
    def log(self):return self.mono(NEAR.ln)
    def sqrt(self):return self.mono(NEAR.sqrt)
    def absmin(self):
        if self.a<=0<=self.b:return Decimal(0)
        return min(self.a.copy_abs(),self.b.copy_abs())


ZERO=I(0);HALF=I('0.5')
def sigmoid(x):return (1+(-x).exp()).inv()
def softplus(x):return (1+x.exp()).log()
def dot(a,b):return sum((u*v for u,v in zip(a,b,strict=True)),ZERO)
H=I('0.05');DT=I('0.0125');D=I(1)/32;R=HALF;MU=-HALF
L=I(2);LOW=I('-0.45');SPAN=I('0.4');RESET=I('0.2')
K=( (MU*MU+4*R*D).sqrt()+MU)/(2*D)
SCALE=(K*L+(-K*L).exp()-1)/(R*K)
DELTA=(-R*I('0.1')).exp()
W=[(-R*(i+HALF)*DT).exp()for i in range(8)]
Y=[(i+HALF)*H for i in range(40)]
CALL=[(K*y+(-K*y).exp()-1)/(R*K*SCALE)for y in Y]
PSI=[(-K*y).exp()*(2-(-K*y).exp())for y in Y]


def deposit(b):
    z=(RESET-b)/H-HALF
    n=int(z.a)
    assert n==int(z.b)and 1<=n<=37
    t=z-n
    w=[(1-t)*(1-t)*(1-t),3*t*t*t-6*t*t+4,-3*t*t*t+3*t*t+3*t+1,t*t*t]
    p=[ZERO]*40
    p[n-1:n+3]=[v/6 for v in w]
    # The exact deposit partitions unity and has this centroid.
    q=sum(p,ZERO);assert q.a<=1<=q.b
    err=dot(Y,p)-(RESET-b);assert err.a<=0<=err.b
    return p


def observations(state):
    b,p,age=state
    z=K*(RESET-b)
    h=(-z).exp();zeta=h*(2-h)
    amp=(1-DELTA)/(1-DELTA*zeta)
    intervention=(b+D*K/R)/R
    value=intervention+(z+(-z).exp()-1)/(R*K)
    call=dot(p,CALL)+(dot(age,W)*value-sum(age,ZERO)*intervention)/SCALE
    risk=amp*(dot(p,PSI)+dot(age,W)*zeta)
    return call,risk


def step(state,y):
    b,p,age=state
    v=I('1.5')*(LOW+SPAN*sigmoid(y)-b)
    l=D/(H*H)-(MU-v)/(2*H);r=D/(H*H)+(MU-v)/(2*H)
    k=2*D/(H*H)
    assert l.a>0 and r.a>0
    z=[ZERO]*40
    for i,m in enumerate(p):
        stay=1-DT*((r if i<39 else k)+(l if i>0 else k))
        assert stay.a>0
        z[i]=z[i]+stay*m
        if i>0:z[i-1]=z[i-1]+DT*l*m
        if i<39:z[i+1]=z[i+1]+DT*r*m
    bn=b+v*DT
    if age[0].b>0:z=[p+age[0]*q for p,q in zip(z,deposit(bn),strict=True)]
    return bn,z,age[1:]+[DT*k*p[0]]


def design(theta,x):
    t=[I(a)for a in theta]
    starts=[LOW+SPAN*sigmoid(v)for v in t[68:]]
    states=[(b,deposit(b),[ZERO]*8)for b in starts]
    tables=[[]for _ in states]
    for frame in x:
        norm=[2*(b-LOW)/SPAN-1 for b,q,a in states]
        updated=[]
        for j,s in enumerate(states):
            call,risk=observations(s)
            drive=t[20+j]-softplus(t[28+2*j])*call+softplus(t[29+2*j])*risk+t[44+j]*norm[j]
            if j<4:
                extra=[I(x)for x in frame];weights=t[5*j:5*j+5]
            else:
                extra=norm[:4];weights=t[52+4*(j-4):56+4*(j-4)]
            row=extra+[I(1),-call,risk,norm[j]]
            tables[j].append(row)
            updated.append(step(s,drive+dot(weights,extra)))
        states=updated
    return tables


def det(A):
    m=[list(row)for row in A]
    d=I(1)
    for k in range(len(m)):
        p=max(range(k,len(m)),key=lambda i:m[i][k].absmin())
        if not m[p][k].absmin():return ZERO
        if p!=k:
            m[k],m[p]=m[p],m[k]
            d=-d
        v=m[k][k]
        d=d*v
        for i in range(k+1,len(m)):
            a=m[i][k]/v
            for j in range(k+1,len(m)):
                m[i][j]=m[i][j]-a*m[k][j]
    return d


def certify(theta,x):
    tables=design(theta,x)
    results=[]
    for i,A in enumerate(tables):
        count=len(A[0])
        lows=[det([A[n]for n in pick]).absmin()for pick in combinations(range(len(A)),count)]
        assert max(lows)>0
        # The exponent e verifies the existence of a minor with |det| >= 10^e.
        results.append(dict(dimension=count,nonzero=sum(d>0 for d in lows),
                            checked=len(lows),lower_power=max(lows).adjusted()))
    return results


if __name__=='__main__':
    report={name:certify(front(model(name)),short()[0])for name in PROFILES}
    for k,v in report.items():print(k,[(q['nonzero'],q['lower_power'])for q in v])
    save('rank.json',dict(precision=PREC,arms=report))
