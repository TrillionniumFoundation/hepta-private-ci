"""Manufactured full owner/model/history packaging, never actual checkpoints."""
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
from test_cell_owned_prior import fixture as owner_fixture,ARTIFACTS
from test_upper_cohort import models,history
import upper_cohort as C
import run_upper_cohort as driver

encode=lambda value:C.canonical(value)+b"\n"
pin=driver.pin


def exercise(root,bad_owner=False,bad_bp_cost=False):
    study=root/"study";study.mkdir();data=root/"data";data.mkdir();workroot=root/"work";workroot.mkdir()
    auth_path=root/"authority.py";auth_path.write_text("# manufactured import boundary\n")
    raw_models,specs=models();hr,wr,hpins=history()
    launch_raw,final,_,summary,expected,previous=owner_fixture()
    profile={k:expected[k] for k in ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")}
    prior_protocol=encode(dict(execution_profile=profile));prior_sha=pin(prior_protocol)["sha256"]
    launch=json.loads(launch_raw);launch["study_protocol_sha256"]=prior_sha;launch_raw=encode(launch)
    final["launch_sha256"]=pin(launch_raw)["sha256"]
    parents={};cases=[];members={};original_fits={};input_rows=[]
    for fit in C.FITS:
        key=str(fit);s=specs[fit]
        candidate=dict(fixed_support_cell_qualified=True,original_generation_quality_gate=True,
            model_sha256=s["SEALED_DIRECT"]["sha256"],head_sha256=s["SEALED_DIRECT"]["head_sha256"])
        parents[key]=dict(phase_qualified=True,process=dict(complete_observed_phase_cpu_seconds=.1),
            raw_result=dict(status="FIXED_B_CELL_AND_UPPER_ATTAINED",candidate=candidate,
                phase_body_cpu_seconds=.08,phase_body_wall_seconds=.1))
        cases.append(dict(fit=fit,parent_head_sha256=s["KEEP"]["head_sha256"],
            direct_model_sha256=s["SEALED_DIRECT"]["sha256"],direct_head_sha256=s["SEALED_DIRECT"]["head_sha256"],
            bp_raw_model_sha256=s["SEALED_BP_RAW_DESCRIPTIVE"]["sha256"],
            bp_raw_head_sha256=s["SEALED_BP_RAW_DESCRIPTIVE"]["head_sha256"]))
        members[key+"/CANDIDATE.model.json.gz"]=raw_models[fit]["SEALED_DIRECT"]
        original_fits[key]=dict(model=dict(sha256=s["KEEP"]["sha256"]))
        name="parent_"+key+".gz";(data/name).write_bytes(raw_models[fit]["KEEP"])
        input_rows.append(dict(path=name,**pin(raw_models[fit]["KEEP"])))
    receipt=encode(dict(protocol_sha256=prior_sha,preflight_qualified=True,
        full_six_score_bit_parity_passes=160,fixed_b_exact_DPs_completed=160,parents=parents))
    previous["receipt_bytes"]=receipt
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w") as z:
        for name,value in dict(members,**{"JOB_RECEIPT.json":receipt,"ATTEMPT_LEDGER.json":previous["ledger_bytes"]}).items():
            z.writestr(name,value)
    zipped=buffer.getvalue()
    final["scientific_artifacts"]={name:pin(value) for name,value in zip(ARTIFACTS,
        (zipped,summary,receipt,previous["ledger_bytes"]))}
    if bad_owner:final["cleanup_certain"]=False
    blobs=dict(launch=launch_raw,status=encode(final),archive=zipped,summary=summary,
        receipt=receipt,ledger=previous["ledger_bytes"])
    baseline={};bp_models={}
    for key,value in blobs.items():
        path=root/("prior_"+key);path.write_bytes(value);baseline[key]=str(path)
    bp_parents={};public_parents={}
    for fit in (11,23,37,53,71):
        s=specs[fit if fit in C.FITS else 11]["SEALED_BP_RAW_DESCRIPTIVE"]
        candidate=dict(model_sha256=s["sha256"],head_sha256=s["head_sha256"])
        bp_parents[str(fit)]=dict(returncode=0,timeout=False,retries=0,admitted=False,routing="KEEP",
            child_process_cpu_seconds=.3,child_result=dict(status="PHASE_COMPLETED",phase_cpu_seconds=.2,raw_candidate=candidate))
        public_parents[str(fit)]=dict(raw_model_sha256=s["sha256"],raw_head_sha256=s["head_sha256"],
            phase_cpu_seconds=.2,process_cpu_seconds=.3)
    if bad_bp_cost:public_parents["11"]["phase_cpu_seconds"]+=.01
    bp=encode(dict(schema="hepta-renewal-confirmation-bp-generation-v1",execution_protocol_sha256="b"*64,
        frozen_budget_sha256="c"*64,parents=bp_parents))
    public=encode(dict(parents=public_parents,totals=dict(gradient_calls=645),whole_supervisor_child_usage=dict(user_cpu_seconds=6.)))
    original=encode(dict(fit_ids=[11,23,37,53,71],fits=original_fits,schedule_fields=["token"]))
    (data/"ORIGINAL_PROTOCOL.json").write_bytes(original)
    input_rows.append(dict(path="ORIGINAL_PROTOCOL.json",**pin(original)))
    manifest=encode(dict(files=input_rows));(study/"INPUT_MEMBERS.json").write_bytes(manifest)
    costpins=dict(q_original_receipt=pin(receipt),q_original_owner=pin(blobs["status"]),
        bp_original_result=pin(bp),bp_public_summary_sha256=pin(public)["sha256"])
    contract=encode(dict(original_protocol_sha256=pin(original)["sha256"],fits=[11,23],cases=cases,
        history_pins=hpins,construction_cost_sources=costpins))
    locations={}
    for key,value in (("_cohort_contract",contract),("_baseline_protocol",prior_protocol),("_bp_summary",public)):
        path=root/(key+".json");path.write_bytes(value);locations[key]=(path,pin(value)["sha256"])
    extras={}
    for key,value in (("bp_result",bp),("history",hr),("old_worlds",wr)):
        path=root/(key+".json");path.write_bytes(value);extras[key]=str(path)
    for fit in C.FITS:
        path=root/("bp_"+str(fit)+".gz");path.write_bytes(raw_models[fit][C.ARMS[2]]);bp_models[str(fit)]=str(path)
    protocol=dict(status="FROZEN_FOR_ONE_STUDY",baseline_artifacts={key:pin(value) for key,value in blobs.items()},
        baseline_protocol_sha256=prior_sha,baseline_request_sha256=expected["request_sha256"],
        cohort_contract_sha256=pin(contract)["sha256"],bp_protocol_sha256="b"*64,bp_budget_sha256="c"*64,
        research_dependencies={"cell_authority":dict(path="authority.py",sha256=pin(auth_path.read_bytes())["sha256"])},
        mxcsr_sha256="manufactured",execution_profile={},transport={},input_members_sha256=pin(manifest)["sha256"])
    praw=encode(protocol);(study/"DRIVER_PROTOCOL.json").write_bytes(praw)
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    staging=encode(dict(origin=origin,work=dict(member_writes=178)));stagepath=root/"STAGING.json";stagepath.write_bytes(staging)
    modules=dict(cell_owned_prior=cell_owned_prior,cell_archive=cell_archive,upper_cohort=C,
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=expected["boot_id_sha256"])),
        value_graph=NS(WORK=dict(hidden_forward_calls=0,readout_forward_calls=0,complete_policy_DPs=0)))
    authority=NS(verify_origin=lambda x:None,process_cpu=lambda:.01,authenticate=lambda *a:locations,
        import_verified=lambda x:modules,numeric_profile=lambda *a:({},lambda:None),
        same_runtime=lambda a,b:a==b,verify_input_objects=lambda *a:[])
    config=dict(job_index=1,output=str(workroot/"attempt"),artifacts=str(workroot),pinned=str(root),
        data=str(data),objects=str(root),profile_receipt="manufactured",baseline=baseline,bp_models=bp_models,
        staging_receipt=dict(path=str(stagepath),**pin(staging)),**extras)
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        stack.enter_context(patch.object(driver,"ROOT",study))
        stack.enter_context(patch.object(driver.importlib.util,"spec_from_file_location",return_value=NS(loader=NS(exec_module=lambda x:None))))
        stack.enter_context(patch.object(driver.importlib.util,"module_from_spec",return_value=authority))
        stack.enter_context(patch.object(driver.resource,"getrlimit",return_value=(32<<20,32<<20)))
        for obj,name in ((driver.resource,"setrlimit"),(driver.signal,"signal"),(driver.signal,"setitimer")):
            stack.enter_context(patch.object(obj,name))
        error=None
        try:result=driver.execute(config,origin,pin(praw)["sha256"])
        except RuntimeError as exc:result=None;error=str(exc)
    return result,error,workroot


class OwnedCohortControls(unittest.TestCase):
    def test_complete_models_history_raw_words_and_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path=exercise(Path(tmp));self.assertIsNone(error)
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertEqual(receipt["work"]["heads"]["gzip_model_decodes_completed"],6)
            self.assertEqual(receipt["result"]["pure_history"]["count"],4276)
            self.assertEqual(receipt["result"]["complete_heads"]["bytes"],9408)
            with zipfile.ZipFile(path/"RESULTS.zip") as z:
                for name in ("COHORT_SEAL.json","HISTORY_UNION.json","HEADS.f64","JOB_RECEIPT.json"):
                    self.assertEqual(z.read(name),(path/"attempt"/name).read_bytes())
            self.assertTrue(result["summary"]["qualified_before_summary_write"])
            self.assertEqual(receipt["entropy_draws"],0)

    def test_bad_prior_rejects_before_model_decoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path=exercise(Path(tmp),bad_owner=True);self.assertIsNone(result)
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertIn("not confirmed successful and reaped",receipt["error"])
            self.assertNotIn("heads",receipt["work"]);self.assertFalse((path/"attempt/COHORT_SEAL.json").exists())

    def test_original_bp_cost_cannot_be_replaced_with_favorable_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,path=exercise(Path(tmp),bad_bp_cost=True);self.assertIsNone(result)
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertIn("cost identity differs",receipt["error"]);self.assertNotIn("heads",receipt["work"])

    def test_draft_refuses_before_import_or_private_inputs(self):
        raw=(Path(driver.__file__).parent/"DRIVER_PROTOCOL.json").read_bytes()
        with patch.object(driver.importlib.util,"spec_from_file_location",side_effect=AssertionError("import")):
            with self.assertRaisesRegex(ValueError,"remains DRAFT"):driver.execute({}, {}, pin(raw)["sha256"])


if __name__=="__main__":unittest.main()
