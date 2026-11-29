"""Actual original serialization/score helpers, public three-word synthetic heads."""
import copy
import math
from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest
import numpy as np
import data_contract as dc
import value_graph as vg
import exact_dag_certificate as exact
from cell_validate import validate_candidate
from cell_data import fixed_b_optimum


def fixture(unreachable=False):
    n=3 if unreachable else 2
    g=dict(schema="hepta-own-law-full-task-v1",public=dict(deadline=6),
        states=[dict(tick=0)]*(n-1)+[dict(tick=1)],order=list(range(n)),initial=0)
    g["masks"]=[[True,True,False,False,True,True] for _ in range(n)]
    g["masks"][-1][1]=False
    g["terminal"]=[[0,0,0,0,-.125,.125] for _ in range(n-1)]+[[0,0,0,0,-.75,.75]]
    g["edges"]=[[[(1.,n-1,.125)],[],[]] for _ in range(n-1)]+[[[],[],[]]]
    g["qstar"]=[[0,.625,0,0,-.125,.125] for _ in range(n-1)]+[[0,0,0,0,-.75,.75]]
    g["optimal_values"]=[.625]*(n-1)+[.75]
    if unreachable:
        g["masks"][0][1]=False;g["edges"][0][0]=[]
        g["qstar"][0][1]=0;g["optimal_values"][0]=.125
    g["posterior"]=[.5625]*(n-1)+[.875]
    base=dict(metadata="unchanged",network=dict(w2=np.zeros((4,48)).tolist(),
        b2=[.75,0.,0.,math.log(15.)],frozen_encoder=[1,2,3]))
    h=np.zeros((n,49));h[:,-1]=1.
    scores,_,_=vg.strict_scores(dc.head(base),h)
    old,_=vg.evaluate(g,scores)
    target=[1]*(n-1)+[5]
    if unreachable:target[0]=5
    upper=fixed_b_optimum(g,scores,target,{},lambda:None)
    world=dict(graph=g,H=h,original_scores=scores,desired=target,target_support=upper["support"],
        upper_initial=upper["initial"],old_report=old,world_index=7,graph_sha256="synthetic")
    return base,[world]


class ValidationTests(unittest.TestCase):
    def run_candidate(self,point,unreachable=False,work=None):
        base,worlds=fixture(unreachable)
        with tempfile.TemporaryDirectory() as temporary:
            return validate_candidate(base,point,worlds,
                dict(mean_improvement_threshold=1e-8,maximum_selection_world_loss=.05),
                Path(temporary),(vg,dc,exact),{} if work is None else work,lambda:None,"synthetic")

    def test_one_saved_original_ball_head_attains_upper(self):
        point=np.zeros(147);point[48]=.25;work={}
        result=self.run_candidate(point,work=work)
        self.assertEqual(result["status"],"FIXED_B_UPPER_ATTAINED")
        self.assertEqual(result["mean_f64_utility_delta"],.5)
        self.assertTrue(result["original_generation_quality_gate"])
        self.assertEqual(work["candidate_score_calls_completed"],1)
        self.assertEqual(work["independent_exact_policy_DPs_completed"],2)

    def test_unattained_fixed_cell_is_not_a_quality_success(self):
        result=self.run_candidate(np.zeros(147))
        self.assertFalse(result["initial_upper_attained_all_graphs"])
        self.assertFalse(result["original_generation_quality_gate"])

    def test_unreachable_deviation_does_not_imply_initial_upper_loss(self):
        result=self.run_candidate(np.zeros(147),unreachable=True)
        self.assertTrue(result["initial_upper_attained_all_graphs"])
        self.assertFalse(result["original_generation_quality_gate"])
        self.assertFalse(result["all_state_optimality_claim"])

    def test_radius_refusal_has_no_candidate_forward(self):
        point=np.zeros(147);point[48]=.5;work={}
        result=self.run_candidate(point,work=work)
        self.assertEqual(result["status"],"REPRESENTED_RADIUS_REJECTED")
        self.assertNotIn("candidate_score_calls_attempted",work)

    def test_other_optimal_tie_is_reported_separately_from_fixed_cell(self):
        base,worlds=fixture()
        world=worlds[0];g=world["graph"]
        g["edges"][0][0]=[(1.,1,.625)]
        g["qstar"][0][1]=.125;g["optimal_values"][0]=.125
        world["old_report"],_=vg.evaluate(g,world["original_scores"])
        upper=fixed_b_optimum(g,world["original_scores"],[1,5],{},lambda:None)
        world["upper_initial"]=upper["initial"]
        with tempfile.TemporaryDirectory() as temporary:
            result=validate_candidate(base,np.zeros(147),worlds,
                dict(mean_improvement_threshold=1e-8,maximum_selection_world_loss=.05),
                Path(temporary),(vg,dc,exact),{},lambda:None,"synthetic")
        self.assertTrue(result["exact_initial_upper_equal_all_graphs"])
        self.assertTrue(result["initial_upper_attained_all_graphs"])
        self.assertFalse(result["fixed_support_cell_realized_all_graphs"])
        self.assertFalse(result["fixed_support_cell_qualified"])

    def test_nonhead_signed_zero_change_refuses_before_forward(self):
        base,worlds=fixture();base["network"]["frozen_encoder"]=[-0.0]
        read=dc.read;work={}
        def altered(path):
            model=read(path);model["network"]["frozen_encoder"]=[0.0]
            return model
        with tempfile.TemporaryDirectory() as temporary,patch.object(dc,"read",side_effect=altered):
            with self.assertRaisesRegex(ArithmeticError,"nonhead fields changed"):
                validate_candidate(base,np.zeros(147),worlds,{},Path(temporary),
                    (vg,dc,exact),work,lambda:None,"synthetic")
        self.assertNotIn("candidate_score_calls_attempted",work)

    def test_serialized_belief_tamper_refuses_before_forward(self):
        base,worlds=fixture();point=np.zeros(147);point[48]=.25;work={}
        read=dc.read
        def altered(path):
            model=copy.deepcopy(read(path))
            model["network"]["b2"][3]=np.nextafter(model["network"]["b2"][3],np.inf).item()
            return model
        with tempfile.TemporaryDirectory() as temporary,patch.object(dc,"read",side_effect=altered):
            with self.assertRaisesRegex(ArithmeticError,"saved represented head"):
                validate_candidate(base,point,worlds,{},Path(temporary),(vg,dc,exact),
                    work,lambda:None,"synthetic")
        self.assertNotIn("candidate_score_calls_attempted",work)


if __name__=="__main__":
    unittest.main()
