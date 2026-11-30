"""Manufactured owner artifacts through the actual durable draw/packaging chain."""
from contextlib import ExitStack
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
import zipfile
import cell_archive
import cell_owned_prior
from test_cell_owned_prior import fixture as owner_fixture,ARTIFACTS
from test_cloud_assembly import fixture as cloud_fixture
from test_upper_draw import FIELDS
import upper_cohort as U
import upper_draw
import draw_capacity
import draw_inputs
import cloud_assembly as A
import run_owned_draw as D

encode=lambda obj:U.canonical(obj)+b"\n"
pin=D.pin


def exercise(root,bad_prior=False,bad_resource=False,bad_controller=False):
    study=root/"study";study.mkdir();data=root/"data";data.mkdir();workroot=root/"work";workroot.mkdir()
    auth=root/"authority.py";auth.write_text("# manufactured import boundary\n")
    args=cloud_fixture();seal=U.decode(args["cohort_raw"]);seal.update(new_candidates=0,schedule_fields=FIELDS)
    history=args["history_raw"];sealraw=encode(seal)
    cloud=U.decode(args["protocol_raw"]);cloud.update(schedule_fields=FIELDS,
        cohort=dict(sha256=pin(sealraw)["sha256"],history_sha256=pin(history)["sha256"]))
    resource_raw=encode(dict(scope="manufactured external admission; no provider authority"))
    cloud["resource_admission"]=pin(resource_raw)
    source={r["path"]:r["content"].encode() for r in U.decode(args["bundle_raw"])["files"]}
    source.pop("CLOUD_PROTOCOL.json")
    for name in ("paired_world","paired_retention","world_journal","frame_groups"):source[name+".py"]=b"# manufactured\n"
    cloud["files"]={n:pin(raw) for n,raw in source.items()};cloudraw=encode(cloud);source["CLOUD_PROTOCOL.json"]=cloudraw
    bundle=encode(dict(files=[dict(path=n,content=raw.decode(),**pin(raw)) for n,raw in source.items()]))
    location=dict(args["bundle_location"],**pin(bundle))
    launchraw,final,_,summary,expected,previous=owner_fixture()
    ep={k:expected[k] for k in ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")}
    original_launch=U.decode(launchraw);config_priors={};protocol_priors={};locations={}
    fixed=dict(fit=11,world_index=62,states=437);counts=dict(hidden_forward_calls=1,readout_forward_calls=3,complete_policy_DPs=3)
    cap_result=dict(schema="hepta-seen-world-retention-capacity-v1",completed=True,states=437,
        actual_cached_hidden_bit_parity=True,three_fixed_heads_evaluated=True,actual_new_worlds=0,
        entropy_draws=0,new_candidates=0,current_bytes=1000000,full_group_bytes=30000,original_work_delta=counts)
    cohort_final=None
    for name in ("cohort","capacity"):
        prior_protocol=dict(execution_profile=ep)
        if name=="capacity":
            prior_protocol.update(fixed_case=fixed,research_dependencies={n:dict(sha256=cloud["files"][n+".py"]["sha256"])
                for n in ("paired_world","paired_retention","world_journal","frame_groups")})
        praw=encode(prior_protocol);psha=pin(praw)["sha256"];path=root/(name+"_protocol.json");path.write_bytes(praw)
        locations["_"+name+"_protocol"]=(path,psha)
        launch=dict(original_launch,study_protocol_sha256=psha);lraw=encode(launch)
        record=dict(schema="hepta-fixed-upper-cohort-job-v1" if name=="cohort" else "hepta-seen-world-capacity-job-v1",
            completion="NORMAL_COMPLETION",error=None,protocol_sha256=psha,result=seal if name=="cohort" else cap_result)
        if name=="capacity":record["sources"]=dict(original_cohort_owner=dict(original_final_sha256=cohort_final))
        receipt=encode(record)
        members=({"COHORT_SEAL.json":sealraw,"HISTORY_UNION.json":history,"HEADS.f64":args["heads_raw"],
            **{"PARENT_"+str(f)+".model.json.gz":v for f,v in args["parents"].items()}} if name=="cohort"
            else {"CAPACITY.json":encode(cap_result)})
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as archive:
            for key,raw in dict(members,**{"JOB_RECEIPT.json":receipt,"ATTEMPT_LEDGER.json":previous["ledger_bytes"]}).items():archive.writestr(key,raw)
        archived=stream.getvalue();fr=dict(final,launch_sha256=pin(lraw)["sha256"])
        fr["scientific_artifacts"]={key:pin(raw) for key,raw in zip(ARTIFACTS,(archived,summary,receipt,previous["ledger_bytes"]))}
        if name=="capacity" and bad_prior:fr["cleanup_certain"]=False
        raw_final=encode(fr)
        if name=="cohort":cohort_final=pin(raw_final)["sha256"]
        blobs=dict(launch=lraw,status=raw_final,summary=summary,archive=archived,receipt=receipt,ledger=previous["ledger_bytes"])
        paths={}
        for key,raw in blobs.items():
            path=root/(name+"_"+key);path.write_bytes(raw);paths[key]=str(path)
        config_priors[name]=paths;protocol_priors[name]=dict(protocol=pin(praw),request_sha256=expected["request_sha256"],
            artifacts={k:pin(v) for k,v in blobs.items()},members={k:pin(v) for k,v in members.items()})
    bootstrap=(Path(A.__file__).with_name("cloud_bootstrap.py")).read_bytes()
    for name,raw in (("_cloud_protocol",cloudraw),("_source_bundle",bundle),("_cloud_bootstrap",bootstrap)):
        path=root/name;path.write_bytes(raw);locations[name]=(path,pin(raw)["sha256"])
    original=encode(dict(schedule_fields=FIELDS));(data/"ORIGINAL_PROTOCOL.json").write_bytes(original)
    rp=root/"RESOURCE.json";rp.write_bytes(resource_raw+(b" " if bad_resource else b""))
    p=dict(status="FROZEN_FOR_ONE_STUDY",priors=protocol_priors,resource_admission=pin(resource_raw),
        source_bundle=location,cloud_protocol=pin(cloudraw),bootstrap=pin(bootstrap),original_protocol=pin(original),
        local_sources={"_entry":dict(sha256=pin(Path(D.__file__).read_bytes())["sha256"])},
        research_dependencies={"cell_authority":dict(path="authority.py",sha256=pin(auth.read_bytes())["sha256"])},
        fixed_capacity_case=fixed,capacity_original_work=counts,mxcsr_sha256="manufactured",
        execution_profile=ep,transport={})
    praw=encode(p);(study/"DRIVER_PROTOCOL.json").write_bytes(praw);psha=pin(praw)["sha256"]
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    stage=encode(dict(origin=origin,work=dict(member_writes=178)));sp=root/"STAGING.json";sp.write_bytes(stage)
    config=dict(job_index=1,output=str(workroot/"attempt"),artifacts=str(workroot),data=str(data),objects=str(root),
        pinned=str(root),profile_receipt="manufactured",priors=config_priors,resource_admission=str(rp),
        staging_receipt=dict(path=str(sp),**pin(stage)),current_request=str(root/"REQUEST.json"),
        current_launch=str(root/"OWNED_LAUNCH.json"))
    request=dict(schema="hepta-fixed-b-owned-request-v1",mode="scientific",job_index=1,owned_root=str(root),
        study_protocol_sha256=psha,driver=dict(path=str(study/"run_owned_draw.py"),sha256=p["local_sources"]["_entry"]["sha256"]),
        entry=dict(sha256=ep["entry_source_sha256"]),launcher=dict(sha256=ep["launcher_source_sha256"]),
        profile=dict(sha256=ep["profile_sha256"]),config=config)
    request_raw=encode(request);Path(config["current_request"]).write_bytes(request_raw);stat=root.stat()
    launch=dict(original_launch,request_sha256=pin(request_raw)["sha256"],study_protocol_sha256=psha,
        parent_pid=os.getppid(),owned_directory_identity=[stat.st_dev,stat.st_ino])
    if bad_controller:launch["parent_pid"]=-1
    Path(config["current_launch"]).write_bytes(encode(launch))
    modules=dict(upper_cohort=U,upper_draw=upper_draw,draw_capacity=draw_capacity,draw_inputs=draw_inputs,
        cell_owned_prior=cell_owned_prior,cell_archive=cell_archive,value_graph=NS(WORK=dict(head=0,hidden=0,DP=0)),
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=expected["boot_id_sha256"])))
    authority=NS(verify_origin=lambda _:None,process_cpu=lambda:.01,authenticate=lambda *a:locations,
        import_verified=lambda _:modules,numeric_profile=lambda *a:({},lambda:None),same_runtime=lambda a,b:a==b,
        verify_input_objects=lambda *a:[])
    entropy=b"".join(hashlib.sha256(("draw_owned"+str(i)).encode()).digest() for i in range(2048))
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        stack.enter_context(patch.object(D,"ROOT",study))
        stack.enter_context(patch.object(D.importlib.util,"spec_from_file_location",return_value=NS(loader=NS(exec_module=lambda _:None))))
        stack.enter_context(patch.object(D.importlib.util,"module_from_spec",return_value=authority))
        stack.enter_context(patch.object(D.resource,"getrlimit",return_value=(32<<20,32<<20)))
        for obj,name in ((D.resource,"setrlimit"),(D.signal,"signal"),(D.signal,"setitimer")):stack.enter_context(patch.object(obj,name))
        random=stack.enter_context(patch.object(upper_draw.os,"urandom",return_value=entropy))
        try:result=D.execute(config,origin,psha);error=None
        except RuntimeError as exc:result=None;error=str(exc)
    return result,error,workroot,random.call_count


class OwnedDrawControls(unittest.TestCase):
    def test_original_owner_two_prerequisites_then_one_draw_and_complete_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path,calls=exercise(Path(tmp));self.assertIsNone(error);self.assertEqual(calls,1)
            receipt=U.decode((path/"attempt/JOB_RECEIPT.json").read_bytes());self.assertEqual(receipt["entropy_calls"],1)
            self.assertEqual(receipt["work"]["draw"]["public_samplers_completed"],2048)
            self.assertEqual(sum(receipt["original_work"].values()),0)
            with zipfile.ZipFile(path/"RESULTS.zip") as archive:
                for name in ("ENTROPY.bin","WORLDS_FROZEN.json","DRAW_SEAL.json","ORIGINAL_CONTROLLER_REQUEST.json"):
                    self.assertEqual(archive.read(name),(path/"attempt"/name).read_bytes())
            self.assertTrue(result["summary"]["qualified_before_summary_write"])

    def test_bad_prior_resource_or_current_controller_stop_before_entropy(self):
        for flag in ("bad_prior","bad_resource","bad_controller"):
            with self.subTest(flag=flag),tempfile.TemporaryDirectory() as tmp:
                result,error,path,calls=exercise(Path(tmp),**{flag:True})
                self.assertIsNone(result);self.assertEqual(calls,0);self.assertFalse((path/"attempt/DRAW_INTENT.json").exists())
                self.assertIsNotNone(U.decode((path/"attempt/JOB_RECEIPT.json").read_bytes())["error"])

    def test_unfrozen_contract_refuses_before_source_import_or_input(self):
        raw=(Path(D.__file__).parent/"DRIVER_PROTOCOL.json").read_bytes()
        with patch.object(D.importlib.util,"spec_from_file_location",side_effect=AssertionError("import")):
            with self.assertRaisesRegex(ValueError,"remains DRAFT"):D.execute({}, {}, pin(raw)["sha256"])
