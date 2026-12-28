"""Analytic approximation proof for the complete contract-A Q27 state interval.

Only integers and directed interval operations enter the enclosures. Reporting
uses decimal strings rounded away from zero. No normal CDF or learned data.
"""
import json
from math import comb,factorial,isqrt
from pathlib import Path
from native_hia2.bounds import certify, Z
from native_hia2.generate import Q

ROOT=Path(__file__).resolve().parent
D=10**90
N=160


def ceil(a,b):
    return -((-a)//b)


class I:
    """Closed [l/D,u/D] with integer endpoints."""
    __slots__=('l','u')
    def __init__(self,l,u):
        assert l<=u
        self.l,self.u=l,u

    def __neg__(self):
        return I(-self.u,-self.l)

    def __add__(self,v):
        v=interval(v)
        return I(self.l+v.l,self.u+v.u)

    __radd__=__add__

    def __sub__(self,v):
        return self+(-interval(v))

    def __rsub__(self,v):
        return interval(v)+(-self)

    def __mul__(self,v):
        if isinstance(v,int):
            return I(self.l*v,self.u*v) if v>=0 else I(self.u*v,self.l*v)
        vals=(self.l*v.l,self.l*v.u,self.u*v.l,self.u*v.u)
        return I(min(vals)//D,ceil(max(vals),D))

    __rmul__=__mul__

    def __truediv__(self,v):
        if isinstance(v,int):
            assert v>0
            return I(self.l//v,ceil(self.u,v))
        if v.u<0:
            return (-self)/(-v)
        if v.l<=0:
            raise ValueError('interval denominator contains zero')
        return self*I(D*D//v.u,ceil(D*D,v.l))

    def __rtruediv__(self,v):
        return interval(v)/self

    def bound(self):
        return max(abs(self.l),abs(self.u))

    def sqrt(self):
        assert self.l>=0
        return I(isqrt(self.l*D),isqrt(self.u*D)+1)


def interval(n):
    if isinstance(n,I):
        return n
    if not isinstance(n,int):
        raise TypeError(type(n))
    return I(n*D,n*D)


def rat(a,b):
    return interval(a)/b


def error(k):
    return I(-k,k)


def exp(x):
    # Taylor with |x|<=1, |remainder|<=e/(91!)<3/(91!).
    assert x.bound()<=D
    term=acc=interval(1)
    for k in range(1,91):
        term=term*x/k
        acc+=term
    return acc+error(ceil(3*D,factorial(91)))


def atan_inv(d):
    # Alternating arctangent on [0,1/5].
    result=sum(rat((-1)**k,(2*k+1)*d**(2*k+1)) for k in range(72))
    return result+error(ceil(D,145*d**145))


def erf(x,pi):
    assert 0<=x.l and x.u<D
    term=acc=x
    for k in range(1,90):
        term=-term*x*x/k
        acc+=term/(2*k+1)
    return 2*(acc+error(ceil(D,factorial(90))))/pi.sqrt()


def parameters():
    pi=16*atan_inv(5)-4*atan_inv(239)
    r,delta,sig,R,tax,alpha=(rat(k,100) for k in (8,4,30,11,27,80))
    m=2
    A=sig*sig/2
    mu=r-delta-A
    a=mu/(2*A)
    def root(s):
        return (a*a+s/A).sqrt()
    def hit_slope(s):
        z=root(s)
        return -a-z*erf(sig*z,pi)-exp(-sig*sig*z*z)/(sig*pi.sqrt())
    f,g,h=map(hit_slope,[0,R,r])
    k=a+root(r)
    tail=exp(r*m)*(-k-h)
    f0=(f+k+tail)/r
    d=exp(-R*m)
    fR=(g+k+d*tail)/(r-R)
    q=f/g
    def barrier(y):
        K=(1-tax)*R*y+(1-y)*(1-d)/m
        return (K*k/r+((1-y)*d*f0+y*fR)/m)/(1+k+alpha*fR/m)
    u=alpha*barrier(0)-q*d
    v=alpha*barrier(1)-1
    assert u.l>0>v.u and 0<q.l<=q.u<D
    y=u/(u-v)
    B=barrier(y)
    assert B.l>0
    K=(1-tax)*R*y+(1-y)*(1-d)/m
    L=(1-y)*d*(1-q)/m
    return pi,r,delta,sig,R,A,mu,g,q,d,B,K,L,y*R


def series():
    """Return first N+1 coefficients of P, P_x, h=E/B, h_x in w=x/Z."""
    pi,r,delta,sig,R,A,mu,g,q,d,B,K,L,coupon=parameters()
    z=rat(Z.numerator,Z.denominator)
    assert z.u*2<rat(321,100).l
    # G,P,h and their x derivatives. The inhomogeneous terms are entire.
    mat=[[0,1,0,0,0,0], [R/A,-mu/A,0,0,0,0],
         [0,0,0,1,0,0], [-q*R/((1-q)*A),0,0,-mu/A,0,0],
         [0,0,0,0,0,1], [0,0,L/(B*A),0,r/A,-mu/A]]
    assert max(sum(interval(a).bound() for a in row) for row in mat)<12*D
    # f_m(x) = x*exp(-(x+2mu)^2/(4 sigma^2))/(4 sigma sqrt(pi)).
    # At |x|<=3.21 the exponent magnitude is <29 and leading factor <2.
    radius=rat(321,100)
    assert (radius/(4*sig*pi.sqrt())).bound()<2*D
    assert ((radius-2*mu)*(radius-2*mu)/(4*sig*sig)).bound()<29*D
    mult=(1-q*d)/((1-q)*A)
    assert max((d/A).bound(),mult.bound())<50*D
    # e < 2.72. Bound |forcing|, ||initial|| and the solution on |w|=2.
    e=rat(272,100)
    powe=[interval(1)]
    for _ in range(39):
        powe.append(powe[-1]*e)
    assert (100*powe[29]).bound()<10**15*D
    assert ((K/B+delta*powe[4])/A).bound()<10**15*D
    assert g.bound()<4*D
    assert ((4+radius*10**15)*powe[39]).bound()<10**33*D
    # Cauchy bound on the omitted sum over |w|<=1.
    tail=rat(10**33,2**N)
    initial=[interval(1),g,interval(1),interval(0),interval(0),interval(0)]
    ys=[[a] for a in initial]
    c0=exp(-mu*mu/(sig*sig))/(4*sig*pi.sqrt())
    linear=-mu*z/(sig*sig)
    quad=-z*z/(4*sig*sig)
    a,prev=c0,interval(0)
    ex=interval(1)
    for j in range(N):
        fm=z*prev
        b=[0,d*fm/A,0,mult*fm,0,((K/B if j==0 else 0)-delta*ex)/A]
        for i,row in enumerate(mat):
            acc=sum(t*ys[k][j] for k,t in enumerate(row))
            ys[i].append(z*(acc+b[i])/(j+1))
        a,prev=(linear*a+2*quad*prev)/(j+1),a
        ex=ex*z/(j+1)
    return z,ys[2:],tail,(B,coupon,q,L)


def channel(coeff,z):
    # a(w)=(Zw)^2 p(1.25 Zw-1) and two derivatives with respect to x.
    a=[interval(0) for _ in range(len(coeff)+2)]
    for j,c in enumerate(coeff):
        term=rat(c,Q)*z*z
        for i in range(j+1):
            a[i+2]+=term*(comb(j,i)*(-1)**(j-i))
            term=term*z*5/4
    def diff(c):
        return [i*t/z for i,t in enumerate(c) if i]
    return a,diff(a),diff(diff(a))


def add(*args):
    out=[interval(0) for _ in range(max(map(len,args)))]
    for a in args:
        for i,v in enumerate(a):
            out[i]+=v
    return out


def neg(a):
    return [-v for v in a]


def product(a,b):
    out=[interval(0) for _ in range(len(a)+len(b)-1)]
    for i,u in enumerate(a):
        for j,v in enumerate(b):
            out[i+j]+=u*v
    return out


def bound(a):
    n=len(a)-1
    weights=[comb(n,i) for i in range(n+1)]
    # Convert power series truncated at n to Bernstein coefficients.
    lo=hi=0
    for j in range(n+1):
        b=sum((a[i]*comb(j,i))/weights[i] for i in range(j+1))
        lo=min(lo,b.l)
        hi=max(hi,b.u)
    return I(lo,hi)


def norm(a):
    return I(0,bound(a).bound())


def upper(v,places=14):
    assert v.u>=0
    x,y=divmod(ceil(v.u*10**places,D),10**places)
    return str(x)+'.'+str(y).zfill(places)


def proof():
    if not __debug__:
        raise RuntimeError("enclosures require assertions")
    poly=json.loads((ROOT/'fit.json').read_text())
    fixed=certify(poly)
    z,(P,Px,h,hx),tail,constants=series()
    a,ax,axx=channel(poly['call'],z)
    b,bx,bxx=channel(poly['panic'],z)
    # U=a(1+h)-h. Avoid division by complex 1+h in the series.
    lower=1+bound(h)-tail
    assert lower.l>0
    u=norm(add(a,product(a,h),neg(h)))+(norm(a)+1)*tail
    ux=norm(add(ax,product(ax,h),product(a,hx),neg(hx)))+(norm(ax)+norm(a)+1)*tail
    ca=u/lower
    cad=(ux+ca*(norm(hx)+tail))/lower
    pa=norm(add([interval(1)],neg(b),neg(P)))+tail
    pad=norm(add(bx,Px))+tail
    rows={}
    for key,ev,ed,v,dv,ddv in [('call',ca,cad,a,ax,axx),('panic',pa,pad,b,bx,bxx)]:
        fv,fd=[fixed[key][name] for name in ('round_value_bound','round_slope_bound')]
        residual=ev+rat(fv.numerator,fv.denominator)+norm(dv)/(2*Q)
        slope=ed+rat(fd.numerator,fd.denominator)+norm(ddv)/(2*Q)
        rows[key]=dict(polynomial_value=upper(ev),polynomial_derivative=upper(ed),
                       q27_value=upper(residual),q27_derivative=upper(slope))
    return dict(order=N,decimal_scale=90,domain_positive_end='1.6',
                analytic_tail_upper=upper(tail,21),denominator_ge_099=lower.l*100>=99*D,
                B_coupon_q_L0_upper=[upper(v) for v in constants],channels=rows)


if __name__=='__main__':
    print(json.dumps(proof(),indent=2))
