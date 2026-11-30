"""Independent exhaustive tiny policies and floating-point boundary controls."""
import copy
from fractions import Fraction
import itertools
import math
import unittest
from fp64_envelope import (check_scalar_profile, exact_mean_bridge,
    ordered_value_envelope, rounding)


def graph():
    masks = [[True, True, True, False, False, False],
             [True, True, False, False, True, False],
             [True, False, False, False, True, False]]
    terminal = [[0.0]*6 for _ in masks]
    terminal[1][4], terminal[2][4] = 0.375, 0.1
    edges = [
        [[(0.7, 1, 0.125), (0.3, 2, 0.25)],
         [(1.000000000001, 2, 0.0)], []],
        [[(1.0, 2, 0.0)], [], []], [[], [], []]]
    return dict(masks=masks, terminal=terminal, edges=edges, order=[0, 1, 2], initial=0)


def reference(g, policy, exact):
    cast = Fraction.from_float if exact else float
    values = [cast(0.0) for _ in g["masks"]]
    for i in reversed(g["order"]):
        action = policy[i]
        if action in (0, 4, 5):
            values[i] = cast(g["terminal"][i][action])
        else:
            total = cast(0.0)
            for p, after, fee in g["edges"][i][action-1]:
                if p:
                    total += cast(p) * (values[after] - cast(fee))
            values[i] = total
    return values


class EnclosureControls(unittest.TestCase):
    def test_every_tiny_policy_and_maximum_are_enclosed_without_renormalization(self):
        g = graph(); before = copy.deepcopy(g); work = {}
        e = ordered_value_envelope(g, work)
        legal = [[i for i, value in enumerate(row) if value] for row in g["masks"]]
        floats, exacts = [], []
        for policy in itertools.product(*legal):
            f, r = reference(g, policy, False), reference(g, policy, True)
            floats.append(Fraction.from_float(f[0])); exacts.append(r[0])
            for i in g["order"]:
                self.assertLessEqual(abs(Fraction.from_float(f[i]) - r[i]), e["errors"][i])
                self.assertLessEqual(abs(Fraction.from_float(f[i])), e["magnitudes"][i])
        self.assertLessEqual(abs(max(floats) - max(exacts)), e["initial_error"])
        self.assertEqual(g, before); self.assertEqual(work["graphs_completed"], 1)
        # This graph deliberately has a non-unit probability row.
        self.assertGreater(g["edges"][0][1][0][0], 1.0)

    def test_underflow_boundary_and_zero_probability_match_original_operations(self):
        check_scalar_profile()
        tiny = float.fromhex("0x0.0000000000001p-1022")
        g = graph()
        g["terminal"][2][4] = tiny
        g["edges"][0][0] = [(0.0, 1, 1e300), (0.5, 2, 0.0)]
        e = ordered_value_envelope(g)
        policy = (1, 0, 4)
        f, r = reference(g, policy, False), reference(g, policy, True)
        self.assertEqual(f[0], 0.0)
        self.assertEqual(r[0], Fraction(1, 1 << 1075))
        self.assertLessEqual(r[0], e["initial_error"])

    def test_strict_gap_bridge_and_explicit_nonclaim_for_numpy_mean(self):
        e = ordered_value_envelope(graph())
        result = exact_mean_bridge(Fraction(1, 8), [e, e])
        self.assertTrue(result["strictly_positive"])
        self.assertFalse(result["numpy_mean_reduction_certified"])
        self.assertFalse(result["original_gap_binding_authenticated"])
        self.assertFalse(exact_mean_bridge(Fraction(0), [e])["strictly_positive"])
        for invalid in (Fraction(-1), 0.0, "not_an_error"):
            with self.assertRaises(ValueError):
                exact_mean_bridge(Fraction(1, 8), [{"initial_error": invalid}])

    def test_malformed_graph_possible_overflow_and_budget_stop_before_certificate(self):
        variants = []
        g = graph(); g["edges"][0][0][0] = (1.0, 0, 0.0); variants.append(g)
        g = graph(); g["edges"][0][0][0] = (-0.1, 1, 0.0); variants.append(g)
        g = graph(); g["terminal"][2][4] = math.inf; variants.append(g)
        g = graph(); g["order"] = [0, 1, 1]; variants.append(g)
        for g in variants:
            with self.assertRaises(ValueError): ordered_value_envelope(g)
        with self.assertRaises(OverflowError): rounding(Fraction(1 << 1024), {})
        work = {}
        def stop(): raise TimeoutError("owned budget")
        with self.assertRaises(TimeoutError): ordered_value_envelope(graph(), work, stop)
        self.assertNotIn("graphs_completed", work)


if __name__ == "__main__":
    unittest.main()
