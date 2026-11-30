"""Manufactured graphs and H49 only; no original checkpoint or input archive."""
from fractions import Fraction
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "reference"))
import ball_quadratic as Q
import calibration as C


def graph(reward=0.625, terminal_reward=0.125, probability=1.0, fee=0.0):
    return dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=0), dict(tick=1)], order=[0, 1], initial=0,
        masks=[[True, True, False, False, True, True], [True, False, False, False, True, True]],
        terminal=[[0.0, 0.0, 0.0, 0.0, terminal_reward, -terminal_reward],
                  [0.0, 0.0, 0.0, 0.0, reward, -reward]],
        edges=[[[[probability, 1, fee]], [], []], [[], [], []]])


def scores():
    return np.asarray([[0, 0.75, 1000, -1, 0.875, -0.875],
                       [0, -1, 1000, -1, 0.875, -0.875]], dtype="<f8")


def exact_aligned_actions(g, s, target):
    actions = []
    for node, continuation in enumerate(target["continuation"]):
        winner = target["terminal_winners"][node]
        shift = Fraction.from_float(float(s[node, winner])) - target["terminal_rewards"][node]
        row = [Fraction.from_float(float(x)) for x in s[node]]
        for offset, value in enumerate(continuation):
            if value is not None:
                row[offset + 1] = value + shift
        actions.append(max((a for a, legal in enumerate(g["masks"][node]) if legal), key=lambda a: (row[a], -a)))
    return actions


def problem_fixture():
    parent = np.zeros((4, 49), dtype="<f8")
    parent[0, -1], parent[1, -1], parent[3, 7] = 2, 2, -0.0
    h = np.zeros((2, 49), dtype="<f8"); h[:, -1] = 1
    legal = np.asarray([[True, False, False], [False, True, False]], dtype="bool")
    raw, aligned = np.zeros((2, 3)), np.zeros((2, 3))
    raw[legal], aligned[legal] = 4, 5
    return parent, h, legal, raw, aligned


class CalibrationControls(unittest.TestCase):
    def test_raw_calibration_counterexample_and_exact_alignment(self):
        g, s, work = graph(), scores(), {}
        answer = C.target_snapshot(g, s, work, lambda: None)
        self.assertEqual(answer["exact"]["actions"], [1, 4])
        self.assertEqual(exact_aligned_actions(g, s, answer["exact"]), [1, 4])
        self.assertEqual(answer["raw_q"][0, 0], 0.625)
        self.assertEqual(answer["aligned_q"][0, 0], 1.375)
        raw_scores, aligned_scores = s.copy(), s.copy()
        raw_scores[:, 1:4], aligned_scores[:, 1:4] = answer["raw_q"], answer["aligned_q"]
        mask = np.asarray(g["masks"])
        self.assertEqual(np.where(mask, raw_scores, -np.inf).argmax(1).tolist(), [4, 4])
        self.assertEqual(np.where(mask, aligned_scores, -np.inf).argmax(1).tolist(), [1, 4])
        self.assertEqual(work["new_fixed_b_exact_DPs_completed"], 1)
        self.assertEqual(work["legal_target_pairs_rounded_completed"], 1)

    def test_terminal_and_continuation_ties_use_actual_lowest_legal_index(self):
        for winner in (0, 4, 5):
            g, s = graph(reward=0.125), scores()
            if winner == 0:
                g = graph(reward=0.0, terminal_reward=0.0)
                s[:, [0, 4, 5]] = 0.0
            elif winner == 5:
                s[:, 4], s[:, 5] = -0.5, 0.5
                g["terminal"][0][5] = g["terminal"][1][5] = 0.125
            else:
                s[:, 4], s[:, 5] = 0.5, 0.5
            answer = C.target_snapshot(g, s, {}, lambda: None)
            expected = [0, 0] if winner == 0 else [1, winner]
            self.assertEqual(answer["exact"]["terminal_winners"], [winner, winner])
            self.assertEqual(answer["exact"]["actions"], expected)
            self.assertEqual(exact_aligned_actions(g, s, answer["exact"]), expected)
            self.assertTrue(np.all(answer["raw_q"][~answer["legal"]] == 0))

    def test_nonunit_stored_edges_and_incremental_fee_not_renormalized(self):
        p = 1.0 + 2.0**-40
        g, s = graph(reward=0.75, probability=p, fee=0.125), scores()
        answer = C.target_snapshot(g, s, {}, lambda: None)
        exact = Fraction.from_float(p) * Fraction(5, 8)
        self.assertEqual(answer["exact"]["continuation"][0][0], exact)
        self.assertNotEqual(exact, Fraction(5, 8))
        self.assertEqual(answer["aligned_q"][0, 0], float(exact + Fraction(3, 4)))
        self.assertEqual(exact_aligned_actions(g, s, answer["exact"]), answer["exact"]["actions"])

    def test_single_rounding_and_f64_argmax_counterexample(self):
        g, s = graph(reward=2.0**-53, terminal_reward=1.0), scores()
        s[0, 4] = 1.0
        answer = C.target_snapshot(g, s, {}, lambda: None)
        self.assertEqual(answer["aligned_q"][0, 0], 2.0**-53)
        self.assertEqual(float(s[0, 4]) + float(answer["raw_q"][0, 0]) - 1.0, 0.0)
        g, s = graph(reward=0.125-2.0**-55), scores()
        answer = C.target_snapshot(g, s, {}, lambda: None)
        self.assertEqual(answer["exact"]["actions"][0], 4)
        self.assertEqual(exact_aligned_actions(g, s, answer["exact"])[0], 4)
        observed = s.copy(); observed[:, 1:4] = answer["aligned_q"]
        self.assertEqual(np.where(np.asarray(g["masks"]), observed, -np.inf).argmax(1)[0], 1)
        self.assertFalse(answer["exact_real_alignment_implies_f64_argmax"])

    def test_common_ball_five_arms_shared_setup_and_no_best_step(self):
        data, work, prefix, emitted = problem_fixture(), {}, {}, []
        answer = C.compare(*data, work, lambda: None, prefix, lambda name, record: emitted.append(name))
        self.assertEqual(emitted, list(C.ARM_ORDER))
        self.assertTrue(answer["completed"])
        self.assertEqual(work["gram_completed"], 3)
        self.assertEqual(work["eigh_completed"], 3)
        self.assertEqual(work["target_cross_completed"], 3)
        self.assertEqual(work["projected_updates_completed"], 256)
        self.assertEqual(work["linear_fullbatch_gradient_completed"], 256)
        for name, record in answer["arms"].items():
            self.assertEqual(record["head"][3].tobytes(), data[0][3].tobytes())
            self.assertLessEqual(Q.displacement_squared(data[0][:3], record["head"][:3]), Fraction(2))
            self.assertFalse(record["actual_strict_scores_evaluated"])
        for target in ("RAW", "ALIGNED"):
            direct, gd = answer["arms"][target+"_DIRECT"], answer["arms"][target+"_GD"]
            np.testing.assert_allclose(direct["head"][:2, -1], [3, 3], rtol=0, atol=2e-12)
            self.assertTrue(direct["method"]["numerical_kkt_passed"])
            self.assertLessEqual(direct["fitting_losses"][target], gd["fitting_losses"][target]+1e-12)
            self.assertEqual(gd["method"]["updates"], 128)
            self.assertFalse(gd["method"]["best_step_selection"])
        separate = data[0][:3].copy(); separate[:2, -1] += math_sqrt_two()
        self.assertGreater(Q.displacement_squared(data[0][:3], separate), Fraction(2))

    def test_rank_deficiency_empty_action_and_minimum_displacement(self):
        q = np.zeros((3, 49), dtype="<f8"); q[0, 1] = 10
        h = np.zeros((3, 49), dtype="<f8"); h[:, [0, -1]] = 1
        legal = np.zeros((3, 3), dtype="bool"); legal[:, 0] = True
        target = np.zeros((3, 3), dtype="<f8"); target[:, 0] = 2
        problem = Q.prepare(q, h, legal, target, target.copy(), {}, lambda: None)
        candidate, report = Q.direct(problem, 0, {}, lambda: None)
        expected = q.copy(); expected[0, [0, -1]] = 1
        np.testing.assert_allclose(candidate, expected, rtol=0, atol=1e-14)
        self.assertEqual(report["multiplier"], 0)
        self.assertEqual([b["rows"] for b in problem["blocks"]], [3, 0, 0])
        self.assertTrue(report["numerical_kkt_passed"])

    def test_zero_radius_is_explicit_degenerate_keep(self):
        parent, h, legal, raw, aligned = problem_fixture(); parent[:3] = 0
        work, prefix = {}, {}
        C.compare(parent, h, legal, raw, aligned, work, lambda: None, prefix, lambda *_: None)
        self.assertEqual(work.get("projected_updates_completed", 0), 0)
        for name, record in prefix["arms"].items():
            self.assertEqual(record["head"].tobytes(), parent.tobytes())
            if name != "KEEP":
                self.assertEqual(record["method"]["status"], "ZERO_RADIUS_KEEP")

    def test_budget_refusal_retains_completed_arms_and_gradient_prefix(self):
        work, prefix, emitted = {}, {}, []
        def budget():
            if work.get("linear_fullbatch_gradient_completed", 0) == 3:
                raise TimeoutError("manufactured fixed budget")
        with self.assertRaisesRegex(TimeoutError, "fixed budget"):
            C.compare(*problem_fixture(), work, budget, prefix, lambda name, record: emitted.append(name))
        self.assertEqual(emitted, ["KEEP", "RAW_DIRECT"])
        self.assertEqual(list(prefix["arms"]), emitted)
        self.assertEqual(work["linear_fullbatch_gradient_completed"], 3)
        self.assertEqual(work["projected_updates_completed"], 2)
        self.assertEqual(prefix["stage"], "RAW_GD")
        self.assertFalse(prefix["completed"])
        self.assertEqual(prefix["error"]["type"], "TimeoutError")


def math_sqrt_two():
    return 2.0**0.5


if __name__ == "__main__":
    unittest.main(verbosity=2)
