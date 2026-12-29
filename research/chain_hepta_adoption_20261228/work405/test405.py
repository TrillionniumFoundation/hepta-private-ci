"""Small exhaustive checks for equal-sized independent-share deadlines (Python 3.10+)."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
from math import ceil
from pathlib import Path
import json
import runpy
import sys
import unittest

PINS = {
    "work402/cuts402.py": "42529bac314186620217906f6875dba1711a24f3fc1722692a7e71327264e4fa",
    "work403/grouped_delivery.py": "26b62b766c015b731561c73498a488053d469307a7eac0caab9fe69f09618d43",
    "work375/share_schedule.py": "8d9db21fe3ec2964489c84fd0799a601dd816215e38ce4cde64ef046db430beb",
}
def load(name, function):
    path = Path(__file__).resolve().parents[1] / name
    if sha256(path.read_bytes()).hexdigest() != PINS[name]:
        raise ValueError(f"source mismatch for {name}")
    return runpy.run_path(str(path))[function]


cut = load("work402/cuts402.py", "solve")
group = load("work403/grouped_delivery.py", "schedule")
dp = load("work375/share_schedule.py", "solve")
NS = 10**9
SYMM = ((NS, 0),) * 3
MIXED = ((700_000_003, 4), (NS, 1), (1_250_000_007, 11))


def all_rows(n):
    return [(m, q) for m in range(1 << n) for q in range(m.bit_count() + 1)]


def providers(mask, n):
    return tuple(j for j in range(n) if mask & (1 << j))


def enumerate_plans(b, h, links, rows):
    """Complete per-row combination sets, exact rational time, no inverse capacities."""
    n = len(links)
    possible = [list(combinations(providers(m, n), q)) for m, q in rows]
    plans = {}
    for choices in product(*possible):
        masks = tuple(sum(1 << j for j in roles) for roles in choices)
        counts = [sum(j in roles for roles in choices) for j in range(n)]
        used = sum(c != 0 for c in counts)
        times = [ceil(Fraction((c*b+h)*NS, r) + d) if c else 0
                 for c, (r, d) in zip(counts, links)]
        plans[masks] = (max(times), used, b*sum(counts)+h*used)
    return plans


def first_witness(t, b, h, links, rows):
    """Minimum load on a subset via direct choices, capacity via testing every k."""
    n = len(links)
    caps = [sum(d + Fraction((b*k+h)*NS, r) <= t for k in range(1, len(rows)+1))
            for r, d in links]
    options = [list(combinations(providers(m, n), q)) for m, q in rows]
    for mask in range(1, 1 << n):
        subset = set(providers(mask, n))
        minimum = sum(min(len(subset.intersection(roles)) for roles in choices)
                      for choices in options)
        available = sum(caps[j] for j in subset)
        if minimum > available:
            return [mask, minimum-available]
    return None


class Exhaustive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counters = {}
        cls.examples = {}

    def compare(self, family, b, h, links, rows, data=None):
        stat = self.counters.setdefault(family, Counter())
        all_plans = enumerate_plans(b, h, links, rows)
        canonical = min(all_plans, key=lambda p: (*all_plans[p][:2], p))
        optimum, min_roles, min_cost = all_plans[canonical]
        when, assigned = group(b, h, links, rows)
        selected = tuple(assigned)
        self.assertIn(selected, all_plans)
        time, roles, cost = all_plans[selected]
        self.assertEqual((when, time), (optimum, optimum))
        self.assertGreaterEqual(roles, min_roles)
        self.assertEqual(cost-min_cost, (roles-min_roles)*h)
        witness = None
        if time:
            witness = first_witness(time-1, b, h, links, rows)
            self.assertIsNotNone(witness)
            self.assertGreater(witness[1], 0)
            stat["positive_deadlines"] += 1
        else:
            stat["no_request"] += 1
        self.assertEqual(cut([b, h, links, rows]), [optimum]+(witness or [0, 0]))
        stat["cases"] += 1
        stat["assignments"] += len(all_plans)
        stat["rows"] += len(rows)
        stat["assigned_shares"] += sum(q for m, q in rows)
        tied = sum(t == optimum for t, _, _ in all_plans.values()) > 1
        stat["ties"] += tied
        stat["ties_positive_fee"] += tied and h > 0
        stat["positive_fee_deadlines"] += h > 0 and time > 0
        stat["extra_paid_roles_cases"] += cost > min_cost
        stat["extra_control_bytes"] += cost-min_cost
        stat["positive_repeated_class_cases"] += any(
            cnt > 1 for cnt in Counter(row for row in rows if row[1]).values())
        if data is not None:
            out = dp(data)
            self.assertTrue(out["feasible"])
            self.assertEqual(tuple(out["stripe_roles"]), canonical)
            self.assertEqual(out["finish_ns"], optimum)
            self.assertEqual(out["logical_bytes"], min_cost)
            self.assertEqual(out["role_requests"], [
                sum((1 << i) for i, m in enumerate(canonical) if j in providers(m, 3))
                for j in range(3)])
            stat["dp_comparisons"] += 1
        return dict(time_ns=time, grouped_masks=assigned, grouped_bytes=cost,
                    fewest_roles_masks=list(canonical), fewest_roles_bytes=min_cost,
                    witness_t_minus_one=witness)

    def compare_three(self, family, b, h, links, live, raw):
        links_data = [dict(domain=str(j), bytes_per_second=r, start_ns=d)
                      for j, (r, d) in enumerate(links)]
        data = dict(live=live, links=links_data, control_bytes=h, stripes=[
            dict(placed=m, cached=c, share_bytes=b) for m, c in raw])
        rows = [(live & m & ~c, max(0, 2-c.bit_count())) for m, c in raw]
        return self.compare(family, b, h, links, rows, data)

    def test_pairs(self):
        # All 20 legal single-row (mask, demand) pairs, including eight zero-demand rows.
        alphabet = all_rows(3)
        self.assertEqual(len(alphabet), 20)
        for rows in product(alphabet, repeat=2):
            self.compare("pairs_equal", 2, 0, SYMM, rows)
            self.compare("pairs_mixed", 17, 78, MIXED, rows)

    def test_interleaved(self):
        alphabet = all_rows(3)
        for a, b in product(alphabet, repeat=2):
            if a[1]:
                self.compare("interleaved", 11, 7, MIXED, (a, b, a))

    def test_expansion(self):
        for n in (1, 2, 3, 4):
            links = ((NS, 0),) * n
            for q in range(1, n+1):
                # Repeated nonadjacent rows, zero demand, and one singleton.
                x = ((1 << n)-1, q)
                rows = (x, (0, 0), x, (1, 1), x, x)
                self.compare("wrap", 3, 9, links, rows)

    def test_forced_allocations(self):
        # At t=1 ns, a byte rate of c*NS permits exactly c one-byte shares.
        # For desired zero capacity, a 1 ns startup makes the first byte late.
        for n in range(1, 5):
            for m in range(1, 4):
                for supply in product(range(m+1), repeat=n):
                    q, remainder = divmod(sum(supply), m)
                    if q and not remainder:
                        links = tuple((NS*c, 0) if c else (NS, 1) for c in supply)
                        rows = (((1 << n)-1, q),)*m
                        case = self.compare("forced", 1, 0, links, rows)
                        self.assertEqual(case["time_ns"], 1)
                        masks = case["grouped_masks"]
                        self.assertEqual(tuple(sum(j in providers(mask, n) for mask in masks)
                                               for j in range(n)), supply)

    def test_three_cache_control(self):
        # Positive tuples only. Some share the same reduced rows after intersecting live roles.
        for live in (3, 5, 6, 7):
            raw = [(m, c) for m, c in product(range(8), repeat=2)
                   if (c | (m & live)).bit_count() >= 2]
            for first in raw:
                self.compare_three("cached", 17, 78, MIXED, live,
                                   (first, (7, 0), (7, 1), first))

    def test_charge_and_tie(self):
        # Same optimal deadline does not imply the same number of active roles.
        case = self.compare_three("fee", 2, 8, SYMM, 7, ((7, 0), (6, 0)))
        self.assertEqual([case[k] for k in ("time_ns", "grouped_bytes", "fewest_roles_bytes")],
                         [12, 32, 24])
        self.examples["time_tie"] = case
        for control in (0, 8):
            links = ((NS, 0), (NS, 0), (800_000_000, 0))
            case = self.compare_three("fee", 2, control, links, 7, ((7, 0),)*3)
            self.assertEqual(case["time_ns"], 14 if control else 5)
            self.examples[f"control_{control}"] = case


if __name__ == "__main__":
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Exhaustive))
    if not result.wasSuccessful():
        sys.exit(1)
    print(json.dumps(dict(sources=PINS, tests=result.testsRun, families=Exhaustive.counters,
                          total=sum(Exhaustive.counters.values(), Counter()),
                          examples=Exhaustive.examples), indent=2, sort_keys=True))
