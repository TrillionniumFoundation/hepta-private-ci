"""Analytic low-dimensional controls embedded in the original147-coordinate box."""
from fractions import Fraction
import hashlib
import unittest
import numpy as np
import cone_direction as C
import dual_ray


def unpack(row):
    return Fraction(int(row["numerator"]),int(row["denominator"]))


class ConeDirectionControls(unittest.TestCase):
    def problem(self,radius_word=2.0):
        a=np.zeros((2,147),dtype="<f8");a[0,0]=1.;a[1,1]=1.
        b=np.ones(2,dtype="<f8")
        q=np.zeros(147,dtype="<f8");q[0]=radius_word
        return a,b,q

    def test_new_direction_succeeds_where_one_fixed_ray_cannot(self):
        a,b,q=self.problem()
        # On old lambda=(1,0), best bound=1/2, exactly the ball threshold.
        old_bound=Fraction(1,2)
        work={};stored=[]
        def seal(point,lam):
            stored.append((point.copy(),lam.copy()))
            return dict(multiplier_sha256=C.digest(lam),private_fixture=True)
        result=C.optimize(a,b,q,work,seal=seal)
        self.assertTrue(result["exclusion_proved"])
        exact=result["exact_best_scale_on_new_direction"]
        self.assertEqual(unpack(exact["original_ball_objective_bound"]),old_bound)
        self.assertEqual(unpack(exact["maximum_ray_dual"]),Fraction(1))
        self.assertGreater(unpack(exact["maximum_ray_dual"]),old_bound)
        self.assertEqual(len(stored),1)
        np.testing.assert_array_equal(stored[0][1],[1.,1.])
        self.assertFalse(result["actual_neural_candidate"])
        self.assertFalse(result["global_optimum_of_all_necessary_directions_proven"])

    def test_original_larger_ball_is_not_excluded(self):
        a,b,q=self.problem(4.)
        result=C.optimize(a,b,q,{})
        self.assertFalse(result["exclusion_proved"])
        self.assertEqual(unpack(result["exact_best_scale_on_new_direction"]["maximum_ray_dual"]),Fraction(1))
        self.assertEqual(unpack(result["exact_best_scale_on_new_direction"]["original_ball_objective_bound"]),Fraction(2))

    def test_solver_abstention_is_not_an_infeasibility_certificate(self):
        a,b,q=self.problem()
        a[1]= -a[0]
        result=C.optimize(a,b,q,{})
        self.assertEqual(result["status"],"ABSTAINED_NO_NEW_CERTIFICATE")
        self.assertFalse(result["exclusion_proved"])
        self.assertFalse(result["partial_vectors_available"])

    def test_one_solve_only_and_original_words_unchanged(self):
        a,b,q=self.problem();before=[x.tobytes() for x in (a,b,q)];work={}
        C.optimize(a,b,q,work)
        self.assertEqual([x.tobytes() for x in (a,b,q)],before)
        with self.assertRaisesRegex(ValueError,"one frozen"):
            C.optimize(a,b,q,work)
        a[0,0]=np.inf
        with self.assertRaisesRegex(ValueError,"bounded original"):
            C.optimize(a,b,q,{})


if __name__=="__main__":
    unittest.main()
