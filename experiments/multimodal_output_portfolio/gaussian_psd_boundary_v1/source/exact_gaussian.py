"""Bounded rational Gaussian identities; exact polynomials, no sampling."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import comb

MAX_DEGREE=8
MAX_BITS=4096

def rational(x):
    q=F(x)
    if max(abs(q.numerator).bit_length(),q.denominator.bit_length())>MAX_BITS:
        raise ValueError('Fixed rational-bit cap')
    return q

@dataclass(frozen=True)
class Jet:
    coefficients:tuple
    def __post_init__(self):
        c=tuple(rational(x) for x in self.coefficients) or (F(),)
        while len(c)>1 and c[-1]==0:c=c[:-1]
        if len(c)>MAX_DEGREE+1:raise ValueError('Fixed polynomial degree')
        object.__setattr__(self,'coefficients',c)
    @staticmethod
    def cast(x):return x if type(x) is Jet else Jet((rational(x),))
    def coefficient(self,k):return self.coefficients[k] if k<len(self.coefficients) else F()
    def __add__(self,other):
        b=Jet.cast(other)
        return Jet(tuple(self.coefficient(i)+b.coefficient(i)
                         for i in range(max(len(self.coefficients),len(b.coefficients)))))
    __radd__=__add__
    def __neg__(self):return Jet(tuple(-x for x in self.coefficients))
    def __sub__(self,other):return self+-Jet.cast(other)
    def __rsub__(self,other):return Jet.cast(other)+-self
    def __mul__(self,other):
        b=Jet.cast(other);c=[F()]*(len(self.coefficients)+len(b.coefficients)-1)
        for i,x in enumerate(self.coefficients):
            for j,y in enumerate(b.coefficients):c[i+j]+=x*y
        return Jet(tuple(c))
    __rmul__=__mul__
    def __truediv__(self,other):
        q=rational(other)
        if q==0:raise ZeroDivisionError('Exact scalar divisor')
        return Jet(tuple(x/q for x in self.coefficients))
    def __pow__(self,n):
        if type(n) is not int or not 0<=n<=MAX_DEGREE:raise ValueError('Bounded integer power')
        result=Jet((F(1),))
        for _ in range(n):result=result*self
        return result

def check_poly(poly):
    if type(poly) is not dict or len(poly)>45:raise ValueError('Finite2D polynomial')
    for p,v in poly.items():
        if type(p) is not tuple or len(p)!=2 or any(type(x) is not int or x<0 for x in p) or sum(p)>MAX_DEGREE:
            raise ValueError('Two-dimensional degree bound')
        rational(v)

def poly_product(left,right):
    check_poly(left);check_poly(right);out={}
    for (i,j),a in left.items():
        for (k,l),b in right.items():
            p=(i+k,j+l);out[p]=out.get(p,F())+a*b
    check_poly(out)
    return {p:rational(v) for p,v in out.items() if v}

def derivative(poly,axis):
    check_poly(poly)
    if axis not in (0,1):raise ValueError('Spatial axis')
    out={}
    for p,x in poly.items():
        if p[axis]:
            q=list(p);q[axis]-=1;out[tuple(q)]=rational(x*p[axis])
    return out

def evaluate(poly,point):
    check_poly(poly)
    if len(point)!=2:raise ValueError('Two-dimensional point')
    x,y=map(Jet.cast,point)
    return sum((Jet.cast(c)*x**i*y**j for (i,j),c in poly.items()),Jet((F(),)))

@lru_cache(maxsize=2048)
def wick(powers,covariance):
    if len(powers)!=2 or sum(powers)>MAX_DEGREE:raise ValueError('Bounded centered moment')
    if sum(powers)==0:return Jet((F(1),))
    if sum(powers)%2:return Jet((F(),))
    first=next(i for i,n in enumerate(powers) if n);rest=list(powers);rest[first]-=1
    total=Jet((F(),))
    for j,multiplicity in enumerate(rest):
        if multiplicity:
            nxt=list(rest);nxt[j]-=1
            total+=multiplicity*covariance[first][j]*wick(tuple(nxt),covariance)
    return total

def gaussian_polynomial(poly,mean,covariance):
    check_poly(poly)
    if len(mean)!=2 or len(covariance)!=2 or any(len(row)!=2 for row in covariance):
        raise ValueError('Two-dimensional Gaussian algebra')
    c=tuple(tuple(Jet.cast(x) for x in row) for row in covariance)
    if c[0][1]!=c[1][0]:raise ValueError('Symmetric covariance polynomial')
    a=tuple(map(Jet.cast,mean));result=Jet((F(),))
    for alpha,coefficient in poly.items():
        for k,l in product(range(alpha[0]+1),range(alpha[1]+1)):
            term=coefficient*comb(alpha[0],k)*comb(alpha[1],l)
            result+=term*a[0]**(alpha[0]-k)*a[1]**(alpha[1]-l)*wick((k,l),c)
    return result

def covariance_of(factor):
    if len(factor)!=2 or not 1<=len(factor[0])<=2 or len(factor[0])!=len(factor[1]):
        raise ValueError('Two states and at most two noise columns')
    return tuple(tuple(sum((Jet.cast(factor[i][k])*Jet.cast(factor[j][k])
                            for k in range(len(factor[0]))),Jet((F(),))) for j in range(2)) for i in range(2))

def expected_hessian(poly,mean,covariance):
    result=tuple(tuple(gaussian_polynomial(derivative(derivative(poly,i),j),mean,covariance)
                       for j in range(2)) for i in range(2))
    if any(len(v.coefficients)!=1 for row in result for v in row):raise ValueError('Fixed Hessian expectation')
    return tuple(tuple(v.coefficient(0) for v in row) for row in result)

def inner(left,right):return sum(rational(x)*rational(y) for a,b in zip(left,right) for x,y in zip(a,b))
def multiply(left,right):
    return tuple(tuple(sum(rational(left[i][k])*rational(right[k][j]) for k in range(len(right)))
                       for j in range(len(right[0]))) for i in range(len(left)))
def scale(matrix,scalar):return tuple(tuple(rational(scalar)*rational(x) for x in row) for row in matrix)
def psd2(matrix):
    a,b,c=rational(matrix[0][0]),rational(matrix[0][1]),rational(matrix[1][1])
    return matrix[1][0]==b and a>=0 and c>=0 and a*c-b*b>=0
