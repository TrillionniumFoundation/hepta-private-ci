"""Direct integer fallback head for a two-attempt Bernoulli example.

This module evaluates counterfactual contracts, not production actions. Inputs
q, r are fixed Q24 marginal probabilities, j=P(A and B) in the same units.
Utility gives one unit per completed task, eta=1, and fee ticks cost 1/16.
"""
from collections import Counter
from decimal import Decimal, localcontext
from functools import lru_cache
from fractions import Fraction
import math

Q = 1 << 24


@lru_cache(None)
def threshold(tick, precision):
    # The same direct assignment can be regenerated without any outcome samples.
    if tick == 0:
        return (0,0)
    if tick == 16:
        return (Q,Q)
    with localcontext() as ctx:
        ctx.prec = precision
        v = Q*(1-(-Decimal(tick)/16).exp())/(1-Decimal(-1).exp())
        return int(v), int(v)+1


def rational_bounds(tick):
    """Exact enclosure for the 17 thresholds by alternating Taylor sums on [0,1]."""
    def one_minus_exponential(t):
        u=Fraction(t,16)
        term=Fraction(1)
        partial=Fraction(0)
        for i in range(1,32):
            term *= -u/i
            partial -= term
            if i==30:
                lower=partial
        return lower,partial
    if tick in (0,16):
        return (tick*Q//16,)*2
    lo,hi=one_minus_exponential(tick)
    den_lo,den_hi=one_minus_exponential(16)
    a=(lo*Q)//den_hi
    b=math.ceil(hi*Q/den_lo)
    assert b-a==1
    return a,b


def weights():
    signed = []
    for t in range(17):
        a,b = rational_bounds(t)
        assert (a,b)==threshold(t,60)==threshold(t,100)
        # score = Q*(r-j) - limit*(Q-q) with input [q,r,j,Q].
        signed.append([[b,Q,-Q,-b], [a,Q,-Q,-a]])
    return signed


def support(q,r):
    if not all(type(x) is int and 0<=x<=Q for x in (q,r)):
        raise ValueError('marginals outside declared Q24 support')
    return max(0,q+r-Q), min(q,r)


def classify(q,r,lo,hi,first,fee,budget,reserve,allowed,table):
    low,high = support(q,r)
    if not all(type(x) is int for x in (lo,hi,first,fee,budget,reserve)) or type(allowed) is not bool:
        raise ValueError('integer contract')
    if not (low<=lo<=hi<=high and 0<=first<=16 and 0<=fee<=16 and 0<=reserve<=budget):
        raise ValueError('infeasible law or cost')
    if not allowed or first+fee+reserve>budget:
        return 'ineligible'
    if q == Q:
        return 'unreachable'
    def dot(w,j):
        return sum(x*y for x,y in zip(w,(q,r,j,Q),strict=True))
    pessimistic,optimistic = table[fee]
    if dot(pessimistic,hi)>0:
        return 'retry'
    if dot(optimistic,lo)<=0:
        return 'stop'
    return 'defer'


def gain(q,r,j,fee):
    # Conditional CE increment upon A having failed. Do not double-charge the sunk first fee.
    p = (r-j)/(Q-q)
    return -math.log1p(p*math.expm1(-1))-fee/16


@lru_cache(None)
def outcomes(tick):
    with localcontext() as ctx:
        ctx.prec = 90
        f = Decimal(tick)/16
        return (f-1).exp(), f.exp()


def sign_from_outcomes(numerator,denominator,tick):
    # Independent high-precision exponential moment over success and failure payoffs.
    with localcontext() as ctx:
        ctx.prec = 90
        yes,no = outcomes(tick)
        moment = numerator*yes+(denominator-numerator)*no
        return 1 if moment < denominator else 0 if moment == denominator else -1


def qualification(table):
    seen = Counter()
    # All joint distributions on the 1/16 grid, every second fee.
    step=Q//16
    for q in range(0,Q+1,step):
        for r in range(0,Q+1,step):
            lo,hi=support(q,r)
            for j in range(lo,hi+1,step):
                for t in range(17):
                    outcome=classify(q,r,j,j,0,t,17,1,True,table)
                    seen[outcome]+=1
                    if q==Q:
                        assert outcome=='unreachable'
                        continue
                    sign=sign_from_outcomes(r-j,Q-q,t)
                    if outcome!='defer':
                        assert (outcome=='retry') == (sign>0)
    edge = Counter()
    for tick in range(17):
        for denominator in (1,17,Q//3,Q//2,Q-1,Q):
            q=Q-denominator
            loc=threshold(tick,100)[0]*denominator//Q
            for m in range(max(0,loc-2),min(denominator,loc+3)+1):
                # The disjoint success events imply j=0.
                result=classify(q,m,0,0,0,tick,17,1,True,table)
                sign=sign_from_outcomes(m,denominator,tick)
                assert result=='defer' or (result=='retry')==(sign>0)
                edge[result]+=1
    assert classify(Q//2,Q//2,0,0,8,8,16,1,True,table)=='ineligible'
    assert classify(Q//2,Q//2,0,0,0,1,16,1,False,table)=='ineligible'
    for q,r,lo,hi in ((Q,Q,0,1),(0,0,0,1),(1,1,1,0),(-1,0,0,0),(True,Q,0,0)):
        try:
            classify(q,r,lo,hi,0,0,16,1,True,table)
        except ValueError:
            continue
        raise AssertionError('invalid law accepted')
    return dict(grid_counts=dict(seen), grid_cases=sum(seen.values()), border_counts=dict(edge),
                border_cases=sum(edge.values()), invalid_rejections=5, ineligible_checks=2)


def panel(records,table):
    counts = Counter()
    chosen = Counter()
    witnesses = []
    inner_flips = Counter()
    for event,row in enumerate(records):
        probability = row[8:12]
        assert all(0<=x<=Q for x in probability)
        fees = [t*16//Q for t in row[28:32]]
        permit = row[32:36]
        for i in range(4):
            for k in range(4):
                if not (i!=k and permit[i] and permit[k]):
                    continue
                q,r=probability[i],probability[k]
                lo,hi=support(q,r)
                label = classify(q,r,lo,hi,fees[i],fees[k],16,1,True,table)
                counts[label]+=1
                if i+1==row[-1]:
                    chosen[label]+=1
                if label!='defer' or hi-lo<=2:
                    continue
                # Also check the extremal fully supported Q24 tables without a chosen separation.
                if gain(q,r,lo+1,fees[k])>0>gain(q,r,hi-1,fees[k]):
                    inner_flips['all'] += 1
                    inner_flips['recorded_first'] += int(i+1==row[-1])
                # Strictly positive joint masses, each endpoint moved inside by 1/8 of the width.
                a=lo+max(1,(hi-lo)//8)
                b=hi-max(1,(hi-lo)//8)
                robust = classify(q,r,a,b,fees[i],fees[k],16,1,True,table)
                if robust!='defer':
                    continue
                positive = gain(q,r,a,fees[k])
                negative = gain(q,r,b,fees[k])
                if not (negative<0<positive):
                    continue
                assert classify(q,r,a,a,fees[i],fees[k],16,1,True,table)=='retry'
                assert classify(q,r,b,b,fees[i],fees[k],16,1,True,table)=='stop'
                assert sign_from_outcomes(r-a,Q-q,fees[k])>0>sign_from_outcomes(r-b,Q-q,fees[k])
                witnesses.append(dict(event=event, first_lane=i+1, second_lane=k+1,
                     same_first_as_recorded=i+1==row[-1], first_fee=fees[i], second_fee=fees[k],
                     marginal_first_Q24=q, marginal_second_Q24=r, positive_both_Q24=a, negative_both_Q24=b,
                     ce_retry_gain_high=round(positive,10), ce_retry_gain_low=round(negative,10)))
    assert witnesses
    specific=[x for x in witnesses if x['same_first_as_recorded']]
    return dict(ordered_permitted_pairs=sum(counts.values()), full_support_bounds=dict(counts),
                strictly_positive_near_extremes=dict(inner_flips),
                conditioned_on_recorded_positive_choice=dict(chosen), strict_opposite_examples=len(witnesses),
                opposite_after_recorded_choice=len(specific), first_example=specific[0])


def four_way_counterexample():
    """A separate positive-support stress case, unrelated to the archived event labels."""
    weights=[[3 if x.bit_count()%2==p else 1 for x in range(16)] for p in (0,1)]
    assert all(sum(w)==32 and min(w)>0 for w in weights)
    marginal_cells=0
    for mask in range(1,15):
        for observed in range(16):
            if observed & ~mask:
                continue
            amounts=[sum(v for x,v in enumerate(w) if x & mask == observed) for w in weights]
            assert amounts[0]==amounts[1]==32//(2**mask.bit_count())
            marginal_cells+=1
    completed=[32-w[0] for w in weights]
    signs=[sign_from_outcomes(x,32,14) for x in completed]
    ce=[round(-math.log1p((x/32)*math.expm1(-1))-.875,12) for x in completed]
    assert signs==[-1,1] and ce[0]<0<ce[1]
    return dict(positive_outcomes=16, identical_proper_marginal_cells=marginal_cells,
                success_numerators=completed,denominator=32,fee_ticks=14,certainty_equivalents=ce)
