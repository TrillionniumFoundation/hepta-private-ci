"""Causal mass-only decoder. No environment state or oracle enters the decoder."""
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'e6_protect'))
import pairs as e
from pairs import np, check

J = e.SLICES['clock']
MASS = slice(43, 76)
TINY = 2.0 ** -40
HALF = 2.0 ** -12
RULES = ('unchanged', 'early', 'retained', 'reliability_only')
EMPTY = ((), None)


def record(p, tick, ledger, action, success):
    """After transition, receive only a due/failure notification. No bits."""
    done, pending = ledger
    check(0 <= tick < 6 and action in (1, 2, 3), 'ledger action')
    if action == 2:
        check(pending is None, 'busy')
        pending = tick
    if pending is not None:
        due = pending + p['read_delay'][pending]
        check(tick + 1 <= due <= 6, 'overdue')
        if due == tick + 1:
            check(type(success) is bool, 'missing notice')
            return (done + (pending,) if success else done, None)
    check(success is None, 'unexpected notice')
    return done, pending


def intersect(x, u, w, eps):
    """Exact feasibility of a segment hitting the closed box at x, binary64 inputs."""
    check(len(x) == len(u) == len(w) and len(x) > 0 and eps >= 0, 'segment domain')
    en, ed = float(eps).as_integer_ratio()
    lo, ld, hi, hd = 0, 1, 1, 1
    for a, b, c in zip(x, u, w):
        an, ad = float(a).as_integer_ratio()
        bn, bd = float(b).as_integer_ratio()
        cn, cd = float(c).as_integer_ratio()
        g = max(ad, bd, cd, ed)
        b0 = bn * (g // bd)
        off, diff, margin = an * (g // ad) - b0, cn * (g // cd) - b0, en * (g // ed)
        if not diff:
            if abs(off) > margin:
                return False
            continue
        if diff < 0:
            off, diff = -off, -diff
        if (off - margin) * ld > lo * diff:
            lo, ld = off - margin, diff
        if (off + margin) * hd < hi * diff:
            hi, hd = off + margin, diff
        if lo * hd > hi * ld:
            return False
    return True


def hits(x, starts, ends, eps):
    """Outward coarse filter, followed by an exact closed comparison."""
    low = np.nextafter(x - eps, -np.inf)
    high = np.nextafter(x + eps, np.inf)
    keep = ((np.minimum(starts, ends) <= high) &
            (np.maximum(starts, ends) >= low)).all(axis=1)
    for i in np.flatnonzero(keep):
        if (np.array_equal(x, starts[i]) or np.array_equal(x, ends[i])
                or intersect(x, starts[i], ends[i], eps)):
            yield int(i)


def select(x, targets, starts, ends, owners, eps):
    """Return an identified history index or protect/refuse."""
    clean = targets[:, 1:34]
    if next(hits(x, clean, clean, TINY), None) is not None:
        return 'protect', None
    candidate = None
    for i in hits(x, starts, ends, eps):
        if candidate is not None and candidate != owners[i]:
            return 'ambiguous', None
        candidate = owners[i]
    return ('outside', None) if candidate is None else ('edit', candidate)


class Codebook:
    def __init__(self, p, tick, done, rule):
        check(0 <= tick <= 6 and len(done) <= 3 and rule in RULES, 'code domain')
        prev = 0
        for i in done:
            check(prev <= i < tick, 'overlapping requests')
            prev = i + p['read_delay'][i]
            check(prev <= tick, 'future completion')
        self.p, self.tick, self.done, self.rule = p, tick, done, rule
        self.bits = list(product((0, 1), repeat=len(done)))
        self.all_mask = (1 << len(done)) - 1
        self.cache = {}
        self.targets = np.stack([self.encode(b, 0) for b in self.bits])
        self.layout = {}

    def encode(self, bits, mask, rule=None):
        """Synthesize hypothetical received observations, never read an actual bit."""
        rule = self.rule if rule is None else rule
        history = []
        for j, (i, bit) in enumerate(zip(self.done, bits, strict=True)):
            due = i + self.p['read_delay'][i]
            active = mask & (1 << j)
            t = i + 1 if active and rule in ('early', 'retained') else due
            r = i + 1 if active and rule in ('early', 'reliability_only') else due
            history.append(dict(observation_tick=t, observation=bit,
                                reliability=self.p['reliability'][r-1]))
        key = tuple((h['observation_tick'], h['observation'], h['reliability']) for h in history)
        if key not in self.cache:
            # Budget, elapsed time and last symbol are discarded. None affect columns J.
            state = dict(tick=self.tick, budget=0, elapsed=0., charges=0., pending=None,
                         last_symbol=0, broken=False, history=history,
                         last_reliability=history[-1]['reliability'] if history else .5)
            self.cache[key] = e.view(e.BASE, self.p, state)[J]
        return self.cache[key]

    def geometry(self, point):
        if point not in self.layout:
            starts, ends, owners = [], [], []
            for i, bits in enumerate(self.bits):
                masks = [self.all_mask] if point else range(self.all_mask + 1)
                seen = set()
                for mask in masks:
                    end = self.encode(bits, mask)[1:34]
                    if end.tobytes() in seen:
                        continue
                    seen.add(end.tobytes())
                    starts.append(end if point else self.targets[i, 1:34])
                    ends.append(end)
                    owners.append(i)
            self.layout[point] = (np.stack(starts), np.stack(ends), owners)
        return self.layout[point]

    def decode(self, sensed, method):
        check(method in ('point', 'line', 'box'), 'decoder method')
        check(sensed.shape == (33,) and sensed.dtype == np.float64 and np.isfinite(sensed).all(),
              'sensed mass')
        result, i = select(sensed, self.targets, *self.geometry(method == 'point'),
                           HALF if method == 'box' else TINY)
        if i is None:
            return result, None, None
        return result, self.targets[i], self.bits[i]


def rank_delta(w, z, target):
    x = z[J]
    den = float(x @ x)
    check(den > 0 and np.isfinite(den), 'rank input')
    return np.outer(w[:, J] @ (target - x), x) / den


def infer(actor, z, target=None, rank=False):
    if target is None:
        return e.read(actor, None, None, z)
    if not rank:
        v = z.copy()
        v[J] = target
        return e.read(actor, None, None, v)
    # One isolated actor per call. Base and static weights cannot be written here.
    check(actor is e.BASE, 'rank expects original')
    work = e.Actor(e.MODEL)
    w = work.network['w1']
    check(not np.shares_memory(w, e.NET['w1']), 'aliased copy')
    w[:, J] += rank_delta(w, z, target)
    return e.read(work, None, None, z)
