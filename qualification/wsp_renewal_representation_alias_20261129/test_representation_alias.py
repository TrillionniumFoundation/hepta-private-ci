"""Finite counterexamples for a representation obstruction, with no neural run."""
import copy
from fractions import Fraction
import itertools
import unittest
from representation_alias import diagnose, verify
from optimal_support import prepare, policy_value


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


def root_choice(values, terminal=0.):
    return graph([0, 1, 1], [terminal, *values],
        {(0, 1): [(1., 1, 0.)], (0, 2): [(1., 2, 0.)]})


def inputs(graphs):
    h = [[[0.]*48+[1.] for _ in g["states"]] for g in graphs]
    b = [[[0., -.25, .25] for _ in g["states"]] for g in graphs]
    return h, b


def fraction(pair):
    return Fraction(int(pair["numerator"]), int(pair["denominator"]))


class RepresentationTests(unittest.TestCase):
    def test_radius_independent_conflict_has_exact_exhaustive_upper(self):
        graphs = [root_choice([1., 0.]), root_choice([0., 1.])]
        h, b = inputs(graphs)
        work = {}
        result = diagnose(graphs, h, b, [1, 1], work)
        self.assertEqual(result["status"], "CONDITIONAL_ALIAS_OBSTRUCTION")
        self.assertEqual(result["witness"]["members"], [
            dict(world=0, node=0, optimal_actions=[1]),
            dict(world=1, node=0, optimal_actions=[2])])
        self.assertEqual(result["witness"]["observation_bytes"], 417)
        self.assertEqual(fraction(result["relaxed_initial_upper"]), 2)
        self.assertEqual(fraction(result["positive_gap_floor"]), 1)
        self.assertEqual(fraction(result["conditional_shared_head_upper"]), 1)
        # Enumerate every common root action, not just the desired optimal actions.
        profiles = [prepare(g, scores, {}) for g, scores in zip(graphs, b)]
        exact_values = [sum((policy_value(p, [a, 5, 5], {})["value"] for p in profiles),
                           Fraction(0)) for a in (1, 2, 5)]
        self.assertEqual(max(exact_values), 1)
        self.assertEqual(work["necessary_alias_rows_checked"], 3)
        self.assertEqual(work["exact_bellman_DPs"], 2)
        self.assertFalse(result["source_authenticated"])
        self.assertFalse(result["numeric_profile_authenticated"])
        self.assertEqual(result["actual_model_calls"], 0)
        self.assertEqual(result["parameter_writes"], 0)
        self.assertTrue(result["independent_of_parameter_radius"])

    def test_three_way_ties_need_full_intersection_not_pairwise_tests(self):
        graphs = [root_choice([1., 1.]), root_choice([0., 1.], 1.),
                  root_choice([1., 0.], 1.)]
        for indices in itertools.combinations(range(3), 2):
            pair_graphs = [graphs[i] for i in indices]
            h, b = inputs(pair_graphs)
            self.assertFalse(diagnose(pair_graphs, h, b, [1, 1], {})[
                "excludes_relaxed_upper_attainment"])
        h, b = inputs(graphs)
        result = diagnose(graphs, h, b, [1, 1, 1], {})
        self.assertEqual([m["optimal_actions"] for m in result["witness"]["members"]],
                         [[1, 2], [2, 5], [1, 5]])
        self.assertEqual(fraction(result["conditional_shared_head_upper"]), 2)

    def test_tied_ancestor_does_not_force_both_descendant_branches(self):
        g = graph([0, 1, 1, 2, 2], [0., 0., 0., 1., 0.],
            {(0, 1): [(1., 1, 0.)], (0, 2): [(1., 2, 0.)],
             (1, 1): [(1., 3, 0.)], (1, 2): [(1., 4, 0.)],
             (2, 1): [(1., 4, 0.)], (2, 2): [(1., 3, 0.)]})
        h, b = inputs([g])
        h[0][0][0] = .5
        result = diagnose([g], h, b, [1], {})
        self.assertEqual(result["status"], "NO_ALIAS_OBSTRUCTION_FOUND")
        self.assertIsNone(result["witness"])
        self.assertEqual(result["work"]["necessary_alias_rows_checked"], 1)
        p = prepare(g, b[0], {})
        self.assertEqual(p["optimal_actions"][0], (1, 2))
        self.assertEqual(p["optimal_actions"][1], (1,))
        self.assertEqual(p["optimal_actions"][2], (2,))
        # Choose either branch; its other conflicting descendant is not reached.
        self.assertTrue(policy_value(p, [1, 1, 1, 5, 5], {})["attains_upper"])

    def test_unique_ancestor_forces_all_positive_but_not_zero_edges(self):
        def family(probability):
            return graph([0, 1, 1, 2, 2], [0., 0., 0., 1., 0.],
                {(0, 3): [(1-probability, 1, 0.), (probability, 2, 0.)],
                 (1, 1): [(1., 3, 0.)], (1, 2): [(1., 4, 0.)],
                 (2, 1): [(1., 4, 0.)], (2, 2): [(1., 3, 0.)]})
        for probability, expected in ((.5, True), (0., False)):
            g = family(probability); h, b = inputs([g])
            result = diagnose([g], h, b, [1], {})
            self.assertEqual(result["excludes_relaxed_upper_attainment"], expected)
            if expected:
                self.assertEqual([(m["world"], m["node"]) for m in
                                  result["witness"]["members"]], [(0, 1), (0, 2)])

    def test_distinct_mask_fixed_scores_and_exact_words_never_alias(self):
        base = [root_choice([1., 0.]), root_choice([0., 1.])]
        for variant in ("mask", "fixed_terminal", "signed_zero", "least_subnormal"):
            with self.subTest(variant=variant):
                graphs = copy.deepcopy(base); h, b = inputs(graphs)
                if variant == "mask":
                    graphs[1]["masks"][0][3] = True
                    graphs[1]["edges"][0][2] = [[1., 1, 0.]]
                elif variant == "fixed_terminal":
                    b[1][0] = [0., -.5, .5]
                elif variant == "signed_zero":
                    h[1][0][0] = -0.
                else:
                    h[1][0][0] = float.fromhex("0x0.0000000000001p-1022")
                self.assertFalse(diagnose(graphs, h, b, [1, 1], {})[
                    "excludes_relaxed_upper_attainment"])

    def test_zero_weight_world_cannot_create_a_necessary_conflict(self):
        graphs = [root_choice([1., 0.]), root_choice([0., 1.])]
        h, b = inputs(graphs)
        result = diagnose(graphs, h, b, [1, 0], {})
        self.assertFalse(result["excludes_relaxed_upper_attainment"])
        self.assertEqual(fraction(result["relaxed_initial_upper"]), 1)
        # Its input is still authenticated and validated, not silently omitted.
        h[1][0][0] = float("nan")
        with self.assertRaises(ValueError):
            diagnose(graphs, h, b, [1, 0], {})

    def test_complete_replay_rejects_forged_member_bound_and_method(self):
        graphs = [root_choice([1., 0.]), root_choice([0., 1.])]
        h, b = inputs(graphs)
        original = diagnose(graphs, h, b, [1, 1], {})
        work = {}
        rebuilt = verify(graphs, h, b, [1, 1], original, work)
        self.assertEqual(rebuilt, original)
        self.assertEqual(work["exact_bellman_DPs"], 2)
        variants = []
        x = copy.deepcopy(original); x["witness"]["members"].pop(); variants.append(x)
        x = copy.deepcopy(original); x["conditional_shared_head_upper"]["numerator"] = "0"; variants.append(x)
        x = copy.deepcopy(original); x["method_sha256"]["alias"] = "0"*64; variants.append(x)
        x = copy.deepcopy(original); x["input_sha256"] = "0"*64; variants.append(x)
        for wrong in variants:
            with self.assertRaises(ValueError):
                verify(graphs, h, b, [1, 1], wrong, {})
        changed = copy.deepcopy(h); changed[0][0][0] = .25
        with self.assertRaises(ValueError):
            verify(graphs, changed, b, [1, 1], original, {})

    def test_interruption_has_no_partial_certificate_and_counts_completed_work(self):
        graphs = [root_choice([1., 0.]), root_choice([0., 1.])]
        h, b = inputs(graphs); work = {}
        calls = [0]
        def budget():
            calls[0] += 1
            if calls[0] == 5:
                raise TimeoutError("synthetic first-profile interruption")
        with self.assertRaises(TimeoutError):
            diagnose(graphs, h, b, [1, 1], work, budget)
        self.assertEqual(work["alias_rows_encoded"], 3)
        self.assertNotIn("exact_bellman_DPs", work)

    def test_nonfinite_boolean_bad_bias_and_negative_weight_fail_closed(self):
        graphs = [root_choice([1., 0.])]
        for variant in ("boolean", "infinite", "bias", "weight", "mask"):
            h, b = inputs(graphs); g = copy.deepcopy(graphs); weights = [1]
            if variant == "boolean": h[0][0][0] = True
            if variant == "infinite": h[0][0][0] = float("inf")
            if variant == "bias": h[0][0][-1] = .5
            if variant == "weight": weights = [-1]
            if variant == "mask": g[0]["masks"][0][0] = 1
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                diagnose(g, h, b, weights, {})


if __name__ == "__main__":
    unittest.main()
