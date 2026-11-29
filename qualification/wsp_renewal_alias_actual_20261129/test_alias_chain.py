"""Manufactured entry wiring: real prior, cached arrays, census and artifact helpers.

Source assembly, current numerical profile and original gen_items are replaced by
explicit fixtures. This is not an original178-input or checkpoint qualification.
"""
from contextlib import ExitStack
import hashlib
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
import alias_scan
import cell_archive
import cell_owned_prior
from test_cell_owned_prior import fixture, pin, ARTIFACTS
import run_alias as driver


def encode(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def exercise(root, bad_prior=False):
    study=root/"study";study.mkdir()
    data=root/"data";data.mkdir()
    score_root=root/"scores";score_root.mkdir()
    workroot=root/"work";workroot.mkdir()
    authority_path=root/"authority.py";authority_path.write_text("# manufactured assembly boundary\n")
    launch_raw,final,_,summary,expected,previous=fixture()
    original_protocol=dict(execution_profile={name:expected[name] for name in
        ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")})
    original_protocol_raw=encode(original_protocol)
    launch=json.loads(launch_raw)
    launch["study_protocol_sha256"]=pin(original_protocol_raw)["sha256"]
    launch_raw=encode(launch);final["launch_sha256"]=pin(launch_raw)["sha256"]
    previous["receipt_bytes"]=encode(dict(preflight_qualified=True,
        full_six_score_bit_parity_passes=160,fixed_b_exact_DPs_completed=160))
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w") as archive:
        archive.writestr("JOB_RECEIPT.json",previous["receipt_bytes"])
        archive.writestr("ATTEMPT_LEDGER.json",previous["ledger_bytes"])
    zipped=buffer.getvalue()
    final["scientific_artifacts"]={name:pin(raw) for name,raw in zip(ARTIFACTS,
        (zipped,summary,previous["receipt_bytes"],previous["ledger_bytes"]))}
    if bad_prior:final["cleanup_certain"]=False
    prior_raw=dict(launch=launch_raw,status=encode(final),archive=zipped,summary=summary,
        receipt=previous["receipt_bytes"],ledger=previous["ledger_bytes"])
    prior_paths={}
    for name,raw in prior_raw.items():
        path=root/("prior_"+name);path.write_bytes(raw);prior_paths[name]=str(path)
    baseline_path=root/"original_protocol.json";baseline_path.write_bytes(original_protocol_raw)
    fits=[11,23,37,53,71];bank=dict(parents={});original=dict(fit_ids=fits,fits={})
    items_by_fit={};score_pins={}
    for fit in fits:
        items=[];mapping=[];arrays={}
        for index in range(32):
            h=np.zeros((1,49),dtype="<f8");h[0,0]=(index+1)/32;h[0,-1]=1.
            graph=dict(states=[{}],masks=[[True,False,False,False,True,True]])
            gsha=hashlib.sha256(str((fit,index)).encode()).hexdigest()
            scores=np.array([[0.,0.,0.,0.,-.25,.25]],dtype="<f8")
            arrays[str(index)+"/original_belief"]=scores
            items.append(dict(world_index=index,H=h,graph=graph,graph_pin=dict(sha256=gsha)))
            mapping.append(dict(world_index=index,graph_sha256=gsha,
                scores_sha256=dict(original_belief=pin(scores.tobytes())["sha256"])))
        directory=score_root/str(fit);directory.mkdir()
        path=directory/"SEALED_SCORES.npz";np.savez_compressed(path,**arrays)
        score_pins[str(fit)]=dict(path=str(fit)+"/SEALED_SCORES.npz",
            sha256=pin(path.read_bytes())["sha256"])
        bank["parents"][str(fit)]=dict(status="BANK83_GENERATION_DIAGNOSTIC_COMPLETE",
            source_reconstruction=mapping)
        original["fits"][str(fit)]=dict(model=dict(sha256="a"*64),hidden=dict(sha256="b"*64))
        items_by_fit[fit]=items
    members=[]
    for name,value in (("ORIGINAL_PROTOCOL.json",original),("bank/RESULT.json",bank)):
        path=data/name;path.parent.mkdir(parents=True,exist_ok=True)
        raw=encode(value);path.write_bytes(raw);members.append(dict(path=name,**pin(raw)))
    manifest=encode(dict(files=members));(study/"INPUT_MEMBERS.json").write_bytes(manifest)
    protocol=dict(status="FROZEN_FOR_ONE_STUDY",baseline_artifacts={k:pin(v) for k,v in prior_raw.items()},
        research_dependencies=dict(cell_authority=dict(path="authority.py",
            sha256=pin(authority_path.read_bytes())["sha256"])),fits=fits,mxcsr_sha256="fixture",
        execution_profile={},baseline_protocol_sha256=pin(original_protocol_raw)["sha256"],
        baseline_request_sha256=expected["request_sha256"],transport={},
        input_members_sha256=pin(manifest)["sha256"],score_archives=score_pins)
    encoded=encode(protocol);(study/"DRIVER_PROTOCOL.json").write_bytes(encoded)
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    staging=encode(dict(origin=origin,work=dict(member_writes=178)))
    staging_path=root/"STAGING.json";staging_path.write_bytes(staging)
    events=[]
    def gen_items(_p,_inputs,fit):
        events.append(("gen",fit));return {},items_by_fit[fit]
    modules=dict(cell_owned_prior=cell_owned_prior,cell_archive=cell_archive,
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=expected["boot_id_sha256"])),
        cell_io=NS(sync=cell_archive.sync),study_io=NS(gen_items=gen_items),alias_scan=alias_scan,
        value_graph=NS(WORK=dict(hidden_forward_calls=0,readout_forward_calls=0,
            own_graphs=0,own_optimal_DPs=0,complete_policy_DPs=0)))
    authority=NS(verify_origin=lambda x:None,process_cpu=lambda:.01,
        authenticate=lambda *a:dict(_baseline_protocol=(baseline_path,protocol["baseline_protocol_sha256"])),
        import_verified=lambda x:modules,numeric_profile=lambda *a:({},lambda:None),
        same_runtime=lambda a,b:a==b,verify_input_objects=lambda *a:[],
        inside=lambda base,relative:Path(base)/relative)
    real_scores=alias_scan.original_scores
    def counted_scores(*args):
        events.append(("scores",Path(args[0]).parent.name));return real_scores(*args)
    config=dict(job_index=1,output=str(workroot/"attempt"),artifacts=str(workroot),pinned=str(root),
        data=str(data),objects=str(root),profile_receipt="manufactured-profile",
        baseline=prior_paths,staging_receipt=dict(path=str(staging_path),**pin(staging)),score_root=str(score_root))
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        stack.enter_context(patch.object(driver,"ROOT",study))
        stack.enter_context(patch.object(driver.importlib.util,"spec_from_file_location",
            return_value=NS(loader=NS(exec_module=lambda module:None))))
        stack.enter_context(patch.object(driver.importlib.util,"module_from_spec",return_value=authority))
        stack.enter_context(patch.object(driver.resource,"getrlimit",return_value=(32<<20,32<<20)))
        stack.enter_context(patch.object(driver.resource,"setrlimit"))
        stack.enter_context(patch.object(driver.signal,"signal"))
        stack.enter_context(patch.object(driver.signal,"setitimer"))
        stack.enter_context(patch.object(alias_scan,"original_scores",side_effect=counted_scores))
        error=None
        try:result=driver.execute(config,origin,pin(encoded)["sha256"])
        except RuntimeError as exc:result=None;error=str(exc)
    return result,error,events,workroot


class ChainTests(unittest.TestCase):
    def test_success_uses_real_prior_scores_census_and_archive(self):
        with tempfile.TemporaryDirectory() as root:
            result,error,events,path=exercise(Path(root))
            self.assertIsNone(error,json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())["error"])
            self.assertTrue(result["summary"]["qualified_before_summary_write"])
            self.assertEqual([name for name,_ in events],["gen","scores"]*5)
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertEqual(receipt["completion"],"NORMAL_COMPLETION")
            self.assertEqual(sum(v["original_score_arrays_verified"] for k,v in receipt["work"].items() if k.isdigit()),160)
            self.assertTrue(all(v["status"]=="NO_ALIAS_CANDIDATE" for v in receipt["results"].values()))
            self.assertEqual(receipt["original_work"]["readout_forward_calls"],0)
            with zipfile.ZipFile(path/"RESULTS.zip") as archive:
                self.assertEqual(archive.read("JOB_RECEIPT.json"),(path/"attempt/JOB_RECEIPT.json").read_bytes())

    def test_bad_original_cleanup_refuses_before_any_cached_score_or_gen_reader(self):
        with tempfile.TemporaryDirectory() as root:
            result,error,events,path=exercise(Path(root),bad_prior=True)
            self.assertIsNone(result);self.assertIsNotNone(error);self.assertEqual(events,[])
            receipt=json.loads((path/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertIn("not confirmed successful and reaped",receipt["error"])
            self.assertEqual(receipt["results"],{})
            self.assertFalse(json.loads((path/"SUMMARY.json").read_bytes())["qualified_before_summary_write"])


if __name__=="__main__":unittest.main()
