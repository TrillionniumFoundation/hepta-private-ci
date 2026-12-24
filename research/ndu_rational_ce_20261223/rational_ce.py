"""Integer outward bounds for finite kappa=1 actual CE.

Declared profile: exact Fraction probabilities sum to one, rewards in [-1,1].
No floating exp/log, model, media decoder, RNG, optimizer or provider calls.
"""
from dataclasses import dataclass
from fractions import Fraction as Q
import struct

SCALE_BITS=128
SCALE=1 << SCALE_BITS
EXP_LAST=96
LOG_TERMS=256
WIDTH_LIMIT=Q(1,10**30)

def need(ok,message):
    if not ok:
        raise ValueError(message)

def up(n,d):
    need(type(n) is int and type(d) is int and n>=0 and d>0,
         "Nonnegative exact integer quotient")
    return (n+d-1)//d

@dataclass(frozen=True)
class Interval:
    lo: Q
    hi: Q
    def __post_init__(self):
        need(type(self.lo) is Q and type(self.hi) is Q and self.lo<=self.hi,
             "Ordered exact rational endpoints")
    @property
    def width(self):
        return self.hi-self.lo

def exp_unit_bounds(x):
    """Enclose exp(x), 0 <= x <= 2, by positive Taylor terms and full tail."""
    need(type(x) is Q and 0<=x<=2,"Exact shifted reward in [0,2]")
    a,b=x.numerator,x.denominator
    lower=upper=SCALE
    sum_lower=sum_upper=SCALE
    for k in range(1,EXP_LAST+1):
        denominator=b*k
        lower=(lower*a)//denominator
        upper=up(upper*a,denominator)
        sum_lower+=lower
        sum_upper+=upper
    # This extra term is not in either finite sum.
    next_upper=up(upper*a,b*(EXP_LAST+1))
    tail_upper=up(next_upper*(EXP_LAST+2),EXP_LAST)
    result=Interval(Q(sum_lower,SCALE),Q(sum_upper+tail_upper,SCALE))
    need(1<=result.lo<=result.hi<=8,"Admitted moment endpoint range, never clipped")
    return result

def log_moment_bounds(z):
    """Enclose log(z), 1 <= z <= 8, with positive atanh series and full tail."""
    need(type(z) is Q and 1<=z<=8,"Exact moment endpoint in [1,8]")
    t=(z-1)/(z+1)
    a,b=t.numerator,t.denominator
    need(0<=9*a<=7*b,"Exact atanh argument in [0,7/9]")
    a2,b2=a*a,b*b
    power_lo=(SCALE*a)//b
    power_hi=up(SCALE*a,b)
    sum_lo=sum_hi=0
    for k in range(LOG_TERMS):
        denominator=2*k+1
        sum_lo+=power_lo//denominator
        sum_hi+=up(power_hi,denominator)
        # After the final term these are bounds for t**(2K+1).
        power_lo=(power_lo*a2)//b2
        power_hi=up(power_hi*a2,b2)
    tail_hi=up(2*power_hi*b2,(2*LOG_TERMS+1)*(b2-a2))
    return Interval(Q(2*sum_lo,SCALE),Q(2*sum_hi+tail_hi,SCALE))

def moment_bounds(probabilities,rewards):
    need(type(probabilities) is tuple and type(rewards) is tuple
         and 1<=len(probabilities)==len(rewards)<=4096,"Bounded finite exact law")
    need(all(type(p) is Q and p>=0 for p in probabilities)
         and sum(probabilities,Q(0))==1,"Exact normalized nonnegative probabilities")
    need(all(type(r) is Q and -1<=r<=1 for r in rewards),"Exact rewards in [-1,1]")
    low=high=Q(0)
    for p,r in zip(probabilities,rewards):
        e=exp_unit_bounds(1-r)
        low+=p*e.lo
        high+=p*e.hi
    return Interval(low,high)

def ce_from_moment(moment):
    need(type(moment) is Interval and 1<=moment.lo<=moment.hi<=8,
         "Shifted exact moment interval")
    low_log=log_moment_bounds(moment.lo)
    high_log=log_moment_bounds(moment.hi)
    value=Interval(1-high_log.hi,1-low_log.lo)
    need(value.width<=WIDTH_LIMIT,"Fixed absolute real-CE enclosure width")
    return value

def ce_bounds(probabilities,rewards):
    moment=moment_bounds(probabilities,rewards)
    return ce_from_moment(moment),moment

def uniform_mean(intervals):
    need(type(intervals) is tuple and 1<=len(intervals)<=4096
         and all(type(v) is Interval for v in intervals),"Finite exact interval mean")
    n=len(intervals)
    return Interval(sum((v.lo for v in intervals),Q(0))/n,
                    sum((v.hi for v in intervals),Q(0))/n)

def subtract(after,before):
    need(type(after) is Interval and type(before) is Interval,"Two exact intervals")
    return Interval(after.lo-before.hi,after.hi-before.lo)

def exact_pair(q):
    need(type(q) is Q,"Exact rational output")
    return [str(q.numerator),str(q.denominator)]

def decimal_out(q,upper=False,places=40):
    """Fixed decimal with mathematical outward direction, including negatives."""
    need(type(q) is Q and type(places) is int and 0<=places<=80,"Decimal display profile")
    scale=10**places
    a=q.numerator*scale
    n=-((-a)//q.denominator) if upper else a//q.denominator
    digits=str(abs(n)).rjust(places+1,"0")
    if places:
        digits=digits[:-places]+"."+digits[-places:]
    return ("-" if n<0 else "")+digits

def report(interval):
    need(type(interval) is Interval,"Exact interval report")
    return {"lower":exact_pair(interval.lo),"upper":exact_pair(interval.hi),
            "lower_decimal_outward":decimal_out(interval.lo),
            "upper_decimal_outward":decimal_out(interval.hi,True),
            "width":exact_pair(interval.width),
            "width_upper_decimal":decimal_out(interval.width,True),
            "strictly_positive":interval.lo>0,"strictly_negative":interval.hi<0,
            "contains_zero":interval.lo<=0<=interval.hi}

def recorded_f64_error(hex_le,value):
    need(type(hex_le) is str and len(hex_le)==16
         and all(c in "0123456789abcdef" for c in hex_le),"One exact original F64 word")
    raw=bytes.fromhex(hex_le)
    bits=int.from_bytes(raw,"little")
    need(((bits>>52)&2047)!=2047,"Finite recorded F64")
    observed=Q.from_float(struct.unpack("<d",raw)[0])
    error=Interval(observed-value.hi,observed-value.lo)
    return {"recorded_word_le":hex_le,"recorded_exact":exact_pair(observed),
            "observed_word_minus_real_CE":report(error),
            "absolute_error_upper":exact_pair(max(abs(error.lo),abs(error.hi))),
            "scope":"Error bound for this saved word and exact finite law, not a general libm guarantee"}
