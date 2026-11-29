"""Numerical counterexamples and complete finite-policy controls; no checkpoint."""
import copy
from fractions import Fraction
import math
import struct
import unittest
import exact_dag_certificate as dag
from single_bias_sweep import (MAX, canonical, first_represented, first_winner, from_key,
    order_key, radius_span, score, sweep, verify, word)


def graph(ticks, terminal, branches):
    masks = [[True, False, False, False, True, True] for _ in ticks]
    edges = [[[], [], []] for _ in ticks]
    for (node, action), outgoing in branches.items():
        masks[node][action] = True
        edges[node][action-1] = [list(e) for e in outgoing]
    return dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=t) for t in ticks], order=list(range(len(ticks))),
        initial=0, masks=masks, edges=edges,
        terminal=[[0., 0., 0., 0., -v, v] for v in terminal])


def q0():
    rows = [[0.]*49 for _ in range(3)]
    rows[0][0], rows[0][48], rows[1][48], rows[2][48] = 1., -.25, -.5, -.5
    return rows


def rows(constants, bias=-.25):
    return [[[0., 0.+(c+bias), -.5, -.5, -.25, .25] for c in cs] for cs in constants]


def value(pair):
    return Fraction(int(pair["numerator"]), int(pair["denominator"]))


def selected(result):
    return struct.unpack("<d", bytes.fromhex(result["selected_bias_f64_le_hex"]))[0]


def independent_policy_value(g, constants, bias):
    actions = [max((a for a, legal in enumerate(mask) if legal),
                   key=lambda a: (row[a], -a))
               for row, mask in zip(rows([constants], bias)[0], g["masks"])]
    checked = dag.validate(g, actions, actions)
    n, order, initial, _, terminal, edges, _, _ = checked
    values = [Fraction(0)]*n
    for node in reversed(order):
        action = actions[node]
        values[node] = terminal[node][action] if action in dag.TERMINAL else sum(
            (p*(values[after]-fee) for p, after, fee in edges[node][action-1]), Fraction(0))
    return values[initial]


class BiasSweepTests(unittest.TestCase):
    def test_quantization_exact_adjacent_bracket_and_both_zero_words(self):
        tau = float.fromhex("0x0.0000000000001p-1022")
        for bound, closed, expected in [
            (Fraction(0), True, -0.), (Fraction(0), False, tau),
            (-Fraction(tau)/2, True, -0.), (Fraction(tau)/2, False, tau),
            (Fraction(1)+Fraction(1, 2**53), True, math.nextafter(1., math.inf)),
            (-Fraction(MAX), True, -MAX)]:
            key = first_represented(bound, closed, {})
            self.assertEqual(word(from_key(key)), word(expected))
            predicate = lambda x: Fraction(x) >= bound if closed else Fraction(x) > bound
            self.assertTrue(predicate(from_key(key)))
            if key > order_key(-MAX):
                self.assertFalse(predicate(from_key(key-1)))
        self.assertIsNone(first_represented(Fraction(MAX), False, {}))

    def test_power_of_two_uses_different_weak_and_strict_midpoints(self):
        low, high = order_key(-1.), order_key(1.)
        weak = first_winner(.75, 1., 1, 5, low, high, {})
        strict = first_winner(.75, 1., 2, 1, low, high, {})
        weak_boundary = Fraction(1, 4)-Fraction(1, 2**54)
        strict_boundary = Fraction(1, 4)+Fraction(1, 2**53)
        self.assertEqual(Fraction(from_key(weak)), weak_boundary)
        self.assertEqual(from_key(strict), math.nextafter(float(strict_boundary), math.inf))
        self.assertGreaterEqual(score(.75, from_key(weak), {}), 1.)
        self.assertLess(score(.75, from_key(weak-1), {}), 1.)
        self.assertGreater(score(.75, from_key(strict), {}), 1.)
        self.assertLessEqual(score(.75, from_key(strict-1), {}), 1.)

    def test_subnormal_signed_zero_and_maximum_finite_boundaries(self):
        tau = float.fromhex("0x0.0000000000001p-1022")
        low, high = order_key(-tau), order_key(tau)
        weak = first_winner(0., 0., 1, 5, low, high, {})
        strict = first_winner(0., -0., 2, 1, low, high, {})
        self.assertEqual(word(from_key(weak)), word(-0.))
        self.assertEqual(from_key(strict), tau)
        self.assertEqual(word(score(-0., -0., {})), word(0.))
        self.assertIsNone(first_winner(0., MAX, 2, 1, order_key(0.), order_key(MAX), {}))
        with self.assertRaisesRegex(ValueError, "finite represented"):
            first_winner(MAX, 0., 1, 5, order_key(-MAX), order_key(MAX), {})

    def test_old_logit_plus_delta_is_not_the_deployed_sum(self):
        constant, before, after = 1., 2.**-53, 3*2.**-53
        true_score = score(constant, after, {})
        shortcut = score(constant, before, {})+(after-before)
        self.assertEqual(true_score, 1.+2.**-51)
        self.assertEqual(shortcut, 1.+2.**-52)
        self.assertNotEqual(word(true_score), word(shortcut))

    def test_scalar_radius_is_maximal_in_the_original_full_q147_ball(self):
        low, high, center, norm2 = radius_span(q0(), 1, {})
        self.assertEqual((from_key(low), from_key(high), from_key(center)),
                         (-.875, .375, -.25))
        for key in (low, high):
            self.assertLessEqual(4*(Fraction(from_key(key))+Fraction(1, 4))**2, norm2)
        for key in (low-1, high+1):
            self.assertGreater(4*(Fraction(from_key(key))+Fraction(1, 4))**2, norm2)
        zero = [[0.]*49 for _ in range(3)]; zero[0][48] = -0.
        lo, hi, original, _ = radius_span(zero, 1, {})
        self.assertEqual((lo, hi, original), (order_key(-0.), order_key(0.), order_key(-0.)))

    def test_complete_sweep_finds_improvement_and_preserves_nearest_word(self):
        g = graph([0, 1], [.2, 1.], {(0, 1): [(1., 1, 0.)]})
        constants = [[0., 0.]]; work = {}
        result = sweep([g], constants, rows(constants), q0(), 1, [1], work)
        boundary = (Fraction(math.nextafter(.25, -math.inf))+Fraction(.25))/2
        first = first_represented(boundary, True, {})
        self.assertEqual(word(selected(result)), word(from_key(first)))
        self.assertEqual(value(result["optimal_weighted_value"]), 1)
        self.assertEqual(result["event_groups"], 1)
        self.assertEqual(result["state_events"], 1)
        self.assertEqual(result["policy_cells"], 2)
        self.assertEqual(work["exact_policy_DPs_completed"], 3)
        for bias in (-.875, -.25, from_key(first-1), from_key(first), .375):
            expected = Fraction(.2) if order_key(bias) < first else Fraction(1)
            self.assertEqual(independent_policy_value(g, constants[0], bias), expected)
        self.assertFalse(result["actual_neural_candidate_verified"])
        self.assertFalse(result["global_q147_optimum_claimed"])
        self.assertGreater(work["scalar_score_evaluations"], 0)

    def test_each_world_gate_includes_zero_objective_weight_worlds(self):
        good = graph([0, 1], [.2, 1.], {(0, 1): [(1., 1, 0.)]})
        bad = graph([0, 1], [.4, 0.], {(0, 1): [(1., 1, 0.)]})
        constants = [[0., 0.], [.1, 0.]]
        for weights in ([1, 1], [1, 0]):
            result = sweep([good, bad], constants, rows(constants), q0(), 1, weights, {})
            self.assertEqual(word(selected(result)), word(-.25))
            self.assertEqual(result["individual_world_values"], result["individual_incumbent_values"])
            self.assertEqual(result["event_groups"], 2)
        # The aggregate would improve if the bad world's safety constraint were dropped.
        self.assertGreater(independent_policy_value(good, constants[0], .375)+
                           independent_policy_value(bad, constants[1], .375),
                           Fraction(.2)+Fraction(.4))

    def test_simultaneous_state_switches_exclude_unattainable_partial_policy(self):
        g = graph([0, 1, 2], [0., 1., 0.],
                  {(0, 1): [(1., 1, 0.)], (1, 1): [(1., 2, 0.)]})
        constants = [[0., 0., 0.]]
        result = sweep([g], constants, rows(constants), q0(), 1, [1], {})
        self.assertEqual(result["state_events"], 2)
        self.assertEqual(result["event_groups"], 1)
        self.assertEqual(value(result["optimal_weighted_value"]), 0)
        self.assertEqual(word(selected(result)), word(-.25))
        # Switching only the root would falsely return 1; no represented bias does so.
        self.assertEqual(independent_policy_value(g, constants[0], -.25), 0)
        self.assertEqual(independent_policy_value(g, constants[0], .375), 0)

    def test_zero_radius_keep_preserves_original_negative_zero_word(self):
        g = graph([0], [1.], {})
        zero = [[0.]*49 for _ in range(3)]; zero[0][48] = -0.
        constants = [[0.]]
        scores = [[[0., 0., 0., 0., -.25, .25]]]
        result = sweep([g], constants, scores, zero, 1, [1], {})
        self.assertEqual(word(selected(result)), word(-0.))
        self.assertEqual(result["event_groups"], 0)
        self.assertEqual(result["policy_cells"], 1)

    def test_nonincumbent_equal_zero_distance_uses_the_declared_ordered_word_tie(self):
        g = graph([0, 1], [0., 0.], {(0, 2): [(1., 1, 1.)]})
        q = q0(); q[1][48] = .25
        constants = [[0., 0.]]
        scores = [[[0., -.25, .25, -.5, 0., 0.] for _ in g["states"]]]
        result = sweep([g], constants, scores, q, 2, [1], {})
        self.assertEqual(value(result["original_weighted_value"]), -1)
        self.assertEqual(value(result["optimal_weighted_value"]), 0)
        self.assertEqual(word(selected(result)), word(-0.))
        self.assertEqual(result["selected_constant_policy_interval_f64_le_hex"][1],
                         struct.pack("<d", 0.).hex())

    def test_final_certificate_size_includes_the_completed_work_ledger(self):
        g = graph([0], [1.], {}); constants = [[0.]]
        result = sweep([g], constants, rows(constants), q0(), 1, [1], {})
        before = copy.deepcopy(result)
        before["work"].pop("single_coordinate_sweeps_completed")
        before["work"]["audit"] = ""
        padding = 65536-len(canonical(before).encode())
        self.assertGreater(padding, 0)
        work = dict(audit="x"*padding)
        with self.assertRaisesRegex(ValueError, "bounded complete scalar certificate"):
            sweep([g], constants, rows(constants), q0(), 1, [1], work)
        self.assertNotIn("single_coordinate_sweeps_completed", work)

    def test_complete_replay_and_source_score_forgery_rejection(self):
        g = graph([0, 1], [.2, 1.], {(0, 1): [(1., 1, 0.)]})
        constants = [[0., 0.]]; scores = rows(constants)
        original = sweep([g], constants, scores, q0(), 1, [1], {})
        replay_work = {}
        self.assertEqual(verify([g], constants, scores, q0(), 1, [1], original, replay_work), original)
        self.assertEqual(replay_work["single_coordinate_sweeps_completed"], 1)
        for key in ("event_schedule_sha256", "input_sha256"):
            wrong = copy.deepcopy(original); wrong[key] = "0"*64
            with self.assertRaises(ValueError):
                verify([g], constants, scores, q0(), 1, [1], wrong, {})
        wrong = copy.deepcopy(original); wrong["method_sha256"]["sweep"] = "0"*64
        with self.assertRaises(ValueError):
            verify([g], constants, scores, q0(), 1, [1], wrong, {})
        scores[0][0][1] = math.nextafter(scores[0][0][1], math.inf)
        with self.assertRaisesRegex(ValueError, "incumbent score bits"):
            sweep([g], constants, scores, q0(), 1, [1], {})

    def test_budget_failure_retains_attempted_work_and_returns_no_certificate(self):
        g = graph([0], [1.], {}); constants = [[0.]]; work = {}; calls = [0]
        def budget():
            calls[0] += 1
            if calls[0] == 5:
                raise TimeoutError("synthetic radius interruption")
        with self.assertRaises(TimeoutError):
            sweep([g], constants, rows(constants), q0(), 1, [1], work, budget)
        self.assertEqual(work["exact_radius_predicates"], 4)
        self.assertEqual(work["single_coordinate_sweeps_attempted"], 1)
        self.assertNotIn("single_coordinate_sweeps_completed", work)
        self.assertNotIn("exact_policy_DPs_attempted", work)


if __name__ == "__main__":
    unittest.main()
