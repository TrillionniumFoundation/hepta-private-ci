"""A second solver using enclosed Decimal arithmetic on the exact default model.

This code depends only on the standard library. The discrete model is evaluated
at rational inputs, including alpha=51/160. No large workspace or network call.
"""
from decimal import Decimal as D,localcontext,ROUND_HALF_EVEN
from functools import cache
from itertools import permutations
import json
import sys

SIZES = (*range(1,33),1024,65536,10**6,10**9,2**40,10**18)
MODES = ("complete","deadline")
PREC = 86


def need(v,msg="certificate"):
    if not v:
        raise ValueError(msg)


def box(v):
    return v if isinstance(v,I) else I(v)


class I:
    __slots__ = ("l","u")

    def __init__(self,lo,hi=None):
        need(type(lo) in (int,str,D),"exact input")
        self.l = D(lo)
        self.u = D(hi) if hi is not None else self.l
        need(self.l.is_finite() and self.u.is_finite() and self.l<=self.u,"endpoints")

    def __neg__(self):
        return I(self.u.copy_negate(),self.l.copy_negate())

    def __add__(self,x):
        x = box(x)
        return I((self.l+x.l).next_minus(),(self.u+x.u).next_plus())

    __radd__ = __add__

    def __sub__(self,x):
        return self+(-box(x))

    def __rsub__(self,x):
        return box(x)-self

    def __mul__(self,x):
        x = box(x)
        z = [a*b for a in (self.l,self.u) for b in (x.l,x.u)]
        return I(min(z).next_minus(),max(z).next_plus())

    __rmul__ = __mul__

    def __truediv__(self,x):
        x = box(x)
        need(x.l>0,"positive divisor")
        return self*I((1/x.u).next_minus(),(1/x.l).next_plus())

    def exp(self):
        return I(self.l.exp().next_minus(),self.u.exp().next_plus())

    def ln(self):
        need(self.l>0,"ln")
        return I(self.l.ln().next_minus(),self.u.ln().next_plus())

    def sqrt(self):
        need(self.l>=0,"sqrt")
        return I(self.l.sqrt().next_minus(),self.u.sqrt().next_plus())

    def square(self):
        return self*self

    def words(self):
        return [str(self.l),str(self.u)]


def equation(x):
    return I("1.2")*x+I(".075")*((x.exp()+(-x).exp())/2).ln()


def root(v):
    # Newton only proposes a point. A is increasing with slope >= 9/8.
    u = (v.l+v.u)/D("2.4")
    for _ in range(9):
        e = u.exp()
        c = (e+1/e)/2
        delta = (D("1.2")*u+D(".075")*c.ln()-(v.l+v.u)/2)/(D("1.2")+D(".075")*(e/c-1))
        u -= delta
        if abs(delta)<D("1e-76"):
            break
    r = equation(I(u))-v
    radius = max(r.l.copy_abs(),r.u.copy_abs(),D("1e-79"))
    z = I(u)+I(radius.copy_negate(),radius)
    need(z.u-z.l<D("1e-68"),"wide root")
    return z


def locate(end,fn):
    # A strict adjacent comparison is mandatory. Retain the final neighbours.
    lo,hi = 0,end
    while lo<hi:
        mid = (lo+hi)//2
        a,b = fn(mid),fn(mid+1)
        if b.l>a.u:
            lo = mid+1
        else:
            need(a.l>b.u,"inconclusive difference")
            hi = mid
    gap = []
    for v in (lo-1,lo+1):
        if 0<=v<=end:
            gap.append((fn(lo)-fn(v)).l)
    need(all(g>0 for g in gap),"not a peak")
    return lo,fn(lo),gap


def shape(n):
    return tuple((n+3-i)//4 for i in range(4))


class Law:
    def __init__(self,k):
        need(type(k) is int and 1<=k<=10**18,"budget")
        self.k = k
        self.cost = I(".15")/k
        self.exponent = I(51)/160
        self.denominator = 1-(-self.exponent).exp()
        self.output = cache(self._output)
        self.respond = cache(self._respond)
        self.first = cache(self._first)
        self.opt,_,self.gap = locate(k,self.first)

    def _output(self,n):
        need(0<=n<=self.k,"count")
        if n==0 or n==self.k:
            return I(n//self.k)
        return (1-(-self.exponent*n/self.k).exp())/self.denominator

    def _first(self,n):
        return -(1-self.output(n)).square()-self.cost*n

    def _respond(self,x,j):
        rest = self.k-sum(x)
        chosen = min(x[j]+rest,max(x[j],self.opt))
        other = sum(self.output(i).square() for h,i in enumerate(x) if h!=j)
        current = -(1-self.output(x[j])).square()-other
        future = root(self.first(chosen)-other+self.cost*x[j])
        return current,future

    def evaluate(self,x,mode,weights=None):
        need(sum(x)<=self.k and len(x)==4 and min(x)>=0 and mode in MODES)
        weights = weights or (25,25,25,25)
        need(sum(weights)==100 and min(weights)>0)
        a,b = zip(*(self.respond(x,j) for j in range(4)),strict=True)
        def avg(row):
            return sum(v*w for v,w in zip(row,weights,strict=True))/100
        deadline = I(".35")
        ma,mb = avg(a),avg(b)
        m = deadline*ma+(1-deadline)*mb
        if mode=="complete":
            variance = deadline*avg([(v-m).square() for v in a])
            variance += (1-deadline)*avg([(v-m).square() for v in b])
        else:
            variance = deadline*(1-deadline)*(ma-mb).square()
        return root(m-self.cost*sum(x)-I(".15")*((1+2*variance).sqrt()-1))


def certify(law,mode):
    k = law.k
    @cache
    def fn(n):
        return law.evaluate(shape(n),mode)
    options,gaps = [],[]
    for r in range(min(k+1,4)):
        i,y,neighbours = locate((k-r)//4,lambda q:fn(4*q+r))
        options.append((4*i+r,y))
        gaps.extend(neighbours)
    n,top = max(options,key=lambda v:v[1].l)
    gaps.extend((top-u).l for m,u in options if m!=n)
    gaps.extend(law.gap)
    need(min(gaps)>0,"residues or response")
    x = shape(n)
    return dict(k=k,mode=mode,early=x,peak=law.opt,
                interval=top.words(),by_residue=[m for m,_ in options],
                minimum_margin=str(min(gaps)),evaluated=fn.cache_info().misses)


def irregular():
    # Only the deadline innovation, so unequal target weights preserve
    # the monotonicity condition. Include all balanced permutations.
    law = Law(12)
    def value(x):
        return law.evaluate(x,"deadline",(97,1,1,1))
    choices = {a for n in range(13) for a in permutations(shape(n))}
    other = max(value(k).u for k in choices)
    static = [(j,0,0,0) for j in range(13)]
    witness,y = max(((x,value(x)) for x in static),key=lambda t:t[1].l)
    gap = (y-I(other)).l
    need(gap>0,"no counterexample")
    return dict(balanced=len(choices),upper=str(other),example=witness,
                interval=y.words(),improvement_lower=str(gap))


def run(sizes=SIZES):
    with localcontext() as ctx:
        ctx.prec,ctx.rounding = PREC,ROUND_HALF_EVEN
        rows = []
        for k in sizes:
            law = Law(k)
            rows.extend(certify(law,m) for m in MODES)
        return dict(precision=PREC,rows=rows,asymmetric=irregular(),active=False,
                    settlement=False,assumptions="fixed analytic output and default parameters")


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
