"""Manufactured original records to complete saved codes; no entropy or job launch."""
from contextlib import ExitStack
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
import upper_cohort as U
import cloud_assembly as A
import draw_inputs
import run_owned_assembly as D

encode=lambda obj:U.canonical(obj)+b"\n"
pin=D.pin


def exercise(root,bad_prior=False,fail_third=False):
    study=root/"study";study.mkdir();data=root/"data";data.mkdir();workroot=root/"work";workroot.mkdir()
    auth=root/"authority.py";auth.write_text("# manufactured import boundary\n")
    a=cloud_fixture();ownerraw,final,_,summary,expected,previous=owner_fixture()
    ep={k:expected[k] for k in ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")}
    oldlaunch=U.decode(ownerraw);priors={};paths_by_name={};locations={};cohort_final=None
    for name in ("cohort","draw"):
        prior_protocol=dict(execution_profile=ep)
        if name=="draw":prior_protocol.update(cloud_protocol=pin(a["protocol_raw"]),source_bundle=a["bundle_location"])
        praw=encode(prior_protocol);psha=pin(praw)["sha256"];ppath=root/(name+"_protocol.json");ppath.write_bytes(praw)
        locations["_"+name+"_protocol"]=(ppath,psha)
        launch=dict(oldlaunch,study_protocol_sha256=psha);lraw=encode(launch)
        if name=="cohort":
            members={"COHORT_SEAL.json":a["cohort_raw"],"HISTORY_UNION.json":a["history_raw"],"HEADS.f64":a["heads_raw"],
                **{"PARENT_"+str(f)+".model.json.gz":v for f,v in a["parents"].items()}}
            receipt=dict(schema="hepta-fixed-upper-cohort-job-v1",result=U.decode(a["cohort_raw"]))
        else:
            draw=U.decode(a["draw_raw"]);draw.update(protocol_sha256=psha,controller_request_sha256=expected["request_sha256"])
            members={"DRAW_SEAL.json":encode(draw),"WORLDS_FROZEN.json":a["worlds_raw"],"ENTROPY.bin":a["entropy"]}
            receipt=dict(schema="hepta-fixed-upper-draw-job-v1",result=draw,entropy_calls=1,original_work=dict(head=0),
                sources=dict(prerequisites=dict(cohort=dict(original_final_sha256=cohort_final))))
        receipt.update(completion="NORMAL_COMPLETION",error=None,protocol_sha256=psha);raw_receipt=encode(receipt)
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as archive:
            for key,raw in dict(members,**{"JOB_RECEIPT.json":raw_receipt,"ATTEMPT_LEDGER.json":previous["ledger_bytes"]}).items():archive.writestr(key,raw)
        archived=stream.getvalue();fr=dict(final,launch_sha256=pin(lraw)["sha256"])
        fr["scientific_artifacts"]={key:pin(raw) for key,raw in zip(ARTIFACTS,(archived,summary,raw_receipt,previous["ledger_bytes"]))}
        if name=="draw" and bad_prior:fr["cleanup_certain"]=False
        fraw=encode(fr)
        if name=="cohort":cohort_final=pin(fraw)["sha256"]
        blobs=dict(launch=lraw,status=fraw,summary=summary,archive=archived,receipt=raw_receipt,ledger=previous["ledger_bytes"])
        paths={}
        for key,raw in blobs.items():path=root/(name+"_"+key);path.write_bytes(raw);paths[key]=str(path)
        paths_by_name[name]=paths;priors[name]=dict(protocol=pin(praw),request_sha256=expected["request_sha256"],
            artifacts={k:pin(v) for k,v in blobs.items()},members={k:pin(v) for k,v in members.items()})
    for name,raw in (("_cloud_protocol",a["protocol_raw"]),("_source_bundle",a["bundle_raw"])):
        path=root/name;path.write_bytes(raw);locations[name]=(path,pin(raw)["sha256"])
    p=dict(status="FROZEN_FOR_ONE_STUDY",priors=priors,source_bundle=a["bundle_location"],cloud_protocol=pin(a["protocol_raw"]),
        bootstrap=pin((Path(A.__file__).with_name("cloud_bootstrap.py")).read_bytes()),
        local_sources={"_entry":dict(sha256=pin(Path(D.__file__).read_bytes())["sha256"])},
        research_dependencies={"cell_authority":dict(path="authority.py",sha256=pin(auth.read_bytes())["sha256"])},
        execution_profile=ep,mxcsr_sha256="manufactured",transport={})
    praw=encode(p);(study/"DRIVER_PROTOCOL.json").write_bytes(praw);psha=pin(praw)["sha256"]
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    staging=encode(dict(origin=origin,work=dict(member_writes=178)));sp=root/"STAGING.json";sp.write_bytes(staging)
    config=dict(job_index=1,output=str(workroot/"attempt"),artifacts=str(workroot),data=str(data),objects=str(root),
        pinned=str(root),profile_receipt="manufactured",priors=paths_by_name,staging_receipt=dict(path=str(sp),**pin(staging)),
        current_request=str(root/"REQUEST.json"),current_launch=str(root/"OWNED_LAUNCH.json"))
    request=dict(schema="hepta-fixed-b-owned-request-v1",mode="scientific",job_index=1,owned_root=str(root),
        study_protocol_sha256=psha,driver=dict(path=str(study/"run_owned_assembly.py"),sha256=p["local_sources"]["_entry"]["sha256"]),
        entry=dict(sha256=ep["entry_source_sha256"]),launcher=dict(sha256=ep["launcher_source_sha256"]),
        profile=dict(sha256=ep["profile_sha256"]),config=config)
    rraw=encode(request);Path(config["current_request"]).write_bytes(rraw);stat=root.stat()
    launch=dict(oldlaunch,request_sha256=pin(rraw)["sha256"],study_protocol_sha256=psha,
        parent_pid=os.getppid(),owned_directory_identity=[stat.st_dev,stat.st_ino])
    Path(config["current_launch"]).write_bytes(encode(launch))
    modules=dict(upper_cohort=U,draw_inputs=draw_inputs,cloud_assembly=A,
        cell_owned_prior=cell_owned_prior,cell_archive=cell_archive,value_graph=NS(WORK=dict(head=0,hidden=0,DP=0)),
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=expected["boot_id_sha256"])))
    authority=NS(verify_origin=lambda _:None,process_cpu=lambda:.01,authenticate=lambda *a:locations,
        import_verified=lambda _:modules,numeric_profile=lambda *a:({},lambda:None),same_runtime=lambda a,b:a==b,
        verify_input_objects=lambda *a:[])
    original_save=D.save
    def write(path,*args):
        if fail_third and path.name=="JOB_2.py":raise OSError("manufactured third-file failure")
        return original_save(path,*args)
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        stack.enter_context(patch.object(D,"ROOT",study))
        stack.enter_context(patch.object(D.importlib.util,"spec_from_file_location",return_value=NS(loader=NS(exec_module=lambda _:None))))
        stack.enter_context(patch.object(D.importlib.util,"module_from_spec",return_value=authority))
        stack.enter_context(patch.object(D.resource,"getrlimit",return_value=(32<<20,32<<20)))
        for obj,name in ((D.resource,"setrlimit"),(D.signal,"signal"),(D.signal,"setitimer")):stack.enter_context(patch.object(obj,name))
        stack.enter_context(patch.object(D,"save",side_effect=write))
        try:result=D.execute(config,origin,psha);error=None
        except RuntimeError as exc:result=None;error=str(exc)
    return result,error,workroot


class OwnedAssemblyControls(unittest.TestCase):
    def test_complete_prior_family_to_four_original_private_codes_and_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path=exercise(Path(tmp));self.assertIsNone(error)
            seal=U.decode((path/"attempt/FOUR_CODE_SEAL.json").read_bytes());self.assertEqual(len(seal["programs"]),4)
            report=U.decode((path/"attempt/ASSEMBLY.json").read_bytes());self.assertEqual(report["work"]["sealed_rows_checked"],2048)
            with zipfile.ZipFile(path/"RESULTS.zip") as archive:
                for item in seal["programs"]:
                    raw=(path/"attempt"/item["filename"]).read_bytes()
                    self.assertEqual(pin(raw),{k:item[k] for k in ("bytes","sha256")});self.assertEqual(archive.read(item["filename"]),raw)
            self.assertTrue(result["summary"]["qualified_before_summary_write"]);self.assertEqual(seal["jobs_submitted"],0)

    def test_uncertain_original_owner_blocks_program_construction(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path=exercise(Path(tmp),bad_prior=True);self.assertIsNone(result)
            receipt=U.decode((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertNotIn("assembly",receipt["work"]);self.assertFalse((path/"attempt/JOB_0.py").exists())

    def test_third_output_failure_retains_first_two_without_complete_seal(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path=exercise(Path(tmp),fail_third=True);self.assertIsNone(result)
            self.assertTrue((path/"attempt/JOB_0.py").exists());self.assertTrue((path/"attempt/JOB_1.py").exists())
            self.assertFalse((path/"attempt/FOUR_CODE_SEAL.json").exists())
            receipt=U.decode((path/"attempt/JOB_RECEIPT.json").read_bytes());self.assertIsNone(receipt["result"])
            self.assertEqual(receipt["work"]["assembly"]["families_completed"],1);self.assertEqual(receipt["entropy_calls"],0)
