"""Manufactured owner-entry wiring; source/profile/data staging are explicit fixtures.

Real original-artifact parsing, exact necessity, prior binding and packaging run.
This is not an original178-input or checkpoint qualification.
"""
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
import numpy as np
import cached_family
import cell_archive
import cell_owned_prior
from test_cell_owned_prior import fixture, pin, ARTIFACTS
from test_original_adapter import prepared, encoded, archive
import original_adapter
import run_necessary as driver


def exercise(root,bad_prior=False):
    study=root/"study";study.mkdir();data=root/"data";data.mkdir();workroot=root/"work";workroot.mkdir()
    authority_path=root/"authority.py";authority_path.write_text("# manufactured source boundary\n")
    launch_raw,final,_,summary,expected,previous=fixture()
    oldproto=dict(execution_profile={k:expected[k] for k in
        ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")})
    oldraw=encoded(oldproto);oldsha=pin(oldraw)["sha256"]
    baseline_path=root/"baseline.json";baseline_path.write_bytes(oldraw)
    launch=json.loads(launch_raw);launch["study_protocol_sha256"]=oldsha;launch_raw=encoded(launch)
    final["launch_sha256"]=pin(launch_raw)["sha256"]
    members,layouts,parents,expectations,cases={},{},{},{},{}
    reconstruction_sources=None
    for fit in (37,53,71):
        worlds,parent,names,original,expected_parent,receipt,sources=prepared()
        reconstruction_sources=sources
        mapping={k:str(fit)+"/"+Path(v).name for k,v in names.items()}
        rows={mapping[k]:original[name] for k,name in names.items()}
        system=json.loads(rows[mapping["system"]]);system.update(fit=fit,method_sha256=oldsha)
        rows[mapping["system"]]=encoded(system)
        layouts[str(fit)]={k:dict(path=name,**pin(rows[name])) for k,name in mapping.items()}
        members.update(rows);parents[str(fit)]=receipt;expectations[str(fit)]=expected_parent
        cases[fit]=(parent,worlds)
    previous["receipt_bytes"]=encoded(dict(preflight_qualified=True,
        full_six_score_bit_parity_passes=160,fixed_b_exact_DPs_completed=160,parents=parents))
    members["JOB_RECEIPT.json"]=previous["receipt_bytes"]
    members["ATTEMPT_LEDGER.json"]=previous["ledger_bytes"]
    zipped=archive(members)
    with zipfile.ZipFile(io.BytesIO(zipped)) as z:manifest_pin=pin(z.read("ARTIFACT_MEMBERS.json"))
    final["scientific_artifacts"]={k:pin(v) for k,v in zip(ARTIFACTS,
        (zipped,summary,previous["receipt_bytes"],previous["ledger_bytes"]))}
    if bad_prior:final["cleanup_certain"]=False
    rawprior=dict(launch=launch_raw,status=encoded(final),archive=zipped,summary=summary,
        receipt=previous["receipt_bytes"],ledger=previous["ledger_bytes"])
    prior_paths={}
    for name,raw in rawprior.items():
        p=root/("prior_"+name);p.write_bytes(raw);prior_paths[name]=str(p)
    original=dict(fit_ids=[11,23,37,53,71],fits={str(f):dict(
        model=dict(sha256="a"*64),hidden=dict(sha256="b"*64)) for f in (37,53,71)})
    input_rows=[]
    for name,value in (("ORIGINAL_PROTOCOL.json",original),("bank/RESULT.json",{})):
        path=data/name;path.parent.mkdir(parents=True,exist_ok=True)
        raw=encoded(value);path.write_bytes(raw);input_rows.append(dict(path=name,**pin(raw)))
    manifest=encoded(dict(files=input_rows));(study/"INPUT_MEMBERS.json").write_bytes(manifest)
    depnames=dict(audit="necessary_dual",minimum_hit="minimum_hit",support="optimal_support",
        policy_cell="policy_cell",exact_graph="exact_dag_certificate",dual="safe_q")
    deps={depnames[k]:dict(sha256=v) for k,v in reconstruction_sources.items()}
    deps["cell_authority"]=dict(path="authority.py",sha256=pin(authority_path.read_bytes())["sha256"])
    protocol=dict(status="FROZEN_FOR_ONE_STUDY",baseline_artifacts={k:pin(v) for k,v in rawprior.items()},
        member_layout=layouts,original_member_manifest=manifest_pin,expected_parents=expectations,
        research_dependencies=deps,fits=[37,53,71],mxcsr_sha256="fixture",execution_profile={},
        baseline_protocol_sha256=oldsha,baseline_request_sha256=expected["request_sha256"],
        transport={},input_members_sha256=pin(manifest)["sha256"],
        score_archives={str(f):dict(path=str(f)+"/UNREAD.npz",sha256="0"*64,bytes=0) for f in cases},
        target_archive_sha256={str(f):"0"*64 for f in cases})
    praw=encoded(protocol);(study/"DRIVER_PROTOCOL.json").write_bytes(praw)
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    staging=encoded(dict(origin=origin,work=dict(member_writes=178)))
    staging_path=root/"STAGING.json";staging_path.write_bytes(staging);events=[]
    def loaded(fit,*args):events.append(fit);return cases[fit]
    modules=dict(cell_owned_prior=cell_owned_prior,cell_archive=cell_archive,
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=expected["boot_id_sha256"])),
        cell_io=NS(sync=cell_archive.sync),original_adapter=original_adapter,cached_family=NS(load_family=loaded),
        value_graph=NS(WORK=dict(hidden_forward_calls=0,readout_forward_calls=0,
            own_graphs=0,own_optimal_DPs=0,complete_policy_DPs=0)))
    authority=NS(verify_origin=lambda x:None,process_cpu=lambda:.01,
        authenticate=lambda *a:dict(_baseline_protocol=(baseline_path,oldsha)),import_verified=lambda x:modules,
        numeric_profile=lambda *a:({},lambda:None),same_runtime=lambda a,b:a==b,
        verify_input_objects=lambda *a:[],inside=lambda base,rel:Path(base)/rel)
    config=dict(job_index=1,output=str(workroot/"attempt"),artifacts=str(workroot),pinned=str(root),
        data=str(data),objects=str(root),profile_receipt="manufactured",baseline=prior_paths,
        staging_receipt=dict(path=str(staging_path),**pin(staging)),score_root=str(root))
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


class OwnedNecessaryTests(unittest.TestCase):
    def test_complete_real_artifact_prior_filter_and_packaging_chain(self):
        with tempfile.TemporaryDirectory() as root:
            result,error,events,path=exercise(Path(root))
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertIsNone(error,receipt["error"]);self.assertEqual(events,[37,53,71])
            self.assertEqual(receipt["completion"],"NORMAL_COMPLETION")
            self.assertTrue(receipt["results"]["53"]["positive_control_passed"])
            self.assertTrue(all(v["original_full_fraction_identity_verified"] for v in receipt["results"].values()))
            self.assertEqual(receipt["original_work"]["readout_forward_calls"],0)
            self.assertTrue(result["summary"]["qualified_before_summary_write"])
            self.assertIn("post_summary_fsync_cost",result)
            with zipfile.ZipFile(path/"RESULTS.zip") as z:
                self.assertEqual(z.read("JOB_RECEIPT.json"),(path/"attempt/JOB_RECEIPT.json").read_bytes())

    def test_bad_prior_refuses_before_any_cached_family_or_filter(self):
        with tempfile.TemporaryDirectory() as root:
            result,error,events,path=exercise(Path(root),True)
            self.assertIsNone(result);self.assertIsNotNone(error);self.assertEqual(events,[])
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertIn("not confirmed successful and reaped",receipt["error"])
            self.assertEqual(receipt["results"],{})


    def test_all32_cached_score_and_target_arrays_are_bound_without_forward(self):
        with tempfile.TemporaryDirectory() as folder:
            data=Path(folder);(data/"envelope/37").mkdir(parents=True)
            worlds,parent,*_=prepared();world=worlds[0];n=len(world["hidden"])
            items=[];graphs=[];records=[];scores={};targets={}
            for i in range(32):
                gsha=pin(str(i).encode())["sha256"]
                h=np.asarray(world["hidden"],dtype="<f8")
                score=np.zeros((n,6),dtype="<f8");score[:,4]=-.25;score[:,5]=.25
                items.append(dict(world_index=i,H=h,graph=world["graph"],graph_pin=dict(sha256=gsha)))
                graphs.append(dict(world_index=i,graph=dict(sha256=gsha)))
                records.append(dict(world_index=i,graph_sha256=gsha,
                    scores_sha256=dict(original_belief=pin(score.tobytes())["sha256"])))
                scores[str(i)+"/original_belief"]=score
                for key in ("terminal_winners","fixed_b_actions","all_actions"):
                    targets[str(i)+"/"+key]=np.asarray(world["target"],dtype="int8")
            scorepath=data/"scores.npz";np.savez_compressed(scorepath,**scores)
            targetpath=data/"envelope/37/ENVELOPE_ACTIONS.npz";np.savez_compressed(targetpath,**targets)
            original=dict(fits={"37":dict(graphs=graphs)})
            bank=dict(parents={"37":dict(status="BANK83_GENERATION_DIAGNOSTIC_COMPLETE",source_reconstruction=records)})
            modules=dict(study_io=NS(gen_items=lambda *a:({},items)),data_contract=NS(head=lambda _:parent))
            work={}
            got,family=cached_family.load_family(37,data,scorepath,pin(scorepath.read_bytes()),
                pin(targetpath.read_bytes())["sha256"],original,bank,modules,work,lambda:None)
            self.assertEqual(len(family),32);self.assertEqual(got.tobytes(),parent.tobytes())
            self.assertEqual(work["cached_six_score_arrays_verified"],32)
            scores["0/original_belief"][0,5]=.5;np.savez_compressed(scorepath,**scores)
            with self.assertRaisesRegex(ValueError,"six-score"):
                cached_family.load_family(37,data,scorepath,pin(scorepath.read_bytes()),
                    pin(targetpath.read_bytes())["sha256"],original,bank,modules,{},lambda:None)

    def test_draft_cannot_import_or_consume_configuration(self):
        raw=(Path(driver.__file__).parent/"DRIVER_PROTOCOL.json").read_bytes()
        with patch.object(driver.importlib.util,"spec_from_file_location",
                side_effect=AssertionError("import before freeze")):
            with self.assertRaisesRegex(ValueError,"remains DRAFT"):
                driver.execute({}, {}, pin(raw)["sha256"])


if __name__=="__main__":unittest.main()
