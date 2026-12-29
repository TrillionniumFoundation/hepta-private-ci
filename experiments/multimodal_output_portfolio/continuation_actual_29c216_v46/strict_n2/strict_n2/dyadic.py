"""Fixed 192-bit outward integer intervals and complete bounded primitive traces.

Every arithmetic truncation is outward. No libm, Decimal, adaptive precision,
candidate model or finite-difference calculation is used by this module.
"""
from dataclasses import dataclass
import json
from . import profile as P
from .words import bounded

S = 1 << P.Q

def ceildiv(n, d):
    if d <= 0:
        raise ValueError('Positive integer denominator required')
    return -((-n)//d)

@dataclass(frozen=True)
class I:
    lo: int
    hi: int

    def __post_init__(self):
        if (type(self.lo) is not int or type(self.hi) is not int or self.lo > self.hi
                or max(abs(self.lo).bit_length(), abs(self.hi).bit_length()) > P.ENDPOINT_BITS):
            raise ValueError('Fixed dyadic endpoint gate')

    def saved(self):
        return [format(self.lo, 'x'), format(self.hi, 'x')]

class Trace:
    """Internal return trace, committed by the enclosing complete-call journal."""
    def __init__(self):
        self.returns = []
        self.pending = None

    def begin(self, kind, request):
        self.pending = {'kind': kind, 'request': request, 'progress': None}

    def progress(self, value):
        if self.pending is not None:
            self.pending['progress'] = value

    def emit(self, kind, value, cap):
        item = [kind, value]
        data = json.dumps(item, separators=(',', ':'), allow_nan=False).encode()
        # The complete return is appended before the size postcondition.
        self.returns.append(item)
        self.pending = None
        if len(self.returns)>1024 or len(data) > cap:
            raise ValueError('Fixed primitive return byte gate: '+kind)
        return len(self.returns)-1

    def saved(self):
        return {'layout': 'ordered [kind,complete-return] entries; signed hex endpoints / 2^192',
                'returns': self.returns, 'pending': self.pending}

class Math:
    def __init__(self):
        self.ops = 0
        self.counts = {k: 0 for k in P.EXPECTED}
        self.ln2 = None

    def bump(self, name=None, n=1):
        self.ops += 1
        if self.ops > P.MAX_OPS:
            raise RuntimeError('Fixed arithmetic-operation cap exhausted')
        if name is not None:
            self.counts[name] += n
            if self.counts[name] > P.EXPECTED[name]:
                raise RuntimeError('Predeclared primitive count exceeded: '+name)

    def q(self, n, d=1):
        self.bump()
        bounded(n, d)
        if d <= 0 or max(abs(n).bit_length(),d.bit_length())>1100:
            raise ValueError('Positive denominator required')
        return I(n*S//d, ceildiv(n*S, d))

    def word(self, w):
        return self.q(*w.ratio())

    def add(self, a, b):
        self.bump()
        return I(a.lo+b.lo, a.hi+b.hi)

    def neg(self, a):
        self.bump()
        return I(-a.hi, -a.lo)

    def sub(self, a, b):
        return self.add(a, self.neg(b))

    def mul(self, a, b):
        self.bump()
        ps = (a.lo*b.lo, a.lo*b.hi, a.hi*b.lo, a.hi*b.hi)
        bounded(*ps)
        return I(min(ps)//S, ceildiv(max(ps), S))

    def scale(self, a, n):
        self.bump()
        bounded(n)
        return I(a.lo*n, a.hi*n) if n >= 0 else I(a.hi*n, a.lo*n)

    def divide_int(self, a, n):
        self.bump()
        if type(n) is not int or n <= 0:
            raise ValueError('Positive exact integer divisor required')
        return I(a.lo//n, ceildiv(a.hi, n))

    def div(self, a, b):
        self.bump()
        if b.lo <= 0:
            raise ValueError('Interval denominator must be strictly positive')
        pairs = [(x*S, y) for x in (a.lo,a.hi) for y in (b.lo,b.hi)]
        for n,d in pairs:
            bounded(n,d)
        return I(min(n//d for n,d in pairs), max(ceildiv(n,d) for n,d in pairs))

    def total(self, values):
        result = I(0,0)
        for x in values:
            result = self.add(result,x)
        return result

    def meet(self, value, lo, hi, reason, trace):
        """Only use a separately proved exact-real domain, saving pre-meet."""
        clipped = I(max(value.lo,lo*S),min(value.hi,hi*S))
        trace.emit('proved-domain-intersection',
                   [reason,value.saved(),[lo,hi],clipped.saved()],384)
        return clipped

    def _exp_point(self, x, trace):
        self.bump('exp_points')
        trace.begin('exp-point',format(x,'x'))
        if type(x) is not int or not -64*S <= x <= 64*S:
            raise ValueError('Fixed exp domain [-64,64]')
        t = I(abs(x)//64,ceildiv(abs(x),64))
        term = I(S,S)
        partial = term
        for j in range(1,P.EXP_TERMS+1):
            term = self.divide_int(self.mul(term,t),j)
            partial = self.add(partial,term)
            trace.progress([j,partial.saved(),term.saved()])
        nxt = self.divide_int(self.mul(term,t),P.EXP_TERMS+1)
        # At t <= 1 all subsequent ratios are <= 1/130.
        tail = ceildiv(nxt.hi*(P.EXP_TERMS+2),P.EXP_TERMS+1)
        value = I(partial.lo,partial.hi+tail)
        base = value
        squares = []
        for _ in range(P.EXP_SQUARINGS):
            value = self.mul(value,value)
            squares.append(value.saved())
        if x < 0:
            value = self.div(I(S,S),value)
        result = [format(x,'x'),t.saved(),partial.saved(),term.saved(),nxt.saved(),
                  format(tail,'x'),base.saved(),squares,value.saved()]
        ref = trace.emit('exp-point',result,2304)
        return value,ref

    def exp(self, x, trace):
        self.bump('exp_intervals')
        a,ar = self._exp_point(x.lo,trace)
        b,br = self._exp_point(x.hi,trace)
        out = I(a.lo,b.hi)
        trace.emit('exp-interval',[x.saved(),[ar,br],out.saved()],384)
        return out

    def _atanh_series(self, t, trace, label):
        if t.lo < 0 or t.hi > S//2:
            raise ValueError('Fixed log-series t domain [0,1/2]')
        square = self.mul(t,t)
        power = t
        partial = I(0,0)
        for j in range(P.LOG_TERMS):
            partial = self.add(partial,self.divide_int(power,2*j+1))
            power = self.mul(power,square)
            trace.progress([label,j+1,partial.saved(),power.saved()])
        partial = self.scale(partial,2)
        den = (2*P.LOG_TERMS+1)*(S*S-t.hi*t.hi)
        tail = ceildiv(2*power.hi*S*S,den)
        out = I(partial.lo,partial.hi+tail)
        return out,[t.saved(),square.saved(),partial.saved(),power.saved(),format(tail,'x')]

    def initialize_ln2(self, trace):
        if self.ln2 is not None:
            raise RuntimeError('ln2 is initialized exactly once')
        self.bump('ln2_series')
        trace.begin('ln2-series',{'terms':P.LOG_TERMS,'t':[1,3]})
        out,details = self._atanh_series(self.q(1,3),trace,'ln2')
        trace.emit('ln2-series',[details,out.saved()],1024)
        self.ln2 = out
        return out

    def _log_point(self, x, trace):
        self.bump('log_points')
        trace.begin('log-point',format(x,'x'))
        if self.ln2 is None or not (1 << 64) <= x <= (1 << 320):
            raise ValueError('Initialized ln2 and fixed log domain [2^-128,2^128] required')
        k = x.bit_length()-1-P.Q
        mantissa = I(x//(1<<k),ceildiv(x,1<<k)) if k>=0 else I(x<<-k,x<<-k)
        t = self.div(self.sub(mantissa,I(S,S)),self.add(mantissa,I(S,S)))
        logm,details = self._atanh_series(t,trace,'logm')
        out = self.add(logm,self.scale(self.ln2,k))
        ref = trace.emit('log-point',[format(x,'x'),k,mantissa.saved(),details,out.saved()],1024)
        return out,ref

    def log(self, x, trace):
        self.bump('log_intervals')
        a,ar = self._log_point(x.lo,trace)
        b,br = self._log_point(x.hi,trace)
        out = I(a.lo,b.hi)
        trace.emit('log-interval',[x.saved(),[ar,br],out.saved()],384)
        return out

    def inverse(self, rhs, a, kappa, trace):
        self.bump('cubic_intervals')
        trace.begin('cubic-interval',[rhs.saved(),a.saved(),kappa.saved()])
        if (not 0<=rhs.lo<=rhs.hi<=S or a.lo!=a.hi or kappa.lo!=kappa.hi
                or a.lo<S or kappa.lo<0):
            raise ValueError('Fixed monotone cubic coefficient/input domain')
        results=[]
        def polynomial_difference(y, target):
            result=a.lo*y*S*S+kappa.lo*y*y*y-target*S*S*S
            bounded(result)
            return result
        for target in (rhs.lo,rhs.hi):
            lo,hi=0,S
            decisions=[]
            for j in range(P.ROOT_STEPS):
                self.bump('cubic_endpoint_steps')
                mid=(lo+hi)//2
                lower=polynomial_difference(mid,target)<=0
                decisions.append('1' if lower else '0')
                if lower:
                    lo=mid
                else:
                    hi=mid
                trace.progress([len(results),j+1,format(lo,'x'),format(hi,'x'),''.join(decisions)])
            fl,fh=polynomial_difference(lo,target),polynomial_difference(hi,target)
            detail=[format(target,'x'),format(lo,'x'),format(hi,'x'),
                    format(fl,'x'),format(fh,'x'),''.join(decisions)]
            results.append(detail)
            trace.progress(['complete_endpoint_returns',results])
            if not fl<=0<=fh or hi-lo>1:
                raise ArithmeticError('Exact final cubic bracket invariant')
        out=I(int(results[0][1],16),int(results[1][2],16))
        trace.emit('cubic-interval',[rhs.saved(),a.saved(),kappa.saved(),results,out.saved()],2560)
        return out
