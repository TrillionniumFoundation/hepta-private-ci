"""Independent primal-QP controls and edge cases for joint_margin_dual."""
import unittest
import numpy as np
from scipy.optimize import minimize, LinearConstraint, nnls
from tools.parameter_field.joint_margin_dual import solve_joint_margin_edit, JointMarginDomainError

RECORDS = []

def primal_oracle(W, H, y, m, Q):
    q, d = W.shape
    rows, rhs = [], []
    for t, h in enumerate(H):
        for j in range(q):
            if j == y[t]:
                continue
            c = np.zeros((q, d))
            c[y[t]] = h
            c[j] = -h
            rows.append(c.ravel())
            rhs.append(m[t] - (W[y[t]]-W[j]) @ h)
    C = np.array(rows)
    constraints = [LinearConstraint(C, np.array(rhs), np.inf)]
    if Q.shape[1]:
        equality = []
        for cls in range(q):
            for k in range(Q.shape[1]):
                e = np.zeros((q,d))
                e[cls] = Q[:, k]
                equality.append(e.ravel())
        constraints.append(LinearConstraint(np.array(equality), 0., 0.))
    out = minimize(lambda x:.5*float(x@x), np.zeros(q*d),
                   jac=lambda x:x, method="SLSQP", constraints=constraints,
                   options={"ftol":1e-12, "maxiter":1000, "disp":False})
    return out, C, np.array(rhs)


def independently_check_primal_kkt(out, C, rhs, Q, q, d):
    gap=C@out.x-rhs
    scales=np.maximum(1.,np.maximum(np.abs(rhs),np.abs(C@out.x)))
    U=np.linalg.qr(Q,mode="complete")[0][:,Q.shape[1]:] if Q.shape[1] else np.eye(d)
    free=(out.x.reshape(q,d)@U).ravel()
    Cfree=np.stack([(row.reshape(q,d)@U).ravel() for row in C])
    active=np.flatnonzero(gap<=1e-7*scales)
    if len(active):
        lam,residual=nnls(Cfree[active].T,free)
        complementarity=float(np.max(np.abs(lam*gap[active]),initial=0.))/max(1.,abs(float(out.fun)))
    else:
        lam=np.empty(0);residual=float(np.linalg.norm(free));complementarity=0.
    stationarity=float(residual/max(1.,np.linalg.norm(free)))
    feasibility=float(np.min(gap/scales))
    protection=float(np.max(np.abs(out.x.reshape(q,d)@Q),initial=0.))
    passed=bool(np.isfinite(out.x).all() and feasibility>=-1e-8 and stationarity<=1e-8 and
                complementarity<=2e-8 and protection<=1e-8 and np.all(lam>=0))
    return {"passed":passed,"primal_relative_min":feasibility,"stationarity_relative":stationarity,
            "complementarity_relative":complementarity,"protection_absolute":protection,
            "active_rows":len(active),"reported_solver_success":bool(out.success),
            "reported_solver_message":str(out.message)}

class JointMarginControls(unittest.TestCase):
    def test_coupled_queries_have_strictly_cheaper_joint_solution(self):
        W = np.array([[0.,-.5],[0.,.5]])
        H = np.array([[1.,0.],[1.,1.]])
        r = solve_joint_margin_edit(W,H,np.array([1,1]),1.)
        # Independent exact reasoning: delta-v=(1,0), energy=1/4.
        # Per-query selected displacement (1,0) forces delta-v=(1,-1), energy=1/2.
        self.assertAlmostEqual(r.diagnostics["actual_energy"], .25, places=13)
        self.assertEqual(r.diagnostics["active_constraints"], 1)
        np.testing.assert_allclose(r.actual_delta, [[-.5,0],[.5,0]], atol=1e-14,rtol=0)
        self.assertAlmostEqual(.5*np.sum(np.array([[-.5,.5],[.5,-.5]])**2), .5)
        RECORDS.append({"case":"coupled_analytic","selected_energy":.5,"joint":r.diagnostics})

    def test_64_independent_full_primal_qp_controls(self):
        rng = np.random.default_rng(20261231)
        for k in range(64):
            d = 4+k%5
            q = 2+k%5
            rdim = k%3
            n = 1+k%min(3,d-rdim)
            basis,_ = np.linalg.qr(rng.normal(size=(d,d)))
            Q = basis[:,:rdim]
            H = rng.normal(size=(n,d))
            W = rng.normal(size=(q,d))
            y = rng.integers(q,size=n)
            m = rng.uniform(.1,1.5,size=n)
            result = solve_joint_margin_edit(W,H,y,m,Q,dual_tolerance=1e-9)
            oracle,C,rhs = primal_oracle(W,H,y,m,Q)
            oracle_kkt=independently_check_primal_kkt(oracle,C,rhs,Q,q,d)
            self.assertTrue(oracle_kkt["passed"],(k,oracle_kkt))
            delta = result.actual_delta.ravel()
            rel = abs(result.diagnostics["actual_energy"]-oracle.fun)/max(1.,abs(oracle.fun))
            self.assertLess(rel,2e-8,k)
            self.assertLess(float(np.linalg.norm(delta-oracle.x)),2e-5,k)
            self.assertGreaterEqual(float(np.min(C@delta-rhs)),-2e-8,k)
            self.assertGreaterEqual(float(np.min(result.alpha,initial=0.)),-1e-14)
            self.assertLess(result.diagnostics["actual_protected_drift"],2e-8)
            self.assertLess(abs(result.diagnostics["primal_dual_gap_float"])/max(1.,abs(oracle.fun)),2e-8)
            RECORDS.append({"case":"random_primal","index":k,"q":q,"d":d,"n":n,
                            "protection_rank":rdim,"oracle_success":bool(oracle.success),
                            "oracle_iterations":int(oracle.nit),"oracle_energy":float(oracle.fun),"oracle_kkt":oracle_kkt,
                            "relative_energy_difference":rel,"delta_error":float(np.linalg.norm(delta-oracle.x)),
                            "result":result.diagnostics})

    def test_class_and_query_permutations(self):
        rng = np.random.default_rng(37)
        W=rng.normal(size=(5,6));H=rng.normal(size=(3,6));y=np.array([0,3,4]);m=np.array([.3,1.,.8])
        a=solve_joint_margin_edit(W,H,y,m)
        cp=np.array([3,0,4,1,2]);qi=np.array([2,0,1]);inv=np.argsort(cp)
        b=solve_joint_margin_edit(W[cp],H[qi],inv[y[qi]],m[qi])
        np.testing.assert_allclose(b.weights[inv],a.weights,rtol=2e-11,atol=2e-11)

    def test_orthogonal_coordinates(self):
        rng=np.random.default_rng(43)
        W=rng.normal(size=(4,6));H=rng.normal(size=(3,6))
        U,_=np.linalg.qr(rng.normal(size=(6,6)));Q=np.eye(6)[:,:1];y=np.array([0,3,1])
        a=solve_joint_margin_edit(W,H,y,.7,Q)
        b=solve_joint_margin_edit(W@U,H@U,y,.7,U.T@Q)
        np.testing.assert_allclose(b.weights@U.T,a.weights,rtol=3e-11,atol=3e-11)

    def test_hidden_scale_and_common_logit_mode(self):
        rng=np.random.default_rng(71)
        W=rng.normal(size=(4,5));H=rng.normal(size=(2,5));y=np.array([2,0])
        a=solve_joint_margin_edit(W,H,y,.6)
        b=solve_joint_margin_edit(W/7,H*7,y,.6)
        np.testing.assert_allclose(b.actual_delta*7,a.actual_delta,rtol=2e-11,atol=2e-11)
        common=rng.normal(size=5)
        c=solve_joint_margin_edit(W+common,H,y,.6)
        np.testing.assert_allclose(c.actual_delta,a.actual_delta,rtol=2e-11,atol=2e-11)

    def test_noop_allows_dependent_and_fully_protected_queries(self):
        W=np.array([[0.,0.],[3.,0.]])
        H=np.array([[1.,0.],[1.,0.]])
        a=solve_joint_margin_edit(W,H,np.array([1,1]),1.,np.eye(2))
        self.assertEqual(a.diagnostics["numerical_status"],"NOOP")
        self.assertEqual(a.diagnostics["projected_query_rank"],0)
        self.assertTrue(a.diagnostics["actual_requested_margins_pass"])
        np.testing.assert_array_equal(a.weights,W)

    def test_needed_dependent_query_edit_rejects_without_feasibility_claim(self):
        W=np.zeros((2,2));H=np.array([[1.,0.],[1.,0.]])
        with self.assertRaisesRegex(JointMarginDomainError,"full-row-rank"):
            solve_joint_margin_edit(W,H,np.array([1,1]),1.)

    def test_protected_projection_roundoff_is_not_editability(self):
        Q=np.array([[1.],[1.]])/np.sqrt(2)
        H=Q.T.copy()
        with self.assertRaisesRegex(JointMarginDomainError,"full-row-rank"):
            solve_joint_margin_edit(np.zeros((2,2)),H,np.array([1]),1.,Q)

    def test_stored_margin_pass_is_separate_from_dual_convergence(self):
        W=np.array([[1e16],[1e16]])
        r=solve_joint_margin_edit(W,np.array([[1.]]),np.array([1]),1.)
        self.assertEqual(r.diagnostics["numerical_status"],"CONVERGED")
        self.assertFalse(r.diagnostics["actual_requested_margins_pass"])
        self.assertEqual(r.diagnostics["actual_energy"],0.)
        self.assertGreater(r.diagnostics["stored_delta_difference_norm"],.7)
        RECORDS.append({"case":"stored_rounding_failure","result":r.diagnostics})

    def test_requested_guard_remains_explicit(self):
        W=np.zeros((2,1));H=np.ones((1,1))
        r=solve_joint_margin_edit(W,H,np.array([1]),1.0001)
        self.assertGreaterEqual(r.diagnostics["actual_margins"][0],1.)
        self.assertEqual(r.diagnostics["requested_margins"],[1.0001])

    def test_finite_active_budget_rejects(self):
        with self.assertRaisesRegex(JointMarginDomainError,"memory budget"):
            solve_joint_margin_edit(np.zeros((5,1)),np.ones((1,1)),np.array([1]),1.,max_active=1)
        with self.assertRaisesRegex(JointMarginDomainError,"iteration budget"):
            solve_joint_margin_edit(np.zeros((5,1)),np.ones((1,1)),np.array([1]),1.,max_iterations=1)

    def test_inputs_not_mutated(self):
        W=np.array([[.3,1.],[.2,-1.],[2.,1.]])
        H=np.array([[1.,.5],[.1,1.]])
        y=np.array([1,2]);m=np.array([1.,.5]);copies=[v.copy() for v in (W,H,y,m)]
        solve_joint_margin_edit(W,H,y,m)
        for a,b in zip((W,H,y,m),copies):np.testing.assert_array_equal(a,b)

    def test_near_orthonormal_full_span_is_not_an_edit_direction(self):
        for value in (1.-2e-11,1.+2e-11):
            with self.assertRaisesRegex(JointMarginDomainError,"full-row-rank"):
                solve_joint_margin_edit(np.zeros((2,1)),np.ones((1,1)),np.array([1]),1.,
                                        np.array([[value]]))

    def test_partial_near_orthonormal_basis_preserves_its_actual_span(self):
        Q=np.array([[1.-2e-11],[0.]])
        r=solve_joint_margin_edit(np.zeros((2,2)),np.array([[1.,1.]]),np.array([1]),1.0001,Q)
        np.testing.assert_array_equal(r.actual_delta[:,0],np.zeros(2))
        self.assertTrue(r.diagnostics["actual_protected_space_pass"])
        self.assertEqual(r.diagnostics["protected_complement_dimension"],1)
        self.assertGreaterEqual(r.diagnostics["actual_margins"][0],1.)

    def test_finite_weights_but_nonfinite_updated_logits_reject(self):
        h=float.fromhex("0x1.6a09e667f3bcdp+510")
        w=float.fromhex("0x1.6a09e667f3bcap+513")
        m=float.fromhex("0x1p+975")
        with np.errstate(over="ignore",invalid="ignore"):
            with self.assertRaisesRegex(JointMarginDomainError,"overflow"):
                solve_joint_margin_edit(np.full((2,1),w),np.array([[h]]),np.array([1]),m)

    def test_invalid_inputs_reject(self):
        base=[np.zeros((3,2)),np.ones((1,2)),np.array([1]),1.]
        variants=[
            (np.array([[np.nan,0.],[0.,0.],[0.,0.]]),base[1],base[2],1.),
            (base[0],np.ones((1,3)),base[2],1.),
            (base[0],base[1],np.array([3]),1.),
            (base[0],base[1],np.array([1.0]),1.),
            (base[0],base[1],base[2],0.),
            (base[0],base[1],base[2],np.inf)]
        for v in variants:
            with self.assertRaises(JointMarginDomainError):solve_joint_margin_edit(*v)
        with self.assertRaises(JointMarginDomainError):
            solve_joint_margin_edit(*base,protected_basis=np.array([[2.],[0.]]))

if __name__ == "__main__":
    unittest.main()
