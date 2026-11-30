"""One manufactured437-state file pipeline; no actual source checkpoint."""
import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import numpy as np
import data_contract as DC
import value_graph as VG
import exact_dag_certificate as E
import paired_world as P
from test_paired_world import fixture
import world_journal as J
import frame_groups as F
import capacity_world as C


def args(root):
    graph,_,heads,_=fixture()
    for _ in range(434):
        graph["states"].append(dict(tick=6));graph["order"].append(len(graph["order"]))
        graph["masks"].append([True,False,False,False,True,True]);graph["edges"].append([[],[],[]])
        graph["posterior"].append(1.);graph["terminal"].append([0.,0.,0.,0.,-1.,1.])
        graph["qstar"].append([0.,0.,0.,0.,-1.,1.]);graph["optimal_values"].append(1.)
    for head in heads.values():head[2,48]=2.
    keep=heads["KEEP"];base=dict(network=dict(w1=np.zeros((48,85)).tolist(),b1=np.zeros(48).tolist(),
        w2=keep[:,:48].tolist(),b2=keep[:,48].tolist()))
    H=np.zeros((437,49));H[:,-1]=1.
    ctx=SimpleNamespace(NumpyPolicy=lambda _:object(),arithmetic_audit={"fixture_calls":0})
    def features(ctx,public,policy,states,budget):
        VG.WORK["semantic_complete_rows"]+=437;VG.WORK["semantic_physical_calls"]+=1
        ctx.arithmetic_audit["fixture_calls"]+=1
        return np.zeros((437,85)),dict(physical_feature_keys=1,complete_feature_rows=437)
    vg=SimpleNamespace(WORK=VG.WORK,semantic_inputs=features,strict_hidden=VG.strict_hidden,
        strict_scores=VG.strict_scores,evaluate=VG.evaluate)
    return dict(root=root,graph=graph,cached_hidden=H,base=base,heads=heads,
        head_pins={a:P.array_hash(v) for a,v in heads.items()},domain="IID",ctx=ctx,vg=vg,dc=DC,exact=E,work={})


class CapacityControls(unittest.TestCase):
    def setUp(self):self.old=dict(VG.WORK);VG.WORK.update({k:0 for k in VG.WORK})
    def tearDown(self):VG.WORK.clear();VG.WORK.update(self.old)

    def test_actual_journal_frame_sections_and_no512_promotion(self):
        with tempfile.TemporaryDirectory() as directory:
            case=args(Path(directory)/"retained");result=C.measure(**case)
            self.assertTrue(result["completed"]);self.assertFalse(result["all512_capacity_guaranteed"])
            self.assertEqual((VG.WORK["hidden_forward_calls"],VG.WORK["readout_forward_calls"],VG.WORK["complete_policy_DPs"]),(1,3,3))
            self.assertEqual((case["work"]["exact_policy_DPs_completed"],case["work"]["exact_occupancy_completed"]),(4,2))
            self.assertEqual(VG.WORK["own_graphs"],0);self.assertEqual(VG.WORK["own_optimal_DPs"],0)
            root=case["root"];m=json.loads((root/"MANIFEST.json").read_bytes())
            self.assertFalse(m["complete"]);self.assertEqual(len(m["worlds"]),1)
            raw=(root/"GROUP_00.frames").read_bytes()
            index,world=F.decode(raw[len(F.MAGIC):],{},lambda:None)
            self.assertEqual(index,0);self.assertEqual(J.digest(world),result["current_sha256"])
            self.assertEqual(sum(r["raw_bytes"] for r in result["sections"])+len(J.MAGIC),len(world))
            saved=J.recover(world,{})["checkpoint"]
            self.assertEqual(saved["construction"]["features"].shape,(437,85))
            self.assertEqual(set(saved["prefix"]["raw"]),set(P.ARMS))
            print("MANUFACTURED437_CAPACITY="+json.dumps({k:result[k] for k in ("current_bytes","full_frame_bytes","body_cpu_seconds","body_wall_seconds")}))

    def test_old_hidden_mismatch_keeps_one_hidden_prefix_without_head_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            case=args(Path(directory)/"retained");case["cached_hidden"][0,0]=.25
            with self.assertRaisesRegex(ValueError,"cached hidden"):C.measure(**case)
            self.assertEqual(VG.WORK["hidden_forward_calls"],1);self.assertEqual(VG.WORK["readout_forward_calls"],0)
            saved=J.recover((case["root"]/"CURRENT_WORLD.bin").read_bytes(),{})["checkpoint"]
            self.assertEqual(saved["stage"],"CAPACITY_FAILED")
            self.assertEqual(saved["construction"]["hidden"].shape,(437,49))

    def test_head_identity_refuses_before_any_forward_or_output(self):
        with tempfile.TemporaryDirectory() as directory:
            case=args(Path(directory)/"retained");case["head_pins"]["KEEP"]="0"*64
            with self.assertRaisesRegex(ValueError,"head"):C.measure(**case)
            self.assertFalse(case["root"].exists());self.assertEqual(sum(VG.WORK.values()),0)
