"""Leaky first-passage control. Python 3.11+, standard library only.

Only proposals for the smooth-fit root use binary floating point. Cost and
root bounds use integer inequalities with outward rounding. Run without -O.
"""
from functools import cache
from itertools import product
from math import erf, exp, floor, pi, sqrt
import json

if not __debug__:
    raise SystemExit("assertions required")

S = 1000 << 44                 # cost units
D = 1 << 46                    # positive distance units
H = 1 << 128                   # auxiliary Taylor bounds
N = 48
R = 1 << 36
M = 2*S                        # exponential cost of a missed deadline
P = (22, 19, 21, 18)           # per-head pass probabilities, scale 32
ALL = tuple(range(1, 16))
K = (0, 1, 2, 3)
CE = (1, 2, 4, 8)
STATS = dict(verified_roots=0, max_bracket_ticks=0)


def ceil_div(a, b):
    return -((-a)//b)


def taylor(z, which):
    """Return [lo,hi] *in H units* for J(z), integral U(z) or exp(z²/2)."""
    assert type(z) is int and 0 <= z <= 3*D and which in ('J','U','exp')
    t = z*z*(H//(2*D*D))
    assert t*2*D*D == z*z*H
    lo = hi = tl = th = H
    for n in range(1, N+1):
        tl = tl*t//(H*n)
        th = ceil_div(th*t, H*n)
        den = 2*n-1 if which == 'J' else (2*n+1 if which == 'U' else 1)
        neg = which != 'exp' and (n % 2 == (0 if which == 'J' else 1))
        if neg:
            lo -= ceil_div(th, den)
            hi -= tl//den
        else:
            lo += tl//den
            hi += ceil_div(th, den)
    # The tail of the absolute exponential series is at most twice its next term.
    assert 2*t <= H*(N+2)
    rem = 2*ceil_div(th*t,H*(N+1))
    if which == 'U':
        return (lo-rem)*z//D, ceil_div((hi+rem)*z,D)
    return lo-rem, hi+rem


@cache
def j(z):
    return taylor(z, 'J')


@cache
def props(d):
    return taylor(d,'U'), taylor(d,'exp')


def guess(q, d):
    """Floating-point proposal, independently enclosed before any use."""
    a,b = d/D, 3.0
    for _ in range(52):
        z = (a+b)/2
        if exp(-z*z/2)+sqrt(pi/2)*z*erf(z/sqrt(2)) < q:
            a = z
        else:
            b = z
    return floor((a+b)/2*D)


def profile(z,d):
    """Bounds on F(d,z) for z at or above the current distance d."""
    assert d <= z <= 3*D
    if d == z:
        return H,H
    jl,jh = j(z)
    (ul,uh),(el,eh) = props(d)
    # F(d,z) = exp(d²/2) [J(z)-z U(d)] >= 1 for z >= d.
    assert jl*D >= z*uh
    return max(H,el*(jl*D-z*uh)//(D*H)),ceil_div(eh*(jh*D-z*ul),D*H)


@cache
def solve_leg(g,b,d):
    """Point input costs. Enclose the value with the option to stop at any time."""
    assert 0 < g < M and 0 < b <= M and 0 < d < D
    denominator = M-g
    target = (M-b)*H
    if target <= denominator*j(d)[0]:
        return g,g
    # The effective distance is max(d,z*), including the indifferent case.
    mid=guess((M-b)/denominator,d)
    width=4
    while True:
        left,right = max(d,mid-width),min(3*D,mid+width)
        if (left == d or j(left)[1]*denominator <= target) and (
                j(right)[0]*denominator >= target):
            break
        width *= 2
        assert width <= 8192
    STATS['verified_roots'] += 1
    STATS['max_bracket_ticks']=max(STATS['max_bracket_ticks'],right-left)
    lo,hi=profile(left,d)[0],profile(right,d)[1]
    return max(b,M-ceil_div(denominator*hi,H)), min(g,M-denominator*lo//H)


@cache
def emit(ready):
    """Independent terminal loss table. Text is mandatory and has a fallback."""
    offers=[]
    for delivery in ALL:
        if not (delivery&1) or delivery & ~ready & 14:
            continue
        t,a,i,v=[int(bool(delivery&ready&m)) for m in CE]
        # Positive combination gain for A,V and T,I. A,I conflict if V missing.
        k=1400-300*t-140*a-145*i-165*v-145*a*v-50*t*i+90*a*i*(1-v)
        offers.append((k*(S//1000), delivery))
    return min(offers)


def distance(mask,fatigue):
    return (4+2*(mask.bit_count()-1)+fatigue)*(D//32)


@cache
def outcomes(mask,ready):
    """Correlated output payoff with independent per-head marks for a fixed probe."""
    bits=[i for i in K if mask & (1<<i)]
    den=32**len(bits)
    branches={}
    for raw in product((0,1), repeat=len(bits)):
        w=1
        mark=0
        for i,good in zip(bits,raw,strict=True):
            w *= P[i] if good else 32-P[i]
            mark |= good<<i
        # A failed probe leaves fatigue. The successful reset is closer to threshold.
        state=(ready|mark,0 if mark else 2)
        branches[state]=branches.get(state,0)+w
    assert sum(branches.values())==den
    return tuple((w,s,h) for (s,h),w in sorted(branches.items())),den


def best(rows):
    assert rows
    return min(r[0] for r in rows), min(r[1] for r in rows)


@cache
def leg(mask,ready,fatigue,rest,retention):
    lo=hi=0
    branches,total=outcomes(mask,ready)
    for weight,s,h in branches:
        g=emit(s)[0]
        a,b=solve(s,h,rest,retention)
        # Stop immediately after the mark or wait through refractory delay.
        lo += weight*min(g,M-ceil_div((M-a)*retention,R))
        hi += weight*min(g,M-(M-b)*retention//R)
    lo,hi=lo//total,ceil_div(hi,total)
    g=emit(ready)[0]
    d=distance(mask,fatigue)
    a=solve_leg(g,lo,d)[0]
    b=solve_leg(g,hi,d)[1]
    assert 0 < a <= b <= g
    return a,b


def moves(program):
    if isinstance(program,int):
        for m in ALL:
            if m.bit_count()<=program:
                yield m,program-m.bit_count()
    else:
        # An ordered precommitment can freely discard any not-yet-started prefix.
        for i,m in enumerate(program):
            yield m,program[i+1:]


@cache
def solve(ready,fatigue,program,retention):
    g=emit(ready)[0]
    return best([(g,g)]+[leg(m,ready,fatigue,rest,retention)
                         for m,rest in moves(program)])


def schedules(b):
    yield ()
    for m,r in moves(b):
        for suffix in schedules(r):
            yield (m,)+suffix


def interval(x):
    return dict(lower=x[0],upper=x[1])


def compare(b,retention):
    counts={}
    for sched in schedules(b):
        counts[sched]=solve(0,0,sched,retention)
    fixed=best(list(counts.values()))
    chosen=min(counts,key=lambda k: counts[k][1])
    adaptive=solve(0,0,b,retention)
    root={m:leg(m,0,0,r,retention) for m,r in moves(b)}
    candidates=[m for m,z in root.items() if z[0]<=adaptive[1]]
    improvement=fixed[0]-adaptive[1]
    # log(y/x) >= (y-x)/y for y>=x. Report a floor in units of 1e-9.
    nano=(10**9*improvement)//fixed[0] if improvement>0 else 0
    return dict(budget=b, survival_units=retention,
                committed_programs=len(counts),example_committed=chosen,
                committed=interval(fixed),adaptive=interval(adaptive),
                possible_first=candidates,strict_utility_lower_nano=nano)


def threshold(b):
    """Bracket the first strict improvement as refractory survival increases."""
    reference=({2:5,3:11,4:15}[b],)
    v=solve(0,0,reference,R)
    # Every schedule is nonincreasing in survival. The proposed best schedule
    # spends the full budget at once and is independent of survival.
    alternatives=best([solve(0,0,s,R) for s in schedules(b) if s!=reference])
    assert v[1]<alternatives[0]

    def adaptive_partial(r):
        return best([leg(m,0,0,k,r) for m,k in moves(b) if k>0])
    left,right=0,R
    while right-left>1:
        mid=(left+right)//2
        a=adaptive_partial(mid)
        if a[0]>v[1]:
            left=mid
        else:
            assert a[1]<v[0]
            right=mid
    assert adaptive_partial(left)[0]>v[1]
    assert adaptive_partial(right)[1]<v[0]

    # Prove which probe starts the optimal reallocation for every r>=r*.
    first={2:1,3:5,4:11}[b]
    def compare_band(l,h):
        target=leg(first,0,0,b-first.bit_count(),l)
        other=best([leg(m,0,0,k,h) for m,k in moves(b) if k>0 and m!=first])
        if target[1]<other[0]:
            return 1
        assert h-l>1
        mid=(l+h)//2
        return compare_band(l,mid)+compare_band(mid,h)
    return dict(budget=b,committed=reference,runner_up_lower=alternatives[0],
                committed_upper=v[1],threshold_retention=[left,right],
                partial_lower_at_left=adaptive_partial(left)[0],
                partial_upper_at_right=adaptive_partial(right)[1],
                adaptive_first=first,verified_bands=compare_band(left,R))


def choices():
    r=31*R//32
    rows=[]
    for w,s,h in outcomes(11,0)[0]:
        g=emit(s)[0]
        post=solve(s,h,1,r)
        wait=(M-ceil_div((M-post[0])*r,R),M-(M-post[1])*r//R)
        first=[a for a,k in moves(1) if leg(a,s,h,k,r)[0]<=post[1]]
        assert wait[1]<g or wait[0]>g
        if wait[1]<g:
            assert len(first)==1
        rows.append(dict(ready=s,fatigue=h,relative_weight=w,stop=g,
                         wait=interval(wait),next_action=first[0] if wait[1]<g else 0))
    return rows


def run():
    assert M*H < (M-emit(0)[0])*j(3*D)[0]
    assert min(emit(s)[0] for s in range(16))>0
    panels=[compare(b,r*(R//256)) for r in [256,255,252,248,244,240,208,160,0] for b in (1,2,3,4)]
    for p in panels:
        a,c=p['adaptive'],p['committed']
        assert a['lower'] <= a['upper'] and c['lower'] <= c['upper']
        assert a['lower'] <= c['upper']
        if p['budget']==1 or not p['survival_units']:
            assert max(a['lower'],c['lower']) <= min(a['upper'],c['upper'])
    breaks=[threshold(i) for i in (2,3,4)]
    trigger=choices()
    return dict(thresholds=breaks,second_stage_31_of_32=trigger,scale=S,distance_scale=D,retention_scale=R,auxiliary_scale=H,terms=N,
                **STATS,panels=panels)


if __name__=='__main__':
    print(json.dumps(run(),indent=2))
