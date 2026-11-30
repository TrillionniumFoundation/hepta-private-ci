"""Manufactured analytical controls; no original checkpoint or network forward."""
import math
import time
import unittest
from unittest import mock
import numpy as np
import direct_math as M

class Controls(unittest.TestCase):
    def test_active_sphere_has_known_global_ridge_solution(self):
        d=np.eye(2);r=np.array([3.,4.])
        delta,proof=M.trust_region_ridge(d,r,2.,ridge=.2)
        np.testing.assert_allclose(delta,[1.2,1.6],rtol=1e-12,atol=1e-12)
        self.assertAlmostEqual(proof["multiplier"],1.3,places=11)
        self.assertLess(proof["stationarity_relative_l2"],1e-12)
        self.assertEqual(proof["neural_derivatives"],0)

    def test_rank_deficient_design_regularizes_without_rank_cutoff(self):
        d=np.array([[1.,0.,0.],[2.,0.,0.]])
        delta,proof=M.trust_region_ridge(d,[1.,2.],5.,ridge=1.)
        np.testing.assert_allclose(delta,[5./6,0.,0.],rtol=1e-13,atol=1e-13)
        self.assertEqual(proof["multiplier"],0.)
        self.assertEqual(proof["svd_calls"],1)

    def test_zero_radius_is_a_singleton_not_a_secular_failure(self):
        with mock.patch.object(np.linalg,"svd",side_effect=AssertionError("unnecessary SVD")):
            delta,proof=M.trust_region_ridge([[2.,3.]],[7.],0.)
        np.testing.assert_array_equal(delta,[0.,0.])
        self.assertEqual(proof["status"],"SINGLETON_ZERO_RADIUS")
        self.assertEqual(proof["residual_squared"],49.)

    def test_other_modules_consume_the_original_parent_radius(self):
        report={"within_profile":True,"layers":{
            "scorer.1":{"base_squared":1.,"delta_squared":1e-5},
            "scorer.3":{"base_squared":1.,"delta_squared":2e-6},
            "act_head.2":{"base_squared":1.,"delta_squared":1e-6}}}
        radius,proof=M.remaining_last_row_radius(report)
        expected=math.sqrt(3*(.0025**2)-1.1e-5)*(1-M.RADIUS_RESERVE)
        self.assertAlmostEqual(radius,expected,places=15)
        self.assertLess(radius,.005)
        self.assertAlmostEqual(proof["other_layers_delta_squared"],1.1e-5,places=18)
        report["layers"]["act_head.2"]["delta_squared"]=2e-5
        with self.assertRaisesRegex(ValueError,"no residual"):M.remaining_last_row_radius(report)

    def test_shared_option_feature_shift_cannot_create_a_price_direction(self):
        g=np.zeros((32,7,768));g[:,:,0]=np.arange(7)
        y=np.arange(32,dtype=np.int64)%7;parent=np.arange(768,dtype=np.float64)/768
        d,r=M.label_design(g,y,parent)
        shift=np.zeros_like(g);shift[:,:,17]=13.
        other_d,other_r=M.label_design(g+shift,y,parent)
        np.testing.assert_array_equal(d,other_d);np.testing.assert_array_equal(r,other_r)
        np.testing.assert_allclose(d.reshape(32,7,768).sum(1),0,atol=1e-13)
        with self.assertRaises(ValueError):M.label_design(g,y.astype(np.float64),parent)


    def test_nonfinite_intermediates_cannot_be_checked_evidence(self):
        # Finite input and a finite returned delta do not imply finite KKT data.
        with np.errstate(over="ignore", invalid="ignore"):
            with self.assertRaisesRegex(ArithmeticError,"nonfinite"):
                M.trust_region_ridge([[1e200]],[1.],1.)
            with self.assertRaisesRegex(ArithmeticError,"nonfinite"):
                M.trust_region_ridge([[1.]],[1e200],0.)

    def test_fixed_budget_must_reject_an_unlocalized_active_multiplier(self):
        # Eighty bisections cannot shrink this bracket down to the active root.
        # A small scaled stationarity residual alone used to admit this point.
        self.assertEqual(M.BISECTION_STEPS,80)
        with self.assertRaisesRegex(ArithmeticError,"active sphere or complementarity"):
            M.trust_region_ridge(np.diag([1e150,1e-10]),[1.,1e10],1.)

if __name__=="__main__":
    started=time.monotonic();cpu=time.process_time()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Controls)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    import json
    print(json.dumps({"schema":"hepta-laya-direct-math-controls-v1",
        "tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
        "wall_seconds":time.monotonic()-started,"self_cpu_seconds":time.process_time()-cpu,
        "original_weights_read":0,"neural_forward_calls":0,"provider_calls":0}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
