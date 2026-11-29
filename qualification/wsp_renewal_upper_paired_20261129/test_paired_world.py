"""Public manufactured states through original pinned F64 code; no actual fresh draw."""
import copy
from fractions import Fraction
import struct
import unittest
from unittest.mock import patch
import numpy as np
import value_graph as VG
import exact_dag_certificate as E
import paired_world as P


def fixture():
    public=dict(schema="joint-current-at-due-fixed-deadline-v1",id="manufactured",
        deadline=6,initial_budget=3,target_tick=6,prior_distance=.125,
        packets=["not_opened_"+str(i)+".json" for i in range(6)],packet_sha256=["0"*64]*6)
    for key,allowed in P.DOMAINS["IID"].items():
        public[key]=[allowed[0]]*6 if isinstance(allowed,tuple) else allowed
    graph=dict(schema="hepta-own-law-full-task-v1",public=public,
        states=[dict(tick=0),dict(tick=1),dict(tick=1)],order=[0,1,2],initial=0,
        masks=[[True,True,True,False,True,True],
               [True,False,False,False,True,True],[True,False,False,False,True,True]],
        edges=[[[[1.,1,.1]],[[1.,2,.2]],[]],[[],[],[]],[[],[],[]]],
        posterior=[.55,1.,0.],
        terminal=[[0.,0.,0.,0.,1.-2*.55,2*.55-1.],
                  [0.,0.,0.,0.,-1.,1.],[0.,0.,0.,0.,1.,-1.]],
        qstar=[[0.,.9,.8,0.,1.-2*.55,2*.55-1.],
               [0.,0.,0.,0.,-1.,1.],[0.,0.,0.,0.,1.,-1.]],
        optimal_values=[.9,1.,1.])
    H=np.ones((3,49),dtype=np.float64);H[:,:48]=0
    keep=np.zeros((4,49),dtype=np.float64);keep[3,48]=np.log(.6/.4)
    direct,bp=keep.copy(),keep.copy()
    direct[0,48]=.3;bp[1,48]=.4
    heads=dict(zip(P.ARMS,(keep,direct,bp)))
    return graph,H,heads,{a:P.array_hash(w) for a,w in heads.items()}


class PairedWorldTests(unittest.TestCase):
    def setUp(self):
        self.prior=dict(VG.WORK)
        VG.WORK.update({k:0 for k in VG.WORK})

    def tearDown(self):
        VG.WORK.clear();VG.WORK.update(self.prior)

    def run_fixture(self,values=None):
        graph,H,heads,pins=fixture() if values is None else values
        work={}
        result,raw=P.evaluate_world(graph,H,heads,pins,"IID",VG,E,work)
        return result,raw,work

    def test_three_actual_original_paths_and_signed_descriptive_loss(self):
        result,raw,work=self.run_fixture()
        self.assertEqual(work["head_calls_completed"],3)
        self.assertEqual(work["hard_policy_DPs_completed"],3)
        self.assertEqual(work["exact_policy_DPs_completed"],4)
        self.assertEqual(work["exact_occupancy_completed"],2)
        self.assertEqual(work["paired_kernel_completed"],1)
        self.assertEqual(VG.WORK["hidden_forward_calls"],0)
        self.assertEqual(VG.WORK["readout_forward_calls"],3)
        self.assertEqual(VG.WORK["complete_policy_DPs"],3)
        self.assertEqual([int(raw[a]["actions"][0]) for a in P.ARMS],[5,1,2])
        self.assertGreater(result["differences"]["SEALED_DIRECT"]["value"],.7)
        self.assertLess(result["differences"]["SEALED_BP_RAW_DESCRIPTIVE"]["value"],-1.)
        self.assertFalse(result["candidate_adoption_eligible"])
        self.assertFalse(result["raw_arrays_durably_retained"])

    def test_f64_observation_is_original_subtraction_and_complete_arrays_bound(self):
        result,raw,_=self.run_fixture()
        for arm in P.ARMS[1:]:
            delta=result["reports"][arm]["utility"]-result["reports"]["KEEP"]["utility"]
            record=result["differences"][arm]
            self.assertEqual(record["f64_le_hex"],struct.pack("<d",delta).hex())
            exact=P.pair_fraction(record["exact_initial_delta"])
            self.assertEqual(P.pair_fraction(record["f64_minus_exact_delta"]),
                             Fraction.from_float(delta)-exact)
            self.assertEqual(result["raw_array_pins"][arm]["actions"],P.array_hash(raw[arm]["actions"],"<i8"))
            self.assertEqual(result["exact_certificates"][arm]["exact_PDI_residual"],E.pair(Fraction(0)))

    def test_fee_limit_refuses_without_a_neural_call_and_preserves_stored_weight(self):
        graph,H,heads,pins=fixture()
        graph["edges"][0][0][0][2]=.25
        with self.assertRaisesRegex(ValueError,"fee bound"):
            self.run_fixture((graph,H,heads,pins))
        self.assertEqual(VG.WORK["readout_forward_calls"],0)
        graph["edges"][0][0][0][2]=np.nextafter(.25,0.).item()
        graph["edges"][0][0][0][0]=1.+1e-12
        work={}
        observed=P.graph_contract(graph,"IID",E,work,lambda:None)
        self.assertGreater(P.pair_fraction(observed["maximum_exact_mass_discrepancy"]),0)
        self.assertEqual(graph["edges"][0][0][0][0],1.+1e-12)
        graph["edges"][0][0][0][0]=1.+1e-9
        with self.assertRaisesRegex(ValueError,"normalization"):
            P.graph_contract(graph,"IID",E,{},lambda:None)

    def test_source_support_and_initial_depth_are_part_of_uniform_bound(self):
        for edit in ("price","boolean","initial","terminal"):
            graph,H,heads,pins=fixture()
            if edit=="price":graph["public"]["read_price"][0]=.13
            elif edit=="boolean":graph["public"]["drive"][0]=True
            elif edit=="initial":graph["initial"]=1
            else:graph["terminal"][1][5]=1.01
            with self.assertRaises(ValueError):
                self.run_fixture((graph,H,heads,pins))
        self.assertEqual(VG.WORK["readout_forward_calls"],0)

    def test_sealed_head_and_belief_word_fail_before_inference(self):
        graph,H,heads,pins=fixture()
        heads["SEALED_DIRECT"][0,48]=.31
        with self.assertRaisesRegex(ValueError,"head bytes"):
            self.run_fixture((graph,H,heads,pins))
        graph,H,heads,pins=fixture()
        heads["SEALED_DIRECT"][3,0]=-0.
        pins["SEALED_DIRECT"]=P.array_hash(heads["SEALED_DIRECT"])
        with self.assertRaisesRegex(ValueError,"Belief49 bytes"):
            self.run_fixture((graph,H,heads,pins))
        self.assertEqual(VG.WORK["readout_forward_calls"],0)

    def test_failed_third_arm_keeps_work_prefix_without_completed_world(self):
        graph,H,heads,pins=fixture();work={}
        original=VG.strict_scores;calls=[]
        def fail_third(rows,hidden):
            calls.append(1)
            if len(calls)==3:raise ArithmeticError("manufactured third-arm failure")
            return original(rows,hidden)
        with patch.object(VG,"strict_scores",fail_third):
            with self.assertRaisesRegex(ArithmeticError,"third-arm"):
                P.evaluate_world(graph,H,heads,pins,"IID",VG,E,work)
        self.assertEqual(work["head_calls_attempted"],3)
        self.assertEqual(work["head_calls_completed"],2)
        self.assertEqual(work["exact_certificates_completed"],1)
        self.assertNotIn("paired_kernel_completed",work)


if __name__=="__main__":
    unittest.main()
