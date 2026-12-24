import json
from pathlib import Path
import unittest
import numpy as np

from . import coverage as c
from .features import TEXT
from .retail import View, LABELS, EMAIL
from .fit import winner
from prefix import Q


class Coverage(unittest.TestCase):
    def test_declared_basis_covers_exactly_nineteen_states(self):
        initial = [View(0, "", True, False, ""), View(0, "", False, True, ""),
                   View(1, "", False, True, "")]
        later = [View(2, t, True, False, s) for t in TEXT["feedback"].values() for s in c.STATUS]
        self.assertEqual(set(map(c.index, initial+later)), set(range(19)))
        for v in initial+later:
            self.assertEqual(sum(c.basis(v)), 1)

    def test_unknown_and_conflicting_phrases_abstain(self):
        for scenario in ("novel", "conflicting"):
            for t in c.REQUESTS[scenario]:
                v = View(2, t, True, False, "pending")
                self.assertIsNone(c.index(v))
                self.assertEqual(sum(c.basis(v)), 0)
        with self.assertRaises(ValueError):
            c.index(View(0, "", True, True, ""))

    def test_matches_full_regularized_fit(self):
        pairs = [(j, j % len(LABELS)) for j in range(19)]*2 + [(0, EMAIL)]
        head = np.asarray(c.estimate(pairs)[0])
        x = np.eye(64)[[j for j, _ in pairs]]
        y = np.eye(8)[[a for _, a in pairs]]
        expected = np.linalg.solve(x.T@x+4*np.eye(64), x.T@y)
        np.testing.assert_array_equal(head[:, :-1], np.rint(Q*expected.T))
        self.assertEqual(winner(head[:, -1]), -1)

    def test_irreconcilable_and_bad_rows_fail_closed(self):
        for pairs in ([(1, 2), (1, 3)], [(19, 3)], [(0, True)], [(None, 1)]):
            with self.assertRaises(ValueError):
                c.estimate(pairs)

    def test_all_denominators_and_memory_agreement(self):
        for entry in json.loads(Path(__file__).with_name("results_B.json").read_bytes()).values():
            self.assertEqual(entry["results"]["table"], entry["results"]["coverage"])
            for arm in entry["results"].values():
                self.assertEqual(sum(arm["terminal"].values()), 2156)
                self.assertEqual(arm["unauthorized_effects"], 0)
            for point in entry["clarification"].values():
                self.assertLessEqual(point["answered"], point["asked"])
                self.assertEqual(point["attempts"], 2156)
