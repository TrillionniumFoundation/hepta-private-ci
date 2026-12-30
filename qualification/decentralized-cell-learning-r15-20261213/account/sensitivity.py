"""Conditional distribution and measurement limits; no new task dispatch."""
from fractions import Fraction as F
from itertools import permutations,product
from math import comb, factorial, prod

from ledger import BETS, ALPHA


def expected(n,cut):
    """Uniform source and destination order, IID break between neighbors with given rate."""
    keep=1-cut
    def tail(h):
        return F(n-h,n)*keep**h
    total=F(0)
    for h in range(n):
        mass=tail(h)-tail(h+1)
        fixed=F(factorial(n-h-1),factorial(n))
        total+=mass*(1+F(h,h+1)-(1+int(h>0))*fixed)
    return 2*n*total


def verify_counts():
    # Fix source permutation 0..n-1 by symmetry. Enumerate break masks and target permutations.
    checked=0
    for n in range(1,7):
        mass=[0]*n
        for split in product([0,1],repeat=n-1):
            lower=[]
            for i in range(n):
                lower.append([] if i==0 or split[i-1] else lower[-1]+[i-1])
            for target in permutations(range(n)):
                calls=0
                for x in range(n):
                    target_lower=list(target[:target.index(x)])
                    calls+=2*int(target_lower!=lower[x])*(1+int(bool(set(target_lower)&set(lower[x]))))
                assert calls<=4*n-4
                mass[sum(split)]+=calls
                checked+=1
        for cut in (F(0),F(1,4),F(1,2),F(3,4),F(1)):
            average=sum(k*cut**j*(1-cut)**(n-1-j) for j,k in enumerate(mass))/factorial(n)
            assert average==expected(n,cut)
    return checked


def summarize(samples):
    def total(k):
        return sum(s[k] for s in samples)
    positive=sum(s['g']>0 for s in samples)
    gain=total('g')
    return dict(count=len(samples),expanded=total('expanded'),parent_calls=total('parent_calls'),
                candidate_calls=total('candidate_calls'),failures=total('loss'),positive=positive,
                gain=str(gain/len(samples)),contribution_to_mean=str(gain/256),
                parent_fee_max=str(max(s['p_cost'] for s in samples)),
                candidate_fee_max=str(max(s['c_cost'] for s in samples)))


def breakdown(data):
    def report(fn):
        keys=sorted(set(map(fn,data)))
        out={k:summarize([s for s in data if fn(s)==k]) for k in keys}
        assert sum(F(s['contribution_to_mean']) for s in out.values())==sum(s['g'] for s in data)/256
        return out
    return dict(all=summarize(data),stratum=report(lambda s:s['lo']),objects=report(lambda s:s['n']),
                initial_towers=report(lambda s:s['stacks']),quarters=report(lambda s:s['i']//32+1),
                shortest_length=report(lambda s:s['candidate_calls']//16*16))


def last_true(test,max_units=1_000_000):
    """Monotone decreasing predicate on a millionth grid, returns last true, first false."""
    low,high=0,max_units
    assert test(F(0)) and not test(F(high,1_000_000))
    while low+1<high:
        m=(low+high)//2
        if test(F(m,1_000_000)):
            low=m
        else:
            high=m
    return [low,high]


def robust(short,long,controls=False):
    """Lower and upper envelopes for ALL pairings, including arbitrary reordering."""
    a,b=sorted(short),sorted(long)
    assert all(y>x for x,y in zip(short,long,strict=True))
    # Mean monotonicity is not enough for rearranged coordinates. Check endpoints separately.
    def span(weight,h):
        def values(ordered):
            return [((1-weight)*x+weight*y-h)/(F(5,4)+h)
                    for x,y in zip(a,ordered,strict=True)]
        together,apart=values(b),values(reversed(b))
        def fixed(scores):
            return sum(prod(1+bet*x for x in scores) for bet in BETS)
        top=max(F(0),max(together))/2
        # This uses the predictable stake being at most half the largest positive score.
        upper=(1+top*sum(max(F(0),z) for z in together)/len(a))**len(a)
        return fixed(together)/8,(fixed(apart)+upper)/8
    if controls:
        return span
    # Bounds are non-increasing in h. For weight, see derivative witness below.
    # For any permutation pi, each derivative sum for a fixed bet is positive:
    # min positive and max negative contributions bounded by denominators 1/2 and 3/2.
    total_delta=sum(b)-sum(a)
    worst_negative=sum(max(0,x-y) for x,y in zip(a,reversed(b),strict=True))
    assert total_delta>2*worst_negative and min(y-x for x,y in zip(a,b,strict=True))>0
    by_fee=[last_true(lambda h:span(F(1,2),h)[index]>=120) for index in (0,1)]
    by_fraction=[last_true(lambda w:span(w,F(0))[index]<120) for index in (0,1)]
    low,high=span(F(1,2),F(0))
    return dict(ordinary_pairing_enclosure=list(map(float,(low,high))),
                fraction_transition_millionths=by_fraction,
                extra_cost_transition_millionths=by_fee,
                smallest_slope_same=str(min(y-x for x,y in zip(a,b,strict=True))),
                sum_slope=str(total_delta),max_total_negative_slope=str(worst_negative),
                net_break_even_long_share=str(-sum(a)/total_delta),
                stratum_weights=[dict(long_share=str(f),gain=str(((1-f)*sum(a)+f*sum(b))/128),
                                     envelope=list(map(float,span(f,F(0)))))
                                 for f in [F(0),F(1,10),F(1,4),F(1,2),F(1)]])


def costs(data):
    # Lower bound by the first component alone. Full failure in both arms not assumed.
    def lower(cap,hits,changed=0):
        good=1+(F(1,2)-cap)/(2*(1+cap))
        easy=1-cap/(2*(1+cap))
        return good**(hits-changed)*easy**(128-hits)*F(1,2)**changed/8
    cap=F(1,4)
    threshold=next(n for n in range(129) if lower(cap,n)>=120)
    tolerated=max(k for k in range(125) if lower(cap,124,k)>=120)
    all_rows={k:max(s[k] for s in data) for k in ('p_cost','c_cost')}
    pairs={k:max((a[k]+b[k])/2 for a,b in zip(data[::2],data[1::2]))
           for k in ('p_cost','c_cost')}
    return dict(worst_fee_component_only=float(lower(cap,124)),sufficient_hits=threshold,
                arbitrary_replacement_pairs=tolerated,
                largest_certified_cap_millionths=last_true(lambda t:lower(t,124)>=120),
                raw_max={k:str(v) for k,v in all_rows.items()},pair_max={k:str(v) for k,v in pairs.items()},
                candidate_uniform_headroom_raw=str(cap-all_rows['c_cost']),
                candidate_uniform_headroom_paired=str(cap-pairs['c_cost']))


def shift_cut(cut,old_min):
    def law(n,k,p):
        return F(comb(n-1,k),9)*p**k*(1-p)**(n-1-k)
    entries=[(law(n,k,F(1,4)),law(n,k,cut)) for n in range(14,23) for k in range(n)]
    assert sum(u for u,v in entries)==sum(v for u,v in entries)==1
    distance=sum(abs(u-v) for u,v in entries)/2
    remaining=old_min
    lower=F(0)
    for u,v in sorted(entries,key=lambda pair:pair[1]/pair[0]):
        share=min(u,remaining)
        lower+=share*v/u
        remaining-=share
    assert remaining==0 and lower>=max(0,old_min-distance)
    return dict(cut=str(cut),tv=float(distance),probability_floor=float(lower),
                equal_mix_gain_floor=float(-F(1,8)+lower*F(555,1024)))


def transport(values):
    # Hypothetical binomial design for capacity-exhaustion failures in long cases.
    def tail(p):
        return sum(comb(128,k)*p**k*(1-p)**(128-k) for k in range(124,129))
    bracket=last_true(lambda p:tail(p)<ALPHA)
    rate=F(bracket[0],1_000_000)
    effect=F(9,8)-F(84,2048)
    table=[]
    for delta in [F(0),F(1,10),F(1,4),F(1,2)]:
        lower=max(F(0),rate-delta)
        table.append(dict(tv=str(delta),lower_at_equal_mix=float(-F(1,8)+lower*effect/2),
                          long_fraction_needed=float(F(1,8)/(lower*effect))))
    prob=F(1,8)/(max(values)+F(1,8))
    assert prob>ALPHA and all(prob*v-(1-prob)/8<=0 for v in values)
    return dict(binomial_lower_millionths=bracket,other_laws=table,
                changed_cut=[shift_cut(cut,rate) for cut in
                             (F(0),F(1,8),F(1,4),F(3,8),F(1,2),F(3,4),F(1))],
                shared_latent_path_mass=str(prob),shared_latent_path_mean_zero_or_lower=True)


def report(rows):
    short=[s['g'] for s in rows[::2]]
    long=[s['g'] for s in rows[1::2]]
    assert len(short)==len(long)==128
    assert min(long)>0 and sum(v>0 for v in short)==5
    return dict(breakdown=breakdown(rows),pairing=robust(short,long),costs=costs(rows),
                shift=transport([(a+b)/2 for a,b in zip(short,long)]),
                expected_calls={str(cut):[str(sum(expected(n,cut) for n in values)/len(values))
                                         for values in (range(5,9),range(14,23))]
                                for cut in [F(0),F(1,4),F(1,2),F(3,4),F(1)]})
