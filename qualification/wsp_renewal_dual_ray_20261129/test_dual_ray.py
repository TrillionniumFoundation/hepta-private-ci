"""Manufactured exact geometric controls; no real checkpoint or new entropy."""
from fractions import Fraction as F
import copy
import hashlib
import math
import struct
import unittest
from unittest.mock import patch

import dual_ray as ray


def digest(values):
    return hashlib.sha256(b"".join(struct.pack("<d", value) for value in values)).hexdigest()


def row(*values):
    return list(map(float, values)) + [0.] * (147 - len(values))


def fixture(matrix=None, rhs=None, weights=None):
    matrix = matrix if matrix is not None else [row(1.)]
    rhs = rhs if rhs is not None else [2.]
    weights = weights if weights is not None else [100.]
    parent = row(2.)
    # Independent direct Fraction reference, deliberately without Meter/code helpers.
    image = [sum((F(w)*F(a[j]) for a,w in zip(matrix,weights)), F(0))
             for j in range(147)]
    alpha = sum((F(w)*F(b) for w,b in zip(weights,rhs)), F(0))
    old = alpha - sum((v*v for v in image),F(0))/2
    objective = sum((F(v)*F(v) for v in parent),F(0))/8
    pack = lambda x: {"numerator":str(x.numerator),"denominator":str(x.denominator)}
    expected = {
        "matrix_sha256":digest([v for a in matrix for v in a]),
        "rhs_sha256":digest(rhs), "multiplier_sha256":digest(weights),
        "parent_q_sha256":digest(parent),
        "fixed_lower_bound":pack(old), "ball_objective_bound":pack(objective)}
    return [matrix,rhs,weights,parent,expected]


def fraction(value):
    return F(int(value["numerator"]),int(value["denominator"]))


class RayControls(unittest.TestCase):
    def test_bad_original_scale_has_strictly_better_exact_same_ray_certificate(self):
        work = {}
        result = ray.audit_direction(*fixture(),work)
        self.assertEqual(fraction(result["fixed_lower_bound"]),-4800)
        self.assertEqual(fraction(result["optimal_nonnegative_ray_scale"]),F(1,50))
        self.assertEqual(fraction(result["maximum_ray_dual"]),2)
        self.assertEqual(fraction(result["original_ball_objective_bound"]),F(1,2))
        self.assertTrue(result["recorded_constraint_ball_excluded"])
        self.assertEqual(result["new_numeric_optimizer_calls"],0)
        self.assertFalse(result["new_multiplier_vector_constructed"])
        self.assertEqual(work,result["work"])
        self.assertEqual(work["ray_audits_completed"],1)

    def test_closed_ball_boundary_and_feasible_below_are_not_excluded(self):
        for b,maximum in ((1.,F(1,2)),(.5,F(1,8))):
            with self.subTest(bound=b):
                result=ray.audit_direction(*fixture(rhs=[b]),{})
                self.assertFalse(result["recorded_constraint_ball_excluded"])
                self.assertEqual(fraction(result["maximum_ray_dual"]),maximum)

    def test_zero_image_positive_linear_term_is_affine_farkas_without_radius_extrapolation(self):
        result=ray.audit_direction(*fixture([row(1.),row(-1.)],[1.,1.],[1.,1.]),{})
        self.assertEqual(fraction(result["alpha"]),2)
        self.assertEqual(fraction(result["beta"]),0)
        self.assertEqual(result["certificate_kind"],"AFFINE_FARKAS_RAY")
        self.assertTrue(result["recorded_constraint_ball_excluded"])
        self.assertIsNone(result["maximum_ray_dual"])
        self.assertIsNone(result["optimal_nonnegative_ray_scale"])
        self.assertFalse(result["new_radius_claim"])
        self.assertFalse(result["necessary_rows_authenticated"])

    def test_nonpositive_linear_term_cannot_pass_the_squared_inequality(self):
        for b,weight in ((-2.,100.),(0.,100.),(2.,0.),(2.,-0.)):
            result=ray.audit_direction(*fixture(rhs=[b],weights=[weight]),{})
            self.assertFalse(result["recorded_constraint_ball_excluded"])
            self.assertEqual(fraction(result["maximum_ray_dual"]),0)
            self.assertEqual(fraction(result["optimal_nonnegative_ray_scale"]),0)

    def test_exact_ray_is_invariant_under_extreme_representable_positive_scaling(self):
        hashes=set()
        for scale in (1.,math.ldexp(1.,900),math.ldexp(1.,-1000)):
            result=ray.audit_direction(*fixture(weights=[scale]),{})
            self.assertEqual(fraction(result["maximum_ray_dual"]),2)
            self.assertTrue(result["recorded_constraint_ball_excluded"])
            hashes.add(result["input_word_sha256"]["multiplier_sha256"])
        self.assertEqual(len(hashes),3)

    def test_explicit_feasible_point_protects_against_false_geometric_exclusion(self):
        # delta=(1/4,-1/2,0,...) lies strictly inside R=1.
        delta=(F(1,4),F(-1,2))
        self.assertLess(sum(v*v for v in delta),1)
        for k in range(1,25):
            matrix=[row(1.,0.),row(0.,-1.),row(-1.,1.)]
            rhs=[.25,.5,-.75-k/32.]
            weights=[k/16.,(25-k)/16.,.25]
            for a,b in zip(matrix,rhs):
                self.assertGreaterEqual(sum(F(a[i])*delta[i] for i in range(2)),F(b))
            result=ray.audit_direction(*fixture(matrix,rhs,weights),{})
            self.assertFalse(result["recorded_constraint_ball_excluded"])
            self.assertLessEqual(fraction(result["maximum_ray_dual"]),F(1,2))

    def test_whole_word_and_old_fraction_bindings_reject_corruption(self):
        changed=fixture()
        changed[0][0][1]=-0. # Same geometric number, different source word.
        work={}
        with self.assertRaisesRegex(ValueError,"word identity"):
            ray.audit_direction(*changed,work)
        self.assertNotIn("ray_audits_completed",work)
        for key in ("fixed_lower_bound","ball_objective_bound"):
            changed=fixture()
            changed[4][key]["numerator"]=str(int(changed[4][key]["numerator"])+1)
            work={}
            with self.assertRaises(ValueError):
                ray.audit_direction(*changed,work)
            self.assertNotIn("ray_audits_completed",work)

    def test_invalid_direction_shape_word_and_fraction_caps_fail_closed(self):
        invalid=[]
        case=fixture();case[2][0]=-1.;invalid.append(case)
        case=fixture();case[0][0][0]=float("nan");invalid.append(case)
        case=fixture();case[2][0]=True;invalid.append(case)
        case=fixture();case[3].pop();invalid.append(case)
        case=fixture();case[4]["ball_objective_bound"]={"numerator":"1","denominator":"0"};invalid.append(case)
        case=fixture();case[4]["fixed_lower_bound"]={"numerator":"1"*2501,"denominator":"1"};invalid.append(case)
        for args in invalid:
            work={}
            with self.assertRaises(ValueError):
                ray.audit_direction(*args,work)
            self.assertNotIn("ray_audits_completed",work)
        with patch.object(ray,"MAX_BITS",8):
            with self.assertRaisesRegex(ValueError,"bit cap"):
                ray.audit_direction(*fixture(),{})

    def test_final_interruption_and_complete_frame_limit_never_mark_audit_completed(self):
        baseline=ray.audit_direction(*fixture(),{})
        checks=baseline["work"]["budget_checks"]
        calls=0
        work={}
        def interrupt_final():
            nonlocal calls
            calls+=1
            if calls==checks:
                raise TimeoutError("final budget")
        with self.assertRaises(TimeoutError):
            ray.audit_direction(*fixture(),work,interrupt_final)
        self.assertEqual(work["budget_checks"],checks)
        self.assertEqual(work["certificate_encodings_completed"],1)
        self.assertNotIn("ray_audits_completed",work)
        work={}
        with patch.object(ray,"MAX_CERTIFICATE_BYTES",1):
            with self.assertRaisesRegex(ValueError,"whole certificate"):
                ray.audit_direction(*fixture(),work)
        self.assertEqual(work["certificate_encodings_completed"],1)
        self.assertNotIn("ray_audits_completed",work)


if __name__=="__main__":
    unittest.main()
