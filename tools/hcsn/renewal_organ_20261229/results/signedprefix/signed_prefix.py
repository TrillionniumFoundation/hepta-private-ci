"""Exact, offline comparison of signed terminal changes with ordered costs.

The public wrapper uses the eight-slot clock and binary64 constants of the
frozen full-fee reference.  It does not read examples, authorize an execution,
solve for a value root, or estimate a law for a new population.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
import struct


S = 10_000_000_000
K = 1 << 64
WORDS = ("3ff0000000000000", "3f947ae147ae147b", "3f747ae147ae147b",
         "3fb999999999999a", "4010000000000000", "3fa0000000000000")
DT, RHO, LAMBDA, BETA, M, R = (
    F.from_float(struct.unpack(">d", bytes.fromhex(w))[0]) for w in WORDS)
D = 1 / (1 + RHO + LAMBDA)
D_NEG = 1 / (1 + RHO)
C = 1 / (1 + RHO - LAMBDA)
N = 8


def require(cond, text):
    if not cond:
        raise ValueError(text)


def exact(x):
    require(type(x) in (F, int), "exact rational or integer required")
    return F(x)


def floor_at(x, unit=K):
    return F((x * unit) // 1, unit)


def ceil_at(x, unit=K):
    return -floor_at(-x, unit)


def outward_ticks(bounds):
    return [int(floor_at(bounds[0], S) * S), int(ceil_at(bounds[1], S) * S)]


def gap_sign(interval):
    lo, hi = interval
    require(lo <= hi, "unordered interval")
    return 1 if lo > 0 else -1 if hi < 0 else 0


def mul(bounds, slope):
    lo, hi = bounds
    d, c = slope
    require(lo <= hi and 0 < d <= c <= 1, "invalid secant interval")
    return min(d*lo, c*lo), max(d*hi, c*hi)


def _validate(delta, charges, slopes):
    require(len(delta) == 2 and delta[0] <= delta[1], "signed delta interval")
    require(0 < len(charges) == len(slopes), "one slope per stage")
    for v in (*delta, *charges):
        exact(v)
    for a, b in slopes:
        require(0 < exact(a) <= exact(b) <= 1, "invalid slope box")


def independent(delta, charges, slopes):
    """Control: signed expansion with each discounted term varied separately."""
    _validate(delta, charges, slopes)
    d = c = F(1)
    lo = hi = F(0)
    for a, (s, t) in zip(charges, slopes):
        d *= s
        c *= t
        lo += min(-a*d, -a*c)
        hi += max(-a*d, -a*c)
    x, y = mul(delta, (d, c))
    return lo+x, hi+y


def joint(delta, charges, slopes):
    """Exact enclosure on the independent *stage* secant box, one multiplier
    per stage, shared by the entire continuation and the current fee."""
    _validate(delta, charges, slopes)
    lo, hi = map(exact, delta)
    for a, slope in reversed(list(zip(charges, slopes))):
        lo, hi = mul((lo-a, hi-a), slope)
    return lo, hi


def threshold(charges, slopes):
    """Terminal payoff required to cover the ordered cost changes."""
    _validate((0, 0), charges, slopes)
    low = high = exact(charges[0])
    for a, (d, c) in list(zip(charges, slopes))[1:]:
        low = a + min(low/d, low/c)
        high = a + max(high/d, high/c)
    return low, high


def shared_tariff(vertices, slopes):
    """Enclose the convex hull of (terminal difference, complete cost vector).
    A single common slope box must cover the whole declared price domain."""
    intervals = [joint((exact(x), exact(x)), fees, slopes) for x, fees in vertices]
    require(intervals, "nonempty set of vertices")
    return min(v[0] for v in intervals), max(v[1] for v in intervals)


@dataclass(frozen=True)
class Plan:
    # Each pair is (integer terminal payoff in ticks, positive integer mass).
    atoms: tuple
    # Costs in clock order, from the outermost to the innermost generation slot.
    fees: tuple

    def __post_init__(self):
        require(type(self.atoms) is tuple and self.atoms, "nonempty discrete law")
        for t, w in self.atoms:
            require(type(t) is int and -M*S <= t <= 0, "payoff outside [-M,0]")
            require(type(w) is int and w > 0, "positive integer masses only")
        require(type(self.fees) is tuple and len(self.fees) == N, "eight cost slots")
        for f in self.fees:
            require(type(f) is int and 0 <= f <= R*S, "missing or invalid slot cost")

    def moments(self):
        n = sum(w for _, w in self.atoms)
        mean = F(sum(t*w for t, w in self.atoms), n*S)
        v = F(sum(t*t*w for t, w in self.atoms), n*S*S) - mean*mean
        return mean, v

    def risk(self):
        mu, v = self.moments()
        # 1+2v/(4+v) <= sqrt(1+v) <= 1+v/2, no radical evaluation.
        low = max(F(min(t for t, _ in self.atoms), S), mu - BETA*v/2)
        return low, mu - BETA*2*v/(4+v)


def paired_delta(before, after):
    """Only call this if callers certify the same underlying atom in each row.
    Equal list length and weights alone cannot establish this coupling."""
    require(len(before.atoms) == len(after.atoms), "unaligned support")
    v = []
    for (x, w), (y, q) in zip(before.atoms, after.atoms):
        require(w == q, "unequal paired masses")
        v.append(F(y-x, S))
    return min(v), max(v)


def risk_interval(before, after):
    base, va = before.moments()
    child, vb = after.moments()
    # Rationalize the difference of square roots before bounding it.
    lo = 2 + 2*va/(4+va) + 2*vb/(4+vb)
    hi = 2 + (va+vb)/2
    numerator = BETA*(vb-va)
    a = child - base - numerator / lo
    b = child - base - numerator / hi
    return min(a, b), max(a, b)


def radical_sign(q, a, b):
    """Sign of q + sqrt(a) - sqrt(b), by sign-checked rational squaring."""
    q, a, b = map(exact, (q, a, b))
    require(a > 0 and b > 0, "positive radicands")
    if q < 0:
        return -radical_sign(-q, b, a)
    residual = b-a-q*q
    if residual < 0:
        return 1
    score = 4*q*q*a - residual*residual
    return (score > 0) - (score < 0)


def risk_test(before, after, fee):
    """Compare the exact risk gap against one rational threshold."""
    mu, va = before.moments()
    mz, vb = after.moments()
    q = mz-mu-exact(fee)
    if BETA == 0:
        return (q > 0) - (q < 0)
    return radical_sign(q/BETA, 1+va, 1+vb)


def radical_interval(q, a, b):
    """Cancellation-safe bracket for q+sqrt(a)-sqrt(b), a,b >= 1.
    The sign remains exact even when the simple moment bounds overlap zero.
    No root evaluation and no iteration on the target value."""
    q, a, b = map(exact, (q, a, b))
    require(a >= 1 and b >= 1, "unit-offset variance required")
    if q < 0:
        lo, hi = radical_interval(-q, b, a)
        return -hi, -lo
    alo, ahi = 1 + 2*(a-1)/(a+3), (a+1)/2
    blo, bhi = 1 + 2*(b-1)/(b+3), (b+1)/2
    r = b-a-q*q
    if r < 0:
        return ((2*q*alo-r)/(q+ahi+bhi), (2*q*ahi-r)/(q+alo+blo))
    v = 4*q*q*a-r*r
    if not v:
        return F(0), F(0)
    t1 = v/((q+ahi+bhi)*(2*q*ahi+r))
    t2 = v/((q+alo+blo)*(2*q*alo+r))
    return min(t1, t2), max(t1, t2)


def margin_interval(before, after, z, slopes):
    """Enclose the centered gap by conjugation at each cost threshold."""
    base, va = before.moments()
    child, vb = after.moments()
    require(BETA > 0, "fixed positive beta")
    lo = BETA*radical_interval((child-base-z[1])/BETA, 1+va, 1+vb)[0]
    hi = BETA*radical_interval((child-base-z[0])/BETA, 1+va, 1+vb)[1]
    d = c = F(1)
    for x, y in slopes:
        d *= x
        c *= y
    return mul((lo, hi), (d, c))


def value_enclosure(plan):
    """Per-slot box only, never an estimate of a numerical value root."""
    lo, hi = plan.risk()
    path = []
    for fee in reversed(plan.fees):
        k = F(fee, S)
        lo = max(-M, C*(lo-k))
        hi = min(F(0), D_NEG*(hi-k))
        require(-M <= lo <= hi <= 0, "negative box")
        path.append((lo, hi))
    return tuple(reversed(path))


def slope_boxes(before, after):
    """Both endpoints of a secant are bounded, so the entire intervening
    interval is covered. For x>=0, x/(1+x) <= tanh(x) <= min(x,1)."""
    boxes = []
    for p, q in zip(value_enclosure(before), value_enclosure(after)):
        small = -max(p[1], q[1])
        large = -min(p[0], q[0])
        low = 1 / (1+RHO-LAMBDA*small/(1+small))
        high = 1 / (1+RHO-LAMBDA*min(large, 1))
        boxes.append((floor_at(low), ceil_at(high)))
    return tuple(boxes)


def compare(before, after):
    """Compare after against before. 0 means unresolved, including a tie.
    Caller certifies a shared clock, information, feasible plans and objective."""
    require(type(before) is Plan and type(after) is Plan, "plans required")
    delta = risk_interval(before, after)
    delta = floor_at(delta[0]), ceil_at(delta[1])
    fees = tuple(F(y-x, S) for x, y in zip(before.fees, after.fees))
    slopes = slope_boxes(before, after)
    bounds = joint(delta, fees, slopes)
    z = threshold(fees, slopes)
    direction = 1 if risk_test(before, after, z[1]) > 0 else (
        -1 if risk_test(before, after, z[0]) < 0 else 0)
    strengthened = margin_interval(before, after, z, slopes)
    require(gap_sign(strengthened) == direction, "two independent sign certificates")
    bounds = (max(bounds[0], floor_at(strengthened[0])),
              min(bounds[1], ceil_at(strengthened[1])))
    require(gap_sign(bounds) in (0, direction), "inconsistent comparison")
    return dict(sign=direction, gap=bounds, tariff=z, risk=delta, slopes=slopes)


def screen(plans):
    """All unordered pairs. Never discard a plan on equality or uncertainty."""
    require(len(plans) > 0, "empty catalog")
    edges = [[] for _ in plans]
    comparisons = []
    for k, l in combinations(range(len(plans)), 2):
        result = compare(plans[k], plans[l])
        s = result["sign"]
        if s:
            loser, winner = (k, l) if s > 0 else (l, k)
            edges[loser].append(winner)
        comparisons.append(dict(k=k, l=l, sign=s, gap_ticks=outward_ticks(result["gap"]),
                                required_ticks=outward_ticks(result["tariff"])))
    # Verify every edge, even when another path can already justify a deletion.
    work = {i: set(row) for i, row in enumerate(edges)}
    while work:
        sinks = {i for i, row in work.items() if not row}
        require(sinks, "cycle")
        work = {i: row-sinks for i, row in work.items() if i not in sinks}
    paths = []
    for k in range(len(plans)):
        chain = [k]
        while edges[chain[-1]]:
            chain.append(min(edges[chain[-1]]))
        paths.append(chain)
    return dict(survivors=[i for i, row in enumerate(edges) if not row],
                paths=paths, comparisons=comparisons,
                claim="finite frozen law only", execution_authorized=False)


def rank_plan(n, hits, weights, fees, *, nested=False):
    """A chosen new utility: minus weighted rank misses, quantized downward.
    Counts refer to the same n equally weighted observations. A single count
    suffices for binary utility. Multiple cutoffs require actual nested events."""
    require(type(n) is int and n > 0 and len(hits) == len(weights) > 0, "count vector")
    require(len(hits) == 1 or nested is True, "nested events must be certified")
    require(all(type(w) is int and w > 0 for w in weights), "positive integer weights")
    atoms = []
    total = sum(weights)
    last = missed = 0
    for c, w in zip(hits, weights):
        require(type(c) is int and last <= c <= n, "nondecreasing counts")
        if c > last:
            atoms.append(((-S*missed)//total, c-last))
        last = c
        missed += w
    if n > last:
        atoms.append((-S, n-last))
    return Plan(tuple(atoms), tuple(fees))
