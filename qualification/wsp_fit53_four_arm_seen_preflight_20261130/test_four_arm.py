"""Manufactured integration only; no private checkpoint, entropy or provider call."""
import copy
from fractions import Fraction
import json
from pathlib import Path
import resource
import struct
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/"reference")]
import data_contract as DC
import value_graph as VG
import exact_dag_certificate as E
import paired_world as P
import fresh_schedule as S
import run_batch as B
import world_journal as J
import frame_groups as G

RECORDS=[]

def fixture(public=None):
    if public is None:
        public=dict(schema="joint-current-at-due-fixed-deadline-v1",id="manufactured",
            deadline=6,initial_budget=3,target_tick=6,prior_distance=.125,
            packets=["not_opened_"+str(i)+".json" for i in range(6)],packet_sha256=["0"*64]*6)
        for key,allowed in P.DOMAINS["IID"].items():
            public[key]=[allowed[0]]*6 if isinstance(allowed,tuple) else allowed
    def state(tick,fee):
        return dict(tick=tick,budget=3,pending=None,broken=False,last_symbol=0,
            last_reliability=.5,history=[],elapsed=float(tick),charges=fee,
            terminal=False,submitted=None)
    states=[state(0,0.),state(1,.1),state(1,.2)]
    graph=dict(schema="hepta-own-law-full-task-v1",public=copy.deepcopy(public),
        states=states,keys=[DC.canonical(x) for x in states],order=[0,1,2],initial=0,
        masks=np.array([[1,1,1,0,1,1],[1,0,0,0,1,1],[1,0,0,0,1,1]],dtype=bool),
        edges=[[[ (1.,1,.1) ],[ (1.,2,.2) ],[]],[[],[],[]],[[],[],[]]],
        posterior=np.array([.55,1.,0.]),
        terminal=np.array([[0.,0.,0.,0.,1.-2*.55,2*.55-1.],
            [0.,0.,0.,0.,-1.,1.],[0.,0.,0.,0.,1.,-1.]]),
        qstar=np.array([[0.,.9,.8,0.,1.-2*.55,2*.55-1.],
            [0.,0.,0.,0.,-1.,1.],[0.,0.,0.,0.,1.,-1.]]),
        optimal_values=np.array([.9,1.,1.]),probability_error=0.)
    graph["state_order_sha256"]=P.digest(DC.canonical(graph["keys"]).encode())
    keep=np.zeros((4,49),dtype=np.float64);keep[:3,48]=-.3;keep[0,0]=10.
    keep[3,48]=np.log(.6/.4)
    edit,full=keep.copy(),keep.copy();edit[0,48]=.3;full[1,48]=.4
    damp=keep.copy()
    for index in np.ndindex((3,49)):
        damp[index]=float(Fraction.from_float(float(keep[index]))*Fraction(7,8)+
            Fraction.from_float(float(full[index]))/8)
    heads=dict(zip(P.ARMS,(keep,edit,full,damp)))
    base=dict(network=dict(w1=np.zeros((48,85)).tolist(),b1=np.zeros(48).tolist(),
        w2=keep[:,:48].tolist(),b2=keep[:,48].tolist()))
    H=np.ones((3,49));H[:,:48]=0.
    return graph,H,heads,{a:P.array_hash(h) for a,h in heads.items()},base

def partition():
    seeds=b"".join(i.to_bytes(32,"little") for i in range(64))
    prep={}
    rows=S.partition_rows(seeds,53,"IID",0,S.SCHEDULE_FIELDS,prep,lambda:None)
    raw=P.canonical(rows)+b"\n"
    expected=dict(schema="hepta-fit53-four-arm-partition-v1",fit=53,domain="IID",
        batch_index=0,n=64,stratum_n=4096,seed_table_bytes=2048,
        seed_table_sha256=P.digest(seeds),schedule_rows_bytes=len(raw),schedule_rows_sha256=P.digest(raw))
    return seeds,expected,prep

class PolicyStub:
    family="renewal"
    def __init__(self,base): self.base=base
    def represent(self,public,state): return np.zeros(33),np.zeros(9),None

def context():
    return SimpleNamespace(NumpyPolicy=PolicyStub,public_features=lambda public,state:np.zeros(43),
        arithmetic_audit=dict(count=0,max_abs_difference=0.,max_input_abs=0.,max_output_abs=0.,nonfinite_count=0))

class FourArmTests(unittest.TestCase):
    def setUp(self):
        self.saved=dict(VG.WORK);VG.WORK.update({k:0 for k in VG.WORK});self.work={};self.prep={}
    def tearDown(self):
        RECORDS.append(dict(test=self.id(),original_numerical_counters=dict(VG.WORK),
            driver_work=dict(self.work),manufactured_schedule_preparation=dict(self.prep)))
        VG.WORK.clear();VG.WORK.update(self.saved)

    def test_complete64_original_numerics_and_all36_checkpoints(self):
        _,_,heads,pins,base=fixture();seeds,part,self.prep=partition()
        def built(ctx,public,model,cap,budget):
            budget();VG.WORK["own_graphs"]+=1;VG.WORK["own_optimal_DPs"]+=1
            return fixture(public)[0]
        with tempfile.TemporaryDirectory() as d,patch.object(VG,"build",built):
            root=Path(d)/"retained"
            result=B.run_batch(root,seeds,part,S.SCHEDULE_FIELDS,base,heads,pins,20000,
                context(),VG,E,DC,self.work)
            manifest=json.loads((root/"MANIFEST.json").read_bytes())
            self.assertTrue(manifest["complete"]);self.assertEqual(len(manifest["worlds"]),64)
            self.assertEqual(result["retention"]["worlds"],64)
            self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),b"")
            verified={}
            for group in manifest["groups"]:
                raw=(root/group["name"]).read_bytes()
                members=[x for x in manifest["worlds"] if x["group"]==group["name"]]
                self.assertEqual(G.inspect_group(raw,group,members,verified)["tail_status"],"EMPTY")
                for member in members:
                    index,current=G.decode(raw[member["start"]:member["end"]],verified,lambda:None)
                    self.assertLessEqual(len(current),6479243)
                    recovered=J.recover(current,verified)
                    cp=recovered["checkpoint"];prefix=cp["prefix"]
                    self.assertEqual((cp["sequence"],cp["stage"],recovered["tail"]),(36,"WORLD_COMPLETED","COMPLETE"))
                    self.assertEqual(set(prefix["exact_certificates"]),set(P.ARMS[1:]))
                    for arm in P.ARMS:
                        self.assertEqual(set(prefix["raw"][arm]),{"scores","logits","belief","actions","values","occupancy","raw_gap"})
                        for key,array in prefix["raw"][arm].items():
                            dtype="<i8" if key=="actions" else "<f8"
                            self.assertEqual(P.array_hash(array,dtype),prefix["result"]["raw_array_pins"][arm][key])
                    reports=prefix["reports"];difference=prefix["differences"]["EDIT_MINUS_DAMPED"]
                    value=reports["EDIT"]["utility"]-reports["GD128_EIGHTH"]["utility"]
                    self.assertEqual(difference["f64_le_hex"],struct.pack("<d",value).hex())
                    self.assertLess(prefix["differences"]["GD128_FULL"]["value"],0)
            self.assertLess((root/"LEDGER.jsonl").stat().st_size,581808)
            self.assertLess((root/"MANIFEST.json").stat().st_size,34048)
        self.assertEqual(self.work["journal_checkpoints_completed"],64*36)
        self.assertEqual(self.work["exact_certificates_completed"],192)
        self.assertEqual(self.work["exact_policy_DPs_completed"],384)
        self.assertEqual(VG.WORK["readout_forward_calls"],256)
        self.assertEqual(VG.WORK["complete_policy_DPs"],256)
        self.assertEqual(VG.WORK["hidden_forward_calls"],64)
        self.assertFalse(result["statistical_claim_eligible"])

    def test_fourth_policy_failure_keeps_three_complete_arms_and_fourth_head(self):
        graph,H,heads,pins,_=fixture();graph=json.loads(DC.canonical(DC.serializable(graph)))
        original=VG.evaluate;calls=[]
        def fail_fourth(*args):
            calls.append(1)
            if len(calls)==4:raise ArithmeticError("manufactured fourth policy failure")
            return original(*args)
        with tempfile.TemporaryDirectory() as d:
            j=J.Journal(Path(d)/"CURRENT",0,graph["public"],self.work)
            j.register("graph",graph);j.register("hidden",H);prefix={}
            try:
                with patch.object(VG,"evaluate",fail_fourth),self.assertRaisesRegex(ArithmeticError,"fourth policy"):
                    P.evaluate_world(graph,H,heads,pins,"IID",VG,E,self.work,prefix=prefix,sink=j)
            finally:j.close()
            cp=J.recover((Path(d)/"CURRENT").read_bytes(),{})["checkpoint"]
        self.assertEqual(cp["stage"],"WORLD_FAILED");p=cp["prefix"]
        self.assertEqual(set(p["reports"]),set(P.ARMS[:3]))
        for arm in P.ARMS[:3]:self.assertEqual(len(p["raw"][arm]),7)
        self.assertEqual(set(p["raw"][P.ARMS[3]]),{"scores","logits","belief"})
        self.assertIsNone(p["result"])
        self.assertEqual((self.work["head_calls_completed"],self.work["hard_policy_DPs_completed"]),(4,3))
        self.assertEqual(self.work["exact_certificates_completed"],2)

    def test_wrong_complete_partition_precedes_any_graph_or_retention(self):
        _,_,heads,pins,base=fixture();seeds,part,self.prep=partition();part["schedule_rows_sha256"]="0"*64
        with tempfile.TemporaryDirectory() as d,patch.object(VG,"build",side_effect=AssertionError("graph called")):
            root=Path(d)/"retained"
            with self.assertRaisesRegex(ValueError,"all64"):
                B.run_batch(root,seeds,part,S.SCHEDULE_FIELDS,base,heads,pins,20000,context(),VG,E,DC,self.work)
            self.assertFalse(root.exists())
        self.assertTrue(all(v==0 for v in VG.WORK.values()))

    def test_fourth_B_signed_zero_precedes_any_graph(self):
        _,_,heads,pins,base=fixture();seeds,part,self.prep=partition()
        heads["GD128_EIGHTH"][3,0]=-0.;pins["GD128_EIGHTH"]=P.array_hash(heads["GD128_EIGHTH"])
        with tempfile.TemporaryDirectory() as d,patch.object(VG,"build",side_effect=AssertionError("graph called")):
            with self.assertRaisesRegex(ValueError,"Belief49"):
                B.run_batch(Path(d)/"retained",seeds,part,S.SCHEDULE_FIELDS,base,heads,pins,20000,
                    context(),VG,E,DC,self.work)
        self.assertTrue(all(v==0 for v in VG.WORK.values()))

    def test_seen_capacity_pin_preserves_public_while_fresh_refuses_it(self):
        graph,H,heads,pins,_=fixture();graph=json.loads(DC.canonical(DC.serializable(graph)))
        graph["public"].update(packets=["boundary_"+str(i)+".json" for i in range(1,7)],packet_sha256=["a"*64]*6)
        original=P.canonical(graph);raw=P.canonical(graph["public"]);pin=dict(bytes=len(raw),sha256=P.digest(raw))
        with self.assertRaisesRegex(ValueError,"packet authority"):
            P.evaluate_world(graph,H,heads,pins,"IID",VG,E,self.work)
        self.assertEqual(VG.WORK["readout_forward_calls"],0)
        result,_=P.evaluate_world(graph,H,heads,pins,"IID",VG,E,self.work,seen_public_pin=pin)
        self.assertEqual(P.canonical(graph),original)
        self.assertEqual(result["graph_canonical_sha256"],P.digest(original))
        self.assertEqual(VG.WORK["readout_forward_calls"],4)
        with self.assertRaisesRegex(ValueError,"seen-public"):
            P.evaluate_world(graph,H,heads,pins,"IID",VG,E,self.work,seen_public_pin=dict(pin,bytes=pin["bytes"]+1))
        self.assertEqual(VG.WORK["readout_forward_calls"],4)

if __name__=="__main__":
    started=time.monotonic()
    result=unittest.main(exit=False,verbosity=2).result
    record=dict(schema="hepta-fit53-four-arm-manufactured-controls-v1",successful=result.wasSuccessful(),
        tests_run=result.testsRun,observations=RECORDS,wall_tests_seconds=time.monotonic()-started,
        self_cpu_cumulative_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+
            resource.getrusage(resource.RUSAGE_SELF).ru_stime,
        graph_builder="manufactured3-node original-format DAG; no actual own-law graph construction",
        numerical_paths="original semantic/H/strict_scores/evaluate/exact.certify plus real fsync CURRENT/groups",
        original_private_checkpoints=0,actual_fresh_worlds=0,entropy_draws=0,provider_calls=0)
    Path("CONTROL_RESULT.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    print(json.dumps(record,sort_keys=True),flush=True)
    raise SystemExit(0 if result.wasSuccessful() else 1)
