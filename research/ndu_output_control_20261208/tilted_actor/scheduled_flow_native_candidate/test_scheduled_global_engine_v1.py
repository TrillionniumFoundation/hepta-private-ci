"""Scripted semantic traces: no stochastic draws, Torch or native callbacks."""

from collections import defaultdict
import hashlib
from pathlib import Path
import sys
import unittest

import scheduled_global_engine_v1 as new


PARENT = Path(__file__).resolve().parents[1] / "bernoulli_actor_native_candidate"
PINS = {
    "virtual_data_root_engine_v1.py": "1d1a11e7f04b4aac9c62ce37a53d273ea067e65955870f1a02eed937a7000430",
    "bernoulli_tilted_engine_v1.py": "610deeb30cc287645b6f391869df5056fb0a7625c620b6d15a5252cc2d09070e",
}
for name, pin in PINS.items():
    if hashlib.sha256((PARENT / name).read_bytes()).hexdigest() != pin:
        raise RuntimeError("The original half-profile reference source changed")
sys.path.insert(0, str(PARENT))
import virtual_data_root_engine_v1 as old


class Script:
    def __init__(self, module, horizon, coins):
        self.module, self.horizon = module, horizon
        self.coins = {role: list(values) for role, values in coins.items()}
        self.events, self.calls, self.proposals, self.coin_rows = [], [], [], []

    def public(self, call_id):
        state = (0, ("public", call_id))
        self.calls.append((call_id, "public", state))
        return self.module.PublicRoot(state, repr(state))

    def proposal(self, state, call_id, outer):
        child = (state[0]+1, (*state[1], call_id))
        self.calls.append((call_id, "proposal", child))
        self.proposals.append((state, child, call_id, outer))
        proposal = old.parent.Proposal if self.module is old else new.Proposal
        return proposal(child, repr(child), ("score", call_id) if outer else None)

    def leaf(self, state, call_id):
        if state[0] != self.horizon:
            raise AssertionError("The original prefix reached the wrong boundary")
        self.calls.append((call_id, "leaf", state))
        return .75

    def coin(self, probability, call_id, role):
        self.coin_rows.append((probability, call_id, role))
        if not self.coins.get(role):
            raise AssertionError("An unregistered coin was requested")
        return self.coins[role].pop(0)

    def sampler(self, betas, cap=100):
        kwargs = dict(primitive_cap=cap, public_root=self.public, proposal=self.proposal,
                      leaf_probability=self.leaf, coin=self.coin,
                      terminal=lambda state: state[0] == self.horizon, emit=self.events.append)
        if self.module is old:
            return old.GlobalDataRootSampler(**kwargs)
        return new.ScheduledGlobalSampler(betas=betas, **kwargs)

    def complete(self, result):
        if any(self.coins.values()):
            raise AssertionError("A declared scripted coin was not consumed")
        if [row[0] for row in self.calls] != list(range(1, result.primitives+1)):
            raise AssertionError("A primitive was not included exactly once")


def projection(events):
    fields = ("kind", "call_id", "operation", "parent_call_id", "role", "probability", "result",
              "public_identity", "edge_identity", "outer", "status", "phase", "primitive_count",
              "completed_outer_edges", "gradient_edges", "public_root_queries", "content_proposals", "leaf_queries")
    return [{key: row[key] for key in fields if key in row}
            | ({"remaining": row["remaining"]} if row["kind"] == "primitive_started" else {})
            for row in events]


class ScheduledTraceTests(unittest.TestCase):
    def test_half_exact_legacy_trace_and_fresh_future(self):
        coins = {"leaf": [False, True, False, True, True],
                 "oracle_failure_stop": [False, True], "outer_race": [False, True, True]}
        scripts = [Script(module, 2, coins) for module in (old, new)]
        legacy = scripts[0].sampler((.5, .5)).sample_global(2)
        result = scripts[1].sampler((.5, .5)).sample_global()
        for script, answer in zip(scripts, (legacy, result), strict=True):
            script.complete(answer)
        self.assertEqual(projection(scripts[0].events), projection(scripts[1].events))
        self.assertEqual(scripts[0].calls, scripts[1].calls)
        self.assertEqual((result.primitives, result.content_proposals, result.leaf_queries), (14, 8, 5))
        outer = [row for row in scripts[1].proposals if row[3]]
        self.assertEqual(outer[0][0], scripts[1].calls[0][2])
        self.assertEqual(outer[0][0], outer[1][0])
        self.assertNotEqual(outer[1][1], scripts[1].proposals[0][1])

    def test_beta_one_factory_has_no_internal_retry(self):
        script = Script(new, 2, {"leaf": [False, True, True, True],
                                 "oracle_failure_stop": [True, True], "outer_race": [True, True]})
        result = script.sampler((1, 1)).sample_global(); script.complete(result)
        self.assertEqual((result.public_root_queries, len(result.gradient_edges)), (2, 2))
        self.assertFalse(any(row["kind"] == "oracle_retry" for row in script.events))
        self.assertTrue(all(p == 1 for p, _, role in script.coin_rows if role != "leaf"))

    def test_mixed_schedule_uses_current_depth_not_child(self):
        script = Script(new, 2, {"leaf": [False, True, False, True, True],
                                 "oracle_failure_stop": [True, False, True], "outer_race": [False, True, True]})
        result = script.sampler((.25, .75)).sample_global(); script.complete(result)
        observed = defaultdict(list)
        for probability, _, role in script.coin_rows:
            observed[role].append(probability)
        self.assertEqual(observed["oracle_failure_stop"], [.75, .25, .75])
        self.assertEqual(observed["outer_race"], [.25, .25, .75])
        self.assertEqual(result.beta_schedule, (.25, .75))
        self.assertEqual(result.status, "complete_fixed_boundary")

    def test_cap_after_one_edge_clears_whole_gradient(self):
        script = Script(new, 2, {"leaf": [True, True], "outer_race": [True]})
        result = script.sampler((.5, .5), cap=7).sample_global(); script.complete(result)
        self.assertEqual(result.status, "primitive_cap_zero_gradient")
        self.assertEqual((result.completed_outer_edges, result.gradient_edges, result.primitives), (1, (), 7))
        self.assertEqual(script.events[-2]["next_kind"], "outer_proposal")

    def test_cap_inside_root_does_not_start_another_callback(self):
        script = Script(new, 2, {})
        result = script.sampler((.25, .75), cap=1).sample_global(); script.complete(result)
        self.assertEqual((result.primitives, result.public_root_queries, result.content_proposals, result.leaf_queries),
                         (1, 1, 0, 0))
        self.assertEqual(result.status, "primitive_cap_zero_gradient")
        self.assertIsNone(result.final_state)

    def test_foreign_callback_errors_are_never_mathematical_caps(self):
        for failure in (RuntimeError("original callback failure"), new.PrimitiveCapReached("foreign cap")):
            with self.subTest(failure=type(failure).__name__):
                script = Script(new, 1, {})
                def fail(*args):
                    raise failure
                sampler = script.sampler((.5,)); sampler.proposal = fail
                with self.assertRaises(type(failure)) as caught:
                    sampler.sample_global()
                self.assertIs(caught.exception, failure)
                self.assertFalse(any(row["kind"] == "global_path_finished" for row in script.events))
                with self.assertRaises(RuntimeError):
                    sampler.sample_global()

    def test_empty_schedule_is_a_charged_terminal_root(self):
        script = Script(new, 0, {"leaf": [True]})
        result = script.sampler(()).sample_global(); script.complete(result)
        self.assertEqual((result.primitives, result.content_proposals, result.leaf_queries), (2, 0, 1))
        self.assertEqual(result.gradient_edges, ())


if __name__ == "__main__":
    unittest.main()
