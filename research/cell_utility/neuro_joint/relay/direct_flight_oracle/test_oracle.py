from itertools import product
import unittest
from ..direct_flight_period.observed import Observation
from ..direct_flight_period.rollout import deploy
from .graph import Arc, UNIT, build, solve


class Branches(unittest.TestCase):
    def test_noninvariant_within_protocol(self):
        class Source:
            def selected(self, q, arm):
                if q == (0, 0):
                    facts = {1: 1}
                elif q == (1, 1):
                    facts = {1: 9} if arm == 0 else {2: 1}
                else:
                    facts = {}
                return Observation(None, facts, 0, 0, "fixture")
        batches = [[((step, i), 3 if (step, i) == (1, 1) else 0, i) for i in range(8)]
                   for step in range(48)]
        immediate = deploy(Source(), (0,)*8, batches, 1, False)
        delayed = deploy(Source(), (0,)*8, batches, 2, True)
        self.assertEqual((immediate.actions[9], delayed.actions[9]), (0, 1))
        self.assertEqual(immediate.end, (8,)*8)
        self.assertEqual(delayed.end, (72,)*8)

    def test_nongreedy_ties(self):
        def step(day, state, action):
            if day == 0:
                return Arc(action, 70, (1-action, 0))
            return Arc(0, 70, (0, 2*state) if action else (2*state, 0))

        for reverse in (False, True):
            graph = build(0, [1, 2], [0, 1], step, reverse)
            winner, upper = solve(graph, 1)
            self.assertEqual(winner.value, 2*UNIT-140)
            self.assertEqual(winner.value, upper)
            self.assertEqual(winner.count, 2)
            self.assertEqual(winner.path, (1, 0))
            self.assertEqual(winner.low, (-140, -140))
            self.assertEqual(winner.high, (4*UNIT-140, 4*UNIT-140))
            limited = build(0, [1, 2], [0, 1], step, reverse, width=1)
            loss, bound = solve(limited, 1)
            self.assertEqual(limited.omitted, 2)
            self.assertLess(loss.value, upper)
            self.assertGreaterEqual(bound, upper)

    def test_exhaustive(self):
        options = [3, 1, 2]
        depth = 5

        def step(day, state, action):
            a = 8*(day+1)+state+action
            return Arc(a % 7, 70+action, (a % 2, a % 3))
        for rate in (0, 1, 10):
            paths = []
            for path in product(options, repeat=depth):
                x, charge = 0, 0
                wins = [0, 0]
                for day, k in enumerate(path):
                    arc = step(day, x, k)
                    x = arc.end
                    charge += arc.wire*rate
                    wins = [a+b for a, b in zip(wins, arc.wins)]
                paths.append((UNIT*sum(wins)-charge, path, [2*UNIT*w-charge for w in wins]))
            best = max(v for v, _, _ in paths)
            opt = [x for x in paths if x[0] == best]
            for width, cap in [(64, 4096), (64, 15), (64, 39), (2, 100)]:
                graph = build(0, [3]*depth, options, step, True, width, cap)
                winner, ub = solve(graph, rate)
                self.assertLessEqual(winner.value, best)
                self.assertGreaterEqual(ub, best)
                self.assertEqual(graph.omitted+sum(graph.terminal.values()), len(paths))
                self.assertLessEqual(graph.facts()["transitions_total"], cap)
                if width == 64 and cap == 4096:
                    self.assertEqual(winner.count, len(opt))
                    self.assertEqual(winner.path, opt[0][1])
                    self.assertEqual(winner.low, tuple(map(min, zip(*(r[2] for r in opt)))))
                    self.assertEqual(winner.high, tuple(map(max, zip(*(r[2] for r in opt)))))
                    self.assertEqual(graph.omitted, 0)
