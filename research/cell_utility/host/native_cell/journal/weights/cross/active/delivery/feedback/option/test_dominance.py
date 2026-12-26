"""Aggregate recheck and an extra all-prices dominance certificate."""
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import unittest

from .audit import INDICES, MENU, TABLE, TARGET, split
from .ordinary import analyze


def conditioned_loss(group, xs, i, extra=None, start=0):
    # Group by observable history just before each action. The extra observation
    # becomes visible before task start. No group ever sees the current answer.
    result = 0
    for j in range(i, len(xs)):
        cells = defaultdict(lambda: [0, 0])
        for h in group:
            row = TABLE[h]
            history = tuple(row[x] for x in xs[i:min(j, 3)])
            if extra is not None and j >= start:
                history += (row[extra],)
            cells[history][row[xs[j]]] += 1
        result += sum(min(counts) for counts in cells.values())
    return result


def gaps(xs):
    margin = defaultdict(list)

    def visit(group, i):
        cold = conditioned_loss(group, xs, i)
        if i == 3:
            best = max(cold-conditioned_loss(group, xs, i, xs[j], j+1)
                       for j in range(3, len(xs)))
        else:
            # Spend exactly one extra authorization on every path below this state.
            best = sum(visit(child, i+1) for child in split(group, xs[i]) if child)
        teach = max(cold-conditioned_loss(group, xs, i, q, i)
                    -sum(1+TABLE[h][q] for h in group) for q in MENU)
        margin[i].append(best-teach)
        return best
    value = visit(INDICES, 0)
    return value, [(len(margin[j]), min(margin[j])) for j in range(4)]


class Dominance(unittest.TestCase):
    def test_every_prefix(self):
        self.assertEqual(gaps(TARGET[:20]), (118, [(1, 138), (2, 69), (4, 16), (8, 4)]))
        self.assertEqual(gaps(TARGET[20:]), (116, [(1, 188), (2, 94), (4, 17), (8, 5)]))

    def test_fees_and_commitments(self):
        result = json.loads(Path(__file__).with_name("ordinary.json").read_text())
        self.assertEqual(analyze(), result)
        for epoch in result["epochs"].values():
            arms = epoch["arms"]
            for key in ("matched", "later", "same", "deferred", "committed", "frozen"):
                self.assertEqual(arms[key]["approved"], arms["paid"]["approved"])
            self.assertEqual(arms["frozen"]["net"], 0)
            self.assertEqual(arms["matched"]["net"], arms["later"]["net"])
            for price in epoch["prices"].values():
                self.assertEqual(price["normal"], price["either"])
                self.assertGreaterEqual(Fraction(price["normal"]["saved"]),
                                        Fraction(price["paid"]["saved"]))


if __name__ == "__main__":
    unittest.main()
