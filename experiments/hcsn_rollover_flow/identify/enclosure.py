"""Integer interval proof for common-kappa calibration of the exact decimal contract.

No NumPy, binary floats, external pricing kernel, Gaussian CDF, or library constants.
Only Python integers, rational input parsing and integer square root enter this proof.
"""
from fractions import Fraction
from math import isqrt, factorial


S=10**46
assert 5**81>S and 2**49*factorial(49)>2*S and factorial(72)>2**72*S


def ceil_div(a,b):
    return -((-a)//b)


class I:
    __slots__=('lo','hi')

    def __init__(self,x,upper=None):
        if upper is None:
            assert isinstance(x,(int,str,Fraction))
            t=Fraction(x)*S
            self.lo=t.numerator//t.denominator
            self.hi=ceil_div(t.numerator,t.denominator)
        else:
            assert isinstance(x,int) and isinstance(upper,int) and x<=upper
            self.lo=x
            self.hi=upper

    def __add__(self,other):
        b=box(other)
        return I(self.lo+b.lo,self.hi+b.hi)

    __radd__=__add__

    def __neg__(self):
        return I(-self.hi,-self.lo)

    def __sub__(self,b):
        return self+(-box(b))

    def __rsub__(self,b):
        return box(b)+(-self)

    def __mul__(self,b):
        b=box(b)
        vals=[x*y for x in (self.lo,self.hi) for y in (b.lo,b.hi)]
        return I(min(vals)//S,ceil_div(max(vals),S))

    __rmul__=__mul__

    def __truediv__(self,b):
        b=box(b)
        assert b.lo>0 or b.hi<0
        return self*I((S*S)//b.hi,ceil_div(S*S,b.lo))

    def __rtruediv__(self,b):
        return box(b)/self

    def root(self):
        assert self.lo>0
        return I(isqrt(S*self.lo),isqrt(S*self.hi)+1)

    def span(self,places=6):
        k=10**places
        a=self.lo*k//S
        b=ceil_div(self.hi*k,S)
        assert a>=0
        return f'[{a//k}.{a%k:0{places}d}, {b//k}.{b%k:0{places}d}]'


def box(x):
    return x if isinstance(x,I) else I(x)


ULP=I(-1,1)


def exp(x):
    x=box(x)
    if max(abs(x.lo),abs(x.hi))*2>S:
        y=exp(x/2)
        return y*y
    v=acc=I(1)
    for i in range(1,49):
        v=v*x/i
        acc=acc+v
    # For |x|<=1/2 the tail is <=2*(1/2)^49/49! < 10^-46.
    return acc+ULP


def atan_inv(n):
    # 40 terms leave less than 5^-81 < 10^-46.
    assert n>=5
    return I(sum(Fraction((-1)**i,(2*i+1)*n**(2*i+1)) for i in range(40)))+ULP


PI=16*atan_inv(5)-4*atan_inv(239)
ROOT=(2*PI).root()


def cdf(x):
    assert max(abs(x.lo),abs(x.hi))<=2*S
    t=-x*x/2
    v=acc=I(1)
    for i in range(1,72):
        v=v*t/i
        acc=acc+v/(2*i+1)
    # Alternating remainder of the integral series <= 2^72/72! < 10^-46.
    return I(1)/2+x*(acc+ULP)/ROOT


# Same exact decimal example as moving.kernel, unit maturity and loading.
r,delta,sigma,fee,tax,C,p=map(I,('.08','.02','.23','.035','.27','6.39','61.68'))
g,dt,limit,center,stim=map(I,('1.7202926345392935','.45','.008','.05','.25'))
rho=r-delta
q=r+fee
a=rho/(sigma*sigma)-I(1)/2
z=(a*a+2*r/(sigma*sigma)).root()
h=(a*a+2*q/(sigma*sigma)).root()
l1=z-a-1
eta=z-a
q1=q-rho
w,w1=C/q,C/q1
D,D1=(p-w)*exp(-q),(p-w1)*exp(-q1)
L,L1=(1-tax)*C+p-w-D,(1-tax)*C+p-w1-D1
S0,S1=C+p-w-D,C+p-w1-D1


def pair(y,x,root):
    gauss=exp(-a*x-((x/sigma)*(x/sigma)+(y*sigma)*(y*sigma))/2)/ROOT
    def lap(sign):
        t=sign*root
        wt=exp((t-a)*x+(t*t-y*y)*sigma*sigma/2)*cdf(-x/sigma-t*sigma)
        out=I(0)
        for branch in (1,-1):
            u=branch*y
            v=exp((u-a)*x)*cdf(-x/sigma-u*sigma)
            if root is y and sign==branch:
                # Removable singularity t=u. Differentiate the tilted Gaussian.
                out=out+sigma*gauss-(x+u*sigma*sigma)*v
            else:
                out=out+(v-wt)/(t-u)
        return out
    return lap(1),lap(-1)


def lap(y,root):
    return pair(y,I(0),root)[0]


T=lap(h,z)
N0=L/eta+D*lap(a,z)+w*T
N1=L1/l1+D1*lap(a+1,z)+w1*T
C0=S0/(h-a)+D*lap(a,h)+w*lap(h,h)
C1=S1/(h-a-1)+D1*lap(a+1,h)+w1*lap(h,h)
DM=sigma*sigma*(1+h+a)/2+lap(h,h)
intercept=C0/DM
slope=C1/DM
assert min((N0-T*intercept).lo,(-D1).lo,DM.lo)>0


def basis(root,x):
    decay=exp(-(root+a)*x)
    rate=r if root is z else q
    b=[(1-decay)/rate,(exp(x)-decay)/(rate-rho)]
    for y in (a,a+1,h):
        f,j=pair(y,x,root)
        f0,j0=pair(y,I(0),root)
        b.append((f+decay*(j0-f0)-j)/(root*sigma*sigma))
    return b,decay


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def contract(k):
    # Affine normalized checks. It suffices to evaluate both endpoints.
    inv=(delta/l1-k*N1+T*k*slope)/(N0-T*intercept)
    alpha=intercept*inv+k*slope
    J=w*inv-alpha+k*w1
    checks=[inv,alpha,1-alpha,(inv+k)*p-alpha,q*J+rho*k*D1*exp(q1),
            delta-k*L1,(inv+k)*((1-tax)*C+p)-alpha-delta,
            q1*alpha-k*S1,(inv+k)*(C+p)-delta-q1*alpha]
    assert min(v.lo for v in checks)>0
    E=(-L*inv,delta-k*L1,-D*inv,-k*D1,-J)
    M=(S0*inv,k*S1,D*inv,k*D1,J)
    def price(s):
        x=center+s
        v=exp(x)
        den=(S0/q)*inv+k*S1*v/q1
        if x.hi<=0:
            return I(0),alpha*v,den
        assert x.lo>0
        equity=dot(E,basis(z,x)[0])
        db,decay=basis(h,x)
        return equity,dot(M,db)+alpha*decay,den
    return [price(s) for s in (stim,-stim,I(0))]


def prove(pieces=512):
    left,right=contract(I(0)),contract(limit)
    c=[1/(exp(stim)-1),-1/(exp(-stim)-1)]
    c.append(-sum(c))
    terms=[]
    for s,mult,(v,m,n),(V,M,N) in zip((stim,-stim,I(0)),c,left,right,strict=True):
        assert min((1+v).lo,(1+V).lo,n.lo,N.lo)>0
        terms.append((-dt*mult*s*(V-v)/4,1+v,V-v))
        terms.append((-dt*g*mult*(m*N-M*n),n,N-n))
    spans=[]
    for j in range(pieces):
        t=I((j*S)//pieces,ceil_div((j+1)*S,pieces))
        total=I(0)
        for num,base,slope in terms:
            den=base+slope*t
            assert den.lo>0
            total=total+num/(den*den)
        spans.append(total/limit)
    result=I(min(b.lo for b in spans),max(b.hi for b in spans))
    assert result.lo>I('18.87').hi and result.hi<I('54.80').lo
    return result


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    print('Exact decimal D derivative enclosure',prove().span())
