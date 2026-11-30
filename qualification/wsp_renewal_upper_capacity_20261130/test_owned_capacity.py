"""Manufactured owned evidence into real frame/packaging paths; no real checkpoint."""
from contextlib import ExitStack
import gzip
import io
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
import zipfile
import numpy as np
import cell_archive
import cell_owned_prior
from test_cell_owned_prior import fixture as owner_fixture,ARTIFACTS
import upper_cohort as C
import capacity_world
import paired_world as P
import exact_dag_certificate as E
import data_contract as DC
import value_graph as VG
from test_capacity_world import args
import run_capacity as D

encode=lambda value:C.canonical(value)+b"\n"
pin=D.pin


def exercise(root,bad_owner=False):
    study=root/"study";study.mkdir();data=root/"data";data.mkdir();workroot=root/"work";workroot.mkdir()
    auth=root/"authority.py";auth.write_text("# manufactured source import boundary\n")
    case=args(workroot/"retained");base=case["base"];base["fit"]=11
    graph=case["graph"];graph["state_order_sha256"]="s"*64
    parent=gzip.compress(encode(base),mtime=0);graphraw=gzip.compress(encode(graph),mtime=0)
    hidden=np.zeros((28192,49));hidden[:,-1]=1.;buffer=io.BytesIO();np.savez_compressed(buffer,H=hidden)
    hiddenraw=buffer.getvalue();allheads=b"";layout=[];parents={}
    for fit in (11,23):
        parents[str(fit)]={}
        for arm in C.ARMS:
            raw=case["heads"][arm].tobytes();layout.append(dict(fit=fit,arm=arm,offset=len(allheads),**pin(raw)))
            allheads+=raw;parents[str(fit)][arm]=dict(head_sha256=pin(raw)["sha256"])
    seal=dict(entropy_draws=0,new_candidates=0,complete_heads=pin(allheads),
        head_layout=layout,pure_cohort=dict(parents=parents))
    launchraw,final,_,summary,expected,previous=owner_fixture()
    profile={k:expected[k] for k in ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")}
    prior=encode(dict(execution_profile=profile));prior_sha=pin(prior)["sha256"]
    launch=json.loads(launchraw);launch["study_protocol_sha256"]=prior_sha;launchraw=encode(launch)
    final["launch_sha256"]=pin(launchraw)["sha256"]
    receipt=encode(dict(schema="hepta-fixed-upper-cohort-job-v1",completion="NORMAL_COMPLETION",
        protocol_sha256=prior_sha,error=None,result=seal))
    members={"COHORT_SEAL.json":encode(seal),"HEADS.f64":allheads,"PARENT_11.model.json.gz":parent}
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w") as z:
        for name,value in dict(members,**{"JOB_RECEIPT.json":receipt,"ATTEMPT_LEDGER.json":previous["ledger_bytes"]}).items():
            z.writestr(name,value)
    zipped=buffer.getvalue()
    final["scientific_artifacts"]={name:pin(raw) for name,raw in zip(ARTIFACTS,
        (zipped,summary,receipt,previous["ledger_bytes"]))}
    if bad_owner:final["cleanup_certain"]=False
    blobs=dict(launch=launchraw,status=encode(final),archive=zipped,summary=summary,
        receipt=receipt,ledger=previous["ledger_bytes"]);baseline={}
    for key,raw in blobs.items():
        path=root/("baseline_"+key);path.write_bytes(raw);baseline[key]=str(path)
    original=encode(dict(fits={"11":dict(model=pin(parent),hidden=pin(hiddenraw),graphs=[dict(world_index=62,
        row_start=27755,row_end=28192,state_order_sha256=graph["state_order_sha256"],graph=pin(graphraw))])}))
    inputs={"ORIGINAL_PROTOCOL.json":original,"model.gz":parent,"graph.gz":graphraw,"hidden.npz":hiddenraw}
    rows=[]
    for name,raw in inputs.items():(data/name).write_bytes(raw);rows.append(dict(path=name,**pin(raw)))
    manifest=encode(dict(files=rows));(study/"INPUT_MEMBERS.json").write_bytes(manifest)
    priorpath=root/"PRIOR.json";priorpath.write_bytes(prior)
    locations={"_cohort_driver_protocol":(priorpath,prior_sha),
        "_input_members":(study/"INPUT_MEMBERS.json",pin(manifest)["sha256"])}
    protocol=dict(status="FROZEN_FOR_ONE_STUDY",baseline_artifacts={k:pin(v) for k,v in blobs.items()},
        cohort_members={k:pin(v) for k,v in members.items()},cohort_protocol_sha256=prior_sha,
        baseline_request_sha256=expected["request_sha256"],research_dependencies={"cell_authority":dict(path="authority.py",sha256=pin(auth.read_bytes())["sha256"])},
        mxcsr_sha256="manufactured",execution_profile={},transport={},input_members_sha256=pin(manifest)["sha256"],
        original_protocol_sha256=pin(original)["sha256"],parent=pin(parent),head_sha256=case["head_pins"],
        fixed_case=dict(state_order_sha256=graph["state_order_sha256"],graph=pin(graphraw),hidden_archive=pin(hiddenraw)),semantic_sources={})
    praw=encode(protocol);(study/"DRIVER_PROTOCOL.json").write_bytes(praw)
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    staging=encode(dict(origin=origin,work=dict(member_writes=178)));stagepath=root/"STAGING.json";stagepath.write_bytes(staging)
    modules=dict(cell_owned_prior=cell_owned_prior,cell_archive=cell_archive,upper_cohort=C,
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=expected["boot_id_sha256"])),
        value_graph=case["vg"],own_context=NS(load=lambda _:case["ctx"]),data_contract=DC,
        paired_world=P,capacity_world=capacity_world,exact_dag_certificate=E)
    authority=NS(verify_origin=lambda x:None,process_cpu=lambda:.01,authenticate=lambda *a:locations,
        import_verified=lambda x:modules,numeric_profile=lambda *a:({},lambda:None),
        same_runtime=lambda a,b:a==b,verify_input_objects=lambda *a:[])
    config=dict(job_index=1,output=str(workroot/"attempt"),artifacts=str(workroot),pinned=str(root),
        data=str(data),objects=str(root),profile_receipt="manufactured",baseline=baseline,
        staging_receipt=dict(path=str(stagepath),**pin(staging)))
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        stack.enter_context(patch.object(D,"ROOT",study))
        stack.enter_context(patch.object(D.importlib.util,"spec_from_file_location",return_value=NS(loader=NS(exec_module=lambda x:None))))
        stack.enter_context(patch.object(D.importlib.util,"module_from_spec",return_value=authority))
        stack.enter_context(patch.object(D.resource,"getrlimit",return_value=(32<<20,32<<20)))
        for obj,name in ((D.resource,"setrlimit"),(D.signal,"signal"),(D.signal,"setitimer")):
            stack.enter_context(patch.object(obj,name))
        error=None
        try:result=D.execute(config,origin,pin(praw)["sha256"])
        except RuntimeError as exc:result=None;error=str(exc)
    return result,error,workroot


class OwnedCapacityControls(unittest.TestCase):
    def setUp(self):self.old=dict(VG.WORK);VG.WORK.update({k:0 for k in VG.WORK})
    def tearDown(self):VG.WORK.clear();VG.WORK.update(self.old)

    def test_complete_fixed_world_flatten_and_original_prefix_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path=exercise(Path(tmp));self.assertIsNone(error)
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertTrue(receipt["result"]["completed"]);self.assertEqual(receipt["work"]["retention_files_flattened"],32)
            self.assertEqual(VG.WORK["hidden_forward_calls"],1);self.assertEqual(VG.WORK["readout_forward_calls"],3)
            with zipfile.ZipFile(path/"RESULTS.zip") as z:
                for name in ("GROUP_00.frames","MANIFEST.json","LEDGER.jsonl","CAPACITY.json","STAGING_RECEIPT.json"):
                    self.assertEqual(z.read(name),(path/"attempt"/name).read_bytes())
            self.assertTrue(result["summary"]["qualified_before_summary_write"])

    def test_bad_original_owner_refuses_before_any_feature_or_head(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path=exercise(Path(tmp),bad_owner=True);self.assertIsNone(result)
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertIn("not confirmed successful and reaped",receipt["error"])
            self.assertIsNone(receipt["result"]);self.assertEqual(sum(VG.WORK.values()),0)
            self.assertFalse((path/"attempt/GROUP_00.frames").exists())

    def test_draft_refuses_before_source_import_or_private_inputs(self):
        raw=(Path(D.__file__).parent/"DRIVER_PROTOCOL.json").read_bytes()
        with patch.object(D.importlib.util,"spec_from_file_location",side_effect=AssertionError("import")):
            with self.assertRaisesRegex(ValueError,"remains DRAFT"):D.execute({}, {}, pin(raw)["sha256"])
