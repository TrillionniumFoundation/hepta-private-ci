"""One stdlib-only saved-evidence run, using the existing bounded read/write implementation."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-e96-pure-interior-saved-error-diagnostic-source-282018167c22-v1/source_v1")
BASE=Path("/home/qian-qi/.cache")
STAGES={"actual":{"root":BASE/"ndu-e96-pure-interior-saved-error-diagnostic-result-282018167c22-v1",
                  "work":780,"final":850,"output_bytes":512<<20}}
AUTH_ROOT=BASE/"ndu-e96-pure-interior-saved-error-diagnostic-authorizations-282018167c22-v1"
READ_BYTES,READ_FILES=8<<30,4096
STAT=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
MODULES=("exact_cost","bounded_npz","baseline_io","npz_cheap_io","e96_saved_control",
         "saved_error_budget","saved_error_math","saved_error_mac","saved_error_words",
         "saved_error_rows","saved_error_admission","saved_error_streams","saved_error_study",
         "qualify_saved_error")
WALL,CPU=time.perf_counter_ns(),time.process_time_ns()
PHASE={"deadline_ns":80000000000}
OWNED=BASE
STARTUP={"attempts":0,"returned":0,"bytes_read":0,"events":[],"cleanup_failures":[]}
SPECIAL={"maps_read_attempts":0,"maps_read_calls":0,"maps_bytes_requested":0,"maps_bytes_returned":0,
         "maps_events":[],"cleanup_failures":[]}


def need(ok,name):
    if not ok:raise ValueError(name)


def failure(error):
    return dict(type=type(error).__name__,message=str(error),notes=list(getattr(error,"__notes__",[])))


def check():
    need(time.perf_counter_ns()-WALL<=PHASE["deadline_ns"],"saved_error_cooperative_deadline")
    parent=OWNED if OWNED.exists() else OWNED.parent
    need(shutil.disk_usage(parent).free>=128<<20,"saved_error_keep_128MiB_free")


def parse(raw):
    def unique(items):
        result={}
        for key,value in items:
            need(key not in result,"unique_frozen_JSON_key");result[key]=value
        return result
    def bad(word):raise ValueError("nonfinite_JSON:"+word)
    return json.loads(raw,object_pairs_hook=unique,parse_constant=bad)


def startup_read(path,expected=None,limit=16<<20):
    """Only the source closure and original 158-file runtime, before loading a candidate."""
    event=dict(path=str(path),bytes_read=0,complete=False)
    STARTUP["events"].append(event);STARTUP["attempts"]+=1
    stream=primary=None
    try:
        check()
        need(STARTUP["attempts"]<=256 and path.is_absolute() and path.resolve(strict=True)==path,
             "bounded_canonical_startup_read")
        before=path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=limit
             and STARTUP["bytes_read"]+before.st_size+1<=64<<20,"startup_read_admission")
        if expected is not None:need(before.st_size==expected["bytes"],"startup_expected_extent")
        stream=path.open("rb",buffering=0)
        opened=os.fstat(stream.fileno())
        need(all(getattr(opened,k)==getattr(before,k) for k in STAT),"startup_same_open_inode")
        chunks=[];digest=hashlib.sha256()
        while True:
            check()
            block=stream.read(min(1<<20,before.st_size+1-event["bytes_read"]))
            event["bytes_read"]+=len(block);STARTUP["bytes_read"]+=len(block)
            need(event["bytes_read"]<=before.st_size and STARTUP["bytes_read"]<=64<<20,
                 "startup_actual_returned_extent")
            if not block:break
            chunks.append(block);digest.update(block)
        end_fd,end=os.fstat(stream.fileno()),path.lstat()
        need(all(getattr(before,k)==getattr(end_fd,k)==getattr(end,k) for k in STAT),"startup_stable_whole_file")
        raw=b"".join(chunks);pin=dict(bytes=len(raw),sha256=digest.hexdigest())
        need(len(raw)==before.st_size and (expected is None or pin==expected),"startup_complete_pin")
        event.update(complete=True,observed=pin);STARTUP["returned"]+=1
        return raw,pin
    except BaseException as error:
        primary=error;event["failure"]=failure(error);raise
    finally:
        if stream is not None:
            try:stream.close()
            except BaseException as error:
                item=dict(stage=str(path),**failure(error));STARTUP["cleanup_failures"].append(item)
                event["complete"]=False;event["cleanup_failure"]=item
                if primary is not None:primary.add_note(json.dumps(item,sort_keys=True))
                else:raise


def sources(manifest_sha,stage,auth_sha):
    raw,mpin=startup_read(ROOT/"SOURCE_MANIFEST.json",limit=1<<16)
    need(mpin["sha256"]==manifest_sha,"same_entry_manifest_argument")
    manifest=parse(raw)
    need(manifest["schema"]=="hepta.e96.saved-error.execution-source.v1"
         and manifest["source_root"]==str(ROOT) and 1<=len(manifest["files"])<=24,
         "finite_business_source_manifest")
    found={str(ROOT/"SOURCE_MANIFEST.json"):mpin};values={}
    def add(path,pin):
        key=str(path)
        if key in found:
            need(found[key]==pin,"same_reused_business_pin");return
        values[key],found[key]=startup_read(path,pin,4<<20)
    def name_path(root,name):
        need(type(name) is str and not Path(name).is_absolute() and ".." not in Path(name).parts
             and str(Path(name))==name,"safe_business_source_name")
        return root/name
    for name,pin in manifest["files"].items():
        add(name_path(ROOT,name),{k:pin[k] for k in ("bytes","sha256")})
    bundle=parse(values[str(ROOT/"BINDINGS.json")])
    need(bundle["schema"]=="hepta.e96.saved-error.module-bindings.v1"
         and list(bundle["modules"])==list(MODULES),"fixed_complete_module_order")
    for item in bundle["components"]:
        path=Path(item["root"])/"SOURCE_MANIFEST.json"
        add(path,item["manifest"])
        component=parse(values[str(path)])
        need(component["source_root"]==item["root"] and component["schema"]==item["schema"],
             "same_declared_component")
        for name,pin in component["files"].items():
            add(name_path(Path(item["root"]),name),{k:pin[k] for k in ("bytes","sha256")})
    for path,pin in bundle["dependencies"].items():add(Path(path),pin)
    for name,item in bundle["modules"].items():
        path=Path(item["path"])
        if path.parent==ROOT:
            need(path.name in manifest["files"],"own_module_declared_in_entry_manifest")
        need(str(path) in values and found[str(path)]==item["pin"],"every_loaded_module_has_actual_bytes")
    auth_path=AUTH_ROOT/(stage+".json")
    raw,apin=startup_read(auth_path,limit=1<<18)
    need(apin["sha256"]==auth_sha,"Root_actual_authorization_bytes")
    found[str(auth_path)]=apin
    auth=parse(raw)
    need(auth["schema"]=="hepta.e96.saved-error.authorization.v1" and auth["stage"]==stage
         and auth["source_manifest"]==mpin and auth["source_reviewed"] is True,
         "fixed_stage_and_source_authorization")
    pub=auth["publication"]
    need(type(pub) is dict and pub["normal_ref_full_content_and_blob_equal"] is True
         and pub["ref_update_succeeded"] is True and type(pub["observed_commit"]) is str
         and len(pub["observed_commit"])==40 and all(c in "0123456789abcdef" for c in pub["observed_commit"]),
         "actual_connector_publication_no_invented_process_exit")
    if stage=="qualification":
        need(auth["original_H"] is auth["qualification"] is None,"qualification_reads_no_science_results")
    return values,found,bundle,auth,mpin


def final_sources(source_pins,reads):
    return {name:reads.read(Path(name),pin,4<<20)[1] for name,pin in source_pins.items()}


def load_modules(values,bundle):
    answer={}
    for name in MODULES:
        need(name not in sys.modules,"unoccupied_local_module_name")
        path=Path(bundle["modules"][name]["path"])
        spec=importlib.util.spec_from_file_location(name,path)
        module=importlib.util.module_from_spec(spec);sys.modules[name]=module
        exec(compile(values[str(path)],str(path),"exec"),module.__dict__)
        answer[name]=module
    return answer


def observed_runtime(runtime,source_pins,reads=None):
    pins={}
    for name,pin in runtime["files"].items():
        _,pins[name]=(startup_read(Path(name),pin) if reads is None else reads.read(Path(name),pin,16<<20))
    allowed=set(pins)|{name for name in source_pins if name.endswith(".py")}
    modules={}
    for name,module in tuple(sys.modules.items()):
        origin=getattr(module,"__file__",None)
        if origin is None:continue
        path=Path(importlib.util.source_from_cache(origin) if origin.endswith(".pyc") else origin).resolve(strict=True)
        need(str(path) in allowed,"new_runtime_module_outside_frozen_closure:"+name)
        modules[name]=str(path)
    stream=primary=None;raw=b""
    SPECIAL["maps_read_attempts"]+=1
    need(SPECIAL["maps_read_attempts"]<=2 and STARTUP["bytes_read"]+
         (0 if reads is None else reads.actual["input_bytes_read"])+SPECIAL["maps_bytes_returned"]+(1<<20)+1
         <=READ_BYTES,"maps_read_reserved_in_aggregate_bytes")
    event=dict(bytes_requested=0,bytes_returned=0,read_calls=0,eof_checked=False,complete=False)
    SPECIAL["maps_events"].append(event)
    try:
        stream=open("/proc/self/maps","rb",buffering=0)
        pieces=[]
        while True:
            check()
            request=min(1<<12,(1<<20)+1-event["bytes_requested"])
            need(request>0,"runtime_maps_request_budget_without_EOF")
            event["read_calls"]+=1;SPECIAL["maps_read_calls"]+=1
            event["bytes_requested"]+=request;SPECIAL["maps_bytes_requested"]+=request
            block=stream.read(request)
            event["bytes_returned"]+=len(block);SPECIAL["maps_bytes_returned"]+=len(block)
            need(len(block)<=request and event["bytes_returned"]<=1<<20,"runtime_maps_actual_returned_extent")
            if not block:
                event["eof_checked"]=True;break
            pieces.append(block)
        raw=b"".join(pieces)
        need(raw.endswith(b"\n"),"complete_runtime_maps_last_line")
    except BaseException as error:
        primary=error;event["failure"]=failure(error);raise
    finally:
        if stream is not None:
            try:stream.close()
            except BaseException as error:
                SPECIAL["cleanup_failures"].append(failure(error));event["cleanup_failure"]=failure(error)
                if primary is not None:primary.add_note(str(SPECIAL["cleanup_failures"][-1]))
                else:raise
    mapped=set()
    for line in raw.decode("utf-8",errors="strict").splitlines():
        fields=line.split(None,5)
        if len(fields)==6 and fields[5].startswith("/"):
            need(not fields[5].endswith(" (deleted)"),"no_deleted_mapped_runtime")
            name=str(Path(fields[5]).resolve(strict=True))
            need(name in runtime["files"],"mapped_file_in_frozen_stdlib_runtime")
            mapped.add(name)
    event["complete"]=True
    return dict(files=pins,module_files=modules,mapped_files=sorted(mapped))


def qualification_admission(auth,reads,bundle,source_pins):
    reuse=bundle["qualification_reuse"]
    record=auth["qualification"]
    need(record==reuse["actual"] and reuse["scope"]=="original_15_cases_and_unchanged_algorithms_only",
         "exact_retained_qualification_no_new_epoch_PASS_claim")
    need(type(record) is dict and set(record)=={"H","RESULT"},"actual_qualification_required")
    h=record["H"]
    need(type(h) is dict and set(h)=={"job_id","request_digest","exit_code","complete","durable",
         "terminal_confirmed","stdout_eof","stderr_eof"} and type(h["exit_code"]) is int
         and h["exit_code"]==0 and all(h[k] is True for k in
         ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof"))
         and type(h["job_id"]) is str and type(h["request_digest"]) is str and len(h["request_digest"])==64,
         "real_completed_qualification_H")
    path=Path(reuse["result_path"])
    raw,pin=reads.read(path,record["RESULT"],16<<20);saved=parse(raw)
    need(saved["complete"] is True and saved["stage"]=="qualification" and saved["first_failure"] is None
         and saved["cleanup_failures"]==[] and saved["source_manifest"]==reuse["source_manifest"]
         and saved["source_before"]==saved["source_after"]
         and saved["runtime_first_last_files_equal"] is True
         and saved["diagnosis"]["complete"] is True and saved["diagnosis"]["cases"]==15
         and saved["diagnosis"]["returned"]==11 and saved["diagnosis"]["specified_rejections"]==4,
         "same_actual_qualification_result")
    old_manifest=reuse["source_root"]+"/SOURCE_MANIFEST.json"
    need(source_pins[old_manifest]==saved["source_before"][old_manifest]==reuse["source_manifest"],
         "original_qualification_manifest_still_byte_bound")
    need(set(reuse["unchanged_modules"])==set(MODULES)-{"saved_error_admission"},
         "complete_unchanged_algorithm_module_mapping")
    for name,old_path in reuse["unchanged_modules"].items():
        current=bundle["modules"][name]
        need(saved["source_before"][old_path]==saved["source_after"][old_path]
             ==current["pin"]==source_pins[current["path"]],
             "actual_qualified_algorithm_bytes_unchanged:"+name)
    return {"H":h,"RESULT":pin,"qualified_source_manifest":reuse["source_manifest"],
            "unchanged_modules":list(reuse["unchanged_modules"]),
            "new_epoch_or_changed_entry_qualified_by_old_run":False}


def main():
    global OWNED
    need(len(sys.argv)==7 and sys.argv[1]=="--stage" and sys.argv[2] in STAGES
         and sys.argv[3]=="--manifest-sha256" and sys.argv[5]=="--authorization-sha256"
         and all(len(sys.argv[i])==64 and all(c in "0123456789abcdef" for c in sys.argv[i])
                 for i in (4,6)),"fixed_stage_arguments")
    stage=sys.argv[2];profile=STAGES[stage];OWNED=profile["root"]
    output,cache=OWNED/"result_v1",OWNED/"cache_v1"
    PHASE["deadline_ns"]=profile["work"]*1000000000
    need(__debug__ and sys.flags.optimize==0 and sys.flags.isolated==sys.flags.no_site==1
         and sys.flags.dont_write_bytecode==1 and sys.byteorder=="little"
         and tuple(sys.version_info[:3])==(3,14,4) and Path(__file__).resolve()==ROOT/"run_saved_error.py"
         and Path(sys.executable).resolve()==Path("/usr/bin/python3.14")
         and sys.pycache_prefix==str(cache),"fixed_saved_error_interpreter_and_flags")
    need(OWNED.parent.resolve(strict=True)==OWNED.parent and not OWNED.exists() and not OWNED.is_symlink()
         and shutil.disk_usage(OWNED.parent).free>=768<<20,"create_only_saved_error_root")
    values,source_before,bundle,auth,mpin=sources(sys.argv[4],stage,sys.argv[6])
    runtime=parse(values[bundle["runtime_path"]])
    need(runtime["schema"]=="hepta.hard-mac.stdlib-runtime.v1" and len(runtime["files"])==158
         and runtime["interpreter"]==str(Path(sys.executable).resolve())
         and runtime["python_version"]==list(sys.version_info[:3]),"same_pinned_158_file_stdlib_runtime")
    runtime_before=observed_runtime(runtime,source_before)
    OWNED.mkdir();cache.mkdir();output.mkdir()
    modules=load_modules(values,bundle)
    caps=dict(input_file_read_attempts=READ_FILES-STARTUP["attempts"],
        input_file_read_returned=READ_FILES-STARTUP["returned"],
        input_bytes_read=READ_BYTES-STARTUP["bytes_read"]-(2<<20)-2,
        NPZ_open_attempts=0,NPZ_open_returned=0,NPY_member_read_attempts=0,
        NPY_member_read_returned=0,NPY_uncompressed_bytes_read=0)
    reads=modules["baseline_io"].Reads(check,caps)
    io=modules["npz_cheap_io"]
    io.OUTPUT_CAP=profile["output_bytes"];io.FILE_CAP=32<<20;io.LINE_CAP=1<<16
    io.EXPECTED_STREAMS={"PROGRESS.jsonl"}|{
        "S"+str(seed)+"_k"+str(k)+"_ROWS.jsonl" for seed in (7103,8207,9301) for k in range(8)}
    outputs=io.Outputs(output,reads,check)
    first=diagnosis=runtime_after=source_after=qualification=None
    cleanup=[];progress={}
    outputs.state={"stage":stage}
    def compact_progress():
        if stage=="qualification":
            return {key:progress.get(key) for key in ("completed","attempted","returned")}|{
                "cases":[{"case":v["case"],"passed":v["passed"]} for v in progress.get("cases",[])]}
        return {key:progress.get(key) for key in ("complete","analysis_admitted","trials","active")}
    outputs.state_getters["progress"]=compact_progress
    try:
        outputs.save("RUNTIME_BEFORE.json",runtime_before)
        if stage=="qualification":
            diagnosis=modules["qualify_saved_error"].execute(check,outputs.save,progress)
        else:
            qualification=qualification_admission(auth,reads,bundle,source_before)
            diagnosis=modules["saved_error_study"].execute(parse(values[str(ROOT/"INPUTS.json")]),
                auth,reads,outputs,parse,check,progress)
    except BaseException as error:first=error
    PHASE["deadline_ns"]=profile["final"]*1000000000
    def finish(label,action):
        nonlocal first
        try:return action()
        except BaseException as error:
            cleanup.append(dict(stage=label,**failure(error)))
            if first is None:first=error
            else:first.add_note(json.dumps(cleanup[-1],sort_keys=True))
    finish("close_saved_diagnostic_streams",lambda:outputs.close_all(first))
    source_after=finish("source_final",lambda:final_sources(source_before,reads))
    runtime_after=finish("runtime_final",lambda:observed_runtime(runtime,source_before,reads))
    if runtime_after is not None:finish("save_runtime_final",lambda:outputs.save("RUNTIME_AFTER.json",runtime_after))
    finish("source_identity",lambda:need(source_after==source_before,"all_consumed_business_source_and_AUTH_unchanged"))
    finish("runtime_identity",lambda:need(runtime_after is not None and
        runtime_after["files"]==runtime_before["files"],"final_complete_runtime_identity"))
    finish("complete_read_reservations",reads.require_closed)
    finish("complete_output_streams",lambda:need(not outputs.active and not outputs.cleanup_failures
        and not outputs.invalid_write_returns,"complete_new_output_streams"))
    success=first is None and diagnosis is not None and diagnosis["complete"] is True
    status=("unresolved_incomplete" if not success else
            "finite_qualification_complete" if stage=="qualification" else diagnosis["status"])
    result=dict(schema="hepta.e96.saved-error.result.v1",stage=stage,status=status,complete=success,
        diagnosis=diagnosis,partial_progress=progress,first_failure=None if first is None else failure(first),
        cleanup_failures=cleanup,source_manifest=mpin,source_before=source_before,source_after=source_after,
        source_scope="All declared business bytes and loaded Python origins; no claim of directory-object inventory.",
        runtime_first_last_files_equal=runtime_after is not None and runtime_after["files"]==runtime_before["files"],
        original_qualification=qualification,startup_IO=STARTUP,special_IO=SPECIAL,
        read_IO_before_final_artifacts=reads.report(),output_IO_before_final_artifacts=outputs.report(),
        wall_before_final_artifacts_ns=time.perf_counter_ns()-WALL,cpu_before_final_artifacts_ns=time.process_time_ns()-CPU,
        timing_scope="Script ledger start after stdlib imports; whole-request timing belongs to actual Root H.",
        peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        final_acceptance_requires_actual_H_exit_zero=True,original_science_status_modified=False,
        new_model_calls=0,new_AD_calls=0,new_LP_calls=0,new_exp_calls=0,new_log_calls=0,
        new_NPZ_decodes=0,new_actual_data_float_conversions=0)
    finish("save_result",lambda:outputs.save("RESULT.json",result))
    listed={name:{key:pin[key] for key in ("bytes","sha256")} for name,pin in outputs.files.items()}
    finish("save_manifest",lambda:outputs.save("MANIFEST.json",
        dict(schema="hepta.e96.saved-error.outputs.v1",files=listed)))
    inventory=finish("final_complete_output_readback",outputs.inventory)
    expected={"RUNTIME_BEFORE.json","RUNTIME_AFTER.json","RESULT.json","MANIFEST.json"}
    if stage=="qualification":
        expected|={"Q_"+name+".json" for name in modules["qualify_saved_error"].CASES}
    elif diagnosis is not None:
        expected.add("ORIGINAL_ADMISSION.json")
        if diagnosis["analysis_admitted"]:
            expected.add("ORIGINAL_SELECTION.json")
            if diagnosis["trials"]:expected.add("PROGRESS.jsonl")
            for row in diagnosis["trials"]:
                stem="S"+str(row["seed"])+"_k"+str(row["k"])
                expected|={stem+"_ROWS.jsonl",stem+"_DIAGNOSTIC.json"}
    if first is None:
        finish("final_inventory",lambda:need(inventory is not None and set(inventory)==expected
            and all(set(pin)=={"bytes","sha256"} for pin in inventory.values()) and len(inventory)<=64
            and sum(pin["bytes"] for pin in inventory.values())<=profile["output_bytes"],
            "complete_new_output_set_including_final_RESULT_and_MANIFEST"))
    finish("final_reads_closed",reads.require_closed)
    finish("final_deadline_and_free",check)
    stdout=dict(stage=stage,status=status if first is None else "unresolved_incomplete",output=str(output),
        complete=bool(success and first is None),first_failure=None if first is None else failure(first),
        original_science_status_modified=False,new_model_AD_LP_exp_log_NPZ_calls=0,
        original_input_bytes_returned=STARTUP["bytes_read"]+reads.actual["input_bytes_read"]+SPECIAL["maps_bytes_returned"],
        output_bytes_returned=outputs.bytes_returned,files=None if inventory is None else len(inventory),
        arithmetic=progress.get("arithmetic"),qualification_attempted=progress.get("attempted"),
        qualification_returned=progress.get("returned"),read_actual=reads.actual,
        read_byte_reservations=reads.byte_reservations,read_first_rejection=reads.first_rejection,
        output_IO=outputs.report(),cleanup_failures=cleanup,partial_trial_cursor=progress.get("active"),
        result=outputs.files.get("RESULT.json"),manifest=outputs.files.get("MANIFEST.json"),
        wall_ns=time.perf_counter_ns()-WALL,cpu_ns=time.process_time_ns()-CPU)
    print(json.dumps(stdout,sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
    check()
    return 0 if success and first is None else 1


if __name__=="__main__":
    try:code=main()
    except BaseException as error:
        print(json.dumps({"status":"unresolved_incomplete","stage":"setup_or_late_return",
            "first_failure":failure(error),"startup_IO":STARTUP,"special_IO":SPECIAL,
            "actual_exit_required":1},sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
        code=1
    raise SystemExit(code)
