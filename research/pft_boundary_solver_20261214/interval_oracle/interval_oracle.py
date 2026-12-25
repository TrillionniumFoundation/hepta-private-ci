"""Outward binary64 oracle for a fixed raw reward augmentation and one JVP.

All input floats mean their exact binary64 rational values. Positive
exponential bounds and Poisson-tail bounds use Fraction arithmetic only.
The finite polynomial uses explicit nextafter outward interval operations.
This is a small-domain reference oracle, not a fast production action.
"""

from dataclasses import dataclass
from fractions import Fraction as F
import math
import sys


def exact(value):
    if type(value) is float and math.isfinite(value):
        return F.from_float(value)
    if type(value) is int:
        return F(value)
    if type(value) is F:
        return value
    raise ValueError("finite binary64 or exact integer/rational input required")


def check_binary64():
    if not (sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and sys.float_info.max_exp == 1024):
        raise RuntimeError("this oracle requires IEEE binary64 float storage")
    # Storage format alone does not reject FTZ/DAZ arithmetic modes. A single
    # nextafter cannot repair a value flushed across many subnormal numbers.
    tiny=math.nextafter(0.0,1.0)
    if (F.from_float(tiny)!=F(1,2**1074)
            or F.from_float(sys.float_info.min*0.5)!=F.from_float(sys.float_info.min)/2
            or F.from_float(tiny*2.0)!=2*F.from_float(tiny)):
        raise RuntimeError("gradual underflow is required; FTZ/DAZ mode is unsupported")


def directed(value, upwards):
    if not math.isfinite(value):
        raise FloatingPointError("nonfinite arithmetic outside oracle domain")
    out=math.nextafter(value, math.inf if upwards else -math.inf)
    if not math.isfinite(out):
        raise FloatingPointError("outward endpoint overflow")
    return out


def rational_endpoints(value):
    """Find binary64 bounds, checking the inequalities with exact rationals."""
    value=exact(value)
    point=float(value)
    if not math.isfinite(point):
        raise FloatingPointError("rational value outside finite float range")
    low=high=point
    while F.from_float(low)>value:
        low=directed(low,False)
    while F.from_float(high)<value:
        high=directed(high,True)
    return low,high


@dataclass(frozen=True)
class Interval:
    low: float
    high: float

    def __post_init__(self):
        if (type(self.low) is not float or type(self.high) is not float
                or not math.isfinite(self.low) or not math.isfinite(self.high)
                or self.low>self.high):
            raise ValueError("finite ordered binary64 interval required")

    @staticmethod
    def point(value):
        return Interval(*rational_endpoints(value))

    @staticmethod
    def rational_range(low,high):
        low,high=exact(low),exact(high)
        if low>high:
            raise ValueError("reversed rational range")
        return Interval(rational_endpoints(low)[0],rational_endpoints(high)[1])

    def zero(self):
        return self.low==0 and self.high==0

    def __neg__(self):
        return Interval(-self.high,-self.low)

    def __add__(self,other):
        if not isinstance(other,Interval):
            other=Interval.point(other)
        if self.zero():
            return other
        if other.zero():
            return self
        return Interval(directed(self.low+other.low,False),directed(self.high+other.high,True))

    def __sub__(self,other):
        if not isinstance(other,Interval):
            other=Interval.point(other)
        return self+(-other)

    def __mul__(self,other):
        if not isinstance(other,Interval):
            other=Interval.point(other)
        if self.zero() or other.zero():
            return Interval(0.0,0.0)
        if self.low==self.high==1:
            return other
        if other.low==other.high==1:
            return self
        pairs=[a*b for a in (self.low,self.high) for b in (other.low,other.high)]
        return Interval(min(directed(p,False) for p in pairs),max(directed(p,True) for p in pairs))

    def __truediv__(self,other):
        if not isinstance(other,Interval):
            other=Interval.point(other)
        if other.low<=0<=other.high:
            raise ZeroDivisionError("interval denominator contains zero")
        if self.zero():
            return Interval(0.0,0.0)
        pairs=[a/b for a in (self.low,self.high) for b in (other.low,other.high)]
        return Interval(min(directed(p,False) for p in pairs),max(directed(p,True) for p in pairs))

    def contains_rational(self,value):
        value=exact(value)
        return F.from_float(self.low)<=value<=F.from_float(self.high)

    def expand(self,radius):
        radius=exact(radius)
        if radius<0:
            raise ValueError("negative radius")
        return Interval.rational_range(F.from_float(self.low)-radius,F.from_float(self.high)+radius)

    def distance_upper(self,value):
        value=exact(value)
        return max(abs(value-F.from_float(self.low)),abs(value-F.from_float(self.high)))

    def as_hex(self):
        return [self.low.hex(),self.high.hex()]


def exp_positive_bounds(argument):
    """Exact rational Taylor + geometric remainder for 0 <= argument <= 128."""
    q=exact(argument)
    if not 0<=q<=128:
        raise ValueError("positive exponential argument outside [0,128]")
    if q==0:
        return F(1),F(1)
    terms=max(96,4*((q.numerator+q.denominator-1)//q.denominator))
    term=total=F(1)
    for k in range(1,terms+1):
        term=term*q/k
        total+=term
    next_term=term*q/(terms+1)
    ratio=q/(terms+2)
    if not ratio<1:
        raise AssertionError("geometric ratio must be below one")
    return total,total+next_term/(1-ratio)


def exp_negative_bounds(argument):
    low,high=exp_positive_bounds(argument)
    return 1/high,1/low


def poisson_cdf_lower(mean,order):
    if order<0:
        return F(0)
    mean=exact(mean)
    low,_=exp_negative_bounds(mean)
    term=total=F(1)
    for k in range(1,order+1):
        term=term*mean/k
        total+=term
    result=low*total
    if not 0<=result<=1:
        raise AssertionError("rational CDF lower bound left [0,1]")
    return result


def row_norm(matrix):
    return max(sum(abs(v) for v in row) for row in matrix)


def augment(q,r):
    n,s=len(q),len(r[0])
    return [q[i]+r[i] for i in range(n)]+[[F(0)]*(n+s) for _ in range(s)]


def exact_problem(q,r,p,e,dr,dp,plan):
    q,r,e,dr=[[[exact(v) for v in row] for row in a] for a in (q,r,e,dr)]
    p,dp=[[exact(v) for v in a] for a in (p,dp)]
    rate,t=exact(plan['rate']),exact(plan['duration'])
    order,m=plan['order'],plan.get('substeps',1)
    n=len(q)
    if not 1<=n<=12 or any(len(row)!=n for row in q+e) or len(e)!=n:
        raise ValueError("1..12 states and square directions required")
    if not len(r)==len(dr)==len(p)==len(dp)==n:
        raise ValueError("problem dimensions differ")
    s=len(r[0])
    if not 1<=s<=2 or any(len(row)!=s for row in r+dr):
        raise ValueError("1..2 reward channels required")
    if (type(order) is not int or not 0<=order<=80 or type(m) is not int
            or not 1<=m<=8 or not F(1,4)<=rate<=64 or not 0<=t<=4):
        raise ValueError("plan outside bounded reference domain")
    if any(abs(v)>64 for mat in (q,r,e,dr) for row in mat for v in row):
        raise ValueError("matrix entry outside [-64,64]")
    if any(abs(v)>16 for row in (p,dp) for v in row):
        raise ValueError("initial entry outside [-16,16]")
    z=rate*t/m
    base=[[F(int(i==j))+q[i][j]/rate for j in range(n)] for i in range(n)]
    c=max(F(1),row_norm(base))
    if z>16 or c>2 or (c-1)*rate*t>128:
        raise ValueError("Poisson/growth range outside bounded reference domain")
    return dict(q=q,r=r,p=p,e=e,dr=dr,dp=dp,rate=rate,t=t,order=order,m=m,n=n,s=s,z=z,c=c)


def rigorous_global_tails(problem):
    """Outward rational evaluation of the proved global exact-arithmetic tails."""
    v=problem
    if v['t']==0:
        return {key:F(0) for key in ('state_l1','state_direction_l1','reward_linf','reward_direction_linf')}
    c,z,m,N,t=v['c'],v['z'],v['m'],v['order'],v['t']
    mu=c*z
    f0,f1,f2=[poisson_cdf_lower(mu,N-j) for j in range(3)]
    t0=1-f0**m
    t1=1-f1*f0**(m-1)
    t2=1-f2 if m==1 else 1-(f2*f0**(m-1)/m+F(m-1,m)*f1*f1*f0**(m-2))
    _,growth=exp_positive_bounds((c-1)*v['rate']*t)
    pn,vn=sum(abs(x) for x in v['p']),sum(abs(x) for x in v['dp'])
    en=row_norm(v['e'])
    rn=max(abs(x) for row in v['r'] for x in row)
    dn=max(abs(x) for row in v['dr'] for x in row)
    return {'state_l1':pn*growth*t0,
            'state_direction_l1':growth*(vn*t0+pn*t*en*t1),
            'reward_linf':pn*growth*t*rn*t1,
            'reward_direction_linf':growth*(t*(vn*rn+pn*dn)*t1+F(1,2)*pn*t*t*en*rn*t2)}


def row_action(row,matrix):
    out=[]
    for col in range(len(matrix[0])):
        total=Interval(0.0,0.0)
        for j,x in enumerate(row):
            total=total+x*matrix[j][col]
        out.append(total)
    return out


def finite_polynomial_intervals(problem):
    """Full augmented matrix recurrence; no split reward implementation reused."""
    v=problem
    d=v['n']+v['s']
    a,da=augment(v['q'],v['r']),augment(v['e'],v['dr'])
    trans=[[Interval.point(F(int(i==j))+a[i][j]/v['rate']) for j in range(d)] for i in range(d)]
    dtrans=[[Interval.point(da[i][j]/v['rate']) for j in range(d)] for i in range(d)]
    x=[Interval.point(p) for p in v['p']]+[Interval(0.0,0.0)]*v['s']
    dx=[Interval.point(p) for p in v['dp']]+[Interval(0.0,0.0)]*v['s']
    if v['t']==0:
        return x,dx
    elo,ehi=exp_negative_bounds(v['z'])
    initial_weight=Interval.rational_range(elo,ehi)
    z=Interval.point(v['z'])
    for _ in range(v['m']):
        term,dterm=x,dx
        weight=initial_weight
        total=[weight*u for u in term]
        dtotal=[weight*u for u in dterm]
        for k in range(1,v['order']+1):
            a1,a2=row_action(dterm,trans),row_action(term,dtrans)
            dterm=[u+w for u,w in zip(a1,a2)]
            term=row_action(term,trans)
            weight=(weight*z)/Interval.point(k)
            total=[s+weight*u for s,u in zip(total,term)]
            dtotal=[s+weight*u for s,u in zip(dtotal,dterm)]
        x,dx=total,dtotal
    return x,dx


def enclose(q,r,p,e,dr,dp,plan):
    check_binary64()
    problem=exact_problem(q,r,p,e,dr,dp,plan)
    value,direction=finite_polynomial_intervals(problem)
    tails=rigorous_global_tails(problem)
    n=problem['n']
    full_value=[a.expand(tails['state_l1' if i<n else 'reward_linf']) for i,a in enumerate(value)]
    full_direction=[a.expand(tails['state_direction_l1' if i<n else 'reward_direction_linf']) for i,a in enumerate(direction)]
    return {'problem':problem,'polynomial_value':value,'polynomial_direction':direction,
            'value':full_value,'direction':full_direction,'tails':tails}


def measured_kernel_error_bounds(oracle,kernel_value,kernel_direction):
    """Exact rational upper bounds for actual float output vs exact action."""
    n=oracle['problem']['n']
    if len(kernel_value)!=len(oracle['polynomial_value']) or len(kernel_direction)!=len(kernel_value):
        raise ValueError("kernel result dimension mismatch")
    vd=[a.distance_upper(float(b)) for a,b in zip(oracle['polynomial_value'],kernel_value)]
    dd=[a.distance_upper(float(b)) for a,b in zip(oracle['polynomial_direction'],kernel_direction)]
    poly={'state_l1':sum(vd[:n]),'state_direction_l1':sum(dd[:n]),
          'reward_linf':max(vd[n:]),'reward_direction_linf':max(dd[n:])}
    result={key:poly[key]+oracle['tails'][key] for key in poly}
    return {'polynomial_discrepancy_bounds':poly,'actual_total_error_bounds':result}


def upper_binary64(value):
    return rational_endpoints(exact(value))[1]
