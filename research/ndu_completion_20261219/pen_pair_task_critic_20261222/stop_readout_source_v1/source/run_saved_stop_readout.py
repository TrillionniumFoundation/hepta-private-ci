"""One fixed saved-state stop-readout H; original byte reader/writer and NumPy Epoch.
Twelve synthetic cases, three stop-head fits and one risk-critic fit; no PEN forward,
child Owner, exp, log, archive extraction, old qualification replay or automatic retry.
"""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
SOURCE = ROOT / "stop_readout_source_v1"
OUTPUT = ROOT / "stop_readout_run_v1"
AUTHORITY = ROOT / "AUTH_stop_readout_v1.json"
START = time.monotonic()
LIMITS = dict(H_seconds=600, work_seconds=480, final_seconds=540,
              memory_bytes=536870912, cpu_percent=100)
BYTE_PIN = dict(bytes=9535, sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
SOURCE_NAMES = {
    "bootstrap.py", "byte_inputs.py", "recovered_runtime.py", "pen_numpy_epoch.py",
    "pen_pair_data.py", "pen_pair_transport.py", "pen_pair_critic.py", "pen_pair_verify.py",
    "pen_constrained_backoff.py", "pen_backoff_saved_inputs.py", "pen_backoff_saved.py",
    "pen_stop_readout.py", "pen_stop_readout_saved.py", "readout_cases.py",
    "run_saved_stop_readout.py", "PREREGISTRATION.json", "INPUTS.json",
    "RECONCILIATION_ACCEPTED.json", "RUNTIME_BINDING.json", "EXECUTION_PLAN.json"}
OUTPUT_CAPS = {"QUALIFICATION.json":65536, "FAMILY.json":16384,
    "HEADS.bin":14168, "RISK.bin":17104, "FIT.json":1048576,
    "CALIBRATION.json":1048576, "SELECTION.json":16384, "TEST.json":2*1048576,
    "RESULT.json":6*1048576, "MANIFEST.json":65536}
READ_BYTES, READ_CALLS, READ_OPENS = 128*1048576, 4096, 192
WRITE_BYTES, WRITE_CALLS = 16*1048576, 16
BOOT = dict(reads=0, requested_bytes=0, returned_bytes=0)
LAST = {}

def need(ok, why):
    if not ok: raise ValueError(why)

def pin(raw):
    return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())

def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,
            s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def snapshot(value):
    return json.loads(json.dumps(value,sort_keys=True,allow_nan=False))

def loads(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"unique_entry_JSON_keys")
            out[key]=value
        return out
    def bad(_): raise ValueError("finite_entry_JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def boot(path, cap):
    need(time.monotonic()<START+30,"bootstrap_deadline")
    before=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(before.st_mode)
         and before.st_nlink==1 and 0<before.st_size<=cap and BOOT["reads"]<3,
         "three_fixed_small_bootstrap_reads")
    BOOT["reads"]+=1;BOOT["requested_bytes"]+=before.st_size+1
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before),"bootstrap_open_identity")
        raw=stream.read(before.st_size+1);BOOT["returned_bytes"]+=len(raw)
        need(len(raw)==before.st_size and stamp(os.fstat(stream.fileno()))==
             stamp(before)==stamp(path.lstat()),"whole_stable_bootstrap")
    return raw

def main():
    global LAST
    need(len(sys.argv)==5 and sys.argv[1]=="--source-freeze-sha256"
         and sys.argv[3]=="--authority-sha256","fixed_stop_readout_arguments")
    work,final=START+LIMITS["work_seconds"],START+LIMITS["final_seconds"]
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
         and Path(__file__).resolve()==SOURCE/"run_saved_stop_readout.py"
         and ROOT.resolve(strict=True)==ROOT and SOURCE.resolve(strict=True)==SOURCE
         and not os.path.lexists(OUTPUT) and sys.pycache_prefix==str(OUTPUT/"pycache"),
         "fixed_isolated_new_source_and_output")
    os.umask(0o077)
    freeze_raw,auth_raw=boot(SOURCE/"SOURCE_FREEZE.json",65536),boot(AUTHORITY,65536)
    need(pin(freeze_raw)["sha256"]==sys.argv[2] and pin(auth_raw)["sha256"]==sys.argv[4],
         "Root_exact_freeze_and_AUTH_bytes")
    freeze,auth=loads(freeze_raw),loads(auth_raw)
    need(type(freeze) is dict and set(freeze)=={"schema","source_root","files"}
         and freeze["schema"]=="hepta.pen-pair.stop-readout-execution-freeze.v1"
         and freeze["source_root"]==str(SOURCE) and set(freeze["files"])==SOURCE_NAMES
         and {p.name for p in SOURCE.iterdir()}==SOURCE_NAMES|{"SOURCE_FREEZE.json"},
         "entire_fixed_flat_source_set")
    need(set(auth)=={"schema","approved","source_publication","source_freeze","source_root",
                    "output_root","limits","runtime","reconciliation","input_spec"}
         and auth["schema"]=="hepta.pen-pair.stop-readout-authority.v1"
         and auth["approved"] is True and auth["source_freeze"]==pin(freeze_raw)
         and auth["source_root"]==str(SOURCE) and auth["output_root"]==str(OUTPUT)
         and auth["limits"]==LIMITS and type(auth["source_publication"]) is str
         and len(auth["source_publication"])==40
         and set(auth["source_publication"])<=set("0123456789abcdef"),
         "Root_reviewed_single_fixed_readout_authority")
    need(freeze["files"]["byte_inputs.py"]==BYTE_PIN
         and pin(boot(SOURCE/"byte_inputs.py",65536))==BYTE_PIN,"original_byte_reader_bootstrap")
    sys.path.insert(0,str(SOURCE))
    bio=importlib.import_module("byte_inputs")
    need(Path(bio.__file__).resolve()==SOURCE/"byte_inputs.py","frozen_reader_origin")
    bio.READ_CAP,bio.READ_CALL_CAP,bio.WRITE_CAP=READ_BYTES,READ_CALLS,WRITE_BYTES
    record=dict(schema="hepta.pen-pair.stop-readout-execution-result.v1",execution_passed=False,
        first_error=None,cleanup_errors=[],qualification={},consumer_work={},consumer=None,
        entry=dict(source_freeze=pin(freeze_raw),authority=pin(auth_raw),
            source_publication=auth["source_publication"],bootstrap_IO=BOOT),
        sources_before={},sources_after={},runtime_inputs_before=[],runtime_inputs_after=[],
        saved_inputs_before=[],saved_inputs_after=[],numerical_epoch=None,
        reads=dict(attempts=[],reserved_bytes=0),outputs=dict(attempts=[],reserved_bytes=0),
        original_H_exit_code=1,original_quality_passed=False,whole_original_experiment_accepted=False,
        new_model_calls=0,new_Owner_calls=0,new_fit_calls=0,new_exp_calls=0,new_log_calls=0,
        new_native_candidate_executed=None,complete_physical_cost_passed=None,
        independent_generalization_passed=None,automatic_replay_allowed=False)
    LAST=record
    source_raw,visited,runtime_inputs={ },[],[]
    runtime=np=canon=None
    consumer_work={}
    output_identity=None
    phase="source"
    def checkpoint(): bio.check_time(work)
    def error(exc,where,cleanup=False):
        row=dict(stage=where,type=type(exc).__name__,message=str(exc)[:2000])
        if cleanup: record["cleanup_errors"].append(row)
        elif record["first_error"] is None: record["first_error"]=row
    def read(path,expected,cap,deadline,keep=True,purpose="entry"):
        need(type(expected) is dict and set(expected)=={"bytes","sha256"}
             and type(expected["bytes"]) is int and 0<=expected["bytes"]<=cap
             and type(expected["sha256"]) is str and len(expected["sha256"])==64
             and set(expected["sha256"])<=set("0123456789abcdef"),"bounded_whole_pin")
        book=record["reads"]
        need(len(book["attempts"])<READ_OPENS and
             book["reserved_bytes"]+expected["bytes"]+1<=READ_BYTES,"entry_reserved_read_account")
        row=dict(path=str(path),expected=dict(expected),purpose=purpose,complete=False)
        book["attempts"].append(row);book["reserved_bytes"]+=expected["bytes"]+1
        actual,raw,meta=bio.read_file(path,deadline,expected["bytes"],keep=keep)
        need(actual==expected,"whole_fixed_entry_pin:"+str(path))
        observation=dict(path=str(path),pin=actual,metadata=meta)
        row.update(complete=True,observation=observation)
        return raw,observation
    def save(name,raw,deadline):
        need(name in OUTPUT_CAPS and type(raw) is bytes and len(raw)<=OUTPUT_CAPS[name]
             and OUTPUT.resolve(strict=True)==OUTPUT,"fixed_output_bytes")
        st=OUTPUT.lstat()
        need(stat.S_ISDIR(st.st_mode) and stamp(st)[:5]==output_identity,
             "same_owned_output_directory")
        book=record["outputs"]
        need(len(book["attempts"])<10 and not any(x["name"]==name for x in book["attempts"])
             and book["reserved_bytes"]+len(raw)<=WRITE_BYTES
             and bio.IO["write_calls"]<WRITE_CALLS,"fixed_create_only_output_account")
        bio.check_time(deadline)
        row=dict(name=name,pin=pin(raw),complete=False,metadata=None)
        book["attempts"].append(row);book["reserved_bytes"]+=len(raw)
        bio.write_new(OUTPUT/name,raw)
        again,observed=read(OUTPUT/name,row["pin"],OUTPUT_CAPS[name],deadline,
                            purpose="complete_output_readback")
        need(again==raw,"durable_full_output_readback")
        row.update(complete=True,metadata=observed["metadata"])
        return dict(row["pin"])
    try:
        for name in sorted(SOURCE_NAMES):
            raw,obs=read(SOURCE/name,freeze["files"][name],1048576,work,purpose="source_before")
            source_raw[name]=raw;record["sources_before"][str(SOURCE/name)]=obs
        for path,raw in ((SOURCE/"SOURCE_FREEZE.json",freeze_raw),(AUTHORITY,auth_raw)):
            same,obs=read(path,pin(raw),65536,work,purpose="source_AUTH_before")
            need(same==raw,"bootstrap_to_original_reader_join")
            record["sources_before"][str(path)]=obs
        plan=loads(source_raw["EXECUTION_PLAN.json"])
        inputs=loads(source_raw["INPUTS.json"])
        accepted=loads(source_raw["RECONCILIATION_ACCEPTED.json"])
        binding=loads(source_raw["RUNTIME_BINDING.json"])
        need(plan["schema"]=="hepta.pen-pair.stop-readout-execution-plan.v1"
             and plan["source_root"]==str(SOURCE) and plan["output_root"]==str(OUTPUT)
             and plan["limits"]==LIMITS and set(plan["source_names"])==SOURCE_NAMES
             and plan["code_bindings"]=={n:freeze["files"][n] for n in SOURCE_NAMES if n.endswith(".py")}
             and auth["input_spec"]==pin(source_raw["INPUTS.json"])
             and auth["runtime"]==binding and auth["reconciliation"]==accepted,
             "whole_fixed_plan_actual_input_and_prerequisite_join")
        need(binding["profile"]["path"]==str(ROOT/"numpy_epoch_v1/RUNTIME_PROFILE.json")
             and binding["publication"]=="0ca19d5f6ed08754322c48ac5f20bd1373b439ba",
             "same_accepted_NumPy_profile_source")
        # Output exists early enough to retain preflight/case failures, never reused.
        OUTPUT.mkdir(mode=0o700);output_identity=stamp(OUTPUT.lstat())[:5]
        fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        primary=None
        try:
            os.fsync(fd)
        except BaseException as exc:
            primary=exc
        try:
            os.close(fd)
        except BaseException as exc:
            error(exc,"new_output_parent_close",True)
            if primary is None: primary=exc
        if primary is not None: raise primary
        phase="numeric_preflight"
        raw,obs=read(Path(binding["profile"]["path"]),binding["profile"]["pin"],262144,work,
                     purpose="runtime_profile_before")
        runtime_inputs.append(obs);record["runtime_inputs_before"]=runtime_inputs
        profile=loads(raw)
        from pen_numpy_epoch import NumpyEpoch, THREAD_ENV
        need(not any(n=="numpy" or n.startswith("numpy.") or n=="torch" or n.startswith("torch.")
                     for n in sys.modules)
             and all(os.environ.get(k)==v for k,v in THREAD_ENV.items()),
             "numeric_environment_before_import")
        runtime=NumpyEpoch(SOURCE,OUTPUT,profile,work,final)
        record["numerical_epoch"]=runtime.obs
        runtime.preflight()
        sys.path[:]=[str(SOURCE),profile["site_packages"]]+profile["boot_paths"]
        import numpy as np
        import numpy.linalg
        import encodings.cp437
        import ast
        import linecache
        import textwrap
        import tokenize
        import traceback
        import unittest
        import readout_cases
        import pen_stop_readout as readout_core
        import pen_stop_readout_saved as consumer
        from pen_constrained_backoff import canonical as canon
        for name in plan["loaded_local_modules"]:
            need(Path(sys.modules[name].__file__).resolve()==SOURCE/(name+".py"),
                 "frozen_actual_module_path:"+name)
        from pen_backoff_saved_inputs import ROOTS, CAPS
        need(pin(source_raw["PREREGISTRATION.json"])==plan["preregistration"] and
             plan["preregistration"]["sha256"]==readout_core.CONTRACT_SHA and
             all(OUTPUT_CAPS[n]==cap for n,cap in consumer.OUTPUT_CAPS.items()),
             "frozen_readout_family_and_output_contract")
        need(inputs["roots"]==ROOTS and set(inputs["pins"])==set(CAPS)
             and inputs["caps"]==CAPS and inputs["reconciliation_accepted"]==accepted,
             "original_37_pin_reader_path_projection")
        runtime.settings("before",np)
        runtime.snapshot("before")
        phase="twelve_new_readout_cases"
        readout_cases.run_cases(checkpoint,record["qualification"])
        save("QUALIFICATION.json",canon(record["qualification"]),work)
        need(record["qualification"]["passed"] is True,"all_twelve_new_readout_cases_pass")
        def read_saved(name,expected,cap):
            part,member=name.split("/",1)
            need(name in CAPS and expected==inputs["pins"][name] and cap==CAPS[name],
                 "only_fixed_logical_input_callback")
            raw,observed=read(Path(ROOTS[part])/member,expected,cap,work,purpose="saved_input_before")
            visited.append(dict(name=name,**observed))
            record["saved_inputs_before"]=visited
            return raw,observed
        phase="saved_stop_readout_once"
        def write_candidate(name,raw,cap):
            need(name in consumer.OUTPUT_CAPS and cap==consumer.OUTPUT_CAPS[name],
                 "only_fixed_readout_output_callback")
            return save(name,raw,work)
        consumer.run_saved_stop_readout(read_saved,write_candidate,
            input_pins=inputs["pins"],accepted_reconciliation=accepted,
            checkpoint=checkpoint,work=consumer_work)
        need(consumer_work["completed"] is True,"saved_consumer_returned_complete")
    except BaseException as exc:
        error(exc,phase)
    # Only completed reads are rechecked. No unvisited test shard is opened.
    for item in visited:
        try:
            _,obs=read(Path(item["path"]),item["pin"],item["pin"]["bytes"],final,
                       keep=False,purpose="visited_input_after")
            record["saved_inputs_after"].append(dict(name=item["name"],**obs))
            need(obs=={k:item[k] for k in ("path","pin","metadata")},"same_actual_visited_input")
        except BaseException as exc:
            error(exc,"visited_input_after:"+item["name"],True)
    for item in runtime_inputs:
        try:
            _,obs=read(Path(item["path"]),item["pin"],item["pin"]["bytes"],final,
                       keep=False,purpose="runtime_profile_after")
            record["runtime_inputs_after"].append(obs)
            need(obs==item,"same_runtime_profile")
        except BaseException as exc:
            error(exc,"runtime_profile_after",True)
    for path,item in record["sources_before"].items():
        try:
            _,obs=read(Path(path),item["pin"],item["pin"]["bytes"],final,
                       keep=False,purpose="source_AUTH_after")
            record["sources_after"][path]=obs
            need(obs==item,"same_complete_source_AUTH")
        except BaseException as exc:
            error(exc,"source_after:"+path,True)
    try:
        need({p.name for p in SOURCE.iterdir()}==SOURCE_NAMES|{"SOURCE_FREEZE.json"},
             "same_entire_flat_source_inventory_after")
    except BaseException as exc:
        error(exc,"source_inventory_after",True)
    if runtime is not None:
        if runtime.obs["settings"].get("before",{}).get("complete") and np is not None:
            try:
                runtime.settings("after",np)
            except BaseException as exc:
                error(exc,"numeric_settings_after",True)
        if runtime.obs["snapshots"].get("before",{}).get("complete"):
            try:
                runtime.snapshot("after")
            except BaseException as exc:
                error(exc,"complete_runtime_after",True)
    fit_entries=consumer_work.get("head_fit",{}).get("stops",[])
    risk_fit=consumer_work.get("risk_fit",{}).get("ridge",{})
    record["candidate_fit_attempts"]=sum(x.get("ridge",{}).get("attempts",0) for x in fit_entries)+risk_fit.get("attempts",0)
    record["candidate_fit_returns"]=sum(x.get("ridge",{}).get("returns",0) for x in fit_entries)+risk_fit.get("returns",0)
    record["qualification_solve_attempts"]=record["qualification"].get("synthetic_ridge_attempts",0)
    record["qualification_solve_returns"]=record["qualification"].get("synthetic_ridge_returns",0)
    record["new_fit_calls"]=record["candidate_fit_attempts"]+record["qualification_solve_attempts"]
    record["byte_cleanup"]=snapshot(bio.CLEANUP)
    if bio.CLEANUP:
        error(ValueError("original_byte_reader_cleanup"),"byte_cleanup",True)
    if canon is not None:
        record["consumer"]=loads(canon(consumer_work.get("report_prefix")))
        record["consumer_work"]=loads(canon({k:v for k,v in consumer_work.items() if k!="report_prefix"}))
    else:
        record["consumer_work"]=consumer_work
    need(record["saved_inputs_after"]==record["saved_inputs_before"] or
         record["first_error"] is not None or record["cleanup_errors"],"visited_input_closure")
    successful=(record["first_error"] is None and not record["cleanup_errors"]
        and record["qualification"].get("passed") is True and consumer_work.get("completed") is True
        and runtime is not None and runtime.obs["snapshots"].get("after",{}).get("complete") is True)
    record["execution_passed"]=successful
    record["byte_IO_before_result"]=snapshot(bio.IO)
    record["elapsed_before_result_seconds"]=time.monotonic()-START
    result_pin=manifest_pin=None
    if output_identity is not None:
        # Serialize a detached snapshot; later writer accounting cannot change this receipt.
        encode=canon if canon is not None else lambda v:(json.dumps(v,sort_keys=True,
            separators=(",",":"),allow_nan=False)+"\n").encode()
        record["outputs"]=snapshot(record["outputs"])
        result_raw=encode(record)
        result_pin=save("RESULT.json",result_raw,final)
        complete={r["name"]:dict(r["pin"]) for r in record["outputs"]["attempts"] if r["complete"]}
        names={p.name for p in OUTPUT.iterdir()}
        need(names=={r["name"] for r in record["outputs"]["attempts"]},"only_fixed_attempted_outputs")
        manifest=dict(schema="hepta.pen-pair.stop-readout-execution-manifest.v1",files=complete,
            execution_passed=successful,original_H_exit_code=1,original_quality_passed=False,
            consumer_status=None if record["consumer"] is None else record["consumer"]["status"],
            exposed_test_quality_passed=None if record["consumer"] is None else
                record["consumer"].get("exposed_test_quality_passed"),
            output_work_before_manifest=snapshot(record["outputs"]),
            byte_IO_before_manifest=snapshot(bio.IO),automatic_replay_allowed=False)
        manifest_pin=save("MANIFEST.json",encode(manifest),final)
    summary=dict(execution_passed=successful,RESULT=result_pin,MANIFEST=manifest_pin,
        consumer_status=None if record["consumer"] is None else record["consumer"]["status"],
        calibration_certified_improvement=None if record["consumer"] is None else
            record["consumer"].get("calibration_certified_improvement"),
        exposed_test_quality_passed=None if record["consumer"] is None else
            record["consumer"].get("exposed_test_quality_passed"),
        actual_saved_reads=len(visited),test_shards_read=sum(x["name"].startswith("science/test_") for x in visited),
        first_error=record["first_error"],cleanup_errors=record["cleanup_errors"],
        final_byte_IO=dict(bio.IO),output_work=snapshot(record["outputs"]),
        automatic_replay_allowed=False,elapsed_before_stdout_seconds=time.monotonic()-START)
    if output_identity is None:
        summary["partial_before_output"]=record
    raw=json.dumps(summary,sort_keys=True,allow_nan=False)
    need(len(raw.encode())<=131072,"bounded_complete_summary")
    print(raw,flush=True)
    return 0 if successful else 1

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(execution_passed=False,
            late_error=dict(type=type(exc).__name__,message=str(exc)[:2000]),
            first_error=LAST.get("first_error"),cleanup_errors=LAST.get("cleanup_errors"),
            output_work=LAST.get("outputs"),automatic_replay_allowed=False),
            sort_keys=True,allow_nan=False),flush=True)
        raise SystemExit(1)
