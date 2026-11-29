"""Public small QPs; never load actual model arrays."""
from fractions import Fraction
from unittest.mock import patch
import unittest
import numpy as np
from cell_solve import single_row_bound, solve_one, scope


class SolveTests(unittest.TestCase):
    def test_single_row_exact_exclusion_is_strict_at_ball_boundary(self):
        a=np.zeros((1,147));a[0,0]=1
        q=np.zeros((3,49));q[0,0]=2
        boundary=single_row_bound(a,np.asarray([1.]),q,{},lambda:None)
        self.assertFalse(boundary["recorded_constraint_ball_excluded"])
        b=np.asarray([np.nextafter(1.,np.inf)])
        result=single_row_bound(a,b,q,{},lambda:None)
        lam=result["multiplier"]
        self.assertEqual(result["lower_bound"],lam*Fraction(float(b[0]))-lam*lam/2)
        self.assertTrue(result["recorded_constraint_ball_excluded"])

    def test_single_row_non_exclusion_does_not_prove_joint_feasible(self):
        a=np.zeros((2,147));a[:,0]=[1,-1]
        q=np.zeros((3,49));q[0,0]=2
        result=single_row_bound(a,np.asarray([.5,.5]),q,{},lambda:None)
        self.assertFalse(result["recorded_constraint_ball_excluded"])
        self.assertIn("no joint feasibility",result["claim"])

    def test_empty_system_never_calls_numerical_solver(self):
        work={}
        with patch("cell_solve.active_projection.solve_dual",side_effect=AssertionError):
            point,lam,proof=solve_one("inner",np.empty((0,147)),np.empty(0),
                np.empty(0),np.zeros((3,49)),work,lambda:None)
        self.assertEqual(point.tolist(),[0.]*147)
        self.assertEqual(lam.size,0)
        self.assertEqual(work["solvers"]["inner"]["numerical_optimizer_calls"],0)
        with self.assertRaisesRegex(RuntimeError,"duplicate"):
            solve_one("inner",np.empty((0,147)),np.empty(0),np.empty(0),
                np.zeros((3,49)),work,lambda:None)

    def test_inner_multipliers_are_rechecked_only_on_outer(self):
        a=np.zeros((1,147));a[0,0]=1
        q=np.zeros((3,49));q[0,0]=2
        point,lam,proof=solve_one("inner",a,np.asarray([2.]),np.asarray([.25]),
            q,{},lambda:None)
        self.assertAlmostEqual(point[0],2.)
        self.assertEqual(proof["lower_bound"],Fraction(-3,2))
        self.assertFalse(proof["recorded_constraint_ball_excluded"])

    def test_numerical_abstention_has_no_fabricated_multiplier(self):
        import active_projection
        work={}
        with patch("cell_solve.active_projection.solve_dual",
                side_effect=active_projection.SolverAbstained("rank guard")):
            result=solve_one("outer",np.ones((1,147)),np.ones(1),np.ones(1),
                np.zeros((3,49)),work,lambda:None)
        self.assertIsNone(result)
        self.assertFalse(work["solvers"]["outer"]["infeasibility_proved"])
        self.assertFalse(work["solvers"]["outer"]["partial_primal_dual_vectors_available"])

    def test_returned_vectors_are_sealed_before_late_budget_check(self):
        state=dict(returned=False);sealed=[];work={}
        def budget():
            if state["returned"]:
                raise TimeoutError("late")
        def solver(*args):
            state["returned"]=True
            return np.zeros(147),np.zeros(1),dict(converged=True)
        def seal(kind,point,lam):
            sealed.append((kind,point.size,lam.size))
            return dict(sha256="synthetic")
        with patch("cell_solve.active_projection.solve_dual",side_effect=solver):
            with self.assertRaises(TimeoutError):
                solve_one("inner",np.ones((1,147)),np.ones(1),np.ones(1),
                    np.zeros((3,49)),work,budget,seal)
        self.assertEqual(sealed,[("inner",147,1)])
        self.assertEqual(work["solver_returns_completed"],1)
        self.assertEqual(work["solvers"]["inner"]["status"],"NUMERICAL_RETURNED")

    def test_scope_upgrade_uses_only_certificate_support_graphs(self):
        proof=dict(recorded_constraint_ball_excluded=True)
        ids=[dict(world_index=1),dict(world_index=2)]
        worlds=[dict(world_index=1,support_unique=True),
                dict(world_index=2,support_unique=False)]
        self.assertEqual(scope(proof,[0],ids,worlds)["kind"],"ONE_GRAPH_UPPER_UNATTAINABLE")
        self.assertEqual(scope(proof,[0,1],ids,worlds)["kind"],"FIXED_SUPPORT_CELLS_ONLY")
        worlds[1]["support_unique"]=True
        self.assertEqual(scope(proof,[0,1],ids,worlds)["kind"],"JOINT_ALL_GRAPH_UPPER_UNATTAINABLE")


if __name__=="__main__":
    unittest.main()
