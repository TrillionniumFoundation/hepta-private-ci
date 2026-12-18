"""Prospective power envelopes. Synthetic laws and arithmetic only."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from functools import lru_cache
from math import isqrt, lcm, log, prod
import json

B = Q(5, 4)
LEVEL = 240
SLOTS = 4096 - 44 - 128
TARGET = Q(4, 5)
BETS = tuple(Q(1, 2**j) for j in range(1, 8))
PEOPLE = (256, 512, 1024, 1536, 2048, 3072, 3924)
SCALE = 1 << 48


@dataclass(frozen=True)
class Case:
    label: str
    # Each pair gives a lower mean and upper absolute first moment, in raw units.
    strata: tuple
    fee: Q = Q(0)
    radius: Q = Q(1)

    @property
    def mean(self):
        return sum(x for x, _ in self.strata) / len(self.strata) - self.fee

    def atoms(self, null=False):
        rows = []
        for mu, d in self.strata:
            if null:
                mu = self.fee
            r = self.radius
            assert abs(mu) <= d <= r and r+self.fee <= B and 0 <= self.fee <= B-1
            row = {r: (d+mu)/(2*r), -r: (d-mu)/(2*r), Q(0): 1-d/r}
            assert sum(row.values()) == 1
            rows.append(row)
        return rows

    def proxy(self):
        masses = {Q(0): Q(1)}
        for row in self.atoms():
            nxt = defaultdict(Q)
            for x, p in masses.items():
                for y, q in row.items():
                    if p*q:
                        nxt[x+y] += p*q
            masses = nxt
        s = {((x/len(self.strata))-self.fee)/B: p for x, p in masses.items()}
        assert sum(s.values()) == 1 and sum(x*p for x, p in s.items()) == self.mean/B
        return s


def scenarios():
    a = (Q(2, 5), Q(3, 5))
    b = (-Q(3, 50), Q(1, 10))
    for price in (0, 1, 4, 8):
        c = Q(price, 200)
        quarter = tuple((x+3*y)/4 for x, y in zip(a, b))
        yield Case(f'flow_{price}', (quarter,), c)
        yield Case(f'block_{price}', (a, b, b, b), c)
    yield Case('entry_A', (a,), Q(1, 200))
    eighth = tuple((x+7*y)/8 for x, y in zip(a, b))
    yield Case('eighth', (eighth,), Q(1, 200))
    for d in (10, 20, 50, 100):
        yield Case(f'discord_{d}', ((Q(1, 10), Q(d, 100)),))
    yield Case('discord_net05', ((Q(1, 20), Q(1)),))
    for net in (50, 100, 125, 150, 200, 250):
        yield Case(f'wide_{net}', ((Q(net, 1000), B),), radius=B)
    yield Case('null', ((Q(0), B),), radius=B)


def first(test, cap=SLOTS):
    """Monotone predicates only. cap+1 means no feasible point up to cap."""
    lo, hi = 0, cap+1
    while hi-lo > 1:
        mid = (lo+hi)//2
        if test(mid):
            hi = mid
        else:
            lo = mid
    assert not test(hi-1) and (hi > cap or test(hi))
    return hi


def bin_survival(n, k, prob):
    if k > n:
        return Q(0)
    if prob == 1:
        return Q(1)
    a, den = prob.as_integer_ratio()
    b = den-a
    term, total = b**n, 0
    for j in range(k):
        total += term
        term = term*(n-j)*a//((j+1)*b)
    return 1-Q(total, den**n)


def info_min(model, shifted=False):
    # Two witnesses. Either match the fee in every stratum, or perturb its law
    # in proportion to the centered outcome. The latter gives zero block mean.
    rows = model.atoms()
    null = model.atoms(True)
    if shifted:
        variance = sum(model.radius*d-mu**2 for mu, d in model.strata)/len(rows)
        if not variance:
            return 0
        slope = model.mean/variance
        null = [{x: p*(1-slope*(x-mu)) for x, p in row.items()}
                for row, (mu, _) in zip(rows, model.strata, strict=True)]
    assert all(sum(row.values()) == 1 for row in null)
    assert sum(x*p for row in null for x,p in row.items()) == len(rows)*model.fee
    pairs = [(p, q[x]) for r, q in zip(rows, null, strict=True) for x, p in r.items() if p]
    if any(q <= 0 for p, q in pairs):
        return 0
    denom = lcm(TARGET.denominator, *(p.denominator for p, q in pairs))
    ratio = prod((p/q)**int(p*denom) for p, q in pairs)
    goal = (TARGET*LEVEL)**int(TARGET*denom) * ((1-TARGET)/(1-Q(1, LEVEL)))**int((1-TARGET)*denom)
    assert ratio > 1 and goal > 1
    precision = 1 << 64
    lo = (ratio*precision)//1
    def enough(n):
        bound = goal.numerator << (64*n)
        if (lo**n)*goal.denominator >= bound:
            return True
        if ((lo+1)**n)*goal.denominator < bound:
            return False
        return ratio**n >= goal
    return first(enough)


def oracle_power(n, p):
    """Neyman-Pearson power at size 1/240 under Bin(n,1/2) versus Bin(n,p)."""
    assert Q(1, 2) < p < 1
    a, den = p.as_integer_ratio()
    x, y = 1, a**n
    room = 1 << n
    total = 0
    for k in range(n, -1, -1):
        if x*LEVEL >= room:
            return Q(total*x*LEVEL + room*y, den**n*x*LEVEL)
        room -= x*LEVEL
        total += y
        x = x*k//(n-k+1)
        y = y*k*(den-a)//((n-k+1)*a)
    raise AssertionError('unreachable')


def necessary(model):
    dist = model.proxy()
    high = max(dist)
    m = model.mean/B
    if m <= 0:
        return None
    # An upper bound for every path with k positive scores.
    k_min = first(lambda k: sum((1+b*high)**k for b in BETS+(high/2,)) >= 8*LEVEL)
    chance = sum(prob for x, prob in dist.items() if x > 0)
    need = dict(positive_count=first(lambda n: bin_survival(n, k_min, chance) >= TARGET),
                expectation=first(lambda n: sum((1+b*m)**n for b in BETS+(Q(1, 2),)) >= 8*LEVEL*TARGET),
                information=info_min(model))
    need['information'] = max(need['information'], info_min(model, True))
    out = dict(min_positive=k_min)
    if len(dist) == 2 and min(dist) == -high:
        p = dist[high]
        need['binary_optimal'] = first(lambda n: oracle_power(n, p) >= TARGET)
        out['oracle_cap_upper_ppm'] = ceil_ppm(oracle_power(SLOTS, p))
    return dict(**out, lower=max(need.values()), components=need)


@lru_cache(None)
def root_above(x, u):
    """Smallest multiple of 2**-48 at or above x**(u/32)."""
    y = x**u
    num, den = y.numerator << (32*48), y.denominator
    z = num//den
    for _ in range(5):
        z = isqrt(z)
    z += (z**32*den != num)
    assert (z-1)**32*den < num <= z**32*den
    return Q(z, SCALE)


def grids(model):
    for j, b in enumerate(BETS, start=1):
        dist = model.proxy()
        for u in range(1, 65):
            a = root_above(Q(8*LEVEL), u)
            m = sum(p*root_above(1+b*x, -u) for x, p in dist.items())
            if m < 1:
                yield j, u, a, m


def certificate(model):
    # Float logs select an admissible witness. Integer powers check the witness.
    options = list(grids(model))
    if not options:
        return None
    j, u, a, m = min(options, key=lambda z: log(float(5*z[2]))/-log(float(z[3])))
    n = first(lambda k: 5*a*m**k <= 1)
    return dict(j=j, u=u, a=str(a), m=str(m), n=n,
                accounts=n*len(model.strata) if n <= SLOTS else None)


def floor_ppm(q):
    return max(0, min(1_000_000, int(q*1_000_000)))


def ceil_ppm(q):
    return min(1_000_000, -((-q*1_000_000)//1))


def sparse_minimum():
    # An exact answer under iid nonnegative gains in {0, 1}. The only
    # unresolved count for the full mixture is k=22 positive observations.
    x = Q(4, 5)
    def fixed(k):
        return sum((1+b*x)**k for b in BETS)
    k = first(lambda t: fixed(t) >= 8*LEVEL)-1
    gap = 8*LEVEL-fixed(k)
    assert k == 22 and 0 < gap <= (1+x*x/2)**k
    assert fixed(k-1)+(1+x*x/2)**(k-1) < 8*LEVEL
    cases = {}
    for p in map(Q, ('1/200', '1/100', '1/50', '1/20', '1/10', '1/5', '2/5')):
        n = first(lambda t: bin_survival(t, k+1, p) >= TARGET)
        cases[n-1] = p
    assert len(cases) == 7
    grid = 1 << (SLOTS+1).bit_length()
    unit = 5*grid
    sums = [1]+[0]*k
    points = []
    for i in range(max(cases)):
        g = 1 << (i+1).bit_length()
        for j in range(min(i, k-1), -1, -1):
            bet = (2*j*g)//(5*i) if i else 0
            factor = unit + 4*bet*(grid//g)
            sums[j+1] += sums[j]*factor**2
        t = i+1
        if t in cases:
            p = cases[t]
            moment = Q(sums[k], unit**(2*k))*p**k*(1-p)**(t-k)
            upper = bin_survival(t, k+1, p) + moment/gap**2
            lower = bin_survival(t+1, k+1, p) if t < SLOTS else None
            assert upper < TARGET and (lower is None or lower >= TARGET)
            points.append(dict(p=str(p), n=t+1, previous_upper_ppm=ceil_ppm(upper),
                               current_lower_ppm=floor_ppm(lower) if lower else None))
    return points


def estimate(model):
    cert = certificate(model)
    need = necessary(model)
    assert (model.mean <= 0) == (cert is None) == (need is None)
    if need:
        assert need['lower'] <= cert['n']
    size = len(model.strata)
    rows = []
    for n in sorted({x//size for x in PEOPLE} | {SLOTS}):
        lower = 0
        if cert:
            lower = floor_ppm(1-Q(cert['a'])*Q(cert['m'])**n)
        rows.append([n, lower])
    return dict(name=model.label, group_size=size, mean=str(model.mean), fee=str(model.fee),
                lower_needed=need, sufficient=cert, curve_n_and_power_lower_ppm=rows)


def main():
    return dict(level=LEVEL, slots=SLOTS, target=str(TARGET), exceeds_slots=SLOTS+1,
                sparse=sparse_minimum(), scenarios=[estimate(model) for model in scenarios()])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps(main(), indent=2, sort_keys=True))
