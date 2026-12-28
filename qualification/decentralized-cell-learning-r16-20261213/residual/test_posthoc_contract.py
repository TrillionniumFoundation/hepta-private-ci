"""Post-hoc refusal retention and strict dual-bound regression checks."""
from collections import Counter
import unittest

import numpy as np

from dual_guard import decide_dual
from posthoc_refine import refine_selected
from residual_guard import IntegerRidgeState


class PosthocContract(unittest.TestCase):
    def setUp(self):
        self.state = IntegerRidgeState(2, 2, 1)
        self.state.add([0], np.array([[1, 0]], dtype=np.uint8), np.array([0]))
        self.query = np.array([[0, 1]], dtype=np.uint8)
        self.wrong = np.array([[.5, 0.], [0., 1.]])

    def test_query_direction_bound_equality_is_refusal(self):
        # Ideal query scores tie at zero; proposed1 is wrong. A zero dual
        # proposal gives c^2*lambda^2 == ||e||^2*||r||^2, never strict dominance.
        for profile in ('binary64_exact', 'q24_exact'):
            decision = decide_dual(self.state, self.wrong, self.query, profile,
                                   lambda g, b: np.zeros_like(b))[0]
            self.assertIsNone(decision.action)
            self.assertEqual(decision.proposed, 1)

    def test_primal_error_nonfinite_and_changed_refusal_are_retained(self):
        def broken(g, b):
            raise np.linalg.LinAlgError('deliberate test error')
        for solver in (broken, lambda g, b: np.full_like(b, np.nan), np.linalg.solve):
            costs = Counter()
            outcome = refine_selected(self.state, self.query, 'q24_exact', solver, [1], costs)
            self.assertEqual(len(outcome), 1)
            self.assertIsNone(outcome[0][0].action)
            self.assertFalse(outcome[0][1])
            self.assertGreater(sum(costs.values()), 0)

    def test_dual_failure_is_counted_after_reproducing_original_refusal(self):
        calls = 0
        def solver(g, b):
            nonlocal calls
            calls += 1
            if calls == 1:
                return self.wrong.copy()
            raise np.linalg.LinAlgError('deliberate dual failure')
        outcome = refine_selected(self.state, self.query, 'q24_exact', solver, [1], Counter())
        decision, reproduced = outcome[0]
        self.assertTrue(reproduced)
        self.assertIsNone(decision.action)
        self.assertEqual(decision.reason, 'dual_proposal_rejected:LinAlgError')


if __name__ == '__main__':
    unittest.main(verbosity=2)
