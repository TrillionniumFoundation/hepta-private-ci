"""One authorized two-owner F32 experiment; complete failures are never retried."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback
SOURCE=Path(__file__).resolve().parent
sys.path.insert(0,str(SOURCE))
from f32_files import write_bytes,write_json,file_manifest,verify_source,digest
from f32_contract import ROLE,PROFILE,COOPERATIVE_SECONDS,RAW_CAP

def main():
    started=time.monotonic();cpu_start=time.process_time()
    parser=argparse.ArgumentParser()
    for key in ("output","source-manifest","commit","publication","publication-sha256"):
        parser.add_argument("--"+key,required=True)
    args=parser.parse_args();root=Path(args.output)
    root.mkdir(parents=True,exist_ok=False)
    write_json(root/"INTENT.json",{"argv":sys.argv,"source":str(SOURCE),"role":ROLE,
        "source_manifest":args.source_manifest,"commit":args.commit,"retry_count":0})
    meter=store=None;complete=False;errors=[];before_env=None;lock=None
    def fail(stage,error):
        row={"stage":stage,"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        errors.append(row)
        try:write_json(root/("FAILURE_"+str(len(errors))+".json"),row)
        except BaseException as extra:
            errors.append({"stage":"failure_retention","type":type(extra).__name__,"message":str(extra)})
    try:
        if re.fullmatch("[0-9a-f]{40}",args.commit) is None:raise ValueError("Actual published commit")
        verify_source(SOURCE,args.source_manifest)
        pubpath=Path(args.publication)
        if digest(pubpath)!=args.publication_sha256:raise ValueError("Root publication bytes")
        publication=json.loads(pubpath.read_bytes())
        if (publication.get("schema")!="ndu.f32-text.publication.v1"
                or publication.get("commit")!=args.commit
                or publication.get("source_manifest_sha256")!=args.source_manifest
                or publication.get("source_full_readback_passed") is not True
                or publication.get("authorize_once")!=ROLE
                or publication.get("original_LP_normal_exit0_full_archive_verified") is not True):
            raise ValueError("Published source and original input success authorization")
        from f32_identity import preflight,limits,before,after
        lock,pre=preflight(SOURCE)
        write_json(root/"ENVIRONMENT.preflight.json",pre)
        actual_limits=limits()
        import numpy as np
        before_env=before(lock,np)
        write_json(root/"ENVIRONMENT.before.json",before_env)
        write_json(root/"ADMISSION.json",{"role":ROLE,"source_manifest":args.source_manifest,
            "commit":args.commit,"publication_sha256":args.publication_sha256,
            "limits":actual_limits,"original_input_auth":publication["original_LP_normal_exit0_full_archive_verified"],
            "new_400_encoder_LP":0,"new_bank_eval_targets":0,
            "two_actual_F32_text_heads_authorized":2})
        from n4_retention import Store
        from n4_meter import Meter
        from n4_return_pack import compact
        from f32_inference import Observe
        from f32_study import run
        from f32_success import verify
        remaining=COOPERATIVE_SECONDS-(time.monotonic()-started)
        if remaining<=0:raise TimeoutError("Cooperative entry budget exhausted")
        store=Store(root/"retained",seconds=remaining,raw_cap=RAW_CAP);meter=Meter(store)
        with Observe(meter):
            result=run(meter)
        # Complete mathematical/inference result retained before its completion assertions.
        meter.snapshot("f32_study_complete_return",result)
        gate=verify(meter,result)
        if time.monotonic()-started>COOPERATIVE_SECONDS:
            raise TimeoutError("Cooperative completion boundary after retained returns")
        forbidden=("qvi_batch","natural400_core","natural400_heads","natural400_input",
                   "natural400_bank","natural400_adjoint","scipy","torch")
        if any(name==prefix or name.startswith(prefix+".") for prefix in forbidden for name in sys.modules):
            raise AssertionError("Unrequested model/solver/bank import")
        write_bytes(root/"RESULT.json",compact({**result,"status":"PASSED","success_gate":gate}))
        complete=True
    except BaseException as error:
        fail("admission_or_study",error)
    if meter is not None:
        try:meter.finish()
        except BaseException as error:fail("meter_finish",error)
    if store is not None:
        try:store.close()
        except BaseException as error:fail("store_close",error)
        try:
            from n4_return_pack import scan_log,FILE
            idx=scan_log(store.root/FILE)
            row={"bytes":idx["bytes"],"sha256":digest(store.root/FILE),
                "frame_count":idx["frame_count"],"capture_count":len(idx["captures"]),
                "event_count":len(idx["events"]),"last_frame_sha256":idx["last_frame_sha256"],
                "content_records":len(idx["records"])}
            write_json(root/"FRAME_READBACK.json",row)
            if complete and (row["frame_count"],row["capture_count"],row["event_count"])!=(332,229,103):
                raise AssertionError("Fixed complete actual-call/snapshot frame matrix")
        except BaseException as error:fail("frame_readback",error)
    if before_env is not None:
        try:write_json(root/"ENVIRONMENT.after.json",after(lock,before_env))
        except BaseException as error:fail("environment_after",error)
    try:verify_source(SOURCE,args.source_manifest)
    except BaseException as error:fail("source_after",error)
    if meter is not None:
        try:write_json(root/"COUNTERS.json",meter.record())
        except BaseException as error:fail("counters",error)
    status=0 if complete and not errors else 1
    try:
        print(json.dumps({"schema":PROFILE+".child-terminal","status_before_final_metadata":status,
            "complete_measurement_return":complete,"errors":len(errors),"output":str(root)},sort_keys=True),flush=True)
    except BaseException as error:
        status=1;fail("stdout",error)
    try:
        write_json(root/"PROCESS.json",{"schema":PROFILE+".process","status":"PASSED" if status==0 else "FAILED",
            "exit_code":status,"complete_scientific_return":complete,"errors":errors,
            "entry_wall_seconds":time.monotonic()-started,"process_CPU_seconds":time.process_time()-cpu_start,
            "actual_exit_and_outer_archive_required":True,
            "negative_precision_outcomes_do_not_fabricate_success":True})
    except BaseException as error:
        status=1;fail("process",error)
    try:write_json(root/"FILE_MANIFEST.json",file_manifest(root,("FILE_MANIFEST.json",)))
    except BaseException as error:
        status=1;fail("file_manifest",error)
    return status

if __name__=="__main__":raise SystemExit(main())
