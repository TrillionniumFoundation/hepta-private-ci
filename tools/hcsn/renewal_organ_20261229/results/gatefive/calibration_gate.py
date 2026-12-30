"""Offline exact-count gate for a precommitted finite roster.

No learner, target labels, external services or device access. Arithmetic uses
Python integers throughout the statistical test. A supplied sampling model
is a mathematical premise, not evidence that an actual split satisfies it.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import comb
from collections import Counter

LABELS = 49
CELLS = 4


def need(ok, why):
    if not ok:
        raise ValueError(why)


def rat(q):
    need(type(q) in (int, F), 'use exact rational arithmetic')
    return F(q)


def natural(n):
    return type(n) is int and n >= 0


def valid_label(v):
    return natural(v) and v < LABELS


def masses(n, m, t, gamma):
    """Unnormalised law with the largest possible lower tail under a bounded
    swap odds premise. Return (first possible calibration errors, masses)."""
    g = rat(gamma)
    need(all(natural(v) for v in (n,m,t)) and t <= n+m and g >= 1, 'invalid design')
    a, b = g.numerator, g.denominator
    low, high = max(0, t-m), min(n, t)
    z = comb(t, low)*comb(n+m-t, n-low)*a**(high-low)
    res = [z]
    for k in range(low, high):
        z, rem = divmod(z*(t-k)*(n-k)*b, (k+1)*(m-t+k+1)*a)
        need(rem == 0, 'nonintegral transition')
        res.append(z)
    return low, tuple(res)


def lower_tail(n, m, t, x, gamma=1):
    lo, v = masses(n, m, t, gamma)
    return F(sum(v[:max(0, x-lo+1)]), sum(v))


def unseen_upper(n, m, x, alpha, gamma=None):
    """Calibration errors x among n. Bound the number of errors among the
    other m fixed units. No design premise -> no nontrivial extrapolation."""
    a = rat(alpha)
    need(all(natural(v) for v in (n,m,x)) and x <= n and 0 < a < 1, 'invalid cell')
    if gamma is None:
        return m
    g = rat(gamma)
    need(g >= 1, 'odds ratio must be at least one')
    left, right = x, x+m+1
    while left+1 < right:
        t = (left+right)//2
        lo, v = masses(n, m, t, g)
        cdf_small = sum(v[:max(0,x-lo+1)])*a.denominator <= sum(v)*a.numerator
        if cdf_small:
            right = t
        else:
            left = t
    return left-x


@dataclass(frozen=True)
class Row:
    """Opaque key is an exact immutable action context. Gaps have to be
    provided on a pre-fixed common integer scale. Class IDs are 0..48."""
    key: str
    before: int
    audio: int
    hia: int
    graph_mask: int
    audio_gap: int
    hia_gap: int

    def __post_init__(self):
        need(type(self.key) is str and self.key, 'missing key')
        need(type(self.before) is int and -1 <= self.before < LABELS, 'old class')
        need(valid_label(self.audio) and valid_label(self.hia), 'view class')
        need(natural(self.graph_mask) and self.graph_mask < 1 << LABELS, 'graph')
        need(natural(self.audio_gap) and natural(self.hia_gap), 'margin')

    def cell(self, adaptive_parent=True):
        gap = min(self.audio_gap, self.hia_gap)
        if (self.audio != self.hia or (not adaptive_parent and self.audio == self.before) or not gap
                or not (self.graph_mask >> self.audio & 1)):
            return None
        return 2*int(self.graph_mask.bit_count() > 2)+int(gap < 4)


@dataclass(frozen=True)
class Cell:
    n: int
    x: int
    m: int
    upper: int


@dataclass(frozen=True)
class Certificate:
    before: tuple   # frozen (key, base action) for the full roster
    choices: tuple  # eligible unlabelled (key, proposed action, cell)
    cells: tuple
    n: int
    m: int
    per_test: F
    gamma: object


def certify(roster, labels, *, gamma=None, alpha=F(1,20), arms=1, protected=(),
            adaptive_parent=True, withheld=()):
    """labels maps calibration keys only. Protected keys are fixed beforehand.
    arms is a predeclared bound on candidate ledgers, including other folds.
    For a new sampling design the caller must recertify or refuse.
    protected is fixed before the split; withheld is only a late veto.
    If the parent used calibration labels, it must not define the cells."""
    a = rat(alpha)
    need(0 < a < 1 and natural(arms) and arms, 'statistical error allocation')
    need(gamma is None or rat(gamma) >= 1, 'unsupported split')
    local = a/(CELLS*arms)
    n, x, m = [0]*CELLS, [0]*CELLS, [0]*CELLS
    parent, options = {}, []
    stops, veto = set(protected), set(withheld)
    need(type(adaptive_parent) is bool, "specify the parent dependence")
    need(all(valid_label(y) for y in labels.values()), 'single target class required')
    for row in roster:
        need(type(row) is Row and row.key not in parent, 'duplicate or invalid key')
        parent[row.key] = row.before
        j = row.cell(adaptive_parent)
        if j is None or row.key in stops:
            continue
        if row.key in labels:
            n[j] += 1
            x[j] += int(labels[row.key] != row.audio)
        else:
            m[j] += 1
            if row.audio != row.before and row.key not in veto:
                options.append((row.key, row.audio, j))
    need(set(labels) <= parent.keys(), 'unknown labelled key')
    cells = tuple(Cell(k, u, b, unseen_upper(k, b, u, local, gamma))
                  for k,u,b in zip(n,x,m))
    return Certificate(tuple(sorted(parent.items())), tuple(sorted(options)), cells,
                       len(labels), len(parent)-len(labels), local, gamma)


def compressed(roster, labels, support, reconstruct, *, size, arms=1,
               gamma=None, alpha=F(1,20), withheld=()):
    """Conditional sample-compression certificate for a fixed support size.
    reconstruct receives rows with no parent state and precisely the sorted
    support labels. It must be fixed before the split, cannot use other
    information about labels or membership, and returns complete Rows.
    The caller must substantiate these premises independently of this API."""
    raw = sorted(roster, key=lambda r:r.key)
    base = {r.key:r.before for r in raw}
    ids = tuple(sorted(support))
    need(natural(arms) and arms > 0 and natural(size) and
         len(ids) == len(set(ids)) == size and set(ids) <= labels.keys(),
         'incorrect compression budget')
    need(len(base) == len(raw) and set(labels) <= base.keys(), 'bad roster')
    blind = tuple(Row(r.key,-1,r.audio,r.hia,r.graph_mask,r.audio_gap,r.hia_gap)
                  for r in raw)
    coded = tuple((k, labels[k]) for k in ids)
    decoded = tuple(reconstruct(blind, coded))
    need(len(decoded) == len(raw) and {r.key for r in decoded} == base.keys(),
         'changed items after reconstruction')
    predictions = [Row(r.key,base[r.key],r.audio,r.hia,r.graph_mask,r.audio_gap,r.hia_gap)
                   for r in decoded]
    return certify(predictions, labels, gamma=gamma, alpha=alpha,
                   arms=arms*comb(len(labels),size), protected=ids,
                   adaptive_parent=True, withheld=withheld)


@dataclass(frozen=True)
class Price:
    risk: F = F(1,20)     # simultaneous error fraction cap, per active cell
    harm: F = F(2)        # 1 for a correction, minus harm for a regression
    query: F = F(1,100)   # per declared access
    write: F = F(1,20)    # per distinct new key
    attach: F = F(1,2)    # per newly active cell

    def __post_init__(self):
        need(0 <= rat(self.risk) < 1, 'error fraction')
        need(all(rat(v) >= 0 for v in (self.harm,self.query,self.write,self.attach)),
             'negative costs')


@dataclass(frozen=True)
class Receipt:
    writes: int
    exposures: int
    bad_keys: int
    bad_exposures: int
    lower: F
    ok: bool


def review(cert, counts, price=Price(), already=()):
    """counts is an exact proposed schedule, not just upper limits. The cap
    applies separately to errors per written key and per planned exposure.
    Existing keys can be reused only with the same frozen output."""
    choices = {k:j for k,_,j in cert.choices}
    existing = set(already)
    need(existing <= choices.keys(), 'unlicensed history')
    need(set(counts) <= choices.keys(), 'unlicensed write')
    parts = [[] for _ in cert.cells]
    for k, v in counts.items():
        need(natural(v) and v > 0, 'need actual positive exposure counts')
        parts[choices[k]].append(v)
    writes = len(set(counts)-existing)
    attach = len({choices[k] for k in counts}-{choices[k] for k in existing})
    ok = bool(counts)
    bad = weighted = 0
    for row, c in zip(parts, cert.cells):
        if row:
            b = min(len(row), c.upper)
            z = sum(sorted(row, reverse=True)[:b])
            ok &= b <= price.risk*len(row) and z <= price.risk*sum(row)
            bad += b
            weighted += z
    total = sum(counts.values())
    bound = total-(1+price.harm)*weighted-price.write*writes-price.query*total-price.attach*attach
    return Receipt(writes,total,bad,weighted,rat(bound),ok and bound > 0)


@dataclass(frozen=True)
class Snapshot:
    cert: Certificate
    price: Price
    schedule: tuple   # cumulative exposures of active keys, sorted
    receipt: Receipt
    previous: object = None

    def responses(self):
        state = dict(self.cert.before)
        active = dict(self.schedule)
        for key, action, _ in self.cert.choices:
            if key in active:
                state[key] = action
        return state


def advance(cert, counts, price=Price(), previous=None):
    """Atomic offline overlay. None means reject the entire proposed delta.
    On success retain the old snapshot for exact rollback. No base-model writes."""
    if previous is not None:
        need(previous.cert == cert and previous.price == price, 'changed premises')
    history = dict(previous.schedule) if previous else {}
    delta = review(cert, counts, price, history)
    if not delta.ok:
        return None
    overall = Counter(history)+Counter(counts)
    whole = review(cert, overall, price)
    if not whole.ok:
        return None
    state = Snapshot(cert, price, tuple(sorted(overall.items())), whole, previous)
    before = previous.responses() if previous else dict(cert.before)
    after = state.responses()
    need(all(after[k] == before[k] for k in before if k not in counts or k in history),
         'unexpected output drift')
    return state


def choose(cert, price=Price()):
    """One planned access per key. Enumerate all complete-cell unions.
    Maximise the robust net lower bound, preferring a smaller mask on ties."""
    best = None
    for mask in range(1, 1 << CELLS):
        requests = {k:1 for k,_,j in cert.choices if mask >> j & 1}
        candidate = advance(cert, requests, price)
        if candidate and (not best or candidate.receipt.lower > best.receipt.lower):
            best = candidate
    return best
