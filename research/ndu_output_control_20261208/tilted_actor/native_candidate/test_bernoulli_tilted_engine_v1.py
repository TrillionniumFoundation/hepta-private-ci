"""Trace-level checks for callback ownership, full cost and cap semantics."""

import unittest

from bernoulli_tilted_engine_v1 import Proposal, TiltedActorSampler


class ScriptedLaw:
    def __init__(self, coins):
        self.coins = list(coins)
        self.events = []
        self.proposals = []
        self.boundaries = []

    def propose(self, state, call_id, outer):
        self.proposals.append((state, call_id, outer))
        return Proposal(state + (call_id,), str(call_id), ("score", call_id) if outer else None)

    def leaf(self, state, call_id):
        self.boundaries.append((state, call_id))
        return .5

    def coin(self, probability, call_id, role):
        expected_role, result = self.coins.pop(0)
        if expected_role != role:
            raise AssertionError((expected_role, role, probability, call_id))
        return result

    def sampler(self, cap, **overrides):
        callbacks = {"proposal": self.propose, "leaf_probability": self.leaf,
                     "coin": self.coin, "terminal": lambda state: False,
                     "emit": self.events.append, **overrides}
        return TiltedActorSampler(primitive_cap=cap, **callbacks)


class EngineTraceTests(unittest.TestCase):
    def test_rejection_keeps_original_state_and_race_phase(self):
        law = ScriptedLaw([("outer_race", True), ("leaf", False), ("leaf", True)])
        result = law.sampler(10).sample((), 1)
        self.assertEqual((result.status, result.primitives, result.proposals, result.leaf_queries),
                         ("complete_fixed_boundary", 4, 2, 2))
        self.assertEqual(law.proposals, [((), 1, True), ((), 3, True)])
        self.assertEqual(tuple(e.score_token for e in result.gradient_edges), (("score", 3),))
        self.assertEqual(law.coins, [])

    def test_internal_failed_subtree_is_charged_but_never_scored(self):
        law = ScriptedLaw([("outer_race", False), ("leaf", False),
                           ("oracle_failure_stop", False), ("leaf", True)])
        result = law.sampler(10).sample((), 2)
        self.assertEqual((result.status, result.primitives, result.proposals, result.leaf_queries),
                         ("complete_auxiliary_kill", 5, 3, 2))
        self.assertEqual(law.proposals, [((), 1, True), ((1,), 2, False), ((1,), 4, False)])
        self.assertEqual(result.gradient_edges, ())
        self.assertEqual(law.coins, [])

    def test_global_cap_discards_whole_gradient_after_an_accepted_prefix(self):
        law = ScriptedLaw([("outer_race", True), ("leaf", True), ("outer_race", True)])
        result = law.sampler(4).sample((), 2)
        self.assertEqual((result.status, result.primitives, result.completed_outer_edges),
                         ("primitive_cap_zero_gradient", 4, 1))
        self.assertEqual(result.gradient_edges, ())
        self.assertEqual(law.proposals, [((), 1, True), ((1,), 2, False), ((1,), 4, True)])
        self.assertEqual(law.boundaries, [((1, 2), 3)])
        self.assertTrue(any(e["kind"] == "primitive_cap" and e["next_kind"] == "leaf" for e in law.events))
        self.assertEqual(law.coins, [])

    def test_outer_future_is_a_fresh_query_not_an_internal_success_tree(self):
        law = ScriptedLaw([("outer_race", True), ("leaf", True),
                           ("outer_race", True), ("leaf", True)])
        result = law.sampler(10).sample((), 2)
        self.assertEqual(result.primitives, 5)
        self.assertEqual(result.final_state, (1, 4))
        self.assertEqual(law.boundaries, [((1, 2), 3), ((1, 4), 5)])
        self.assertEqual(tuple(e.score_token for e in result.gradient_edges), (("score", 1), ("score", 4)))

    def test_original_callback_failure_is_not_cap_or_partial_success(self):
        law = ScriptedLaw([("outer_race", True)])
        def fail(state, call_id, outer):
            raise ArithmeticError("original numerical failure")
        sampler = law.sampler(10, proposal=fail)
        with self.assertRaisesRegex(ArithmeticError, "original numerical failure"):
            sampler.sample((), 1)
        self.assertEqual((sampler.primitives, sampler.proposals, sampler.leaves), (1, 1, 0))
        self.assertFalse(any(e["kind"] == "path_finished" for e in law.events))

    def test_initial_fixed_boundary_has_zero_actor_gradient_and_work(self):
        law = ScriptedLaw([])
        sampler = law.sampler(10, terminal=lambda state: True)
        result = sampler.sample((), 2)
        self.assertEqual((result.primitives, result.gradient_edges, result.status),
                         (0, (), "complete_fixed_boundary"))
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            sampler.sample((), 2)


if __name__ == "__main__":
    unittest.main()
