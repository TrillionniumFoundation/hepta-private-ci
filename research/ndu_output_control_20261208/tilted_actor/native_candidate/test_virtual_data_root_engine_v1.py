"""Scripted global-root ownership and budget traces; no RNG or neural calls."""

import unittest

from bernoulli_tilted_engine_v1 import PrimitiveCapReached, Proposal
from virtual_data_root_engine_v1 import GlobalDataRootSampler, PublicRoot


class ScriptedLaw:
    def __init__(self, coins):
        self.coins = list(coins)
        self.events, self.roots, self.proposals, self.leaves = [], [], [], []

    def public_root(self, call_id):
        state = ("public-" + str(call_id),)
        self.roots.append((call_id, state))
        return PublicRoot(state, state[0])

    def proposal(self, state, call_id, outer):
        self.proposals.append((state, call_id, outer))
        return Proposal(state + (call_id,), str(call_id), ("score", call_id) if outer else None)

    def leaf(self, state, call_id):
        self.leaves.append((state, call_id))
        return .5

    def coin(self, probability, call_id, role):
        expected, value = self.coins.pop(0)
        if role != expected:
            raise AssertionError((expected, role, probability, call_id))
        return value

    def engine(self, cap, **overrides):
        callbacks = {"public_root": self.public_root, "proposal": self.proposal,
            "leaf_probability": self.leaf, "coin": self.coin,
            "terminal": lambda state: False, "emit": self.events.append, **overrides}
        return GlobalDataRootSampler(primitive_cap=cap, **callbacks)


class GlobalRootTraceTests(unittest.TestCase):
    def test_rejected_classes_and_fresh_outer_share_all_ids_and_costs(self):
        law = ScriptedLaw([("leaf", False), ("oracle_failure_stop", True),
                           ("leaf", True), ("outer_race", True), ("leaf", True)])
        result = law.engine(20).sample_global(1)
        self.assertEqual((result.primitives, result.public_root_queries, result.content_proposals, result.leaf_queries),
                         (8, 2, 3, 3))
        self.assertEqual(law.proposals, [(("public-1",), 2, False),
            (("public-4",), 5, False), (("public-4",), 7, True)])
        self.assertEqual(result.final_state, ("public-4", 7))
        self.assertEqual(tuple(edge.score_token for edge in result.gradient_edges), (("score", 7),))
        ids = [event["call_id"] for event in law.events if event["kind"] == "primitive_started"]
        self.assertEqual(ids, list(range(1, 9)))
        self.assertEqual(law.coins, [])

    def test_content_kill_does_not_return_any_virtual_or_inner_token(self):
        law = ScriptedLaw([("leaf", True), ("outer_race", False), ("leaf", True)])
        result = law.engine(10).sample_global(1)
        self.assertEqual((result.status, result.primitives, result.gradient_edges),
                         ("complete_auxiliary_kill", 5, ()))
        self.assertEqual(result.final_state, ("public-1",))
        self.assertEqual(law.coins, [])

    def test_cap_before_any_class_acceptance_preserves_work_and_zero_gradient(self):
        law = ScriptedLaw([])
        sampler = law.engine(2)
        result = sampler.sample_global(1)
        self.assertEqual((result.status, result.primitives, result.public_root_queries,
            result.content_proposals, result.leaf_queries, result.completed_outer_edges, result.gradient_edges),
            ("primitive_cap_zero_gradient", 2, 1, 1, 0, 0, ()))
        self.assertIsNone(result.final_state)
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            sampler.sample_global(1)

    def test_cap_after_accepted_content_prefix_discards_whole_gradient(self):
        law = ScriptedLaw([("leaf", True), ("outer_race", True), ("leaf", True), ("outer_race", True)])
        result = law.engine(8).sample_global(2)
        self.assertEqual((result.status, result.primitives, result.completed_outer_edges, result.gradient_edges),
                         ("primitive_cap_zero_gradient", 8, 1, ()))
        self.assertEqual(result.final_state, ("public-1", 5))
        self.assertEqual(law.leaves, [(("public-1", 2, 3), 4), (("public-1", 5, 6), 7)])
        self.assertEqual(law.coins, [])

    def test_zero_content_horizon_still_uses_the_declared_global_data_law(self):
        law = ScriptedLaw([("leaf", True)])
        sampler = law.engine(3)
        result = sampler.sample_global(0)
        self.assertEqual((result.primitives, result.public_root_queries, result.content_proposals,
            result.leaf_queries, result.gradient_edges), (2, 1, 0, 1, ()))
        with self.assertRaisesRegex(RuntimeError, "sample_global"):
            sampler.sample((), 0)

    def test_foreign_cap_callback_failure_is_not_a_declared_cap(self):
        law = ScriptedLaw([])
        error = PrimitiveCapReached("external callback failure")
        def fail(_call_id):
            raise error
        with self.assertRaises(PrimitiveCapReached) as caught:
            law.engine(10, public_root=fail).sample_global(1)
        self.assertIs(caught.exception, error)
        self.assertFalse(any(event["kind"] == "global_path_finished" for event in law.events))

    def test_invalid_public_root_is_an_original_callback_failure(self):
        law = ScriptedLaw([])
        with self.assertRaisesRegex(ValueError, "Public root"):
            law.engine(10, public_root=lambda call_id: Proposal((), str(call_id), None)).sample_global(1)
        self.assertFalse(any(event["kind"] == "global_path_finished" for event in law.events))


if __name__ == "__main__":
    unittest.main()
