"""Manufactured finite graphs and multipliers; no checkpoint or optimizer."""
import copy
from fractions import Fraction
import unittest
import numpy as np
import optimal_support
import policy_cell
from minimum_hit import minimum_hit
from necessary_dual import audit, reconstruct


def graph(ticks, reward, branches):
    masks = [[True, False, False, False, True, True] for _ in ticks]
    edges = [[[], [], []] for _ in ticks]
    for (node, action), outgoing in branches.items():
        masks[node][action] = True; edges[node][action-1] = [list(e) for e in outgoing]
    return dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=t) for t in ticks], order=list(range(len(ticks))), initial=0,
        masks=masks, edges=edges, terminal=[[0.,0.,0.,0.,-v,v] for v in reward])


def merge(end=1., middle=.1):
    return graph([0,1,1,2,3], [0.,0.,0.,middle,end],
        {(0,1):[(1.,1,0.)], (0,2):[(1.,2,0.)], (1,1):[(1.,3,0.)],
         (2,1):[(1.,3,0.)], (3,1):[(1.,4,0.)]})


def profile(g):
    return optimal_support.prepare(g, [[0.,-.25,.25] for _ in g["states"]], {})


def fixture(g, bias=-1.):
    p = profile(g); q = [[0.]*48+[b] for b in (bias,0.,0.)]
    w = dict(world_index=7, graph=g, hidden=[[0.]*48+[1.] for _ in g["states"]],
             terminal_scores=[[0.,-.25,.25] for _ in g["states"]], target=p["chosen"])
    c = policy_cell.build_cell(g,w["hidden"],w["terminal_scores"],w["target"],q,{},lambda:None)
    return [w], q, np.zeros(len(c["matrix"]),dtype=np.float64), c["identities"]


def checked(w,q,lam):
    binding = reconstruct(w,q,lam,{},lambda:None)[-1]
    return audit(w,q,lam,binding,{},lambda:None)


class NecessaryTests(unittest.TestCase):
    def test_tied_branches_rejoin_at_a_mandatory_node(self):
        p = profile(merge())
        self.assertEqual(p["optimal_actions"][0], (1,2))
        self.assertNotIn((3,1), p["forced_assignments"])
        self.assertEqual(minimum_hit(p,3,{}), Fraction(1))

    def test_avoidable_and_zero_weight_reach_are_not_necessary(self):
        g = graph([0,1,1], [0.,1.,1.], {(0,1):[(1.,1,0.)],(0,2):[(1.,2,0.)]})
        self.assertEqual(minimum_hit(profile(g),1,{}),0)
        z = graph([0,1,1], [0.,1.,1.], {(0,1):[(0.,1,0.),(1.,2,0.)]})
        self.assertEqual(minimum_hit(profile(z),1,{}),0)

    def test_target_absorbs_and_initial_target_is_one(self):
        p = profile(merge()); work = {}
        self.assertEqual(minimum_hit(p,0,work),1)
        self.assertEqual(minimum_hit(p,3,{}),1)
        self.assertEqual(work["minimum_hit_DPs_completed"],1)
        with self.assertRaises(ValueError): minimum_hit(p,True,{})

    def test_nonunit_stored_mass_is_not_renormalized(self):
        eps = 2.**-48
        g = graph([0,1],[0.,1.],{(0,1):[(.5,1,0.),(.5+eps,1,0.)]})
        self.assertEqual(minimum_hit(profile(g),1,{}),1+Fraction(eps))

    def test_necessary_witness_upgrades_despite_irrelevant_optimal_tie(self):
        w,q,lam,ids = fixture(merge())
        row = next(i for i,r in enumerate(ids) if r["node"]==3 and r["rival"]==5)
        lam[row] = 1.
        result = checked(w,q,lam)
        self.assertEqual(result["status"],"JOINT_ALL_GRAPH_UPPER_EXCLUDED")
        self.assertEqual(result["retained_rows"],[row])
        self.assertTrue(result["filtered"]["recorded_constraint_ball_excluded"])
        self.assertFalse(result["source_authenticated"])
        self.assertEqual((result["model_forwards"],result["numerical_optimizer_calls"]), (0,0))

    def test_dropping_nonnecessary_rows_can_increase_or_decrease_dual(self):
        for bias, increases in ((1.,True),(-1.,False)):
            w,q,lam,ids = fixture(merge(.25,.75),bias)
            root = next(i for i,r in enumerate(ids) if r["node"]==0 and r["rival"]==2)
            join = next(i for i,r in enumerate(ids) if r["node"]==3 and r["rival"]==1)
            lam[root] = lam[join] = 1.
            r = checked(w,q,lam)
            value = lambda x: Fraction(int(x["numerator"]),int(x["denominator"]))
            self.assertEqual(value(r["filtered"]["lower_bound"]) > value(r["original"]["lower_bound"]),increases)
            self.assertEqual(r["discarded_rows"],[root])

    def test_source_rows_and_full_multiplier_bytes_are_bound(self):
        w,q,lam,ids = fixture(merge())
        expected = reconstruct(w,q,lam,{},lambda:None)[-1]
        for field in ("family_sha256","matrix_sha256","outer_rhs_sha256","row_identity_sha256",
                      "multiplier_sha256","source_sha256"):
            bad = copy.deepcopy(expected); bad[field] = "0"*64
            with self.assertRaises(ValueError): audit(w,q,lam,bad,{},lambda:None)
        changed = lam.copy(); changed[0] = 1.
        with self.assertRaises(ValueError): audit(w,q,changed,expected,{},lambda:None)
        changed[0] = -1.
        with self.assertRaises(ValueError): audit(w,q,changed,expected,{},lambda:None)

    def test_failed_budget_preserves_attempted_prefix(self):
        work = {}
        def stop(): raise TimeoutError("fixed manufactured budget")
        with self.assertRaises(TimeoutError): minimum_hit(profile(merge()),3,work,stop)
        self.assertEqual(work,dict(minimum_hit_DPs_attempted=1))


if __name__ == "__main__":
    unittest.main()
