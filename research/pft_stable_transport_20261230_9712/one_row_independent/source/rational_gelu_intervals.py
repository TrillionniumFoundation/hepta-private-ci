"""Pure-rational real GELU bounds. No NumPy/SciPy/model dependency.

Inputs: exact Fractions, integers, or floats interpreted as dyadics.
Outputs: (lower, upper) Fractions. Series tail <= 2^-120.
"""
from fractions import Fraction
from functools import lru_cache
import math

TAIL_BITS=120
TAIL=Fraction(1,1<<TAIL_BITS)

def exact(value):
    if isinstance(value,Fraction):return value
    if isinstance(value,int):return Fraction(value)
    return Fraction.from_float(float(value))

def add_bounds(a,b):
    return a[0]+b[0],a[1]+b[1]

def scale_bounds(value,bounds):
    value=exact(value);ends=(value*bounds[0],value*bounds[1])
    return min(ends),max(ends)

def multiply_bounds(a,b):
    values=[x*y for x in a for y in b]
    return min(values),max(values)

def square_bounds(bounds):
    lo,hi=bounds
    if lo>hi:raise ValueError('Reversed interval')
    return (Fraction(0) if lo<=0<=hi else min(lo*lo,hi*hi)),max(lo*lo,hi*hi)

def outward_bounds(bounds,bits=160):
    unit=1<<bits;lo,hi=bounds
    if lo>hi:raise ValueError('Reversed interval')
    lower=(lo.numerator*unit)//lo.denominator
    upper=-((-hi.numerator*unit)//hi.denominator)
    result=Fraction(lower,unit),Fraction(upper,unit)
    if result[0]>lo or result[1]<hi:raise ArithmeticError('Outward rounding failed')
    return result

def sqrt_bounds(value,bits=160):
    value=exact(value)
    if value<0:raise ValueError('Square root requires nonnegative input')
    numerator=value.numerator*(1<<(2*bits))
    low=numerator//value.denominator;high=(numerator+value.denominator-1)//value.denominator
    a,b=math.isqrt(low),math.isqrt(high)
    if b*b<high:b+=1
    result=Fraction(a,1<<bits),Fraction(b,1<<bits)
    if not result[0]**2<=value<=result[1]**2:raise ArithmeticError('Square root bound failed')
    return result

def _atan_bounds(x,terms):
    total=Fraction(0);power=x
    for n in range(terms):
        total+=power/(2*n+1);power*=-x*x
    following=power/(2*terms+1)
    return min(total,total+following),max(total,total+following)

@lru_cache(maxsize=1)
def normal_constant_bounds():
    pi=add_bounds(scale_bounds(16,_atan_bounds(Fraction(1,5),80)),scale_bounds(-4,_atan_bounds(Fraction(1,239),24)))
    if not 3<pi[0]<pi[1]<Fraction(22,7):raise ArithmeticError('Machin bounds failed')
    return sqrt_bounds(1/(2*pi[1]))[0],sqrt_bounds(1/(2*pi[0]))[1]

def _exp_negative_bounds(a):
    total=term=Fraction(1);n=0
    while True:
        following=term*(-a)/(n+1)
        if n>=a and abs(following)<=TAIL:
            return min(total,total+following),max(total,total+following)
        n+=1;term=following;total+=term
        if n>1024:raise ArithmeticError('Series term limit exceeded')

def _tail_density_upper(x):
    a=x*x/2;power=a.numerator//a.denominator
    if power>100000:power=100000
    return normal_constant_bounds()[1]*Fraction(1,1<<power)

@lru_cache(maxsize=8192)
def normal_cdf_bounds(value):
    x=exact(value)
    if x*x/2>=TAIL_BITS+8:
        tail=_tail_density_upper(abs(x))/abs(x)
        return (1-tail,Fraction(1)) if x>0 else (Fraction(0),tail)
    result=add_bounds((Fraction(1,2),Fraction(1,2)),multiply_bounds(normal_constant_bounds(),_integral_bounds(x)))
    return max(Fraction(0),result[0]),min(Fraction(1),result[1])

@lru_cache(maxsize=8192)
def gelu_bounds(value):
    x=exact(value)
    if x*x/2>=TAIL_BITS+8:
        error=_tail_density_upper(abs(x))
        return (x-error,x) if x>0 else (-error,Fraction(0))
    return scale_bounds(x,normal_cdf_bounds(x))

@lru_cache(maxsize=8192)
def gelu_derivative_bounds(value):
    x=exact(value)
    if x*x/2>=TAIL_BITS+8:
        density=(Fraction(0),_tail_density_upper(abs(x)))
    else:
        density=multiply_bounds(normal_constant_bounds(),_exp_negative_bounds(x*x/2))
    return add_bounds(normal_cdf_bounds(x),scale_bounds(x,density))

def _integral_bounds(x):
    sign=-1 if x<0 else 1;x=abs(x);a=x*x/2;total=term=x;n=0
    while True:
        following=term*(-a)*(2*n+1)/((n+1)*(2*n+3))
        if n>=a and abs(following)<=TAIL:
            return scale_bounds(sign,(min(total,total+following),max(total,total+following)))
        n+=1;term=following;total+=term
        if n>1024:raise ArithmeticError('Series term limit exceeded')
