"""Single unchanged-F evaluator with explicit retained final-word materialization."""
import argparse
import contextlib
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from binding import load_bound
from child_words import materialize
from common import (HERE,contract,copy_exact,directory_identity,fsync_dir,gate_snapshot,
                    pin,read_json,require,save_json,save_raw,verify_inputs,
                    verify_source,verify_upstream)
from runtime_metadata import actual_profile

def alarm(signum, frame):
    raise TimeoutError("fixed worker phase deadline")

def prevalidate(inputs, artifacts):
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.examples.scan import INSTANCE_ID
    spec=importlib.util.spec_from_file_location("r21_fixed_reader",HERE/"read_final_words.py")
    reader=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    c=contract()
    chosen=reader.manifest(HERE/"selection_64.json",c["selection"]["sha256"])
    inst=load_instance(inputs/"downloads"/"hf/weights/instances"/INSTANCE_ID)
    base=inst.params
    child,receipt=materialize(base,chosen["base"],chosen["direct"],
                              inputs/"PUBLIC_CHILD_ORIGINAL.json")
    identities={chosen["base"],chosen["direct"]}
    labels={"original":chosen["base"],"direct":chosen["direct"]}
    for group, parts in chosen["groups"].items():
        for role,row in parts.items():
            target=row["params_sha256"]
            labels[group+"/"+role]=target
            if target in identities:
                continue
            with np.load(artifacts/(str(row["shard"])+".npz"),allow_pickle=False) as archive:
                params={k:archive[row["prefix"]+k] for k in base}
            require(params_sha256(params)==target,"selected original parameter canonical")
            require(all(np.isfinite(v).all() and v.shape==base[k].shape
                        for k,v in params.items()),"selected parameter shape/finite")
            identities.add(target)
    require(len(identities)==8 and len(labels)==10,"fixed eight models / ten labels")
    require(params_sha256(base)==chosen["base"] and params_sha256(child)==chosen["direct"],
            "prevalidation parent/child")
    return {"schema":"hepta.r21.final64.model_identity_prevalidation.v2",
            "identities":sorted(identities),"labels":labels,"materialization":receipt,
            "F_examples_materialized":False,"F_prediction_calls":0,
            "model_reconstruction_in_prevalidation_is_repeated_by_original_reader":True}

def claim_original_gate(b, binding_pin, started):
    c=contract()
    before=gate_snapshot()
    require(before==b["old_gate_state"],"old F gate state changed")
    old=Path(c["old_final_root"])
    if before["old_final_directory"] is None:
        old.mkdir(mode=0o700,exist_ok=False)
        fsync_dir(old.parent)
    else:
        require(directory_identity(old)==before["old_final_directory"],"old final directory identity")
    require(directory_identity(old.parent)==before["recovery_parent"],"old parent identity")
    gate={"schema":"hepta.r21.final64.shared_F_start_finalwords.v2",
          "original_formal_key":c["old_formal_key"],"amendment_key":c["new_key"],
          "execution_binding":binding_pin,"selection_sha256":c["selection"]["sha256"],
          "scope":"one frozen official-public F reader; prior public-input exposure retained",
          "original_delta_archive_recovered":False,"saved_child_final_words":257,
          "worker_pid":os.getpid(),"monotonic_seconds_from_worker_start":time.monotonic()-started,
          "no_automatic_retry":True}
    identity=save_json(Path(c["old_gate"]),gate)
    require(directory_identity(old.parent)==before["recovery_parent"],"parent changed after gate")
    return {"path":c["old_gate"],**identity,"parent":directory_identity(old),
            "shared_original_once_gate":True}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--binding",required=True);ap.add_argument("--binding-sha256",required=True)
    ap.add_argument("--owner-pid",required=True,type=int)
    args=ap.parse_args()
    libc=ctypes.CDLL(None,use_errno=True)
    require(libc.prctl(1,int(signal.SIGKILL),0,0,0)==0,"parent-death contract")
    require(os.getppid()==args.owner_pid,"owner disappeared before worker admission")
    start=time.monotonic();cpu=time.process_time()
    p,b,seal=load_bound(args.binding,args.binding_sha256)
    c=contract();lim=c["limits"]
    attempt=Path(c["task_root"])/"attempt_v1";out=attempt/"evidence"
    out.mkdir(mode=0o700,exist_ok=False);fsync_dir(attempt)
    progress={"schema":"hepta.r21.final64.worker_progress.v2","phase":"prevalidation",
              "F_gate_create_attempted":False,"F_reader_entered":False,"reader_returned":False,
              "published_program_replays":0,"new_training":0,"new_candidate_search":0}
    def checkpoint(name):
        save_json(out/name,{**progress,"wall_seconds":time.monotonic()-start,
                           "cpu_seconds":time.process_time()-cpu})
    checkpoint("WORKER_STARTED.json")
    signal.signal(signal.SIGALRM,alarm);signal.alarm(lim["prevalidate_seconds"])
    result_identity=None;gate=None
    try:
        require(gate_snapshot()==b["old_gate_state"],"original F already started/changed")
        require(actual_profile(p)==b["numeric_profile"],"new actual profile changed before F")
        require(verify_upstream(p["source_checkout"])==b["upstream"],"fixed upstream changed")
        rows=verify_inputs(p);require(rows==b["input_files"],"actual inputs changed")
        # Ignore unregistered old bytecode without writing to original source.
        sys.pycache_prefix=str(attempt/"unused_bytecode_cache")
        sys.dont_write_bytecode=True
        sys.path.insert(0,p["source_checkout"])
        inputs=attempt/"inputs";inputs.mkdir(mode=0o700)
        artifacts=inputs/"artifacts";artifacts.mkdir(mode=0o700)
        for row in rows:
            expected={k:row[k] for k in ("bytes","sha256")}
            role=row["role"]
            if role.startswith("public/"): target=inputs/"downloads"/role[len("public/"):]
            elif role.startswith("archive/"): target=artifacts/(role.split("/")[1]+".npz")
            elif role=="public_child_words": target=inputs/"PUBLIC_CHILD_ORIGINAL.json"
            else: raise RuntimeError("unregistered input role")
            copy_exact(row["path"],target,expected)
        identities=prevalidate(inputs,artifacts)
        save_json(out/"MODEL_IDENTITIES.json",identities)
        require(time.monotonic()-start<=lim["prevalidate_seconds"],"prevalidation observed late")
        progress["F_gate_create_attempted"]=True
        checkpoint("F_GATE_INTENT.json")
        gate=claim_original_gate(b,pin(args.binding),start)
        save_json(out/"SHARED_F_GATE_BINDING.json",gate)
        progress["phase"]="F_reader";progress["F_reader_entered"]=True
        checkpoint("F_READER_INTENT.json")
        reader_started=time.monotonic()
        signal.alarm(lim["reader_seconds"])
        argv=[str(HERE/"read_final_words.py"),str(HERE/"selection_64.json"),
              c["selection"]["sha256"],str(inputs),str(artifacts)]
        saved_argv=sys.argv
        stdout=out/"F_READER.stdout"
        try:
            sys.argv=argv
            with stdout.open("x",encoding="utf-8") as stream:
                with contextlib.redirect_stdout(stream):
                    runpy.run_path(argv[0],run_name="__main__")
                stream.flush();os.fsync(stream.fileno())
        finally:
            sys.argv=saved_argv
        reader_elapsed=time.monotonic()-reader_started
        require(reader_elapsed<=lim["reader_seconds"],"reader returned beyond observed deadline")
        progress["reader_returned"]=True;progress["phase"]="postvalidation"
        signal.alarm(lim["worker_finalize_seconds"])
        post_started=time.monotonic()
        raw=stdout.read_bytes();require(len(raw)<=4<<20,"reader output extent")
        result=json.loads(raw)
        require(result["selection_sha256"]==c["selection"]["sha256"] and
                result["F_evaluated"] is True and result["unique_models"]==8 and
                len(result["labels"])==10 and result["batch"]==64,"fixed F result contract")
        require(set(result["results"])==set(identities["identities"]) and
                result["labels"]==identities["labels"],"all frozen models evaluated")
        for item in result["results"].values():
            require(item["metrics"]["new"]["n"]==2568 and item["metrics"]["old"]["n"]==1000,
                    "original F partitions")
        result_identity=save_raw(out/"F_RESULT.json",raw)
        require(verify_inputs(p)==rows and verify_upstream(p["source_checkout"])==b["upstream"]
                and verify_source()==seal,"source/input final identities")
        require(actual_profile(p)==b["numeric_profile"],"post F actual profile differs")
        require(pin(c["old_gate"])=={k:gate[k] for k in ("bytes","sha256")},
                "shared once gate changed")
        acceptance=time.monotonic()
        require(acceptance-start<=lim["worker_seconds"] and
                acceptance-post_started<=lim["worker_finalize_seconds"],"postvalidation observed late")
        complete={"schema":"hepta.r21.final64.retained_words_complete.v2",
          "status":"COMPLETE_FROZEN_PUBLIC_FINAL64_READOUT","F_result":result_identity,
          "selection":c["selection"],"source_seal":seal,"execution_binding":pin(args.binding),
          "shared_F_gate":gate,"models":8,"labels":10,
          "source_derived_completed_partition_predict_calls":16,
          "source_derived_completed_row_model_evaluations":28544,
          "internal_forward_microsteps_independently_counted":False,
          "published_program_replays":0,"new_training":0,"new_selection":0,
          "original_delta_archive_recovered":False,"fresh_independent_holdout":False,
          "reader_wall_seconds":reader_elapsed,"scientific_acceptance_seconds":acceptance-start,
          "worker_CPU_seconds":time.process_time()-cpu,"maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          "artifact_finalization_may_follow_scientific_acceptance":True}
        signal.alarm(0)
        cp=save_json(out/"COMPLETE.json",complete)
        print(json.dumps({"status":complete["status"],"complete":cp,"F_result":result_identity},sort_keys=True))
        return 0
    except BaseException as error:
        signal.alarm(0)
        progress["phase"]="failed"
        failure={**progress,"status":"FAILED_OR_INCOMPLETE_NO_AUTOMATIC_RETRY",
                 "error_type":type(error).__name__,"error_message":str(error)[:4000],
                 "partial_F_result":result_identity,"shared_F_gate":gate,
                 "wall_seconds":time.monotonic()-start,"CPU_seconds":time.process_time()-cpu,
                 "F_internal_work_after_entry_not_instrumented":progress["F_reader_entered"],
                 "existing_partial_files_not_deleted":True,
                 "complete_retention_verified":False}
        save_json(out/"FAILURE.json",failure)
        print(json.dumps({"status":failure["status"],"phase":progress["phase"]},sort_keys=True))
        return 2
    finally:
        signal.alarm(0)

if __name__=="__main__":
    raise SystemExit(main())
