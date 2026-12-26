"""Reconstruct all losses and count messages without the deployed selector."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import unittest

BASE = Path(__file__).parent
FAMILIES = {"any": (0, 1, 1, 1), "one": (0, 1, 0, 0), "parity": (0, 1, 0, 1)}


def data():
    return json.loads((BASE/"results.json").read_text())


def cases():
    for group in combinations(range(6), 3):
        points = [sum((x >> i) & 1 for i in group) for x in range(64)]
        for name, f in FAMILIES.items():
            for y in (0, 1):
                yield name, y, [y ^ f[3] ^ f[v] for v in points]


def panel():
    tasks = [x for x in range(64) if x.bit_count() in (3, 4, 5) and x != 7]
    return [7]+sorted(tasks, key=lambda x: (17*x+5) % 64)


def screening(rounds):
    # Counterfactual extension. Only two responses: keep or decline the existing answer.
    rows = [row for _, label, row in cases() if label]
    columns = [sum(row[x] << i for i, row in enumerate(rows))
               for x in range(63) if x.bit_count() <= 2]
    levels = {}
    for i, row in enumerate(rows):
        gain = sum(2*row[x]-1 for x in panel())
        levels[gain] = levels.get(gain, 0) | (1 << i)

    choice = {}

    @lru_cache(maxsize=65536)
    def best(group):
        value = upper = 0
        for gain, block in levels.items():
            amt = -gain*rounds*(group & block).bit_count()
            value += amt
            upper += max(amt, 0)
        result = max(value, 0)
        minimum = group.bit_count()
        if result+minimum >= upper:
            return result
        for bits in columns:
            yes = group & bits
            price = minimum+yes.bit_count()
            if yes and yes != group and result+price < upper:
                candidate = best(yes)+best(group ^ yes)-price
                if candidate > result:
                    choice[group] = (yes, price)
                    result = candidate
        return result

    def walk(group):
        if group not in choice:
            negative = (group & levels[-3]).bit_count()
            mixed = 0 < negative < group.bit_count()
            return 0, 0, int(mixed)
        yes, cost = choice[group]
        a, b, m = walk(yes)
        c, d, n = walk(group ^ yes)
        return 1+max(a, c), cost+b+d, m+n

    root = (1 << len(rows))-1
    result = best(root)
    certificate = walk(root)
    best.cache_clear()
    return (result, *certificate)


class Audit(unittest.TestCase):
    def test_repetition_boundary(self):
        self.assertEqual(screening(5), (0, 0, 0, 1))
        self.assertEqual(screening(6), (60, 6, 300, 0))

    def test_losses(self):
        raw = data()
        cold = raw["arms"]["cold"]
        self.assertEqual(cold["service"]["reads"], 7380)
        self.assertFalse(cold["frames"])
        for interrupted in (False, True):
            key = "_stop" if interrupted else ""
            hist = defaultdict(Counter)
            handoff_miss = 0
            for family, label, row in cases():
                gain = -1-label
                for j, x in enumerate(panel(), 1):
                    if label and (not interrupted or (j < 33 and j not in (5, 10, 15, 20))):
                        gain += 2*row[x]-1
                        handoff_miss += int(interrupted and j == 25 and not row[x])
                for k in ("total", f"label_{label}", f"class_{family}_{label}"):
                    hist[k][str(gain)] += 1
            for k, expected in hist.items():
                observed = raw["pairs"]["prior"+key][k]
                self.assertEqual(observed["gains"], dict(expected))
                self.assertEqual(observed["net"], sum(int(d)*n for d, n in expected.items()))
            net = raw["pairs"]["prior"+key]["total"]["net"]
            for arm in ("answer", "hand", "native", "late"):
                block = raw["arms"][arm+key]
                self.assertEqual(block["feedback"]["feedback_n"], 120)
                self.assertEqual(block["teaching"]["reads"], 180)
                service = block["service"]
                self.assertEqual(service["reads"]+180+net, 7380)
                self.assertEqual(service["tasks"], 4920)
                self.assertEqual(service["handoff_miss"], handoff_miss)

    def test_frames(self):
        raw = data()["arms"]
        for key, arm in raw.items():
            if key == "cold":
                continue
            pause = key.endswith("_stop")
            late = key.startswith("late")
            counts = {"initial": 4920, "handoff": 60*(28 if pause else 41)}
            if not late:
                counts.update(proposal=60*(31 if pause else 41),
                              dispatch=60*(30 if pause else 41),
                              tool=60*(29 if pause else 41))
            self.assertEqual(set(arm["frames"]), set(counts))
            for stage, expected in counts.items():
                f = arm["frames"][stage]
                self.assertEqual((f["n"], f["sent"], f["received"]), (expected,)*3)
            if pause:
                self.assertEqual(arm["events"]["withdrawn"], 120)
                self.assertEqual(arm["events"]["denied"], 600)
                self.assertEqual(arm["events"]["allowed"], 600)
                self.assertEqual(arm["service"].get("discarded", 0), 0 if late else 180)
            if key.startswith("native"):
                self.assertEqual(arm["execution"]["bind"]["predict"]["n"],
                                 120*(31 if pause else 41))
            else:
                self.assertFalse(arm["execution"])
            self.assertEqual(arm["endpoint"]["sent"]+arm["endpoint"]["received"], 360)

    def test_proof(self):
        witness = json.loads((BASE/"proof.json").read_text())
        rows = [(name, row) for name, label, row in cases() if label]
        choices = tuple(x for x in range(63) if x not in panel())
        fixed = witness["fixed"]
        observed = defaultdict(set)
        for name, row in rows:
            gain = sum(2*row[x]-1 for x in panel())
            self.assertEqual(gain, {"any": 39, "one": 17, "parity": -3}[name])
            observed[tuple(row[x] for x in fixed)].add(gain < 0)
        self.assertEqual(max(map(len, observed.values())), 1)
        self.assertEqual(witness["avoidable"], 60)
        self.assertEqual(witness["first_min_reads"], min(
            sum(1+row[x] for _, row in rows) for x in choices))
        self.assertEqual(witness["fixed_reads"], sum(
            1+row[x] for _, row in rows for x in fixed))

        # Independent dynamic program on disjoint sets of row indices.
        columns = [frozenset(i for i, (_, row) in enumerate(rows) if row[x]) for x in choices]
        bad = frozenset(i for i, (name, _) in enumerate(rows) if name == "parity")
        impossible = 10000

        @lru_cache(maxsize=65536)
        def price(group, depth):
            if group <= bad or group.isdisjoint(bad):
                return 0
            if not depth:
                return impossible
            best = impossible
            for col in columns:
                hit = group & col
                if not hit or hit == group:
                    continue
                a = price(hit, depth-1)
                if a < best:
                    b = price(group-hit, depth-1)
                    best = min(best, a+b+len(group)+len(hit))
            return best

        full = frozenset(range(len(rows)))
        self.assertEqual(witness["decision"]["depth"], 5)
        self.assertEqual(price(full, 4), impossible)
        self.assertEqual(price(full, 5), 319)
        price.cache_clear()


if __name__ == "__main__":
    unittest.main()
