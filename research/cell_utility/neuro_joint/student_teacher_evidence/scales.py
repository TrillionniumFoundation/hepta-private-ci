"""Directed integer log bounds from rational series, no floating arithmetic at the decision."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache

from ..student_teacher_anytime import online as a

SCALES = (8,16,24,40,54)
MAIN = 24
LIMIT = 512
U64 = 2**64-1
check = a.check
NO,YES,RECHECK = 0,1,2


@lru_cache
def enclosure(x,terms=48):
    check(F(1,3)<=x<=2 and terms>0)
    t = (x-1)/(x+1)
    subtotal = sum(2*t**(2*k+1)/(2*k+1) for k in range(terms))
    error = 2*abs(t)**(2*terms+1)/((2*terms+1)*(1-t*t))
    return subtotal-error,subtotal+error


def logs(bits):
    check(0<bits<64)
    q = 1<<bits
    low,high = enclosure(F(960,1024))
    a0,a1 = enclosure(F(2))
    goal = low+10*a0,high+10*a1
    coefficients = [enclosure(x) for x in a.FACTORS]
    def unique(bounds,offset):
        x,y = (v*q+offset for v in bounds)
        check(x//1==y//1)
        return x//1
    return tuple((unique(z,0),unique(z,F(1,2))) for z in (*coefficients,goal))


@dataclass(frozen=True)
class Fixed:
    bits:int
    unit:int
    down:tuple
    nearest:tuple
    threshold:int
    rounded:int

    @property
    def bias(self):
        return tuple(k+self.unit for k in self.down)

    def classify(self,total,used):
        check(1<=used<=LIMIT)
        goal = self.threshold+self.unit*used
        return YES if total>goal else NO if total+used<=goal else RECHECK

    def exact(self,counts):
        check(len(counts)==len(a.FACTORS) and all(0<=n<=LIMIT for n in counts) and 1<=sum(counts)<=LIMIT)
        num = den = 1
        for v,k in zip(a.FACTORS,counts,strict=True):
            num *= v.numerator**int(k)
            den *= v.denominator**int(k)
        return num>=a.BUDGET*den

    def profile(self):
        scale = max(self.bias)*LIMIT+LIMIT
        gate = self.threshold+self.unit*LIMIT
        return dict(bits=self.bits,down=self.down,nearest=self.nearest,bias=self.bias,
                    goal=self.threshold,rounded=self.rounded,max_score_plus_count=scale,
                    max_goal=gate,max_ambiguity_width=str(F(LIMIT+1,self.unit)))


@lru_cache
def create(bits):
    check(type(bits)==int and 0<bits<=55)
    values = logs(bits)
    floor,nearest = map(tuple,zip(*values[:-1],strict=True))
    data = Fixed(bits,1<<bits,floor,nearest,*values[-1])
    maximum = max(data.bias)*LIMIT+LIMIT
    threshold = data.threshold+LIMIT*data.unit
    check(min(data.bias)>=0 and maximum<=U64 and threshold<=U64)
    return data
