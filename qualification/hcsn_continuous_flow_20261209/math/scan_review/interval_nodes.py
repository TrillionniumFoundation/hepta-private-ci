"""Outward fixed-point intervals for all stored response knots. Run with assertions enabled."""
import math
import argparse
import json
import hashlib
from fractions import Fraction
from pathlib import Path
import numpy as np

S = 10**37
POWER = 36

class I:
    """An interval [lo/S,hi/S] with unbounded integer endpoints."""
    __slots__ = ('lo','hi')

    def __init__(self, lo, hi):
        assert lo<=hi
        self.lo, self.hi = lo, hi

    def __neg__(self):
        return I(-self.hi, -self.lo)

    def __add__(self,b):
        b=q(b)
        return I(self.lo+b.lo,self.hi+b.hi)
    __radd__=__add__

    def __sub__(self,b):
        return self+(-q(b))

    def __rsub__(self,b):
        return -self+b

    def __mul__(self,b):
        b=q(b)
        a0,a1,b0,b1 = self.lo,self.hi,b.lo,b.hi
        if a0>=0 and b0>=0:
            small,large=a0*b0,a1*b1
        else:
            products=(a0*b0,a0*b1,a1*b0,a1*b1)
            small,large=min(products),max(products)
        return I(small//S,-((-large)//S))
    __rmul__=__mul__

    def __truediv__(self,b):
        b=q(b)
        assert b.lo*b.hi>0
        return self*I((S*S)//b.hi,-((-S*S)//b.lo))

    def __rtruediv__(self,b):
        return q(b)/self

    def magnitude(self):
        return max(abs(self.lo),abs(self.hi))

    def widen(self,w):
        return I(self.lo-w,self.hi+w)

    def sqrt(self):
        assert self.lo>=0
        return I(math.isqrt(self.lo*S),math.isqrt(self.hi*S)+1)

    def show(self):
        return [self.lo,self.hi]


def q(v):
    if isinstance(v,I):
        return v
    if type(v) is int:
        return I(v*S,v*S)
    value = Fraction(v)
    a,b = value.numerator*S,value.denominator
    return I(a//b,-((-a)//b))


def poly(coeff,x):
    val=coeff[-1]
    for a in reversed(coeff[:-1]):
        val=val*x+a
    return val


def atan_inv(n):
    total=sum((Fraction((-1)**j,n**(2*j+1)*(2*j+1)) for j in range(40)),Fraction(0))
    assert 81*n**81 > S
    return q(total).widen(1)


PI = 16*atan_inv(5)-4*atan_inv(239)
DENSITY = 1/(2*PI).sqrt()
EXP = [q(Fraction(1,math.factorial(i))) for i in range(35)]
CDF = [q(Fraction((-1)**i,(2*i+1)*2**i*math.factorial(i))) for i in range(37)]
assert 3*S < math.factorial(35)
assert Fraction(5,2)*Fraction(25,8)**37/(75*math.factorial(37)) < Fraction(1,10**26)


def exp(x):
    x=q(x)
    k=0
    while x.magnitude()>S:
        x=x/2
        k+=1
    val=poly(EXP,x).widen(1)
    for _ in range(k):
        val=val*val
    return val


def Phi(x):
    x=q(x)
    assert x.magnitude()*2<=5*S
    return (q('.5')+x*DENSITY*poly(CDF,x*x)).widen(S//10**26)


def exp_coefs(a):
    out=[q(1)]
    for j in range(1, POWER+1):
        out.append(out[-1]*a/j)
    return out


def multiply(a,b):
    return [sum((a[j]*b[i-j] for j in range(i+1)),q(0)) for i in range(POWER+1)]


def phi_coefs(c):
    # Phi(c-4x) has derivative -4*phi(c)*exp(4cx-8x^2).
    e=[q(1),4*c]
    for j in range(1, POWER):
        e.append((4*c*e[-1]-16*e[-2])/(j+1))
    factor=-4*DENSITY*exp(-c*c/2)
    return [Phi(c)]+[factor*e[j]/(j+1) for j in range(POWER)]


def integral(k,c):
    # Integral on the half-line of exp(-k x) Phi(c-4x).
    return (Phi(c)-exp(-k*c/4+k*k/32)*Phi(c-k/4))/k


def setup():
    delta=q('.078125')
    nu=q('-.015625')
    gamma=q('1.5')
    rate=q('.10375')
    loss=q('.73')*q('6.39')
    face=q('61.68')
    coupon=q('6.39')/rate
    premium=exp(-rate)*(face-coupon)
    roots=[-nu,(nu*nu+rate/8).sqrt()]
    hits=[[((-nu+z)*16,-4*z),((-nu-z)*16,4*z)] for z in roots]
    assert all(a.magnitude()<21*S//10 and c.magnitude()<S//2 for group in hits for a,c in group)
    fi,gi=[sum(integral(2-a,c) for a,c in group) for group in hits]
    b=((loss+(1-exp(-rate))*(face-coupon))/2+premium*fi+coupon*gi)/(delta+gi/10)
    assert q('124.7').hi<b.lo<b.hi<125*S
    ext=(b/10-loss-face)/q('.09375')
    D=(-(1+gamma)*b-gamma*ext)/(2+gamma)
    assert 157*S < D.lo < D.hi < 158*S
    src=[delta*b*w for w in exp_coefs(q(1))]
    src[0]+=coupon+premium-loss-face
    for coeff,terms in zip([-premium,b/10-coupon],hits):
        for a,c in terms:
            u=multiply(exp_coefs(a),phi_coefs(c))
            src=[s+coeff*t for s,t in zip(src,u)]
    E=[q(0),q(0)]
    for j in range(POWER-1):
        E.append((3*E[j]+(j+1)*E[j+1]/2-32*src[j])/((j+1)*(j+2)))
    assert len(E)==POWER+1
    assert Fraction(10**11)*Fraction(13,100)**(POWER+1)/Fraction(87,100)<Fraction(1,10**20)
    T=exp(q('-.309375'))
    def fields(c):
        u=exp(c/2)
        u2=u*u
        u3=u2*u
        u4=u2*u2
        rho=1-T*u3
        Z=(b*(u4*u-1)+2*D*(u4*u3-1))/gamma
        K=(-q('2.5')*b*(u2-1)-q('3.5')*D*(u4-1))/gamma+T*Z
        return K,Z,rho,u3
    low=fields(q('-.004'))[0]
    span=fields(q('-.016'))[0]-low
    assert q('3.07').hi < span.lo < span.hi < q('3.074').lo
    rmin=fields(q('-.002'))[2]
    nmax=2*exp(q('-.048'))/rmin
    qmin=q('2.5')*b*exp(q('-.018'))/2
    mmax=2*gamma*gamma*nmax/(qmin*rmin*rmin)
    se,sn=3/(span*nmax),3/(span*mmax)
    assert q('.1373').hi < se.lo < se.hi < q('.1374').lo
    assert q('.3366').hi < sn.lo < sn.hi < q('.3367').lo
    const=dict(b=b.show(),D=D.show(),span=span.show(),se=se.show(),sn=sn.show(),
               pi=PI.show(),scale=S,degree=POWER)
    vol=q('.1').sqrt()/4
    def score(i,y,f):
        a=q(2)-q(6*i)/4096
        x=q('.03')+q('.1')/(1+exp(a))
        assert q('.03').lo<=x.lo and x.hi<=q('.13').hi
        c=q('-.010')-q('.006')*y
        assert q('-.016').lo<=c.lo and c.hi<=q('-.004').hi
        K,Z,rho,u3=fields(c)
        v=(K-low)/span
        assert 0<=v.lo and v.hi<=S
        E0=poly(E,x).widen(S//10**20)
        h=exp(-gamma*x)
        G=(se*(E0+h*Z)-sn*h*u3/rho)/4
        gap=x-c
        fit=Phi((q('.1')/64-gap)/vol)+exp(gap/2)*Phi((-q('.1')/64-gap)/vol)
        residual=(v-1/(1+exp(-a-G))).magnitude()
        delta_c=I(0,residual)*q('.0126')
        ey=(delta_c/q('.006')).hi
        ef=(fit-f).magnitude()+(q('10.2')*delta_c).hi
        return residual,ey,ef
    return const,score


def main(folder):
    path=folder/'bank.npz'
    bank_sha=hashlib.sha256(path.read_bytes()).hexdigest()
    assert bank_sha==json.loads((folder/'RESULT.json').read_text())['weights_sha']
    table=np.load(path,allow_pickle=False)['table']
    assert table.shape==(16385,4)
    const,score=setup()
    maxima=[(0,-1)]*3
    for i,(y,f,_,_) in enumerate(table):
        result=score(i,q(float(y)),q(float(f)))
        maxima=[max(m,(v,i)) for m,v in zip(maxima,result)]
        if i%4096==0:
            print(i,[(k/S,j) for k,j in maxima],flush=True)
    assert max(k for k,_ in maxima)<S//10**9
    return dict(constants=const,bank_sha256=bank_sha,nodes=len(table),
                upper_numerator_and_index=dict(zip(['fixed_point_residual','y_error','F_error'],maxima)))


if __name__=='__main__':
    assert __debug__
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('output',type=Path)
    args=ap.parse_args()
    result=main(args.folder)
    with args.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)

