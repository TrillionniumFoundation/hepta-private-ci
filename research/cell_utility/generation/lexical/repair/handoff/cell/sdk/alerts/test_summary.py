"""Exact comparisons do not need held events."""
import unittest

from .summary import prices


class Breakpoints(unittest.TestCase):
    def test_bounds(self):
        costs = dict(off=(0, 0, 0), rule=(6, 3, 4), copy=(6, 3, 4), lower=(6, 3, 5), flat=(3, 0, 4))
        wins = prices(costs)
        self.assertNotIn("lower", wins)
        self.assertEqual(wins["rule"], wins["copy"])
        self.assertEqual(wins["rule"], dict(false=["0", "1"], byte=["0", "3/2"]))
        self.assertEqual(wins["flat"], dict(false=["1", None], byte=["0", "3/4"]))
        self.assertEqual(wins["off"], dict(false=["0", None], byte=["3/4", None]))

    def test_non_dominated_may_never_win(self):
        costs = dict(off=(0, 0, 0), high=(10, 5, 10), medium=(4, 3, 5), tie=(5, 3, 5), face=(5, 2, 5))
        winners = prices(costs)
        self.assertIn("face", winners)
        self.assertNotIn("tie", winners)
        self.assertNotIn("medium", winners)
        costs["face"] = (5, 2, 6)
        # At c=0.5u, the three active costs tie. "face" wins strictly if c<0.5u.
        self.assertIn("face", prices(costs))
        costs["face"] = (5, 2, 5)
        costs["high"] = (10, 4, 10)
        self.assertNotIn("face", prices(costs))
