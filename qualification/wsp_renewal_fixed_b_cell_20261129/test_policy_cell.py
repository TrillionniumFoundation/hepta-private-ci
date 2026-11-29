"""Independent public controls; no real head/cache or optimizer execution."""
from fractions import Fraction as F
import math
import unittest
from exact_dag_certificate import certify, validate
from policy_cell import build_cell, positive_support, outward, row_enclosures, ETA


def graph(ticks, rewards, outgoing):
    return dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=t) for t in ticks], order=list(range(len(ticks))), initial=0,
        masks=[[True, bool(row), False, False, True, True] for row in outgoing],
        edges=[[row, [], []] for row in outgoing],
        terminal=[[0, 0, 0, 0, -r, r] for r in rewards])


def hidden(n):
    return [[0.] * 48 + [1.] for _ in range(n)]


def qhead(bias=.75):
    return [[0.] * 48 + [bias], [0.] * 49, [0.] * 49]


def cell(g, desired, score=.875, q=None, h=None):
    return build_cell(g, h or hidden(len(desired)), [[0., -score, score]] * len(desired),
        desired, q or qhead(), {}, lambda: None)


class PolicyCellTests(unittest.TestCase):
    def test_directed_bounds_include_signed_underflow_and_inexact_decimals(self):
        for value in (F(1, 10), F(-1, 10), ETA / 3, -ETA / 3):
            self.assertLessEqual(F(outward(value, "lower")), value)
            self.assertGreaterEqual(F(outward(value, "upper")), value)

    def test_uniform_enclosure_contains_cancellation_and_subnormal_product(self):
        examples = [
            ([1e16, 1., -1e16] + [0.] * 46, [1.] * 49),
            ([float(ETA)] + [0.] * 48, [.5] + [0.] * 47 + [1.])]
        for words, h in examples:
            q = [[F(v) for v in words], [F(0)] * 49, [F(0)] * 49]
            radius = sum(map(abs, q[0]), F(0)) / 2
            anchor, errors = row_enclosures(q, h, radius, {}, lambda: None)
            products = [a*b for a,b in zip(words,h)]
            for values in (products, list(reversed(products))):
                total = 0.
                for value in values:
                    total += value
                self.assertLessEqual(abs(F(total)-anchor[0]), errors[0])

    def test_positive_support_does_not_drop_underflowed_occupancy(self):
        tiny = float(ETA)
        g = graph([0, 1, 1, 2, 2], [0.] * 5,
            [[(tiny, 1, 0.), (1., 2, 0.)], [(tiny, 3, 0.), (1., 4, 0.)], [], [], []])
        actions = [1, 1, 5, 5, 5]
        checked = validate(g, actions, actions)
        self.assertEqual(tiny*tiny, 0.)
        self.assertGreater(ETA*ETA, 0)
        self.assertEqual(positive_support(checked, actions, {}, lambda: None), list(range(5)))

    def test_support_match_suffices_at_initial_without_all_state_match(self):
        g = graph([0, 1, 2], [1., 0., .75], [[(1., 1, 1.)], [(1., 2, 0.)], []])
        desired, actual = [5, 1, 5], [5, 5, 5]
        result = cell(g, desired, score=.5, q=qhead(0.))
        self.assertEqual(result["support"], [0])
        self.assertEqual({x["node"] for x in result["identities"]}, {0})
        proof = certify(g, desired, actual)
        self.assertEqual(F(**{k:int(v) for k,v in proof["initial_delta"].items()}), 0)
        self.assertFalse(proof["all_graph_selected_advantages_nonnegative"])

    def test_policy_is_ball_reachable_when_absolute_score_target_is_not(self):
        g = graph([0, 1], [.125, .75], [[(1., 1, .125)], []])
        result = cell(g, [1, 5])
        i = next(i for i,row in enumerate(result["identities"])
                 if row == dict(node=0, winner=1, rival=5, strict_tie_margin_required=False))
        # The exact .875 tie really selects action1 before terminal5.
        self.assertEqual(max([(0., 0), (.875, -1), (-.875, -4), (.875, -5)])[1], -1)
        self.assertLessEqual(F(result["outer_rhs"][i]), F(1, 8))
        self.assertGreater(F(result["inner_rhs"][i]), F(1, 8))
        delta = F(.876) - F(.75)
        self.assertGreater(delta, F(result["inner_rhs"][i]))
        self.assertLessEqual(4*delta*delta, F(.75)**2)
        score_target = F(.875) + F(.625) - F(.125)
        self.assertGreater(4*(score_target-F(.75))**2, F(.75)**2)

    def test_opposite_shared_rows_can_conflict_only_in_stronger_inner_system(self):
        g = graph([0, 1, 2], [0., 0., .75], [[(1., 1, 0.)], [(1., 2, 0.)], []])
        for node in (0, 1):
            g["masks"][node][2] = True
            g["edges"][node][1] = list(g["edges"][node][0])
        q = qhead(.6); q[1][-1] = .6
        result = cell(g, [1, 2, 5], score=.5, q=q)
        ids = result["identities"]
        i = next(i for i,v in enumerate(ids) if (v["node"],v["winner"],v["rival"])==(0,1,2))
        j = next(i for i,v in enumerate(ids) if (v["node"],v["winner"],v["rival"])==(1,2,1))
        self.assertEqual([a+b for a,b in zip(result["matrix"][i],result["matrix"][j])], [0.]*147)
        self.assertGreater(F(result["inner_rhs"][i])+F(result["inner_rhs"][j]), 0)
        self.assertLessEqual(F(result["outer_rhs"][i])+F(result["outer_rhs"][j]), 0)
        # Outer feasibility is not an assertion that a shared deterministic head can do this.

    def test_nonwinning_fixed_terminal_is_refused_before_any_dot(self):
        g = graph([0], [.5], [[]]); work = {}
        with self.assertRaisesRegex(ValueError, "fixed terminal cannot win"):
            build_cell(g, hidden(1), [[0., -.5, .5]], [4], qhead(), work, lambda: None)
        self.assertNotIn("exact_dot_enclosures", work)

    def test_empty_system_is_a_zero_displacement_case(self):
        result = cell(graph([0], [.5], [[]]), [5])
        self.assertEqual((result["matrix"], result["inner_rhs"], result["outer_rhs"]), ([], [], []))
        self.assertEqual(result["support"], [0])

    def test_completed_validation_cost_survives_the_following_budget_rejection(self):
        work, calls = {}, []
        def budget():
            calls.append(1)
            if len(calls) == 2:
                raise TimeoutError("after completed validation")
        with self.assertRaises(TimeoutError):
            build_cell(graph([0], [.5], [[]]), hidden(1), [[0., -.5, .5]],
                [5], qhead(), work, budget)
        self.assertEqual(work, dict(graph_validation_attempts=1, graph_validations_completed=1))

    def test_overflow_and_wrong_bias_premises_refuse(self):
        g = graph([0], [.5], [[]])
        with self.assertRaisesRegex(ValueError, "hidden profile"):
            cell(g, [5], h=[[0.]*49])
        huge = float.fromhex("0x1.fffffffffffffp+1023")
        with self.assertRaisesRegex(OverflowError, "finite-range premise"):
            cell(g, [5], q=[[huge]*49, [0.]*49, [0.]*49], h=[[1.]*49])


if __name__ == "__main__":
    unittest.main()
