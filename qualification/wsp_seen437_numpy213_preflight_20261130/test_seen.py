"""New manufactured controls; original producer APIs, no private data or provider."""
import copy
import gzip
import io
import json
from pathlib import Path
import resource
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile
import numpy as np
import data_contract as DC
import value_graph as VG
import exact_dag_certificate as E
import world_journal as J
import frame_groups as G
import original_paired as OLD
import seen_inputs as I
import seen_replay as S
import seen_run as R

ROOT=Path(__file__).resolve().parent
OBS=[]


class Policy:
    family="renewal"
    def __init__(self,base):self.base=base
    def represent(self,public,state):return np.zeros(33),np.zeros(9),None


def context():
    return SimpleNamespace(NumpyPolicy=Policy,public_features=lambda public,state:np.zeros(43),
        arithmetic_audit=dict(count=0,max_abs_difference=0.,max_input_abs=0.,max_output_abs=0.,nonfinite_count=0))


def fixture():
    public=dict(schema="joint-current-at-due-fixed-deadline-v1",id="manufactured",
        deadline=6,initial_budget=3,target_tick=6,prior_distance=.125,
        packets=["not_opened_"+str(i)+".json" for i in range(6)],packet_sha256=["0"*64]*6)
    for key,value in OLD.DOMAINS["IID"].items():
        public[key]=[value[0]]*6 if type(value) is tuple else value
    def state(tick,fee):
        return dict(tick=tick,budget=3,pending=None,broken=False,last_symbol=0,last_reliability=.5,
            history=[],elapsed=float(tick),charges=fee,terminal=False,submitted=None)
    states=[state(0,0.),state(1,.1),state(1,.2)];masks=[[1,1,1,0,1,1],[1,0,0,0,1,1],[1,0,0,0,1,1]]
    masks=[[bool(v) for v in row] for row in masks]
    graph=dict(schema="hepta-own-law-full-task-v1",public=public,states=states,
        keys=[DC.canonical(x) for x in states],order=[0,1,2],initial=0,masks=masks,
        edges=[[[[1.,1,.1]],[[1.,2,.2]],[]],[[],[],[]],[[],[],[]]],posterior=[.55,1.,0.],
        terminal=[[0.,0.,0.,0.,1.-2*.55,2*.55-1.],[0.,0.,0.,0.,-1.,1.],[0.,0.,0.,0.,1.,-1.]],
        qstar=[[0.,.9,.8,0.,1.-2*.55,2*.55-1.],[0.,0.,0.,0.,-1.,1.],[0.,0.,0.,0.,1.,-1.]],
        optimal_values=[.9,1.,1.],probability_error=0.)
    graph["state_order_sha256"]=I.digest(I.canonical(graph["keys"]))
    keep=np.zeros((4,49));keep[:3,48]=-.3;keep[0,0]=10.;keep[3,48]=np.log(.6/.4)
    direct,bp=keep.copy(),keep.copy();direct[0,48]=.3;bp[1,48]=.4
    heads=dict(zip(I.ARMS,(keep,direct,bp)))
    base=dict(network=dict(w1=np.zeros((48,85)).tolist(),b1=np.zeros(48).tolist(),
        w2=keep[:,:48].tolist(),b2=keep[:,48].tolist()))
    return graph,heads,base


def zip_bytes(files):
    manifest=dict(members=[dict(path=k,**I.pin(v)) for k,v in sorted(files.items())],
        unconfirmed_directories_excluded=[])
    files=dict(files,**{"ARTIFACT_MEMBERS.json":I.canonical(manifest)+b"\n"})
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for name,raw in sorted(files.items()):z.writestr(name,raw)
    return out.getvalue()


def prepared(root,work,hidden_difference=False):
    graph,heads,base=fixture();ctx=context();pins={k:I.digest(v.tobytes()) for k,v in heads.items()}
    X,fr=VG.semantic_inputs(ctx,graph["public"],Policy(base),graph["states"],lambda:None)
    H=VG.strict_hidden(base,X)
    if hidden_difference:H[0,0]=.01
    path=root/"OLD_CURRENT.bin";prefix={}
    j=J.Journal(path,0,graph["public"],work)
    j.register("schedule",dict(fit=11,original_world=62,original_gen_index=0))
    j.register("original_build_return",graph);j.register("graph",graph)
    j.register("features",X);j.register("feature_report",fr);j.register("hidden",H)
    OLD.evaluate_world(graph,H,heads,pins,"IID",VG,E,work,prefix=prefix,sink=j);j.close()
    current=path.read_bytes();frame=G.encode(0,current,work,lambda:None);whole=G.MAGIC+frame
    member=dict(index=0,group="GROUP_00.frames",start=len(G.MAGIC),end=len(whole),bytes=len(current),
        sha256=I.digest(current),frame_sha256=I.digest(frame))
    groups=[dict(name=f"GROUP_{i:02}.frames",committed_end=len(whole if i==0 else G.MAGIC),
        sha256=I.digest(whole if i==0 else G.MAGIC)) for i in range(29)]
    manifest=dict(schema="hepta-append-world-groups-v1",complete=False,groups=groups,worlds=[member])
    cap=dict(completed=True,states=3,actual_new_worlds=0,current_bytes=len(current),
        current_sha256=I.digest(current),full_group_bytes=len(whole),full_frame_sha256=I.digest(frame))
    files={g["name"]:whole if i==0 else G.MAGIC for i,g in enumerate(groups)}
    files.update({"CAPACITY.json":I.canonical(cap),"MANIFEST.json":I.canonical(manifest),
        "CURRENT_WORLD.bin":b"","LEDGER.jsonl":b"",
        "JOB_RECEIPT.json":b"{}","ATTEMPT_LEDGER.json":b"{}","STAGING_RECEIPT.json":b"{}"})
    layout=[];headbytes=b""
    for fit in (11,23):
        for arm in I.ARMS:
            raw=heads[arm].tobytes();layout.append(dict(fit=fit,arm=arm,offset=len(headbytes),**I.pin(raw)))
            headbytes+=raw
    cohort=dict(head_layout=layout,complete_heads=I.pin(headbytes),entropy_draws=0)
    packed=gzip.compress(I.canonical(base),mtime=0)
    other={"COHORT_SEAL.json":I.canonical(cohort),"HEADS.f64":headbytes,
        "PARENT_11.model.json.gz":packed,"PARENT_23.model.json.gz":packed,
        "HISTORY_UNION.json":b"[]","JOB_RECEIPT.json":b"{}","ATTEMPT_LEDGER.json":b"{}","STAGING_RECEIPT.json":b"{}"}
    cp,zp=root/"capacity.zip",root/"cohort.zip"
    cp.write_bytes(zip_bytes(files));zp.write_bytes(zip_bytes(other))
    return cp,zp


class Controls(unittest.TestCase):
    def setUp(self):
        self.saved=dict(VG.WORK);VG.WORK.update({k:0 for k in VG.WORK})
        self.prep={};self.work={};self.prep_counts={}

    def tearDown(self):
        OBS.append(dict(test=self.id(),preparation_work=self.prep,
            preparation_original_numerical_counters=self.prep_counts,work=self.work,
            replay_original_numerical_counters={k:VG.WORK[k]-self.prep_counts.get(k,0) for k in VG.WORK}))
        VG.WORK.clear();VG.WORK.update(self.saved)

    def loaded(self,root,difference=False):
        a,b=prepared(root,self.prep,difference);self.prep_counts=dict(VG.WORK);verified={}
        cap=I.archive(a,I.pin(a.read_bytes()),self.work,lambda:None,verified,"capacity")
        cohort=I.archive(b,I.pin(b.read_bytes()),self.work,lambda:None,verified,"cohort")
        data=I.recover(cap,cohort,dict(states=3),np,J,G,self.work,lambda:None)
        return data,a,verified

    def test_whole_archives_real_loader_and_DRAFT_precedence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);data,path,verified=self.loaded(root)
            self.assertEqual(len(verified),46+2)
            self.assertEqual(data["cached_hidden"].shape,(3,49))
            self.assertEqual(set(data["old"]["raw"]["KEEP"]),{"scores","actions","values","occupancy","raw_gap"})
            wrong=I.pin(path.read_bytes());wrong["sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"immutable byte"):
                I.archive(path,wrong,self.work,lambda:None,{},"bad")
            p=R.parse((ROOT/"SEEN_PROTOCOL.json").read_bytes())
            mods=R.modules(ROOT,p,self.work,lambda:None)
            semantic={k:dict(path=str(ROOT/v["path"]),bytes=v["bytes"],sha256=v["sha256"])
                for k,v in p["semantic_sources"].items()}
            ctx=mods["own_context"].load(semantic)
            self.assertTrue(callable(ctx.NumpyPolicy));self.assertEqual(ctx.arithmetic_audit["count"],0)
            out=root/"refusal";out.mkdir()
            config=dict(capacity_archive="UNREAD",cohort_archive="UNREAD",source_root=str(ROOT),
                protocol_sha256=I.digest((ROOT/"SEEN_PROTOCOL.json").read_bytes()))
            with self.assertRaisesRegex(ValueError,"DRAFT"):
                R.run(config,out,lambda:None,{})
            self.assertEqual(I.parsed((out/"RESULT.json").read_bytes())["work"].get("file_reads_attempted",0),0)

    def test_mismatch_is_complete_diagnostic_and_full_new_raw_retained(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);data,_,_=self.loaded(root,True);out=root/"new";out.mkdir()
            result=S.replay(data,out,context(),VG,E,DC,self.work)
            self.assertEqual(result["status"],"COMPLETE");self.assertFalse(result["old_cached_parity"])
            self.assertEqual(result["comparisons"]["hidden"]["different_words"],1)
            self.assertEqual(result["original_work_delta"]["readout_forward_calls"],3)
            self.assertEqual(result["original_work_delta"]["complete_policy_DPs"],3)
            current=(out/"CURRENT_WORLD.bin").read_bytes();checkpoint=J.recover(current,{},lambda:None)["checkpoint"]
            for arm in I.ARMS:self.assertEqual(set(checkpoint["prefix"]["raw"][arm]),
                {"scores","belief","logits","actions","values","occupancy","raw_gap"})
            self.assertFalse(result["retention"]["four_arm64_capacity_proven"])

    def test_third_policy_failure_preserves_two_complete_arms_and_third_head(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);data,_,_=self.loaded(root);out=root/"failure";out.mkdir();original=VG.evaluate;calls=0
            def fail(graph,scores,occupancy=None):
                nonlocal calls
                calls+=1
                if calls==3:raise RuntimeError("manufactured third policy failure")
                return original(graph,scores,occupancy)
            with patch.object(VG,"evaluate",fail),self.assertRaisesRegex(RuntimeError,"third policy"):
                S.replay(data,out,context(),VG,E,DC,self.work)
            checkpoint=J.recover((out/"CURRENT_WORLD.bin").read_bytes(),{},lambda:None)["checkpoint"]
            self.assertEqual(checkpoint["stage"],"WORLD_FAILED")
            raw=checkpoint["prefix"]["raw"]
            for arm in I.ARMS[:2]:self.assertEqual(set(raw[arm]),
                {"scores","belief","logits","actions","values","occupancy","raw_gap"})
            self.assertEqual(set(raw[I.ARMS[2]]),{"scores","belief","logits"})
            self.assertEqual(self.work["head_calls_completed"],3);self.assertEqual(self.work["policy_DPs_completed"],2)


    def test_entry_failure_retains_original_checked_mm_audit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a,b=prepared(root,self.prep);self.prep_counts=dict(VG.WORK)
            p=R.parse((ROOT/"SEEN_PROTOCOL.json").read_bytes())
            mods=R.modules(ROOT,p,self.work,lambda:None)
            semantic={k:dict(path=str(ROOT/v["path"]),bytes=v["bytes"],sha256=v["sha256"])
                for k,v in p["semantic_sources"].items()}
            ctx=mods["own_context"].load(semantic);old_policy=ctx.NumpyPolicy
            def failed_policy(base):
                ctx.checked_mm(np.ones((1,1)),np.ones((1,1)))
                raise RuntimeError("manufactured policy setup after checked_mm")
            ctx.NumpyPolicy=failed_policy
            p=copy.deepcopy(p);p["status"]="FROZEN_FOR_ONE_SEEN437_NUMPY213_PREFLIGHT"
            p["fixed_case"]["states"]=3
            p["original_archives"]={"capacity":I.pin(a.read_bytes()),"cohort":I.pin(b.read_bytes())}
            out=root/"entry_failure";out.mkdir()
            config=dict(capacity_archive=str(a),cohort_archive=str(b),source_root=str(ROOT),
                protocol_sha256=I.digest((ROOT/"SEEN_PROTOCOL.json").read_bytes()))
            try:
                # Explicit manufactured authority/platform seams, never a provider claim.
                with patch.object(R,"parse",return_value=p),patch.object(R.sys,"version_info",(3,13,0)),\
                        patch.object(mods["own_context"],"load",return_value=ctx),\
                        self.assertRaisesRegex(RuntimeError,"after checked_mm"):
                    R.run(config,out,lambda:None,{"numpy_version":"2.1.3"})
            finally:ctx.NumpyPolicy=old_policy
            result=I.parsed((out/"RESULT.json").read_bytes())
            self.work.update(result["work"])
            self.work["manufactured_original_checked_mm_completed"]=ctx.arithmetic_audit["count"]
            self.assertEqual(result["status"],"FAILED")
            self.assertEqual(result["arithmetic_audit"],ctx.arithmetic_audit)
            self.assertEqual(result["arithmetic_audit"]["count"],1)
            self.assertEqual(result["complete_old_worlds"],0)
            for key in ("hidden_forward_calls","readout_forward_calls","complete_policy_DPs"):
                self.assertEqual(VG.WORK[key]-self.prep_counts[key],0)


if __name__=="__main__":
    start=time.monotonic();answer=unittest.main(exit=False,verbosity=2).result
    record=dict(schema="hepta-seen437-numpy213-manufactured-controls-v1",
        tests_run=answer.testsRun,successful=answer.wasSuccessful(),observations=OBS,
        numpy_version=np.__version__,python=sys.version.split()[0],fixture_states=3,
        private_checkpoint_calls=0,actual_seen437_runs=0,provider_calls=0,entropy_draws=0,
        cost=dict(self_cpu_cumulative_seconds=time.process_time(),wall_tests_seconds=time.monotonic()-start))
    print(json.dumps(record,sort_keys=True,allow_nan=False))
    sys.exit(0 if answer.wasSuccessful() else 1)
