"""Manufactured dual-owner entry wiring; no original model/H/world is consumed."""
from contextlib import ExitStack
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
import cell_archive
import cell_owned_prior
from test_cell_owned_prior import fixture as owner_fixture, ARTIFACTS
from test_original_adapter import archive
from test_ray_saved import fixture,call,pin
import original_adapter
import ray_saved
import run_saved_ray as driver

encode=ray_saved.canonical


def exercise(root,bad_necessity=False):
    study=root/"study";study.mkdir();data=root/"data";data.mkdir();workroot=root/"work";workroot.mkdir()
    auth_path=root/"authority.py";auth_path.write_text("# manufactured source boundary\n")
    template=owner_fixture();expected=template[4]
    profile={k:expected[k] for k in ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")}
    proto={name:encode(dict(execution_profile=profile,fixture=name)) for name in ("baseline","necessity")}
    psha={name:pin(raw)["sha256"] for name,raw in proto.items()}
    locations={}
    for name,raw in proto.items():
        path=root/(name+".json");path.write_bytes(raw);locations["_"+name+"_protocol"]=(path,psha[name])
    members={};necessity_members={};parents={};saved_results={};summaries={};layouts={};cases={}
    for fit in (37,53,71):
        case=fixture(fit)
        with patch.object(ray_saved,"audit_saved",side_effect=lambda *args:args):
            args=call(case,{})
        _,parent,hidden,raw,names,old_parent,necessary_raw,saved,exp,_,_=args
        system=json.loads(raw["system"]);system["method_sha256"]=psha["baseline"]
        raw["system"]=encode(system)
        exp["original_member_pins"]={key:pin(value) for key,value in raw.items()}
        mapping={key:str(fit)+"/"+key for key in raw}
        layouts[str(fit)]={key:dict(path=mapping[key],**pin(value)) for key,value in raw.items()}
        members.update({mapping[key]:value for key,value in raw.items()})
        necessity_members["FIT_"+str(fit)+".json"]=necessary_raw
        parents[str(fit)]=old_parent;saved_results[str(fit)]=saved;summaries[str(fit)]=exp
        cases[fit]=(dict(head=parent),[dict(world_index=i,H=hidden[0].copy()) for i in range(32)])
    receipts=dict(baseline=dict(protocol_sha256=psha["baseline"],preflight_qualified=True,
        full_six_score_bit_parity_passes=160,fixed_b_exact_DPs_completed=160,parents=parents),
        necessity=dict(protocol_sha256=psha["necessity"],schema="hepta-original-necessary-dual-job-v1",
        completion="NORMAL_COMPLETION",results=saved_results,original_work={"readout_forward_calls":0}))
    bundles={};configs={};manifests={}
    for name,values in (("baseline",members),("necessity",necessity_members)):
        launch_raw,final,_,summary,_,previous=owner_fixture()
        launch=json.loads(launch_raw);launch["study_protocol_sha256"]=psha[name];launch_raw=encode(launch)
        final["launch_sha256"]=pin(launch_raw)["sha256"]
        previous["receipt_bytes"]=encode(receipts[name])
        values.update({"JOB_RECEIPT.json":previous["receipt_bytes"],"ATTEMPT_LEDGER.json":previous["ledger_bytes"]})
        zipped=archive(values)
        with zipfile.ZipFile(io.BytesIO(zipped)) as z:manifests[name]=pin(z.read("ARTIFACT_MEMBERS.json"))
        final["scientific_artifacts"]={key:pin(value) for key,value in zip(ARTIFACTS,
            (zipped,summary,previous["receipt_bytes"],previous["ledger_bytes"]))}
        if name=="necessity" and bad_necessity:final["cleanup_certain"]=False
        raw=dict(launch=launch_raw,status=encode(final),archive=zipped,summary=summary,
            receipt=previous["receipt_bytes"],ledger=previous["ledger_bytes"])
        configs[name]={}
        for key,value in raw.items():
            path=root/(name+"_"+key);path.write_bytes(value);configs[name][key]=str(path)
        bundles[name]={key:pin(value) for key,value in raw.items()}
    public=encode(dict(protocol_sha256=psha["necessity"],parents=summaries,
        original_complete_receipt=bundles["necessity"]["receipt"],original_archive=bundles["necessity"]["archive"]))
    summary_path=root/"necessary_summary.json";summary_path.write_bytes(public)
    locations["_necessity_summary"]=(summary_path,pin(public)["sha256"])
    original=encode(dict(fit_ids=[11,23,37,53,71],fits={str(f):dict(
        model=dict(sha256="a"*64),hidden=dict(sha256="b"*64)) for f in cases}))
    (data/"ORIGINAL_PROTOCOL.json").write_bytes(original)
    manifest=encode(dict(files=[dict(path="ORIGINAL_PROTOCOL.json",**pin(original))]))
    (study/"INPUT_MEMBERS.json").write_bytes(manifest)
    protocol=dict(status="FROZEN_FOR_ONE_STUDY",fits=[37,53,71],member_layout=layouts,
        baseline_artifacts=bundles["baseline"],necessity_artifacts=bundles["necessity"],
        baseline_member_manifest=manifests["baseline"],necessity_member_manifest=manifests["necessity"],
        baseline_protocol_sha256=psha["baseline"],necessity_protocol_sha256=psha["necessity"],
        baseline_request_sha256=expected["request_sha256"],necessity_request_sha256=expected["request_sha256"],
        necessity_summary_sha256=pin(public)["sha256"],research_dependencies={"cell_authority":dict(
            path="authority.py",sha256=pin(auth_path.read_bytes())["sha256"])},
        mxcsr_sha256="manufactured",execution_profile={},transport={},input_members_sha256=pin(manifest)["sha256"])
    praw=encode(protocol);(study/"DRIVER_PROTOCOL.json").write_bytes(praw)
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    staging=encode(dict(origin=origin,work=dict(member_writes=178)))
    staging_path=root/"STAGING.json";staging_path.write_bytes(staging);events=[]
    def loaded(_original,_path,fit):events.append(fit);return cases[fit]
    modules=dict(cell_owned_prior=cell_owned_prior,cell_archive=cell_archive,
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=expected["boot_id_sha256"])),
        cell_io=NS(sync=cell_archive.sync),original_adapter=original_adapter,ray_saved=ray_saved,
        study_io=NS(gen_items=loaded),data_contract=NS(head=lambda base:base["head"]),
        value_graph=NS(WORK=dict(hidden_forward_calls=0,readout_forward_calls=0,
            own_graphs=0,own_optimal_DPs=0,complete_policy_DPs=0)))
    authority=NS(verify_origin=lambda x:None,process_cpu=lambda:.01,authenticate=lambda *a:locations,
        import_verified=lambda x:modules,numeric_profile=lambda *a:({},lambda:None),
        same_runtime=lambda a,b:a==b,verify_input_objects=lambda *a:[])
    config=dict(job_index=1,output=str(workroot/"attempt"),artifacts=str(workroot),pinned=str(root),
        data=str(data),objects=str(root),profile_receipt="manufactured",baseline=configs["baseline"],
        necessity_baseline=configs["necessity"],staging_receipt=dict(path=str(staging_path),**pin(staging)))
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        stack.enter_context(patch.object(driver,"ROOT",study))
        stack.enter_context(patch.object(driver.importlib.util,"spec_from_file_location",
            return_value=NS(loader=NS(exec_module=lambda module:None))))
        stack.enter_context(patch.object(driver.importlib.util,"module_from_spec",return_value=authority))
        stack.enter_context(patch.object(driver.resource,"getrlimit",return_value=(32<<20,32<<20)))
        for obj,name in ((driver.resource,"setrlimit"),(driver.signal,"signal"),(driver.signal,"setitimer")):
            stack.enter_context(patch.object(obj,name))
        error=None
        try:result=driver.execute(config,origin,pin(praw)["sha256"])
        except RuntimeError as exc:result=None;error=str(exc)
    return result,error,events,workroot


class OwnedRayControls(unittest.TestCase):
    def test_both_owned_jobs_real_saved_adapter_and_packaging(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,events,path=exercise(Path(tmp))
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertIsNone(error,receipt["error"]);self.assertEqual(events,[37,53,71])
            self.assertEqual(receipt["completion"],"NORMAL_COMPLETION")
            self.assertTrue(receipt["results"]["53"]["positive_control_passed"])
            self.assertTrue(all(v["work"]["ray"]["ray_audits_completed"]==1 for v in receipt["results"].values()))
            self.assertTrue(result["summary"]["qualified_before_summary_write"])
            self.assertEqual(result["diagnosis_budget"]["cpu_seconds"],120)
            with zipfile.ZipFile(path/"RESULTS.zip") as z:
                self.assertEqual(z.read("JOB_RECEIPT.json"),(path/"attempt/JOB_RECEIPT.json").read_bytes())

    def test_bad_necessity_owner_rejected_before_hidden_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,events,path=exercise(Path(tmp),True)
            self.assertIsNone(result);self.assertIsNotNone(error);self.assertEqual(events,[])
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertIn("not confirmed successful and reaped",receipt["error"])
            self.assertEqual(receipt["results"],{})

    def test_draft_refuses_before_research_import_or_inputs(self):
        raw=(Path(driver.__file__).parent/"DRIVER_PROTOCOL.json").read_bytes()
        with patch.object(driver.importlib.util,"spec_from_file_location",side_effect=AssertionError("import")):
            with self.assertRaisesRegex(ValueError,"remains DRAFT"):driver.execute({}, {}, pin(raw)["sha256"])


if __name__=="__main__":unittest.main()
