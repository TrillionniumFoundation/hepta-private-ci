"""Synthetic checks only; this module never loads captured model inputs."""
from fractions import Fraction
import unittest
from unittest.mock import patch
import numpy as np
import margin_head_core as m

class MarginHeadTests(unittest.TestCase):
    def setup_problem(self):
        return (np.array([[[1., 1.], [0., 1.], [1., 0.]]], dtype=np.float32),
                np.array([0], dtype=np.int64), np.array([-1., -2.], dtype=np.float32),
                np.zeros((1, 2), dtype=np.float32), np.array([[2.]], dtype=np.float32))

    def test_orthogonal_closed_form_and_fixed_b(self):
        h, slots, base, a, b = self.setup_problem()
        arrays, record = m.construct_head(h, slots, base, a, b)
        expected = np.array([1+m.SOLVE_MARGIN, 2+m.SOLVE_MARGIN])
        np.testing.assert_allclose(arrays["delta_f64"], expected, atol=1e-12, rtol=0)
        np.testing.assert_allclose(arrays["a3_f32"], (expected/2)[None], atol=0, rtol=0)
        self.assertEqual(record["solver_invocations"], 1)
        self.assertFalse(record["optimality_proved"])
        self.assertIsNone(record["radius_constraint"])
        gates, witness = m.exact_stored_check(h, slots, base, a, b, arrays["a3_f32"])
        self.assertTrue(gates["all_exact_margins_ge_accept"])
        margins=[Fraction(int(x["numerator"]),int(x["denominator"])) for x in witness["margins"]]
        self.assertEqual(margins,[Fraction(1,512)]*2)

    def test_negative_b_and_group_order(self):
        h, slots, base, a, b = self.setup_problem()
        h=np.concatenate([h,h[:,[1,2,0]]],axis=0);slots=np.array([0,2])
        b=-b
        arrays,_=m.construct_head(h,slots,base,a,b)
        self.assertTrue(np.all(arrays["a3_f32"]<0))
        self.assertEqual(arrays["constraint_order"].tolist(),[[0,0,1],[0,0,2],[1,2,0],[1,2,1]])
        gates,_=m.exact_stored_check(h,slots,base,a,b,arrays["a3_f32"])
        self.assertTrue(gates["all_exact_margins_ge_accept"])

    def test_exact_acceptance_boundary_and_stored_norm(self):
        h=np.array([[[1.],[0.]]],dtype=np.float32);slots=np.array([0])
        base=np.array([0.],dtype=np.float32);a=np.array([[0.]],dtype=np.float32);b=np.array([[1.]],dtype=np.float32)
        row=np.array([[m.ACCEPT_MARGIN]],dtype=np.float32)
        gates,witness=m.exact_stored_check(h,slots,base,a,b,row)
        self.assertTrue(gates["all_exact_margins_ge_accept"])
        self.assertEqual(witness["update_norm_squared"],{"numerator":"1","denominator":"1048576"})
        below=np.nextafter(row,np.array([[-np.inf]],dtype=np.float32))
        rejected,_=m.exact_stored_check(h,slots,base,a,b,below)
        self.assertFalse(rejected["all_exact_margins_ge_accept"])
        self.assertTrue(rejected["all_exact_margins_strictly_positive"])

    def test_no_radius_assumption(self):
        h,slots,base,a,b=self.setup_problem()
        arrays,_=m.construct_head(h,slots,base,a,b)
        gates,_=m.exact_stored_check(h,slots,base,a,b,arrays["a3_f32"])
        self.assertGreater(gates["relative_stored_update_norm_float"],1)
        self.assertIsNone(gates["radius_constraint"])

    def test_reject_zero_b_zero_rows_nonfinite_and_non_f32(self):
        h,slots,base,a,b=self.setup_problem()
        cases=[(h,slots,base,a,b*0),(h*0,slots,base,a,b),
               (h*np.nan,slots,base,a,b),(h,slots,base.astype(float)+1e-10,a,b)]
        for args in cases:
            with self.subTest(args_shape=np.shape(args[0])):
                with self.assertRaises(ValueError):m.construct_head(*args)

    def test_reject_shapes_and_slots(self):
        h,slots,base,a,b=self.setup_problem()
        cases=[(h[0],slots,base,a,b),(h,np.array([3]),base,a,b),
               (h,np.array([0.]),base,a,b),(h,slots,base,a[0],b),
               (np.array(1.),slots,base,a,b)]
        for args in cases:
            with self.subTest(shape=np.shape(args[0])):
                with self.assertRaises(ValueError):m.construct_head(*args)

    def test_single_failed_solver_is_retained_without_retry(self):
        h,slots,base,a,b=self.setup_problem()
        class Result:
            x=np.array([1.,2.]);success=False;status=9;message="synthetic iteration limit";nit=2000
        with patch.object(m,"minimize",return_value=Result()) as call:
            arrays,record=m.construct_head(h,slots,base,a,b)
        self.assertEqual(call.call_count,1)
        self.assertFalse(record["solver_success"])
        self.assertEqual(record["solver_status"],9)
        self.assertTrue(np.isfinite(arrays["a3_f32"]).all())
        self.assertFalse(record["optimality_proved"])

    def test_raw_negative_multiplier_is_not_clipped(self):
        h,slots,base,a,b=self.setup_problem()
        class Result:
            x=np.array([-0.25,1.]);success=False;status=9;message="synthetic outside bounds";nit=2
        with patch.object(m,"minimize",return_value=Result()):
            arrays,record=m.construct_head(h,slots,base,a,b)
        self.assertLess(arrays["alpha"][0],0)
        self.assertLess(arrays["delta_f64"][0],0)
        self.assertFalse(record["returned_multiplier_clipping"])
        self.assertFalse(record["dual_feasible_multiplier_sign"])
        self.assertFalse(record["dual_objective_is_rigorous_lower_bound"])

    def test_nonfinite_solver_result_retains_raw_evidence(self):
        h,slots,base,a,b=self.setup_problem()
        class Result:
            x=np.array([np.nan,1.]);success=False;status=5;message="synthetic invalid return";nit=1
        with patch.object(m,"minimize",return_value=Result()):
            with self.assertRaises(m.ConstructionFailure) as captured:
                m.construct_head(h,slots,base,a,b)
        self.assertTrue(np.isnan(captured.exception.arrays["raw_returned_z"][0]))
        self.assertEqual(captured.exception.diagnostics["solver_status"],5)

if __name__ == "__main__":unittest.main()

