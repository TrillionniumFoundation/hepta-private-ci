"""Synthetic algebra and source-binding controls; no real model or private input."""
from fractions import Fraction
from pathlib import Path
import sys
import unittest
import numpy as np
import bank_mechanism as bm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "wsp_renewal_exact_certificate_20261129"))
import exact_dag_certificate as exact


def graph(p=.9):
    v = 2 * p - 1
    return dict(schema="hepta-own-law-full-task-v1", public={"deadline": 6},
        states=[{"tick": 0}, {"tick": 1}], initial=0, order=[0, 1],
        masks=[[True, True, False, False, True, True],
               [True, False, False, False, True, True]],
        terminal=[[0., 0., 0., 0., -v, v] for _ in range(2)],
        posterior=[p, p], edges=[[[[1., 1, 1.7]], [], []], [[], [], []]])


def evaluate(task, scores):
    # Independent two-state fixture: root WAIT pays 1.7 and reaches leaf surely.
    masks = np.asarray(task["masks"], bool)
    a = bm.actions(scores, masks)
    leaf = task["terminal"][1][a[1]]
    root = leaf - 1.7 if a[0] == 1 else task["terminal"][0][a[0]]
    occupancy = np.array([1., float(a[0] == 1)])
    reward = leaf if a[0] == 1 else task["terminal"][0][a[0]]
    expense = 1.7 if a[0] == 1 else 0.
    return (dict(utility=root, expected_terminal_reward=reward,
                 expected_expense=expense, PDI_tolerance=1e-12),
            dict(actions=a, values=np.array([root, leaf]), occupancy=occupancy))


def scores(belief=.995, continuation=.9):
    return np.array([[0., continuation, 0., 0., 1 - 2 * belief, 2 * belief - 1],
                     [0., 0., 0., 0., 1 - 2 * belief, 2 * belief - 1]])


class MechanismControls(unittest.TestCase):
    def test_correct_terminal_probability_can_reduce_whole_policy_utility(self):
        task = graph()
        variants = bm.interventions(scores(), np.array(task["posterior"]),
                                    np.asarray(task["masks"], bool))
        before = evaluate(task, variants[bm.ARMS[0]])
        bank = evaluate(task, variants[bm.ARMS[1]])
        reverse = evaluate(task, variants[bm.ARMS[2]])
        self.assertAlmostEqual(before[0]["utility"], .8)
        self.assertAlmostEqual(bank[0]["utility"], -.9)
        self.assertAlmostEqual(reverse[0]["utility"], -2.5)
        self.assertEqual(bank[1]["actions"].tolist(), [1, 5])
        self.assertEqual(reverse[1]["actions"].tolist(), [1, 4])
        check = bm.swap_check(task, bank, reverse)
        self.assertTrue(check["occupancy_bitwise_equal"])
        self.assertAlmostEqual(check["utility_difference"], 1.6)
        self.assertLess(bank[0]["utility"], before[0]["utility"])

    def test_stop_and_continuation_tie_priority_survive_terminal_swap(self):
        original = np.array([[0., -1., -1., -1., 0., 0.],
                             [0., 2 * .8 - 1, -1., -1., -.6, .6]])
        masks = np.ones((2, 6), bool)
        variants = bm.interventions(original, np.array([.5, .8]), masks)
        for name in bm.ARMS[1:3]:
            self.assertEqual(bm.actions(variants[name], masks).tolist(), [0, 1])
            self.assertEqual(variants[name][:, :4].tobytes(), original[:, :4].tobytes())
        masks[0, 5] = False
        with self.assertRaises(ValueError):
            bm.interventions(original, np.array([.5, .8]), masks)

    def test_replay_requires_real_coordinate_and_authentic_hidden(self):
        x = np.zeros((2, 85))
        x[:, 83] = [.25, .75]
        h = np.zeros((2, 49))
        h[:, 48] = 1
        gate = dict(hidden_cache_max_abs_tolerance=2e-12,
                    bank_graph_posterior_max_abs_tolerance=2e-11)
        bank, result = bm.replay_check(x, h, h.copy(), np.array([.25, .75]), gate)
        self.assertEqual(bank.tolist(), [.25, .75])
        self.assertTrue(result["hidden_bitwise_equal"])
        wrong = h.copy()
        wrong[0, 0] = 1e-6
        with self.assertRaises(ValueError):
            bm.replay_check(x, wrong, h, bank, gate)
        changed = x.copy()
        changed[0, 83] = .5
        with self.assertRaises(ValueError):
            bm.replay_check(changed, h, h, bank, gate)
        changed[0, 83] = -1e-16
        with self.assertRaises(ValueError):
            bm.replay_check(changed, h, h, bank, gate)

    def test_selection_includes_larger_harmful_effect_and_uses_old_occupancy(self):
        worlds = []
        for index, (task, original) in enumerate(((graph(), scores()), (graph(.6), scores(.005, -.9)))):
            variants = bm.interventions(original, np.array(task["posterior"]), np.asarray(task["masks"], bool))
            worlds.append(dict(graph=task, masks=np.asarray(task["masks"], bool),
                scores=variants, old_detail=evaluate(task, original)[1], world_index=index))
        work = {}
        chosen = bm.choose_node(worlds, work, lambda: None)
        self.assertEqual((chosen["world"], chosen["node"]), (0, 0))
        self.assertAlmostEqual(chosen["old_local_effect"], -1.7)
        self.assertEqual(work["single_node_selection_rows"], 4)

    def test_single_node_exact_identity_binds_changed_action_set(self):
        task = graph()
        work = {}
        witness = bm.exact_single(exact, task, [5, 5], [1, 5], 0, work, lambda: None)
        effect = witness["exact_local_effect"]
        self.assertEqual(Fraction(int(effect["numerator"]), int(effect["denominator"])),
                         -Fraction.from_float(1.7))
        self.assertTrue(witness["exact_old_occupancy_identity"])
        self.assertEqual((work["exact_policy_DPs"], work["exact_occupancy_passes"]), (3, 2))
        with self.assertRaises(ValueError):
            bm.exact_single(exact, task, [5, 5], [1, 4], 0, {}, lambda: None)

    def test_old_policy_pdi_attributes_harm_to_terminal_to_continue(self):
        task = graph()
        variants = bm.interventions(scores(), np.array(task["posterior"]), np.asarray(task["masks"], bool))
        old, bank = (evaluate(task, variants[name]) for name in bm.ARMS[:2])
        work = {}
        report = bm.pdi_breakdown(task, old[0], old[1], bank[0], bank[1], work, lambda: None)
        self.assertAlmostEqual(report["groups"]["terminal_to_continue"]["occupied_advantage"], -1.7)
        self.assertAlmostEqual(report["expense_delta"], 1.7)
        self.assertEqual(report["newly_reached_nodes"], 1)
        self.assertAlmostEqual(report["delta_minus_sum"], 0.)
        self.assertEqual(work["old_policy_pdi_rows"], 2)

    def test_swap_rejects_changed_occupancy_or_nonantisymmetric_payoff(self):
        task = graph()
        variants = bm.interventions(scores(), np.array(task["posterior"]), np.asarray(task["masks"], bool))
        bank, reverse = (evaluate(task, variants[name]) for name in bm.ARMS[1:3])
        reverse[1]["occupancy"][1] = 0.
        with self.assertRaises(ArithmeticError):
            bm.swap_check(task, bank, reverse)
        reverse = evaluate(task, variants[bm.ARMS[2]])
        task["terminal"][1][4] += .1
        with self.assertRaises(ArithmeticError):
            bm.swap_check(task, bank, reverse)


if __name__ == "__main__":
    unittest.main()
