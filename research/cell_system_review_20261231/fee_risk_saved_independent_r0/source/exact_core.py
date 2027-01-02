"""Exact saved-data primitives; independent of the original numerical modules."""
from fractions import Fraction as F
import hashlib
import json
import math

Q, K, D = 1 << 24, 1 << 16, 7372800
BASE, LO, HI = Q//2, Q//4, 3*Q//4
FEES = (F(0), F(1, 10000), F(1, 2000), F(1, 1000), F(1, 200))
FAMILIES = ("quarter", "half", "three_quarters")
TRUTH = dict(zip(FAMILIES, (LO, BASE, HI)))
S, SCALE_OUT = 1 << 192, 1 << 128

def need(ok, reason):
    if type(ok) is not bool or not ok:
        raise ValueError(reason)

def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(canon(value)).hexdigest()

def exact_equal(a, b):
    return canon(a) == canon(b)

def strict_json(raw):
    def pairs(xs):
        out = {}
        for k, v in xs:
            need(k not in out, "duplicate JSON member")
            out[k] = v
        return out
    def no_constant(x):
        raise ValueError("nonfinite JSON constant " + x)
    def finite(x):
        y = float(x)
        need(math.isfinite(y), "nonfinite JSON number")
        return y
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=no_constant, parse_float=finite)

def integer_string(x):
    need(type(x) is str and len(x) <= 2048, "canonical decimal integer")
    y = int(x)
    need(str(y) == x, "noncanonical integer")
    return y

def frac(x):
    need(type(x) is list and len(x) == 2, "rational pair")
    n, d = map(integer_string, x)
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 1024, "rational domain/bit cap")
    v = F(n, d)
    need((v.numerator, v.denominator) == (n, d), "reduced rational required")
    return v

def enc(x):
    return [str(x.numerator), str(x.denominator)]

def iv(x):
    need(type(x) is list and len(x) == 2, "interval pair")
    a, b = map(integer_string, x)
    need(a <= b, "ordered interval")
    return a, b

def ei(x):
    return [str(x[0]), str(x[1])]

def overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]

def ceiling(n, d):
    need(type(n) is int and type(d) is int and d > 0, "ceil integer domain")
    return -((-n)//d)

def atanh_twice(n, d):
    """Integer Q192 interval for 2 atanh(n/d), n/d in [0,1/3]."""
    need(type(n) is int and type(d) is int and d > 0 and 0 <= 3*n <= d, "atanh domain")
    if n == 0:
        return 0, 0
    zl, zu = S*n//d, ceiling(S*n, d)
    sl, su = zl*zl//S, ceiling(zu*zu, S)
    pl, pu, low, high = zl, zu, 0, 0
    for r in range(80):
        odd = 2*r+1
        low += pl//odd
        high += ceiling(pu, odd)
        if r < 79:
            pl, pu = pl*sl//S, ceiling(pu*su, S)
    # Positive remainder <= 9/(4*161*3**161).
    return 2*low, 2*high + ceiling(9*S, 4*161*3**161)

class Logs:
    def __init__(self):
        self.ln2 = atanh_twice(1, 3)
        self.cache = {}
        self.calls = 0
        self.max_bits = 0
        self.max_exponent = 0

    def log(self, x):
        need(type(x) is F and x > 0, "positive Fraction logarithm")
        n, d = x.numerator, x.denominator
        bits = max(n.bit_length(), d.bit_length())
        need(bits <= 1024, "log input bit cap")
        self.max_bits = max(bits, self.max_bits)
        self.calls += 1
        key = n, d
        if key in self.cache:
            return self.cache[key]
        need(len(self.cache) < 120000, "unique log cap")
        if n == d:
            answer = (0, 0)
        else:
            k = n.bit_length() - d.bit_length()
            below = n < (d << k) if k >= 0 else (n << -k) < d
            if below:
                k -= 1
            mn, md = (n, d << k) if k >= 0 else (n << -k, d)
            need(md <= mn < 2*md, "exact power-two reduction")
            l, u = atanh_twice(mn-md, mn+md)
            l2, u2 = self.ln2
            l += k*(l2 if k >= 0 else u2)
            u += k*(u2 if k >= 0 else l2)
            answer = l//(1 << 64), ceiling(u, 1 << 64)
            self.max_exponent = max(abs(k), self.max_exponent)
        self.cache[key] = answer
        return answer

    def stats(self):
        return {"calls": self.calls, "unique": len(self.cache), "max_ratio_bits": self.max_bits,
                "max_abs_range_exponent": self.max_exponent, "Q_internal": 192, "Q_output": 128,
                "atanh_terms": 80, "ln2_q192": ei(self.ln2),
                "positive_tail": ["9", str(4*161*3**161)], "original_log_calls": 0}

def weighted(intervals, numerators, denominator, total):
    need(len(intervals) == len(numerators) > 0 and type(denominator) is int and denominator > 0,
         "weighted shape")
    need(all(type(x) is int and x >= 0 for x in numerators) and sum(numerators) == total,
         "nonnegative exact common-denominator weights")
    low = sum(n*v[0] for n, v in zip(numerators, intervals))
    high = sum(n*v[1] for n, v in zip(numerators, intervals))
    return low//denominator, ceiling(high, denominator)

def sign(x):
    return (x > 0) - (x < 0)

def rne(x):
    n, r = divmod(x.numerator, x.denominator)
    return n + int(2*r > x.denominator or (2*r == x.denominator and n % 2 != 0))

def law(catalog, word):
    need(type(word) is int and LO <= word <= HI, "frozen lambda domain")
    return [(Q-word)*u + word*v for u, v in catalog]

def conditional(nums, depth, prefix):
    xs = nums[prefix << (5-depth):(prefix+1) << (5-depth)]
    mass = sum(xs)
    plus = sum(xs[len(xs)//2:])
    return F(plus, mass), mass, plus

def factor(action, y, fee):
    return F(1) + y*F(action, K) - fee*F(abs(action), K)

def gain(logs, q, fee, j, k):
    xs = [logs.log(factor(j, y, fee)/factor(k, y, fee)) for y in (-1, 1)]
    return weighted(xs, [q.denominator-q.numerator, q.numerator], q.denominator, q.denominator)

def wealth(actions, fee):
    need(set(actions) == {(d, p) for d in range(5) for p in range(1 << d)}, "31-prefix policy")
    out = []
    for word in range(32):
        value = F(1)
        for depth in range(5):
            j = actions[depth, word >> (5-depth)]
            need(type(j) is int and -K < j < K, "strict Q16 action")
            m = factor(j, 1 if word >> (4-depth) & 1 else -1, fee)
            need(m > 0, "positive wealth factor")
            value *= m
        out.append(value)
    return out

def endpoints(intervals, domain, catalog):
    need(type(domain) is list and len(domain) == 2 and
         all(type(x) is int for x in domain) and LO <= domain[0] <= domain[1] <= HI, "domain endpoints")
    values = [weighted(intervals, law(catalog, w), Q*D, Q*D) for w in domain]
    return values, (min(v[0] for v in values), min(v[1] for v in values))

class Checks:
    def __init__(self):
        self.counts = {}
    def check(self, category, condition, label):
        need(condition, category + ": " + label)
        self.counts[category] = self.counts.get(category, 0)+1
    def result(self):
        return {"total": sum(self.counts.values()), "failed": 0, "categories": dict(sorted(self.counts.items()))}
