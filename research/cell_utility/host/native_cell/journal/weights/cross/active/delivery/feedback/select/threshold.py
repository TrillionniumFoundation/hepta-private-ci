"""First-inquiry value when future observations arrive at known positions."""
from fractions import Fraction
from functools import lru_cache
import json
from time import perf_counter_ns as clock
from typing import NamedTuple

from ..policy import MAIN, SUPPORT, UNIVERSE, WORLDS
from ....tree import members


RULES = ("next", "odd", "missing", "lag1", "lag4")
MENU = tuple(x for x in range(64) if x.bit_count() in (0, 1, 2, 6))


class Value(NamedTuple):
    errors: int
    reads: int
    demos: int
    probe: int


def release(index, regime):
    """Zero-based decision index at which label index can first be used."""
    if regime == "missing" or (regime == "odd" and index % 2 == 1):
        return None
    return index+1+{"next": 0, "odd": 0, "lag1": 1, "lag4": 4}[regime]


def partition(order, regime, universe):
    releases = {}
    groups = [universe]
    mixed = []
    for t, x in enumerate(order):
        if t in releases:
            split = SUPPORT[releases[t]]
            groups = [part for cell in groups for part in (cell & split, cell & ~split)
                      if part.bit_count() > 1]
        col = SUPPORT[x]
        for group in groups:
            yes = group & col
            if yes and yes != group:
                mixed.append((group ^ yes, yes))
        arrival = release(t, regime)
        if arrival is not None:
            releases[arrival] = x
    return mixed


def direct(state, order, regime):
    """Explicit paths instead of partition intersections."""
    groups = {i: 0 for i in members(state)}
    total = 0
    waiting = {}
    for t, x in enumerate(order):
        if t in waiting:
            column = SUPPORT[waiting[t]]
            for i in groups:
                groups[i] = 2*groups[i]+((column >> i) & 1)
        counts = {}
        for i, group in groups.items():
            pair = counts.setdefault(group, [0, 0])
            pair[(SUPPORT[x] >> i) & 1] += 1
        total += sum(min(pair) for pair in counts.values())
        arrival = release(t, regime)
        if arrival is not None:
            waiting[arrival] = x
    return total


def combine(state, right, q, left_value, right_value):
    n = state.bit_count()
    return Value(left_value.errors+right_value.errors,
                 n+right.bit_count()+left_value.reads+right_value.reads,
                 n+left_value.demos+right_value.demos, q)


class Market:
    def __init__(self, order, regime, *, depth=7, root=UNIVERSE, menu=MENU):
        self.order = order
        self.regime = regime
        self.root = root
        self.menu = menu
        self.depth = depth
        self.groups = partition(order, regime, root)
        self.loss = lru_cache(maxsize=240000)(self._loss)
        self.none = self.loss(root)
        if self.none != direct(root, order, regime):
            raise ValueError("calendar")
        self.visits = 0

    def _loss(self, state):
        if state.bit_count() < 2:
            return 0
        return sum(min((a & state).bit_count(), (b & state).bit_count())
                   for a, b in self.groups)

    def ratio(self, proposal):
        return Fraction(self.none-proposal.errors, proposal.reads) if proposal.reads else Fraction()

    def once(self):
        options = []
        for q in self.menu:
            part = self.root & SUPPORT[q]
            if part and part != self.root:
                options.append(Value(self.loss(part)+self.loss(self.root ^ part),
                                     self.root.bit_count()+part.bit_count(), self.root.bit_count(), q))
        return min(options, key=lambda v: (-self.ratio(v), v.reads, v.demos, v.probe))

    def solve(self, price):
        p, d = price.numerator, price.denominator
        n0 = self.root.bit_count()

        @lru_cache(maxsize=350000)
        def optimal(state, levels):
            count = state.bit_count()
            error = self.loss(state)
            best = Value(error, 0, 0, -1)
            if not levels or error*d <= p*(count+1):
                return best
            rank = error*d, 0, 0, -1
            for q in self.menu:
                yes = state & SUPPORT[q]
                if not yes or yes == state:
                    continue
                immediate = (count+yes.bit_count())*p
                if immediate > rank[0]:
                    continue
                no = state ^ yes
                a = optimal(no, levels-1)
                if immediate+a.errors*d+a.reads*p > rank[0]:
                    continue
                b = optimal(yes, levels-1)
                candidate = combine(state, yes, q, a, b)
                value = (candidate.errors*d+candidate.reads*p, candidate.reads, candidate.demos, q)
                if value < rank:
                    rank = value
                    best = candidate
            return best

        result = optimal(self.root, self.depth)
        covers = errors = demos = reads = 0
        agenda = [(self.root, 0, 0)]
        while agenda:
            s, probes, cost = agenda.pop()
            chosen = optimal(s, self.depth-probes)
            if chosen.probe == -1:
                if covers & s:
                    raise ValueError("overlap")
                covers |= s
                errors += direct(s, self.order, self.regime)
                reads += cost*s.bit_count()
                demos += probes*s.bit_count()
            else:
                right = s & SUPPORT[chosen.probe]
                agenda.extend(((s ^ right, probes+1, cost+1), (right, probes+1, cost+2)))
        if (n0, covers, errors, reads, demos) != (covers.bit_count(), self.root, *result[:3]):
            raise ValueError("certificate")
        self.visits += optimal.cache_info().misses
        optimal.cache_clear()
        return result

    def analyze(self):
        start = clock()
        best = single = self.once()
        rate = self.ratio(best)
        rounds = 0
        while True:
            trial = self.solve(rate)
            rounds += 1
            gain = self.none-trial.errors-rate*trial.reads
            if not gain:
                if trial.reads:
                    raise ValueError("free stopping must win a tie")
                break
            if gain < 0 or not trial.reads:
                raise ValueError("invalid ratio improvement")
            best = trial
            rate = self.ratio(best)
        unit = self.solve(Fraction(1))
        if (rate > 1) != bool(unit.reads):
            raise ValueError("threshold policy")
        self.loss.cache_clear()
        return dict(no_errors=self.none, unit=unit._asdict(), rate=str(rate),
                    witness=best._asdict(), once=str(self.ratio(single)), once_plan=single._asdict(),
                    rounds=rounds, visits=self.visits, elapsed_ns=clock()-start)


def run():
    if len(WORLDS) != 120:
        raise ValueError("policy prior")
    start = clock()
    data = {}
    for horizon in (5, 10, 20, 41):
        data[horizon] = {method: Market(MAIN[:horizon], method).analyze() for method in RULES}
    return dict(elapsed_ns=clock()-start, scenarios=data)


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), sort_keys=True))
