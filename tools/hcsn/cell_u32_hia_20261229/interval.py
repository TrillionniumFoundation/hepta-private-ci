"""Directed bounds for a uniform four-target integer controller. Only Python's decimal module."""
from decimal import Decimal as D, localcontext
from functools import lru_cache


class Interval:
    """Guard each rounded primitive by adjacent Decimal representables."""
    __slots__ = ('lo','hi')
    def __init__(self,lo,hi=None):
        self.lo = D(lo)
        self.hi = self.lo if hi is None else D(hi)
        if not self.lo.is_finite() or not self.hi.is_finite() or self.lo>self.hi:
            raise ArithmeticError('invalid enclosure')
    def __neg__(self):
        return Interval(self.hi.copy_negate(),self.lo.copy_negate())
    def __add__(self,o):
        o = wrap(o)
        return pad(self.lo+o.lo,self.hi+o.hi)
    __radd__ = __add__
    def __sub__(self,o):
        return self+(-wrap(o))
    def __rsub__(self,o):
        return wrap(o)+(-self)
    def __mul__(self,o):
        o = wrap(o)
        terms = [x*y for x in (self.lo,self.hi) for y in (o.lo,o.hi)]
        return pad(min(terms),max(terms))
    __rmul__ = __mul__
    def __truediv__(self,o):
        o = wrap(o)
        if o.lo<=0<=o.hi:
            raise ZeroDivisionError
        return self*pad(D(1)/o.hi,D(1)/o.lo)
    def square(self):
        if self.lo<=0<=self.hi:
            return Interval(0,max(self.lo*self.lo,self.hi*self.hi).next_plus())
        return self*self
    def unary(self,fn):
        return pad(fn(self.lo),fn(self.hi))


def wrap(x):
    return x if isinstance(x,Interval) else Interval(x)


def pad(lo,hi):
    return Interval(lo.next_minus(),hi.next_plus())


def inverse(y):
    # Approximate center only. Certification below uses H' >= 1.125 globally.
    z = (y.lo+y.hi)/2
    x = z/D('1.2')
    for _ in range(9):
        a = x.exp()
        b = x.copy_negate().exp()
        f = D('1.2')*x+D('.075')*((a+b)/2).ln()-z
        if abs(f)<D('1e-36'):
            break
        x -= f/(D('1.2')+D('.075')*(a-b)/(a+b))
    u = Interval(x)
    c = (u.unary(D.exp)+(-u).unary(D.exp))/2
    h = u*D('1.2')+c.unary(D.ln)*D('.075')
    correction = (y-h)/D('1.125')
    return u+Interval(min(D(0),correction.lo),max(D(0),correction.hi))


def integer_peak(value,lo,hi):
    """Search a discrete concave sequence. On unresolved sign, bound the whole unpruned interval."""
    while lo<hi:
        mid = (lo+hi)//2
        s,t = value(mid),value(mid+1)
        delta = t-s
        if delta.lo>0:
            lo = mid+1
        elif delta.hi<0:
            hi = mid
        else:
            # Right slopes <= delta.hi, left slopes >= delta.lo.
            bound = max((s+Interval(0,delta.hi)*(hi-mid)).hi,
                        (s+Interval(delta.lo,0)*(lo-mid)).hi)
            return mid,bound,False
    return lo,value(lo).hi,True


def solve(context,k,digits=48,exhaustive=False):
    if type(k)!=int or not 1<=k<=2**32-1 or type(digits)!=int or not 40<=digits<=144:
        raise ValueError('integer budget or precision')
    with localcontext() as ctx:
        ctx.prec=digits
        b,p,c = [D(str(t)) for t in context]
        if not (D('.25')<=b<=2 and D('.2')<=p<=D('.8') and 0<=c<=1):
            raise ValueError('profile')
        a = Interval(b)*51/160
        price = Interval(b)*c/k
        den = 1-(-a).unary(D.exp)
        @lru_cache(None)
        def output(i):
            if i==0 or i==k:
                return Interval(i//k)
            return (1-(-a*i/k).unary(D.exp))/den
        @lru_cache(None)
        def target(i):
            return -(1-output(i)).square()
        @lru_cache(None)
        def net(i):
            return target(i)-price*i
        peak,_,resolved = integer_peak(net,0,k)
        if not resolved:
            raise ArithmeticError('target slope unresolved')
        prob = Interval(p)
        def actions(m):
            x = tuple((m+3-i)//4 for i in range(4))
            y = tuple(max(0,min(peak-t,k-m)) for t in x)
            return x,y
        @lru_cache(None)
        def value(m):
            x,y = actions(m)
            stopped,late = [],[]
            for i,h in sorted(set(zip(x,y))):
                loss = sum(output(v).square() for l,v in enumerate(x) if l!=x.index(i))
                stopped.extend([target(i)-loss]*x.count(i))
                late.extend([inverse(target(i+h)-loss-price*h)]*x.count(i))
            mean = (sum(stopped)*prob+sum(late)*(1-prob))/4
            var = (sum((u-mean).square() for u in stopped)*prob+
                   sum((u-mean).square() for u in late)*(1-prob))/4
            risk = ((1+2*var).unary(D.sqrt)-1)*D('.15')
            return inverse(mean-price*m-risk)
        choices = []
        for r in range(min(4,k+1)):
            index,upper,resolved = integer_peak(lambda j:value(4*j+r),0,(k-r)//4)
            choices.append((4*index+r,upper,resolved))
        m = max((x for x,_,_ in choices),key=lambda n:value(n).lo)
        winner = value(m)
        upper = max(u for _,u,_ in choices)
        gap = (upper-winner.lo).next_plus()
        x,y = actions(m)
        evaluations = value.cache_info().currsize
        if exhaustive:
            if k>64:
                raise ValueError('bounded comparison')
            if any(value(i).lo>upper for i in range(k+1)):
                raise ValueError('missed integer optimum')
            for i in range(k-7):
                if (value(i)+value(i+8)-2*value(i+4)).lo>0:
                    raise ValueError('residue curvature')
        return dict(early=x,add_target=y,total=m,target=peak,lower=str(winner.lo),
                    upper=str(upper),upper_regret=str(gap),target_calls=net.cache_info().currsize,
                    evaluated_totals=evaluations,
                    unresolved_residue_slopes=sum(not yes for _,_,yes in choices))
