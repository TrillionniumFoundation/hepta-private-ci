"""Independent exact-arithmetic and input-contract checks; public toy data only."""
import json
import math
import unittest
from fractions import Fraction
import numpy as np
from .linear_feasibility import verify_linear_infeasibility

def rational(row):
    return Fraction(int(row["numerator"]), int(row["denominator"]))

class LinearFeasibilityTests(unittest.TestCase):
    def check(self, a, b, lam):
        return verify_linear_infeasibility(np.asarray(a,dtype=np.float64),
            np.asarray(b,dtype=np.float64),lam)

    def test_two_dimensional_contradiction(self):
        r=self.check([[1.,0.],[0.,1.],[-1.,-1.]],[1.,1.,-1.],[1,1,1])
        self.assertTrue(r["verified"])
        self.assertEqual([rational(x) for x in r["annihilator"]],[0,0])
        self.assertEqual(rational(r["weighted_rhs"]),1)

    def test_boundary_feasible_problem_is_not_verified(self):
        r=self.check([[1.],[-1.]],[1.,-1.],[1,1])
        self.assertFalse(r["verified"])
        self.assertEqual(r["rejection_reasons"],["nonpositive_exact_weighted_rhs"])
        self.assertFalse(r["failed_check_implies_feasible"])

    def test_negative_multiplier_cannot_prove_contradiction(self):
        r=self.check([[1.],[1.]],[2.,1.],[1,-1])
        self.assertEqual(rational(r["weighted_rhs"]),1)
        self.assertTrue(r["annihilator_is_zero"])
        self.assertFalse(r["verified"])
        self.assertEqual(r["rejection_reasons"],["negative_multiplier"])

    def test_ulp_residual_is_not_zero(self):
        r=self.check([[1.],[-np.nextafter(1.,math.inf)]],[1.,0.],[1,1])
        self.assertEqual(rational(r["annihilator"][0]),-Fraction(1,1<<52))
        self.assertFalse(r["verified"])

    def test_smallest_binary64_subnormal_residual_is_not_zero(self):
        tiny=np.nextafter(0.,1.)
        r=self.check([[1.],[-1.],[tiny]],[1.,0.,0.],[1,1,1])
        self.assertEqual(rational(r["annihilator"][0]),Fraction(1,1<<1074))
        self.assertFalse(r["verified"])

    def test_exact_binary64_not_decimal_reinterpretation(self):
        r=self.check([[.1],[.2],[-.3]],[1.,0.,0.],[1,1,1])
        self.assertEqual(rational(r["annihilator"][0]),Fraction(1,1<<55))
        self.assertFalse(r["verified"])

    def test_positive_rhs_below_float_range_remains_positive(self):
        small=Fraction(1,1<<1074)
        r=self.check([[1.],[-1.]],[np.nextafter(0.,1.),0.],[small,small])
        self.assertEqual(rational(r["weighted_rhs"]),Fraction(1,1<<2148))
        self.assertTrue(r["verified"])

    def test_large_exact_cancellation_does_not_overflow(self):
        k=10**400
        r=self.check([[1e308],[-1e308]],[1.,0.],[k,k])
        self.assertTrue(r["verified"])
        self.assertEqual(rational(r["weighted_rhs"]),k)

    def test_explicit_rational_forms_and_canonical_identity(self):
        a,b=[[1.],[-1.]],[1.,0.]
        x=self.check(a,b,[Fraction(1,2),Fraction(1,2)])
        y=self.check(a,b,[(1,2),(2,4)])
        z=self.check(a,b,[(2,1),(2,1)])
        self.assertTrue(x["verified"] and y["verified"] and z["verified"])
        self.assertEqual(x["argument_sha256"],y["argument_sha256"])
        self.assertNotEqual(x["argument_sha256"],z["argument_sha256"])
        self.assertEqual(x["problem_sha256"],z["problem_sha256"])

    def test_float_guesses_and_invalid_rationals_are_rejected(self):
        for lam in ([.5,.5],[True,1],[(1,0),1],[("1",2),1],["1/2",1]):
            with self.subTest(lam=lam):
                with self.assertRaises(ValueError):
                    self.check([[1.],[-1.]],[1.,0.],lam)

    def test_shape_and_nonfinite_contract(self):
        cases=[(np.empty((0,1)),np.empty(0)),(np.empty((1,0)),np.ones(1)),
               (np.ones((2,1)),np.ones(1)),(np.ones(2),np.ones(2)),
               (np.array([[np.inf],[-1.]]),np.ones(2)),
               (np.array([[1.],[-1.]]),np.array([np.nan,0.]))]
        for a,b in cases:
            with self.subTest(shape=a.shape):
                with self.assertRaises(ValueError):
                    verify_linear_infeasibility(a,b,[1,1])

    def test_non_binary64_arrays_are_rejected(self):
        for dtype in (np.float32,np.int64,np.complex128,np.bool_,object):
            with self.subTest(dtype=dtype):
                a=np.array([[1],[-1]],dtype=dtype)
                with self.assertRaises(ValueError):
                    verify_linear_infeasibility(a,np.array([1.,0.]),[1,1])
        with self.assertRaises(ValueError):
            self.check([[1.],[-1.]],[1.,0.],[1])

    def test_readonly_inputs_and_multiplier_pairs_unchanged(self):
        a=np.array([[1.,-0.],[-1.,0.]])
        b=np.array([1.,0.])
        a.flags.writeable=False
        b.flags.writeable=False
        before=(a.tobytes(),b.tobytes(),a.dtype.str,b.dtype.str)
        lam=[[1,2],[1,2]]
        r=verify_linear_infeasibility(a,b,lam)
        self.assertTrue(r["verified"])
        self.assertEqual(before,(a.tobytes(),b.tobytes(),a.dtype.str,b.dtype.str))
        self.assertFalse(a.flags.writeable or b.flags.writeable)
        self.assertEqual(lam,[[1,2],[1,2]])
        json.dumps(r,allow_nan=False)

    def test_identity_is_layout_independent_but_preserves_signed_zero(self):
        a=np.array([[1.,0.],[-1.,-0.]])
        b=np.array([1.,0.])
        first=verify_linear_infeasibility(a,b,[1,1])
        second=verify_linear_infeasibility(np.asfortranarray(a).astype(">f8"),b.astype(">f8"),[1,1])
        self.assertEqual(first["problem_sha256"],second["problem_sha256"])
        a[1,1]=0.
        third=verify_linear_infeasibility(a,b,[1,1])
        self.assertTrue(third["verified"])
        self.assertNotEqual(first["matrix_sha256"],third["matrix_sha256"])

    def test_result_does_not_alias_input_and_zero_argument_is_not_verified(self):
        a=np.array([[1.],[-1.]])
        b=np.array([1.,0.])
        r=verify_linear_infeasibility(a,b,[1,1])
        frozen=json.dumps(r,sort_keys=True)
        a[:]=0.;b[:]=0.
        self.assertEqual(frozen,json.dumps(r,sort_keys=True))
        z=verify_linear_infeasibility(a,b,[0,0])
        self.assertFalse(z["verified"])
        self.assertFalse(z["search_performed"])

if __name__=="__main__":
    unittest.main()
