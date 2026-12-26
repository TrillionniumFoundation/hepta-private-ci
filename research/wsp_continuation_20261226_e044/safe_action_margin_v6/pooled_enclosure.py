"""Outward dyadic aggregation of exact conditional finite PMFs.

Input atoms remain exact rationals. Aggregate probability arithmetic uses
fixed 128-bit outward bounds, not renormalized probability distributions.
Enclosures concern a fixed empirical mixture, not a population interval.
"""
from fractions import Fraction as F

BITS=128
TAIL=F(1,20)
RISK=F(1,4)
COST=F(1,100)


def dyadic(value,bits=BITS):
    value=F(value);scale=1<<bits
    numerator=value.numerator*scale;denominator=value.denominator
    lo=numerator//denominator;hi=-((-numerator)//denominator)
    return F(lo,scale),F(hi,scale)


def interval(lo,hi):
    assert lo<=hi
    return {'lo':lo,'hi':hi}


def difference(left,right,identical=False):
    if identical:return interval(F(0),F(0))
    return interval(left['lo']-right['hi'],left['hi']-right['lo'])


def aggregate(distributions,bits=BITS):
    count=len(distributions);assert count>0 and count&(count-1)==0
    weight=F(1,count);atoms={};calls_lo=calls_hi=F(0);positive_atoms=0
    for row in distributions:
        assert sum(row['payoff'].values(),F(0))==1
        assert all(p>=0 for p in row['payoff'].values())
        lo,hi=dyadic(row['calls'],bits);calls_lo+=weight*lo;calls_hi+=weight*hi
        for reward,probability in row['payoff'].items():
            assert isinstance(reward,F) and -3<=reward<=1
            if not probability:continue
            positive_atoms+=1
            lo,hi=dyadic(probability,bits)
            old_lo,old_hi=atoms.get(reward,(F(0),F(0)))
            atoms[reward]=(old_lo+weight*lo,old_hi+weight*hi)
    assert sum((v[0] for v in atoms.values()),F(0))<=1<=sum((v[1] for v in atoms.values()),F(0))
    mean_lo=sum((reward*(lo if reward>=0 else hi) for reward,(lo,hi) in atoms.items()),F(0))
    mean_hi=sum((reward*(hi if reward>=0 else lo) for reward,(lo,hi) in atoms.items()),F(0))
    losses=sorted((-r,lo,hi) for r,(lo,hi) in atoms.items())
    tail_lo=sum((lo for _,lo,_ in losses),F(0));tail_hi=sum((hi for _,_,hi in losses),F(0))
    moment_lo=sum((loss*lo for loss,lo,_ in losses),F(0))
    moment_hi=sum((loss*hi for loss,_,hi in losses),F(0))
    minimum_lo=minimum_hi=None;eta_upper=None
    for eta,lo,hi in losses:
        # Every remaining loss is >=eta, so all hinge coefficients are
        # nonnegative even when the weighted loss moments themselves are not.
        lower=eta+(moment_lo-eta*tail_lo)/TAIL
        upper=eta+(moment_hi-eta*tail_hi)/TAIL
        assert lower<=upper
        if minimum_lo is None or lower<minimum_lo:minimum_lo=lower
        if minimum_hi is None or upper<minimum_hi:
            minimum_hi=upper;eta_upper=eta
        tail_lo-=lo;tail_hi-=hi;moment_lo-=eta*lo;moment_hi-=eta*hi
    assert tail_lo==tail_hi==moment_lo==moment_hi==0
    assert minimum_lo<=minimum_hi
    average_atoms=F(positive_atoms,count);unit=F(1,1<<bits)
    bounds={'probability_mass_width':average_atoms*unit,'mean_width':3*average_atoms*unit,
        'cvar_width':80*average_atoms*unit,'calls_width':unit,
        'J_width':(23*average_atoms+COST)*unit}
    assert mean_hi-mean_lo<=bounds['mean_width']
    assert minimum_hi-minimum_lo<=bounds['cvar_width']
    assert calls_hi-calls_lo<=bounds['calls_width']
    return {'mean':interval(mean_lo,mean_hi),'cvar':interval(minimum_lo,minimum_hi),
        'calls':interval(calls_lo,calls_hi),
        'J':interval(mean_lo-RISK*minimum_hi-COST*calls_hi,mean_hi-RISK*minimum_lo-COST*calls_lo),
        'eta':eta_upper,'eta_rule':'lowest finite loss atom attaining minimum upper H; not asserted exact optimizer',
        'baseline_J_eta_gap_upper':RISK*(minimum_hi-minimum_lo),
        'worlds':count,'loss_atoms':len(losses),'probability_bits':bits,'rounding_error_bounds':bounds,
        'scope':'fixed empirical mixed PMF numerical enclosure, not a population interval'}


def average_bounds(values,bits=BITS):
    assert values
    lower=upper=F(0)
    for value in values:
        lo,hi=dyadic(value,bits);lower+=lo;upper+=hi
    return interval(lower/len(values),upper/len(values))
