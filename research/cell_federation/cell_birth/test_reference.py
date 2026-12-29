"""Targeted exact controls; no native or learning work."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
from fractions import Fraction as F
import json
from pathlib import Path
import unittest
from reference import AffineEndpoint, FunctionalBirth, from_protocol, rational


class BirthControls(unittest.TestCase):
    def setUp(self):
        self.protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_text())
        self.birth = from_protocol(self.protocol)
        self.zero = (F(0),)*4

    def test_mutable_inputs_are_copied_into_immutable_endpoints(self):
        matrix, offset, scales = [[F(1, 2)]], [F(1, 4)], [F(1)]
        endpoint = AffineEndpoint(matrix, offset, scales, F(1, 2))
        matrix[0][0], offset[0], scales[0] = F(0), F(0), F(7)
        self.assertEqual(endpoint.evaluate((F(1),)), (F(3, 4),))
        with self.assertRaises(FrozenInstanceError):
            endpoint.offset = (F(0),)
        with self.assertRaises(TypeError):
            endpoint.matrix[0][0] = F(0)

    def test_inexact_boolean_and_oversized_inputs_are_refused(self):
        for value in (True, False, 0.5, "1/2", F(1, 2**128), 2**128):
            with self.subTest(value=str(value)), self.assertRaises(ValueError):
                rational(value)
        self.assertEqual(rational(F(1, 2**127)), F(1, 2**127))
        for bad in (True, F(-1, 2), F(3, 2)):
            with self.subTest(gate=str(bad)), self.assertRaises(ValueError):
                self.birth.evaluate((bad, F(0), F(0), F(0)), self.zero)
        with self.assertRaisesRegex(ValueError, "outside_common_box"):
            self.birth.evaluate(self.zero, (F(2), F(0), F(0), F(0)))
        with self.assertRaisesRegex(ValueError, "vector_shape"):
            self.birth.evaluate(self.zero, (F(0),)*3)

    def test_invalid_shape_gain_and_invariance_fail_separately(self):
        cases = [
            ((), (), (), F(1, 2), "dimension"),
            (((F(0),),), (F(0),), (F(0),), F(1, 2), "positive_scales"),
            (((F(0),),), (F(0),), (F(1),), F(1), "contractive_alpha"),
            (((F(0), F(0)),), (F(0),), (F(1),), F(1, 2), "shape"),
            (((F(3, 4),),), (F(0),), (F(1),), F(1, 2), "row_gain"),
            (((F(1, 2),),), (F(3, 4),), (F(1),), F(1, 2), "box_not_invariant"),
        ]
        for matrix, offset, scales, alpha, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                AffineEndpoint(matrix, offset, scales, alpha)
        with self.assertRaisesRegex(ValueError, "dimension"):
            AffineEndpoint(tuple((F(0),)*9 for _ in range(9)), (F(0),)*9, (F(1),)*9, F(1, 2))

    def test_common_scales_and_actual_inactive_embedding_are_required(self):
        old, new = self.birth.old, self.birth.new
        scaled = AffineEndpoint(new.matrix, new.offset, (F(2),)*4, new.alpha)
        with self.assertRaisesRegex(ValueError, "common_state"):
            FunctionalBirth(old, scaled, (2, 3))
        offset = list(old.offset)
        offset[2] = F(1, 8)
        with self.assertRaisesRegex(ValueError, "zero_anchor"):
            FunctionalBirth(AffineEndpoint(old.matrix, offset, old.scales, old.alpha), new, (2, 3))
        matrix = [list(row) for row in old.matrix]
        matrix[0][1], matrix[0][2] = F(1, 16), F(1, 16)
        with self.assertRaisesRegex(ValueError, "depends_on_inactive"):
            FunctionalBirth(AffineEndpoint(matrix, old.offset, old.scales, old.alpha), new, (2, 3))
        for inactive in ((True,), (4,), (2, 2)):
            with self.subTest(inactive=inactive), self.assertRaisesRegex(ValueError, "inactive_index"):
                FunctionalBirth(old, new, inactive)

    def test_cumulative_staging_is_anchored_to_active_and_preserves_pending(self):
        one, two, limit = (F(1, 1024),)*4, (F(1, 512),)*4, F(11, 16384)
        first = self.birth.stage(self.zero, None, one, limit)
        self.assertTrue(first.accepted)
        self.assertEqual(self.birth.drift(one, two), limit)
        second = self.birth.stage(self.zero, first.pending, two, limit)
        self.assertFalse(second.accepted)
        self.assertEqual(second.reason, "aggregate_drift_from_active")
        self.assertEqual(second.drift, 2*limit)
        self.assertEqual(second.pending, one)
        for equivalent in (self.zero, (F(0), F(1), F(0), F(0))):
            same = self.birth.stage(self.zero, first.pending, equivalent, limit)
            self.assertFalse(same.accepted)
            self.assertEqual(same.reason, "no_function_change")
            self.assertEqual(same.pending, one)
        with self.assertRaisesRegex(ValueError, "existing_pending"):
            self.birth.stage(self.zero, two, one, limit)
        with self.assertRaisesRegex(ValueError, "negative_drift"):
            self.birth.stage(self.zero, None, one, -limit)

    def test_joint_row_edits_use_maximum_and_keep_their_real_function(self):
        gates = (F(1, 8), F(3, 4), F(1, 8), F(1, 8))
        self.assertEqual(self.birth.drift(self.zero, gates), F(11, 128))
        self.assertEqual(self.birth.row_separation, (F(1, 4), F(0), F(11, 16), F(11, 16)))
        state = (F(1), F(-1), F(1, 3), F(-2, 3))
        old, new = self.birth.old.evaluate(state), self.birth.new.evaluate(state)
        independent = tuple((1-g)*a+g*b for g, a, b in zip(gates, old, new))
        self.assertEqual(self.birth.evaluate(gates, state), independent)

    def test_coupled_exact_solution_and_heterogeneous_gates(self):
        matrix = ((F(0), F(1, 2)), (F(1, 4), F(0)))
        old = AffineEndpoint(matrix, (F(1, 8), F(-1, 8)), (F(1),)*2, F(1, 2))
        new = AffineEndpoint(matrix, (F(-1, 8), F(1, 8)), (F(1),)*2, F(1, 2))
        birth = FunctionalBirth(old, new, ())
        cases = [((F(0), F(0)), (F(1, 14), F(-3, 28))),
                 ((F(1, 2), F(1, 2)), (F(0), F(0))),
                 ((F(0), F(1)), (F(3, 14), F(5, 28)))]
        for gates, expected in cases:
            with self.subTest(gates=gates):
                result = birth.fixed_point(gates)
                self.assertEqual(result.state, expected)
                self.assertEqual(birth.evaluate(gates, result.state), expected)
                self.assertGreater(result.max_elimination_denominator_bits, 0)

    def test_elimination_reports_large_exact_intermediates_without_clipping(self):
        a, b = F(1, 2**127-1), F(1, 2**127-3)
        matrix = ((F(0), a), (b, F(0)))
        endpoint = AffineEndpoint(matrix, (F(1, 8), F(-1, 8)), (F(1),)*2, F(1, 2))
        result = FunctionalBirth(endpoint, endpoint, ()).fixed_point((F(0), F(0)))
        x, y = result.state
        self.assertEqual(x, a*y+F(1, 8))
        self.assertEqual(y, b*x-F(1, 8))
        self.assertGreater(result.max_elimination_denominator_bits, 128)

    def test_raw_weight_midpoint_is_not_a_functional_midpoint(self):
        first, second = (F(4), F(1, 16)), (F(1, 16), F(4))
        midpoint = tuple((a+b)/2 for a, b in zip(first, second))
        raw_gain = midpoint[0]*midpoint[1]
        self.assertEqual(first[0]*first[1], F(1, 4))
        self.assertEqual(second[0]*second[1], F(1, 4))
        self.assertEqual(raw_gain, F(4225, 1024))
        with self.assertRaisesRegex(ValueError, "row_gain"):
            AffineEndpoint(((raw_gain,),), (F(0),), (F(1),), F(1, 4))
        endpoint = AffineEndpoint(((F(1, 4),),), (F(0),), (F(1),), F(1, 4))
        birth = FunctionalBirth(endpoint, endpoint, ())
        self.assertEqual(birth.evaluate((F(1, 2),), (F(1),)), (F(1, 4),))

    def test_protocol_parser_keeps_exact_types_and_canonical_fractions(self):
        for bad in (True, 0.5, "01", "1/01", "1/1", "-0", "0/7", "1"*81):
            protocol = deepcopy(self.protocol)
            protocol["old_A"][0][0] = bad
            with self.subTest(value=str(bad)), self.assertRaises(ValueError):
                from_protocol(protocol)
        for active in ([True], [0, 0], [4], [[]]):
            protocol = deepcopy(self.protocol)
            protocol["old_active"] = active
            with self.subTest(active=active), self.assertRaises(ValueError):
                from_protocol(protocol)

    def test_retirement_requires_actual_anchor_state_and_cleared_dependencies(self):
        old = AffineEndpoint(((F(1, 2),),), (F(0),), (F(1),), F(1, 2))
        new = AffineEndpoint(((F(0),),), (F(0),), (F(1),), F(1, 2))
        birth = FunctionalBirth(old, new, ())
        stored, gate = (F(1, 2),), (F(1),)
        before = birth.retirement_numeric_state(gate, stored, (0,))
        self.assertTrue(before.constant_anchors)
        self.assertFalse(before.stored_anchors)
        self.assertFalse(before.numerically_ready)
        old_result = birth.evaluate((F(0),), stored)
        self.assertFalse(birth.retirement_numeric_state(gate, old_result, (0,)).numerically_ready)
        current_result = birth.evaluate(gate, stored)
        self.assertEqual(current_result, (F(0),))
        self.assertTrue(birth.retirement_numeric_state(gate, current_result, (0,)).numerically_ready)
        old2 = AffineEndpoint(((F(1, 2), F(0)), (F(1, 4), F(0))),
                              (F(0), F(0)), (F(1),)*2, F(1, 2))
        new2 = AffineEndpoint(((F(0), F(0)), (F(1, 4), F(0))),
                              (F(0), F(0)), (F(1),)*2, F(1, 2))
        blocked = FunctionalBirth(old2, new2, ()).retirement_numeric_state(
            (F(1), F(1)), (F(0), F(0)), (0,))
        self.assertFalse(blocked.dependencies_cleared)
        self.assertFalse(blocked.numerically_ready)


if __name__ == "__main__":
    unittest.main()
