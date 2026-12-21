"""Constructed semantic tests only; no actual checkpoint or world is opened."""
from collections import defaultdict
from fractions import Fraction as F
import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source"))
from attribution_core import attribute
from exact_saved_rows import ObservedRationals, prepare_law_observed
from saved_inputs import verify_value_header


def law_fixture(rewards, branches, ticks):
    n = len(ticks)
    masks = [[True, bool(branches[i]), False, False, True, True] for i in range(n)]
    states = [{"tick": t} for t in ticks]
    raw = dict(posterior=[0.5] * n,
               terminal_rewards=[[r, 0, 0, 0, r, -r] for r in rewards],
               edges=[[row, [], []] for row in branches], probability_sum_error_max=0)
    ops, cost = ObservedRationals(), defaultdict(int)
    law = prepare_law_observed(raw, states, masks, cost, ops, "functional", "synthetic")
    return law, states, ops, cost


def paths(law, actions, s, probability=F(1)):
    # Independent path enumeration checks the forward recurrence on fixtures.
    found = [(s, probability)]
    if actions[s] not in (0, 4, 5):
        for p, ch, fee in law["edges"][s][actions[s]]:
            found += paths(law, actions, ch, probability * p)
    return found


class ExactSemantics(unittest.TestCase):
    def test_original_e6_serialized_arm_mapping(self):
        # Exact header shape emitted by pinned original single_value177_worker.py.
        v = dict(case_id="fixture", arm="support1_candidate", law="independent", root=0, values_exact=["0"])
        verify_value_header(v, "candidate", "fixture", "independent", 0, 1)
        with self.assertRaisesRegex(ValueError, "serialized arm"):
            verify_value_header(dict(v, arm="candidate"), "candidate", "fixture", "independent", 0, 1)
        with self.assertRaisesRegex(ValueError, "serialized arm"):
            verify_value_header(v, "reference_r3", "fixture", "independent", 0, 1)

    def check_case(self, rewards, branches, ticks, old, new, v0, v1):
        law, states, ops, cost = law_fixture(rewards, branches, ticks)
        summary, rows = attribute(law, states, old, new, list(map(F, v0)), list(map(F, v1)), 0, ops, cost)
        independent = defaultdict(F)
        for i, mass in paths(law, new, 0):
            independent[i] += mass
        self.assertEqual([F(r["occupancy_exact"]) for r in rows], [independent[i] for i in range(len(rows))])
        self.assertEqual(cost["occupancy_forward_passes_completed"], 1)
        self.assertEqual(summary["root_identity_residual_exact"], "0")
        return summary, rows

    def test_terminal_sign_and_no_continuation(self):
        s, r = self.check_case([1], [[]], [0], [4], [5], [1], [-1])
        self.assertEqual(s["negative_contribution_exact"], "-2")

    def test_delayed_loss_and_fee(self):
        s, r = self.check_case([0, 1], [[[1, 1, 0.25]], []], [0, 1], [1, 4], [1, 5], [F(3, 4), 1], [-F(5, 4), -1])
        self.assertEqual(r[0]["advantage_exact"], "0")
        self.assertEqual(r[1]["contribution_exact"], "-2")
        self.assertEqual(s["negative_value_classes"]["downstream_loss_nonnegative_advantage_reached"], 1)

    def test_unreachable_loss_is_retained(self):
        s, r = self.check_case([1, 1], [[], []], [0, 1], [4, 4], [4, 5], [1, 1], [1, -1])
        self.assertEqual(s["root_delta_exact"], "0")
        self.assertEqual(s["negative_value_classes"]["local_negative_advantage_unreached"], 1)

    def test_signed_cancellation_and_normalized_raw_masses(self):
        s, r = self.check_case([0, 1, 1], [[[2, 1, 0], [6, 2, 0]], [], []], [0, 1, 1], [1, 4, 5], [1, 5, 4], [-F(1, 2), 1, -1], [F(1, 2), -1, 1])
        self.assertEqual(s["positive_contribution_exact"], "3/2")
        self.assertEqual(s["negative_contribution_exact"], "-1/2")
        self.assertEqual(s["root_delta_exact"], "1")

    def test_merging_paths_accumulate_probability(self):
        s, r = self.check_case([0, 0, 0, 1], [[[1, 1, 0], [1, 2, 0]], [[1, 3, 0]], [[1, 3, 0]], []], [0, 1, 1, 2], [1, 1, 1, 4], [1, 1, 1, 5], [1, 1, 1, 1], [-1, -1, -1, -1])
        self.assertEqual(r[3]["occupancy_exact"], "1")
        self.assertEqual(s["expected_decisions_exact"], "3")

    def test_repair_continuation_uses_original_edges(self):
        law, states, ops, cost = law_fixture([0, 1], [[[1, 1, 0]], []], [0, 1])
        edges = list(law["edges"]); row = list(edges[0]); row[3] = row[1]; edges[0] = tuple(row)
        masks = list(law["masks"]); mask = list(masks[0]); mask[3] = True; masks[0] = tuple(mask)
        law.update(edges=tuple(edges), masks=tuple(masks))
        s, r = attribute(law, states, [1, 4], [3, 5], [F(1), F(1)], [F(-1), F(-1)], 0, ops, cost)
        self.assertEqual(s["root_delta_exact"], "-2")

    def test_corrupt_saved_value_is_rejected(self):
        law, states, ops, cost = law_fixture([1], [[]], [0])
        with self.assertRaisesRegex(ValueError, "residuals"):
            attribute(law, states, [4], [4], [F(2)], [F(1)], 0, ops, cost)

    def test_backward_or_reset_time_jump_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "DAG"):
            law_fixture([0, 1], [[[1, 1, 0]], []], [0, 0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
