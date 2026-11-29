"""Small exhaustive controls; no Hepta model or actual cached array is loaded."""
from fractions import Fraction
import itertools
import unittest
from optimal_support import prepare, policy_value, aggregate_floor, partition


def graph(ticks, terminal, branches):
    n = len(ticks)
    masks = [[True, False, False, False, True, True] for _ in ticks]
    edges = [[[], [], []] for _ in ticks]
    for (node, action), outgoing in branches.items():
        masks[node][action] = True
        edges[node][action - 1] = [list(e) for e in outgoing]
    return dict(schema="hepta-own-law-full-task-v1", states=[dict(tick=t) for t in ticks],
                public=dict(deadline=6), order=list(range(n)), masks=masks,
                edges=edges, initial=0, terminal=[[0., 0., 0., 0., -v, v] for v in terminal])


def profile(g, work=None):
    return prepare(g, [[0., -0.25, 0.25] for _ in g["states"]],
                   {} if work is None else work)


def all_policies(p):
    return list(itertools.product(*p["allowed"]))


def compatible(prefix, policies):
    return all(policies[world][node] == action for world, node, action in prefix)


class OptimalSupportTests(unittest.TestCase):
    def test_unique_reachable_optima_are_necessary(self):
        p = profile(graph([0, 1], [.5, 1.], {(0, 1): [(1., 1, .2)]}))
        self.assertTrue(p["all_chosen_support_optima_unique"])
        self.assertEqual(p["forced_assignments"], ((0, 1), (1, 5)))
        for actions in all_policies(p):
            r = policy_value(p, actions, {})
            if r["attains_upper"]:
                self.assertTrue(all(actions[s] == a for s, a in p["forced_assignments"]))
                self.assertTrue(all(actions[s] == p["chosen"][s] for s in p["support"]))

    def test_tie_cells_cover_different_supports_without_forcing_one(self):
        p = profile(graph([0, 1, 1], [1., 1., 1.],
                          {(0, 1): [(1., 1, 0.)], (0, 2): [(1., 2, 0.)]}))
        self.assertEqual(p["optimal_actions"][0], (1, 2, 5))
        self.assertFalse(p["all_chosen_support_optima_unique"])
        self.assertEqual(p["forced_assignments"], ())
        r = partition([p], 100, 100, {})
        self.assertTrue(r["complete"])
        self.assertEqual(len(r["leaves"]), 3)
        self.assertEqual({len(x) for x in r["leaves"]}, {1, 2})
        for actions in all_policies(p):
            self.assertEqual(sum(compatible(x, [actions]) for x in r["leaves"]),
                             int(policy_value(p, actions, {})["attains_upper"]))

    def test_unreachable_tie_does_not_destroy_unique_support_certificate(self):
        p = profile(graph([0, 1, 2], [2., 1., 1.],
                          {(0, 1): [(1., 1, 0.)], (1, 1): [(1., 2, 0.)]}))
        self.assertEqual(p["support"], (0,))
        self.assertEqual(p["optimal_actions"][1], (1, 5))
        self.assertTrue(p["all_chosen_support_optima_unique"])
        self.assertEqual(p["forced_assignments"], ((0, 5),))

    def test_zero_probability_never_creates_positive_support_or_path(self):
        p = profile(graph([0, 1, 1, 2], [0., 1., 0., 1.],
                          {(0, 1): [(1., 1, 0.), (0., 2, 0.)],
                           (2, 1): [(1., 3, 0.)]}))
        self.assertEqual(p["support"], (0, 1))
        self.assertIsNone(p["least_path"][2])
        self.assertIsNone(p["least_path"][3])
        self.assertEqual(p["positive_gap_floor"], 1)
        self.assertNotIn((2, 1), p["forced_assignments"])

    def test_forced_prefix_stops_at_an_optimal_tie(self):
        p = profile(graph([0, 1, 2], [0., 1., 1.],
                          {(0, 1): [(1., 1, 0.)], (1, 1): [(1., 2, 0.)]}))
        self.assertEqual(p["forced_assignments"], ((0, 1),))
        for actions in all_policies(p):
            if policy_value(p, actions, {})["attains_upper"]:
                self.assertEqual(actions[0], 1)

    def test_exact_regret_floor_with_merged_paths_and_nonunit_row_mass(self):
        g = graph([0, 1, 1, 2], [0., 0., 0., 1.],
                  {(0, 1): [(.5, 1, 0.), (.5 + 2.**-48, 2, 0.)],
                   (1, 1): [(1., 3, 0.)], (2, 1): [(1., 3, 0.)]})
        work = {}
        p = profile(g, work)
        self.assertEqual(p["least_path"][3], Fraction(1, 2))
        self.assertGreater(p["checked"][6], 0)
        best = policy_value(p, p["chosen"], work)
        self.assertGreater(best["occupancy"][3], 1)
        self.assertEqual(best["gap"], 0)
        gaps = []
        for actions in all_policies(p):
            r = policy_value(p, actions, work)
            self.assertEqual(r["gap"], r["regret_sum"])
            if r["gap"] > 0:
                gaps.append(r["gap"])
        self.assertTrue(gaps)
        self.assertGreaterEqual(min(gaps), p["positive_gap_floor"])
        self.assertEqual(work["exact_bellman_DPs"], 1)
        self.assertEqual(work["least_positive_path_passes"], 1)

    def test_multigraph_partition_and_caps_preserve_all_optimal_policies(self):
        p = profile(graph([0, 1, 1], [1., 1., 2.],
                          {(0, 1): [(1., 1, 0.)], (0, 2): [(1., 2, 2.)]}))
        profiles = [p, p]
        choices = list(itertools.product(all_policies(p), repeat=2))
        for cap in (0, 1, 2, 3, 5, 10, 100):
            r = partition(profiles, cap, 100, {})
            cells = r["leaves"] + r["frontier"]
            for actions in choices:
                optimal = all(policy_value(p, a, {})["attains_upper"] for a in actions)
                count = sum(compatible(cell, actions) for cell in cells)
                if optimal:
                    self.assertEqual(count, 1)
                if r["complete"]:
                    self.assertEqual(count, int(optimal))
            self.assertEqual(r["neural_feasibility_calls"], 0)
        limited = partition(profiles, 100, 1, {})
        self.assertFalse(limited["complete"])
        self.assertTrue(limited["frontier"])

    def test_aggregate_gap_floor_is_conditional_and_handles_zero_weights(self):
        p = profile(graph([0, 1], [0., 1.], {(0, 1): [(1., 1, 0.)]}))
        tied = profile(graph([0, 1], [1., 1.], {(0, 1): [(1., 1, 0.)]}))
        self.assertIsNone(tied["positive_gap_floor"])
        r = aggregate_floor([p, tied], [Fraction(1, 3), Fraction(2, 3)])
        self.assertEqual(r["upper"], dict(numerator="1", denominator="1"))
        self.assertEqual(r["nonzero_gap_floor"], dict(numerator="1", denominator="3"))
        self.assertFalse(r["excludes_upper_attainment"])
        self.assertFalse(r["neural_family_global_upper_certified"])
        zero = aggregate_floor([p, tied], [0, 1])
        self.assertIsNone(zero["nonzero_gap_floor"])
        with self.assertRaises(ValueError):
            aggregate_floor([p], [-1])

    def test_invalid_and_budget_boundaries_are_not_success(self):
        g = graph([0], [1.], {})
        with self.assertRaises(ValueError):
            prepare(g, [[0., .25, .25]], {})
        p = profile(g)
        with self.assertRaises(ValueError):
            policy_value(p, [True], {})
        with self.assertRaises(ValueError):
            partition([p], True, 5, {})
        with self.assertRaises(ValueError):
            partition([p], 5, 0, {})
        with self.assertRaises(RuntimeError):
            prepare(g, [[0., -.25, .25]], {},
                    lambda: (_ for _ in ()).throw(RuntimeError("budget")))
        self.assertFalse(p["source_authenticated"])
        self.assertFalse(p["numerical_cell_authenticated"])


if __name__ == "__main__":
    unittest.main()
