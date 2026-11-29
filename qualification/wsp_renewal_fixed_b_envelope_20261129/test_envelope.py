"""Six independent small exact-DAG controls; no actual model or graph cache."""
from fractions import Fraction
import math
import unittest
from envelope import envelope


def f(pair):
    return Fraction(int(pair["numerator"]),int(pair["denominator"]))


def graph(ticks, rewards, outgoing):
    masks, edges = [], []
    for row in outgoing:
        masks.append([True,bool(row),False,False,True,True])
        edges.append([row,[],[]])
    return dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=t) for t in ticks], order=list(range(len(ticks))), initial=0,
        masks=masks,edges=edges,terminal=[[0,0,0,0,-reward,reward] for reward in rewards])


class EnvelopeTests(unittest.TestCase):
    def test_q_oracle_is_not_the_fixed_b_upper_bound(self):
        g=graph([0,1],[.125,.75],[[(1,1,.125)],[]])
        scores=[[0,-.875,.875]]*2
        # True qstar(wait)=.625; mixing it with learned terminal score.875 selects5.
        q_oracle=max([(0,0),(.625,-1),(-.875,-4),(.875,-5)])[1]*-1
        self.assertEqual(q_oracle,5)
        # An actual shared scalar readout with H=1 witnesses the original ball:
        # parent WAIT=.75, edited WAIT=1; other Q coordinates stay zero.
        parent_q, edited_q = Fraction(3,4), Fraction(1)
        self.assertLessEqual(4*(edited_q-parent_q)**2,parent_q**2)
        original_action=max([(0,0),(float(parent_q),-1),(-.875,-4),(.875,-5)])[1]*-1
        edited_action=max([(0,0),(float(edited_q),-1),(-.875,-4),(.875,-5)])[1]*-1
        self.assertEqual(original_action,5)
        self.assertEqual(edited_action,1)
        # WAIT is masked at state1; the same scalar head therefore chooses5 there.
        result,_=envelope(g,scores,[original_action,5],[edited_action,5])
        oracle,_=envelope(g,scores,[original_action,5],[q_oracle,5])
        self.assertEqual(f(oracle["policies"]["candidate"]["initial_value"]),Fraction(1,8))
        self.assertEqual(f(result["policies"]["candidate"]["initial_value"]),Fraction(5,8))
        self.assertGreater(f(result["policies"]["candidate"]["initial_value"]),
            f(oracle["policies"]["candidate"]["initial_value"]))
        self.assertEqual(f(result["policies"]["fixed_b_envelope"]["initial_value"]),Fraction(5,8))

    def test_statewise_optimum_can_require_incompatible_shared_hidden_actions(self):
        g=graph([0,1,1,2,2],[0,0,.5,.5,0],
            [[(.5,1,0),(.5,2,0)],[(1,3,0)],[(1,4,0)],[],[]])
        result,detail=envelope(g,[[0,-.5,.5]]*5,[1,5,5,5,5],[1,1,1,5,5])
        # If H1=H2, shared Q scores and equal terminal scores force equal decisions.
        self.assertEqual(detail["fixed_b_actions"][1:3],[1,5])
        self.assertEqual(f(result["policies"]["fixed_b_envelope"]["initial_value"]),Fraction(1,2))
        self.assertEqual(f(result["policies"]["parent"]["initial_value"]),Fraction(1,4))
        self.assertEqual(f(result["policies"]["candidate"]["initial_value"]),Fraction(1,4))
        self.assertFalse(result["shared_head_reachability_tested"])

    def test_exact_nonunit_edge_mass_is_preserved(self):
        p=math.nextafter(1.,0.)
        g=graph([0,1],[0,.5],[[(p,1,.125)],[]])
        result,_=envelope(g,[[0,-.5,.5]]*2,[5,5],[1,5])
        row=result["policies"]["fixed_b_envelope"]
        self.assertEqual(f(row["initial_value"]),Fraction(p)*Fraction(3,8))
        self.assertEqual(f(row["terminal_mass"]),Fraction(p))
        self.assertEqual(f(row["expense"]),Fraction(p)/8)
        self.assertEqual(f(result["maximum_exact_outgoing_normalization_error"]),1-Fraction(p))
        self.assertEqual(f(row["payoff_residual"]),0)

    def test_incremental_edge_fee_is_paid_once_inside_the_edge(self):
        g=graph([0,1],[.125,.5],[[(1,1,.75)],[]])
        result,detail=envelope(g,[[0,-.5,.5]]*2,[1,5],[5,5])
        self.assertEqual(f(result["policies"]["parent"]["initial_value"]),Fraction(-1,4))
        self.assertEqual(f(result["policies"]["parent"]["expense"]),Fraction(3,4))
        self.assertEqual(f(result["policies"]["fixed_b_envelope"]["initial_value"]),Fraction(1,8))
        self.assertEqual(detail["fixed_b_actions"][0],5)
        worse,_=envelope(g,[[0,-.5,.5]]*2,[5,5],[1,5])
        self.assertFalse(worse["candidate_all_state_nondecreasing"])
        self.assertEqual(f(worse["candidate_gain"]),Fraction(-3,8))

    def test_terminal_ties_use_actual_lowest_index(self):
        g=graph([0],[.5],[[]])
        result,detail=envelope(g,[[0,0,0]],[0],[0])
        self.assertEqual(detail["terminal_winners"],[0])
        self.assertEqual(f(result["policies"]["fixed_b_envelope"]["initial_value"]),0)
        self.assertEqual(f(result["frozen_terminal_ranking_gap"]),Fraction(1,2))

    def test_legal_but_nonwinning_fixed_terminal_is_refused(self):
        g=graph([0],[.5],[[]])
        work={}
        with self.assertRaisesRegex(ValueError,"frozen terminal-ranking"):
            envelope(g,[[0,-.5,.5]],[5],[4],work)
        self.assertEqual(work["graph_validations_completed"],1)
        self.assertNotIn("policy_DP_attempts",work)


if __name__=="__main__":
    unittest.main()
