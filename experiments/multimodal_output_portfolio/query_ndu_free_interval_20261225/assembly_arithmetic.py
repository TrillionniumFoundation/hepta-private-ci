"""Finite outward h=1 assembly. The vendor transcendental engine is unchanged."""
from dataclasses import dataclass
from fractions import Fraction as Q
from math import isqrt
from exact_arithmetic import Engine, Interval, Invalid, ResourceLimit, Work, SCALE, LIMITS

BOX = (Q.from_float(-.35), Q(1))
COEFFICIENT_LIMITS = tuple(tuple(Q.from_float(x) for x in row)
    for row in ((.05,.125),(.02,.0625),(.10,.25)))
PRICE = Q.from_float(.0005)
ETA = Q(4)
CUBIC_STEPS = 128
EXTRA_LIMITS = {"sqrt_requests":128,"cubic_roots":256,"cubic_probes":32768,
    "h1_requests":64,"pooled_requests":16,"input_rational_operations":8192,
    "coefficient_calls":2,"probability_roundtrip_words":22,"qual_case_attempts":36}
BASE_LIMITS = {**LIMITS, "exp_requests":256,"exp_points":512,"series_advances":32768,
    "log_requests":64,"log_points":128,"log_series_advances":16384,
    "outward_rounds":200000,"support_scans":0,"problem_calls":0,
    "contraction_updates":0,"retained_atom_terms":0,"coordinate_squared_terms":0}


class AssemblyWork(Work):
    def __init__(self, *, deadline, emit, limits=None):
        super().__init__(deadline=deadline,emit=emit,limits=BASE_LIMITS)
        self.counts.update({key:0 for key in EXTRA_LIMITS})
        self.limits.update(EXTRA_LIMITS)
        if limits is not None:
            if set(limits)!=set(self.limits) or any(type(v) is not int or v<0 for v in limits.values()):
                raise Invalid("Complete nonnegative integer limits")
            self.limits=dict(limits)

    def arithmetic(self, operation, *values):
        for value in values:self.checked(value)
        self.tick("input_rational_operations")
        if operation=="add":result=values[0]+values[1]
        elif operation=="sub":result=values[0]-values[1]
        elif operation=="mul":result=values[0]*values[1]
        elif operation=="div":result=values[0]/values[1]
        else:raise Invalid("Unknown admitted rational operation")
        return self.checked(result)


@dataclass(frozen=True)
class Coefficients:
    rho: Q
    cubic: Q
    amplitude: Q

    def checked(self,work):
        for value,(lower,upper) in zip((self.rho,self.cubic,self.amplitude),COEFFICIENT_LIMITS):
            work.checked(value)
            if not lower<=value<=upper:raise Invalid("Original coefficient box")
        if 2*self.amplitude*(BOX[1]-BOX[0])>=1:
            raise Invalid("Original strict continuation monotonicity margin")
        return self


def point(x,work):
    work.checked(x)
    return Interval(x,x)


def sqrt_interval(x,engine):
    work=engine.work;work.checked(x)
    if x<0:raise Invalid("Nonnegative square root")
    work.tick("sqrt_requests")
    scaled=work.checked(x*Q(SCALE*SCALE))
    n=scaled.numerator//scaled.denominator
    lower=isqrt(n)
    upper=lower if lower*lower*scaled.denominator==scaled.numerator else lower+1
    result=Interval(Q(lower,SCALE),Q(upper,SCALE))
    work.emit("sqrt_return",input=x,result=result,counts=dict(work.counts))
    return result


def tanh_square(value,engine):
    if type(value) is not Interval:raise Invalid("Tanh-square interval")
    lo,hi=value.lower,value.upper
    engine.work.checked(lo);engine.work.checked(hi)
    if not Q(-4)<=lo<=hi<=Q(4):raise Invalid("Tanh-square exponential domain")
    near=Q(0) if lo<=0<=hi else min(abs(lo),abs(hi))
    far=max(abs(lo),abs(hi))
    def at(x):
        if x==0:return Interval(Q(0),Q(0))
        e=engine.exp(2*x)
        a=max(Q(0),(e.lower-1)/(e.lower+1))
        b=(e.upper-1)/(e.upper+1)
        return engine.outward(a*a,b*b)
    a,b=at(near),at(far)
    result=Interval(a.lower,b.upper)
    engine.work.emit("tanh_square_return",input=value,result=result)
    return result


def polynomial(y,rho,cubic,work):
    work.checked(y);work.checked(rho);work.checked(cubic)
    return work.checked((1+rho)*y+cubic*y*y*y)


def cubic_point(rhs,rho,cubic,engine):
    work=engine.work
    for x in (rhs,rho,cubic):work.checked(x)
    if rho<0 or cubic<0:raise Invalid("Monotone cubic coefficients")
    work.tick("cubic_roots")
    endpoint=work.checked(rhs/(1+rho))
    lo,hi=min(Q(0),endpoint),max(Q(0),endpoint)
    for iteration in range(CUBIC_STEPS):
        if lo==hi:break
        work.tick("cubic_probes")
        mid=work.checked((lo+hi)/2)
        value=polynomial(mid,rho,cubic,work)
        work.emit("cubic_probe_return",iteration=iteration,low=lo,high=hi,
                  midpoint=mid,value=value,rhs=rhs)
        if value==rhs:lo=hi=mid;break
        if value<rhs:lo=mid
        else:hi=mid
    result=engine.outward(lo,hi)
    left=polynomial(result.lower,rho,cubic,work)
    right=polynomial(result.upper,rho,cubic,work)
    work.emit("cubic_return",rhs=rhs,rho=rho,cubic=cubic,result=result,
              left_value=left,right_value=right,counts=dict(work.counts))
    if not left<=rhs<=right:raise Invalid("Monotone cubic bracket failed")
    return result


def h1_point(children,p,coefficients,engine):
    work=engine.work;work.checked(p)
    if not Q(0)<=p<=Q(1):raise Invalid("Probability in [0,1]")
    if type(children) is not tuple or len(children)!=2 or type(coefficients) is not Coefficients:
        raise Invalid("Two ordered child slots and exact coefficients")
    coefficients.checked(work)
    weights=(1-p,p)
    for child,weight in zip(children,weights):
        if weight==0:
            if child is not None:raise Invalid("Impossible child must be absent")
        else:
            work.checked(child)
            if not BOX[0]<=child<=BOX[1]:raise Invalid("Continuation box")
    work.tick("h1_requests")
    mean=sum((w*v for w,v in zip(weights,children) if v is not None),Q())
    if p in (0,1):
        z=Interval(Q(0),Q(0));risk=Interval(Q(0),Q(0))
    else:
        scale=sqrt_interval(work.checked(p*(1-p)),engine)
        delta=children[1]-children[0]
        a,b=scale.lower*delta,scale.upper*delta
        z=engine.outward(min(a,b),max(a,b))
        risk=tanh_square(z,engine)
    rhs=engine.outward(mean-coefficients.amplitude*risk.upper,
                        mean-coefficients.amplitude*risk.lower)
    lower=cubic_point(rhs.lower,coefficients.rho,coefficients.cubic,engine)
    upper=lower if rhs.lower==rhs.upper else cubic_point(
        rhs.upper,coefficients.rho,coefficients.cubic,engine)
    result=Interval(lower.lower,upper.upper)
    work.emit("h1_return",children=children,p=p,coefficients=coefficients,z=z,
              risk=risk,rhs=rhs,result=result)
    return result


def h1(children,p,coefficients,engine):
    if type(children) is not tuple or len(children)!=2:raise Invalid("Child intervals")
    for child in children:
        if child is not None and type(child) is not Interval:raise Invalid("Typed child interval")
    low=h1_point(tuple(None if x is None else x.lower for x in children),p,coefficients,engine)
    high=h1_point(tuple(None if x is None else x.upper for x in children),p,coefficients,engine)
    result=Interval(low.lower,high.upper)
    engine.work.emit("monotone_h1_interval_return",children=children,p=p,result=result)
    return result


def ce_from_moment(moment,engine):
    value=engine.log(moment)
    return Interval(-value.upper/ETA,-value.lower/ETA)


def pooled(values,engine):
    if type(values) is not tuple or len(values)!=2 or any(type(x) is not Interval for x in values):
        raise Invalid("Two equally weighted context intervals")
    engine.work.tick("pooled_requests")
    terms=[]
    for value in values:
        a,b=engine.exp(-ETA*value.upper),engine.exp(-ETA*value.lower)
        terms.append(Interval(a.lower,b.upper))
    moment=engine.outward(sum(x.lower for x in terms)/2,sum(x.upper for x in terms)/2)
    result=ce_from_moment(moment,engine)
    engine.work.emit("pooled_return",values=values,moment=moment,result=result)
    return result
