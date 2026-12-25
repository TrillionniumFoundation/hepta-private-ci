"""Saved moment reward/law decomposition; no model, direction, log, CE, or slot search."""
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

ROOT=Path("/home/qian-qi/.cache/ndu-usps-external-moment-decomposition-source-282018167c22-v1/source_v1")
OWNED=Path("/home/qian-qi/.cache/ndu-usps-external-moment-decomposition-result-282018167c22-v1")
OUTPUT,CACHE=OWNED/"result_v1",OWNED/"cache_v1"
READ_BYTES=512<<20
READ_FILES=640
STAT=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
MODULES=("exact_cost","bounded_npz","baseline_io","hard_mac_actual","staged_payload_saved",
         "npz_cheap_io","interval_math","npz_ce_budget","external_ce_rows","external_ce_admission",
         "moment_budget","moment_coefficients","moment_fold","moment_oracles","moment_admission",
         "moment_io","moment_study")
WALL,CPU=time.perf_counter_ns(),time.process_time_ns()
PHASE={"deadline_ns":270000000000}
STARTUP={"attempts":0,"returned":0,"bytes_read":0,"events":[],"cleanup_failures":[]}
SPECIAL={"maps_read_attempts":0,"maps_read_calls":0,"maps_bytes_requested":0,"maps_bytes_returned":0,
         "maps_events":[],"cleanup_failures":[]}


def need(ok,name):
    if not ok:raise ValueError(name)


def failure(error):
    return dict(type=type(error).__name__,message=str(error),notes=list(getattr(error,"__notes__",[])))


def check():
    need(time.perf_counter_ns()-WALL<=PHASE["deadline_ns"],"new_diagnostic_cooperative_deadline")
    parent=OWNED if OWNED.exists() else OWNED.parent
    need(shutil.disk_usage(parent).free>=128<<20,"new_diagnostic_keep_128MiB_free")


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


def sources():
    need(len(sys.argv)==3 and sys.argv[1]=="--manifest-sha256"
         and len(sys.argv[2])==64 and all(c in "0123456789abcdef" for c in sys.argv[2]),"fixed_manifest_argument")
    raw,pin=startup_read(ROOT/"SOURCE_MANIFEST.json",limit=1<<16)
    need(pin["sha256"]==sys.argv[2],"new_source_manifest_SHA")
    manifest=parse(raw)
    need(manifest["schema"]=="ndu.external-moment-decomposition.source.v1"
         and manifest["source_root"]==str(ROOT) and 1<=len(manifest["files"])<=32,"new_source_manifest_contract")
    found={"SOURCE_MANIFEST.json":pin};values={}
    for name,declared in manifest["files"].items():
        need(type(name) is str and not Path(name).is_absolute() and ".." not in Path(name).parts
             and str(Path(name))==name and set(declared)=={"bytes","sha256"},"safe_frozen_source_name")
        values[name],found[name]=startup_read(ROOT/name,declared,1<<20)
    need(all("source/"+name+".py" in values for name in MODULES),
         "all_exact_named_business_modules_in_source_manifest")
    # Named file/module closure only; tool control sidecars are never opened or inventoried.
    return values,found


def final_sources(source_pins,reads):
    found={name:reads.read(ROOT/name,pin,1<<20)[1] for name,pin in source_pins.items()}
    need(set(found)==set(source_pins),"complete_final_named_source_file_set")
    return found


def load_modules(values):
    answer={}
    for name in MODULES:
        need(name not in sys.modules,"unoccupied_local_module_name")
        path=ROOT/"source"/(name+".py")
        spec=importlib.util.spec_from_file_location(name,path)
        module=importlib.util.module_from_spec(spec);sys.modules[name]=module
        exec(compile(values["source/"+name+".py"],str(path),"exec"),module.__dict__)
        answer[name]=module
    return answer


def observed_runtime(runtime,source_pins,reads=None):
    pins={}
    for name,pin in runtime["files"].items():
        _,pins[name]=(startup_read(Path(name),pin) if reads is None else reads.read(Path(name),pin,16<<20))
    allowed=set(pins)|{str(ROOT/name) for name in source_pins if name.endswith(".py")}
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


def main():
    need(__debug__ and sys.flags.optimize==0 and sys.flags.isolated==sys.flags.no_site==1
         and sys.flags.dont_write_bytecode==1 and sys.byteorder=="little"
         and tuple(sys.version_info[:3])==(3,14,4) and Path(__file__).resolve()==ROOT/"run_moment_decomposition.py"
         and Path(sys.executable).resolve()==Path("/usr/bin/python3.14")
         and sys.pycache_prefix==str(CACHE),"fixed_new_diagnostic_interpreter_and_flags")
    need(OWNED.parent.resolve(strict=True)==OWNED.parent and not OWNED.exists() and not OWNED.is_symlink()
         and shutil.disk_usage(OWNED.parent).free>=256<<20,"create_only_new_diagnostic_root")
    values,source_before=sources();runtime=parse(values["RUNTIME_BINDINGS.json"])
    need(runtime["schema"]=="hepta.hard-mac.stdlib-runtime.v1" and len(runtime["files"])==158
         and runtime["interpreter"]==str(Path(sys.executable).resolve())
         and runtime["python_version"]==list(sys.version_info[:3]),"same_fixed_stdlib_runtime")
    runtime_before=observed_runtime(runtime,source_before)
    OWNED.mkdir();CACHE.mkdir();OUTPUT.mkdir()
    modules=load_modules(values)
    caps=dict(input_file_read_attempts=READ_FILES-STARTUP["attempts"],
        input_file_read_returned=READ_FILES-STARTUP["returned"],
        input_bytes_read=READ_BYTES-STARTUP["bytes_read"]-(2<<20)-2,
        NPZ_open_attempts=48,NPZ_open_returned=48,NPY_member_read_attempts=864,
        NPY_member_read_returned=864,NPY_uncompressed_bytes_read=64<<20)
    reads=modules["baseline_io"].Reads(check,caps)
    outputs=modules["moment_io"].Outputs(OUTPUT,reads,check)
    first=diagnosis=runtime_after=source_after=None
    cleanup=[]
    try:
        outputs.save("RUNTIME_BEFORE.json",runtime_before)
        diagnosis=modules["moment_study"].execute(parse(values["INPUTS.json"]),
            parse(values["INPUT_OBSERVATION.json"]),parse(values["CE_INPUTS.json"]),
            runtime,values,reads,outputs,check)
    except BaseException as error:first=error
    PHASE["deadline_ns"]=290000000000
    def finish(label,action):
        nonlocal first
        try:return action()
        except BaseException as error:
            cleanup.append(dict(stage=label,**failure(error)))
            if first is None:first=error
            else:first.add_note(json.dumps(cleanup[-1],sort_keys=True))
    finish("close_diagnostic_streams",lambda:outputs.close_all(first))
    source_after=finish("source_final",lambda:final_sources(source_before,reads))
    runtime_after=finish("runtime_final",lambda:observed_runtime(runtime,source_before,reads))
    if runtime_after is not None:finish("save_runtime_final",lambda:outputs.save("RUNTIME_AFTER.json",runtime_after))
    finish("source_identity",lambda:need(source_after==source_before,"final_complete_new_source_identity"))
    finish("runtime_identity",lambda:need(runtime_after is not None and
        runtime_after["files"]==runtime_before["files"],"final_complete_runtime_identity"))
    finish("complete_read_reservations",reads.require_closed)
    finish("complete_output_streams",lambda:need(not outputs.active and not outputs.cleanup_failures
        and not outputs.invalid_write_returns,"complete_new_output_streams"))
    compared=(diagnosis is not None and diagnosis["complete"] and diagnosis["input_identity_final"]
              and diagnosis["all_required_payloads_and_original_metadata_verified"])
    finish("complete_required_moment_work",lambda:need(compared,"complete_moment_decomposition_work"))
    status="complete" if first is None else "unresolved_incomplete"
    result=dict(schema="ndu.external-moment-decomposition.result.v1",status=status,
        complete=first is None,diagnosis=diagnosis,partial_state=outputs.snapshot(),
        first_failure=None if first is None else failure(first),cleanup_failures=cleanup,
        source_before=source_before,source_after=source_after,runtime_first_last_files_equal=
        runtime_after is not None and runtime_after["files"]==runtime_before["files"],
        startup_IO=STARTUP,special_IO=SPECIAL,read_IO_before_final_artifacts=reads.report(),
        output_IO_before_final_artifacts=outputs.report(),wall_before_final_artifacts_ns=time.perf_counter_ns()-WALL,
        cpu_before_final_artifacts_ns=time.process_time_ns()-CPU,
        timing_scope="Script ledger start after stdlib imports; whole-request timing belongs to the Root H receipt.",
        peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        final_acceptance_requires_actual_H_exit_zero=True,original_gates_changed=False,
        new_parameter_selection=False,new_reference_Armijo=None,
        new_reference_Armijo_status="not_evaluated",new_model_calls=0,new_reverse_API_calls=0,new_LP_solves=0,
        new_exp_log_calls={k:modules["interval_math"].COUNTS.get(k,0) for k in
            ("exp_interval_calls","log_interval_calls","CE_interval_calls")})
    finish("save_result",lambda:outputs.save("RESULT.json",result))
    listed={name:{key:pin[key] for key in ("bytes","sha256")} for name,pin in outputs.files.items()}
    finish("save_manifest",lambda:outputs.save("MANIFEST.json",dict(schema="ndu.external-moment-decomposition.outputs.v1",files=listed)))
    inventory=finish("final_complete_output_readback",outputs.inventory)
    expected=set(modules["moment_io"].EXPECTED_STREAMS)|{
        str(seed)+"_k"+str(k)+suffix for seed,k in modules["moment_study"].TRIALS
        for suffix in ("_DECOMPOSITION.json",)}
    expected|={"RUNTIME_BEFORE.json","RUNTIME_AFTER.json","INPUT_ADMISSION.json","MOMENT_WORK.json","ORACLES.json","RESULT.json","MANIFEST.json"}
    if first is None:
        finish("final_output_inventory",lambda:need(inventory is not None and set(inventory)==expected
            and all(set(pin)=={"bytes","sha256"} for pin in inventory.values())
            and sum(pin["bytes"] for pin in inventory.values())<=32<<20,"exact_closed_new_output_set_and_bytes"))
    if first is None:
        finish("all_fixed_output_record_counts",lambda:need(outputs.kind_records==
            dict(keys=43008,rows=1536,vertices=1536,npz=48,progress=49),"all_complete_moment_records"))
    finish("final_reads_closed",reads.require_closed)
    finish("final_deadline_and_free",check)
    stdout=dict(status=status if first is None else "unresolved_incomplete",output=str(OUTPUT),
        all_fixed_moment_decomposition_complete=bool(compared and first is None),
        original_gates_changed=False,new_reference_Armijo_status="not_evaluated",
        raw_bytes_returned=STARTUP["bytes_read"]+reads.actual["input_bytes_read"]+SPECIAL["maps_bytes_returned"],
        NPY_bytes_returned=reads.actual["NPY_uncompressed_bytes_read"],output_bytes_returned=outputs.bytes_returned,
        wall_ns=time.perf_counter_ns()-WALL,cpu_ns=time.process_time_ns()-CPU,
        timing_scope="Script ledger start through stdout construction; Root H has whole-request timing.",
        first_failure=None if first is None else failure(first))
    print(json.dumps(stdout,sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
    check()
    return 0 if compared and first is None else 1


if __name__=="__main__":
    raise SystemExit(main())
