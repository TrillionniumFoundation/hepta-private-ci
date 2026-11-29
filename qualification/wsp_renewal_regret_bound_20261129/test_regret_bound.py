"""Independent finite-policy checks and a manufactured exact shared-ball bound."""
import copy
from fractions import Fraction
from itertools import product
import unittest
import numpy as np
import optimal_support
import policy_cell
import necessary_dual
import regret_bound as R


def graph(ticks, rewards, branches):
    masks = [[True, False, False, False, True, True] for _ in ticks]
    edges = [[[], [], []] for _ in ticks]
    for (node, action), outgoing in branches.items():
        masks[node][action] = True
        edges[node][action-1] = [list(edge) for edge in outgoing]
    return dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=t) for t in ticks], order=list(range(len(ticks))), initial=0,
        masks=masks, edges=edges, terminal=[[0.,0.,0.,0.,-v,v] for v in rewards])


def profile(g):
    return optimal_support.prepare(g, [[0.,-.25,.25] for _ in g["states"]], {})


def merge():
    return graph([0,1,1,2,3], [0.,0.,0.,.125,1.],
        {(0,1):[(1.,1,0.)], (0,2):[(1.,2,0.)], (1,1):[(1.,3,0.)],
         (2,1):[(1.,3,0.)], (3,1):[(1.,4,0.)]})


def fixture(weight=1.):
    g = graph([0,1],[0.,1.],{(0,1):[(1.,1,0.)]})
    p = profile(g)
    w = dict(world_index=7,graph=g,hidden=[[0.]*48+[1.]]*2,
             terminal_scores=[[0.,-.25,.25]]*2,target=p["chosen"])
    q = [[0.]*48+[b] for b in (-1.,0.,0.)]
    c = policy_cell.build_cell(g,w["hidden"],w["terminal_scores"],w["target"],q,{},lambda:None)
    lam = np.zeros(len(c["matrix"]),dtype=np.float64)
    row = next(i for i,r in enumerate(c["identities"]) if r["node"]==0 and r["rival"]==5)
    lam[row] = 1.
    return [w],q,lam,[weight]


def bound(w,q,lam,weights,work=None):
    binding = necessary_dual.reconstruct(w,q,lam,{},lambda:None)[-1]
    return R.certify(w,q,lam,weights,binding,{} if work is None else work)


def frac(value):
    return Fraction(int(value["numerator"]),int(value["denominator"]))


class RegretTests(unittest.TestCase):
    def test_complete_enumeration_matches_every_forbidden_decision(self):
        p = profile(merge())
        for node, allowed in enumerate(p["allowed"]):
            if len(allowed)<2:
                continue
            for action in allowed:
                values = [optimal_support.policy_value(p,list(policy),{})["value"]
                    for policy in product(*p["allowed"]) if policy[node]!=action]
                self.assertEqual(R.best_without(p,node,action,{}), max(values))

    def test_tied_routes_can_have_strict_downstream_loss(self):
        p = profile(merge())
        self.assertEqual(p["optimal_actions"][0],(1,2))
        self.assertNotIn((3,1),p["forced_assignments"])
        self.assertEqual(R.best_without(p,3,1,{}),Fraction(1,8))

    def test_avoidable_and_tied_decisions_have_zero_gap(self):
        p = profile(merge())
        self.assertEqual(R.best_without(p,0,1,{}),1)
        self.assertEqual(R.best_without(p,1,1,{}),1)
        g=graph([0,1,1,2],[0.,0.,1.,1.],{(0,1):[(0.,1,0.),(1.,2,0.)],(1,1):[(1.,3,0.)]})
        self.assertEqual(R.best_without(profile(g),1,1,{}),1)

    def test_nonunit_mass_and_fees_are_preserved(self):
        eps=2.**-48
        g=graph([0,1,2],[0.,.125,1.],
                {(0,1):[(.5,1,.125),(.5+eps,1,.125)],(1,1):[(1.,2,0.)]})
        self.assertEqual(R.best_without(profile(g),1,1,{}),0)
        self.assertEqual(R.best_without(profile(g),1,5,{}),(1+Fraction(eps))*Fraction(7,8))

    def test_witness_can_certify_exact_keep_value_without_new_candidate(self):
        result=bound(*fixture())
        self.assertEqual(result["status"],"STRICT_CONDITIONAL_VALUE_UPPER")
        self.assertEqual(frac(result["value_loss_lower_bound"]),1)
        self.assertEqual(frac(result["shared_head_value_upper"]),0)
        self.assertFalse(result["global_value_bound_attained"])
        self.assertEqual(result["numerical_optimizer_calls"],0)
        self.assertFalse(result["source_authenticated"])

    def test_weighted_union_bound_and_zero_weight_world(self):
        w,q,lam,weights=fixture(.25)
        result=bound(w,q,lam,weights)
        self.assertEqual(frac(result["value_loss_lower_bound"]),Fraction(1,4))
        extra=copy.deepcopy(w[0]);extra["world_index"]=8
        lam2=np.r_[lam,np.zeros_like(lam)]
        result=bound(w+[extra],q,lam2,[0.,1.])
        self.assertEqual(result["status"],"NO_QUANTITATIVE_EXCLUSION")
        self.assertEqual(frac(result["shared_head_value_upper"]),1)

    def test_no_witness_is_not_feasibility_or_optimality(self):
        w,q,lam,weights=fixture()
        result=bound(w,q,np.zeros_like(lam),weights)
        self.assertEqual(result["status"],"NO_QUANTITATIVE_EXCLUSION")
        self.assertEqual(frac(result["value_loss_lower_bound"]),0)

    def test_corruption_and_interruption_never_issue_certificate(self):
        w,q,lam,weights=fixture()
        binding=necessary_dual.reconstruct(w,q,lam,{},lambda:None)[-1]
        bad=copy.deepcopy(binding);bad["multiplier_sha256"]="0"*64
        with self.assertRaises(ValueError):R.certify(w,q,lam,weights,bad,{})
        work={}
        def stop():raise TimeoutError("fixed control")
        with self.assertRaises(TimeoutError):R.certify(w,q,lam,weights,binding,work,stop)
        self.assertEqual(work,dict(value_bound_audits_attempted=1))
        with self.assertRaises(ValueError):R.best_without(profile(w[0]["graph"]),1,5,{})


if __name__=="__main__":
    unittest.main()
