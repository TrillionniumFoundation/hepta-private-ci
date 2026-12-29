"""Exact finite direction subproblem; no model execution or F64 gradient claims."""
from dataclasses import dataclass
from fractions import Fraction as Q

MAX_DIMENSION, MAX_INPUT_BITS, MAX_INTERMEDIATE_BITS = 78, 2048, 32768

class ArithmeticLimit(RuntimeError):
    pass

def bounded(value, bits=MAX_INTERMEDIATE_BITS):
    if type(value) is not Q:
        raise ValueError('Exact Fraction values are required')
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > bits:
        raise ArithmeticLimit('Exact arithmetic resource limit; not infeasibility')
    return value

def total(values):
    result = Q(0)
    for value in values:
        result = bounded(result + bounded(value))
    return result

def dot(left, right):
    return total(bounded(a*b) for a,b in zip(left,right,strict=True))

@dataclass(frozen=True)
class Problem:
    gradient: tuple
    constraint_gradient: tuple
    lower: tuple
    upper: tuple
    metric: tuple
    slack: Q

    def validate(self):
        fields=(self.gradient,self.constraint_gradient,self.lower,self.upper,self.metric)
        if any(type(v) is not tuple for v in fields):
            raise ValueError('Immutable vector tuples required')
        n=len(self.gradient)
        if not 1<=n<=MAX_DIMENSION or any(len(v)!=n for v in fields):
            raise ValueError('One to 78 coordinates with identical dimensions required')
        for values in fields:
            for value in values: bounded(value,MAX_INPUT_BITS)
        bounded(self.slack,MAX_INPUT_BITS)
        if self.slack<0 or any(l>0 or u<0 or l>u for l,u in zip(self.lower,self.upper)):
            raise ValueError('Current feasible slack and a direction box containing zero required')
        if any(w<=0 for w in self.metric):
            raise ValueError('Strictly positive diagonal metric required')
        return self

@dataclass(frozen=True)
class Solution:
    direction: tuple
    multiplier: Q
    linear_slack: Q
    directional_gain: Q
    metric_norm_squared: Q
    evaluated_multipliers: tuple

def at(problem,multiplier):
    return tuple(min(u,max(l,bounded(bounded(g+bounded(multiplier*a))/w)))
                 for g,a,w,l,u in zip(problem.gradient,problem.constraint_gradient,
                                      problem.metric,problem.lower,problem.upper,strict=True))

def solve(problem):
    if type(problem) is not Problem:
        raise ValueError('Explicit exact problem required')
    p=problem.validate();calls=[]
    def evaluate(multiplier):
        bounded(multiplier);calls.append(multiplier)
        d=at(p,multiplier)
        return d,bounded(p.slack+dot(p.constraint_gradient,d))
    zero=Q(0);d,f=evaluate(zero);multiplier=zero
    if f<0:
        points={zero}
        for g,a,w,l,u in zip(p.gradient,p.constraint_gradient,p.metric,p.lower,p.upper,strict=True):
            if a:
                for bound in (l,u):
                    t=bounded(bounded(bounded(w*bound)-g)/a)
                    if t>=0:points.add(t)
        previous=zero
        for endpoint in sorted(points-{zero}):
            candidate,following=evaluate(endpoint)
            if following>=0:
                multiplier=endpoint if following==0 else bounded(previous+bounded(bounded((-f)*(endpoint-previous))/(following-f)))
                d,f=evaluate(multiplier)
                if f!=0:raise AssertionError('Exact breakpoint root is not zero')
                break
            previous,f=endpoint,following
        else:raise AssertionError('Containing-zero box must supply a finite root')
    gain=dot(p.gradient,d)
    norm=total(bounded(w*bounded(v*v)) for w,v in zip(p.metric,d,strict=True))
    if f<0 or multiplier<0 or multiplier*f!=0 or gain<norm:
        raise AssertionError('Exact primal/dual direction invariant failed')
    return Solution(d,multiplier,f,gain,norm,tuple(calls))

@dataclass(frozen=True)
class FeasibleDirection:
    status: str
    direction: tuple | None
    mixing_fraction: Q
    maximum_linear_constraint_gain: Q
    gradient_gain: Q
    constraint_gain: Q

def strictify(problem,solution):
    """The exact theoretical rule; returned fractions are not rounded model updates."""
    if type(problem) is not Problem:
        raise ValueError('Explicit exact problem required')
    p=problem.validate()
    if type(solution) is not Solution or solution!=solve(p):
        raise ValueError('Solution must match this exact problem')
    d=solution.direction;r=dot(p.gradient,d);a_d=dot(p.constraint_gradient,d)
    v=tuple(u if a>0 else l if a<0 else Q(0)
            for a,l,u in zip(p.constraint_gradient,p.lower,p.upper,strict=True))
    maximum=dot(p.constraint_gradient,v)
    if not any(d):return FeasibleDirection('linearized_stationary',None,Q(0),maximum,Q(0),Q(0))
    if p.slack>0 or a_d>0:return FeasibleDirection('direction',d,Q(0),maximum,r,a_d)
    if maximum==0:return FeasibleDirection('no_strict_first_order_slack',None,Q(0),maximum,r,a_d)
    gamma=bounded(r/bounded(2*bounded(r+abs(dot(p.gradient,v)))))
    mixed=tuple(bounded(bounded((1-gamma)*x)+bounded(gamma*y)) for x,y in zip(d,v,strict=True))
    new_r,new_a=dot(p.gradient,mixed),dot(p.constraint_gradient,mixed)
    if new_r<r/2 or new_a<=0 or any(x<l or x>u for x,l,u in zip(mixed,p.lower,p.upper,strict=True)):
        raise AssertionError('Strict direction invariant failed')
    return FeasibleDirection('strict_mixed_direction',mixed,gamma,maximum,new_r,new_a)
