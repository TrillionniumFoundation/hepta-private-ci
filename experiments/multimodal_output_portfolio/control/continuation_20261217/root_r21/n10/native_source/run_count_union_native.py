"""ROOT-dispatched native outer shell for exactly one frozen positive N10 proposal.
No private-result pins or H process/plan receipt are manufactured by this source.
The actual request, bootstrap and source closure must be frozen before dispatch.
"""
import argparse,hashlib,json,math,os,resource,signal,stat,sys,time,traceback,types
from pathlib import Path
ENTRY=time.monotonic()
START=ENTRY
SCHEMA="N10.original-native-single-candidate-request.v1"
RUNTIME_BYTES=36914
RUNTIME_SHA="1ba7eb6d194f7dda8b81bb7234ab5c4f4e6d960c3e68cd89ee0f4dc5836b0a22"
ADAPTER_BYTES=30633
ADAPTER_SHA="d1c037dfd0079b796b503f6f9971244275fe5e288558cbbcb9af276688cb0115"
INPUT_N8_SHA="e2c4ac6f5bb44ac9e0995234b43ec2e40b1c25cf626e7996f0f2e3abea102c1d"
OLD_TASK=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-policy-family-v1")

class BudgetStop(RuntimeError): pass

def need(value,why):
    if not value: raise ValueError(why)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def parse(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"duplicate frozen input key")
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def regular(path,maximum):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path and ".." not in path.parts,"ordinary canonical native file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as handle:
        a=os.fstat(handle.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=maximum,"bounded regular native file")
        raw=handle.read(maximum+1)
        b=os.fstat(handle.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
    need(stamp(a)==stamp(b)==stamp(path.stat()) and len(raw)==a.st_size,"stable complete native bytes")
    return raw

def library(name,raw,path):
    need(name not in sys.modules,"fresh ROOT native outer module")
    value=types.ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),"exec"),value.__dict__)
    return value

def alarm(_signal,_frame):
    raise BudgetStop("unchanged original native whole-job CPU/wall boundary")

def compile_complete_sources(spec,runtime):
    old_raw=runtime.read_pin(spec["n8_original_input"])
    need(len(old_raw)==23302 and sha(old_raw)==INPUT_N8_SHA,"whole original N8 qualification request")
    old=parse(old_raw)
    files=list(old["sources"].values())+list(old["event_sources"].values())+[
        old["anchor"]["wrapper_source"]]+list(spec["native_sources"].values())+[
        spec["source_closure"]["private_protocol"]]
    unique={}
    for pin in files:
        key=pin["path"]
        previous=unique.setdefault(key,pin)
        need((previous["bytes"],previous["sha256"])==(pin["bytes"],pin["sha256"]),"one identity per source path")
    need(len(unique)==29,"complete original26 plus adapter/outer/protocol source closure")
    records=[]
    for path,pin in sorted(unique.items()):
        body=runtime.read_pin(pin)
        compile(body,path,"exec",dont_inherit=True)
        records.append(dict(path=path,bytes=len(body),sha256=sha(body)))
    return runtime.json("COMPLETE_SOURCE_SYNTAX_QUALIFICATION.json",dict(
        schema="N10.native-whole-source-syntax-qualification.v1",sources=records,
        whole_source_files_verified_and_compiled=29,source_execution_not_claimed_by_compile=True,
        optimizer_invocations=0,model_invocations=0))


def publish(runtime,result,status,error,input_sha,exit_code,source_pin):
    runtime.publishing=True
    signal.setitimer(signal.ITIMER_REAL,max(.01,runtime.budget["publish_wall"]-(time.monotonic()-START)))
    counts=runtime.progress.get("N10_final_prefix_counts")
    count_pin=runtime.json("NATIVE_FINAL_OPERATION_PREFIX.json",dict(
        schema="N10.native-final-prefix-publication.v1",complete_snapshot=counts,
        full_tree_and_cache=runtime.progress.get("N10_full_and_cache_counts",{}),
        paths=runtime.progress.get("N10_path_counts",{}),
        bank_admission_decode=runtime.progress.get("bank_admission_decode_counts",{}),
        refused_extra_operation=runtime.progress.get("N10_refused_extra_operation"),
        no_model_work_implied_when_admission_failed_before_modules=counts is None and
            not runtime.progress.get("N10_full_and_cache_counts"),
        new_solver_calls=0,new_raw_encoder_forwards=0,new_VJP=0,extra_zero_model_calls=0,
        failed_entered_returned_prefix_retained=True))
    timing=runtime.json("NATIVE_RUNTIME.json",dict(
        schema="N10.original-native-single-candidate-runtime.v1",
        whole_cgroup_CPU_seconds=runtime.cpu(),wall_seconds_since_bootstrap=time.monotonic()-START,
        process_CPU_seconds=time.process_time(),
        peak_parent_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        full_input_read_calls=runtime.read_calls,full_input_bytes=runtime.input_bytes,
        budget=runtime.budget,phases=runtime.phases,progress=runtime.progress,
        observation_scope="before final RESULT/MANIFEST; actual H terminal still authoritative",
        final_native_CPU_seconds=None,final_native_wall_seconds=None))
    r=runtime.json("RESULT.json",dict(schema=SCHEMA+".result",status=status,exit_code=exit_code,
        input_sha256=input_sha,error=error,result=result,operation_prefix=count_pin,
        native_runtime=timing,source_qualification=source_pin,
        independent_cold_pass_claimed=False,automatic_adoption=False))
    m=runtime.json("MANIFEST.json",dict(schema=SCHEMA+".manifest",functional_complete=status=="complete",
        original_exit_code=exit_code,files=list(runtime.files),payload_bytes=runtime.output_bytes,result=r,
        failed_original_prefix_retention_attempted=True,
        scientific_success_requires_original_native_guards_and_independent_cold=True,
        complete_project_blocker_closure_claimed=False))
    print(canonical(dict(status=status,result=r,manifest=m,
        actual_warm_scientific_eligible=bool(result and result.get("scientific_eligible")),
        independent_cold_pending=True)).decode().strip(),flush=True)


def main():
    global START
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--input-sha256",required=True)
    args=parser.parse_args()
    runtime=result=error=source_pin=None
    status,code="failed",1
    os.umask(0o077)
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    try:
        need(sys.flags.isolated==1 and sys.dont_write_bytecode,
             "same original isolated and no-bytecode Python invocation")
        raw=regular(args.input,1048576)
        need(sha(raw)==args.input_sha256,"whole ROOT-frozen native request")
        spec=parse(raw)
        root=Path(spec["task_root"])
        need(spec["schema"]==SCHEMA and spec["phase"]=="warm" and
             spec["binding_state"]=="frozen_actual_positive_private_return" and
             root.parent==Path("/home/qian-qi/HeptaRuntimeTasks") and root!=OLD_TASK and
             root.name.startswith("ndu-count-union-native-") and
             Path(args.input)==root/"INPUT.json" and
             Path(__file__).resolve()==root/"source"/"run_count_union_native.py" and
             spec["output_root"]==str(root/"actual_one") and spec["cpu_affinity"]==[5] and
             set(spec["native_sources"])=={"count_union_native_adapter.py","run_count_union_native.py"},
             "fresh dedicated ROOT task; pending return templates cannot execute")
        for name,pin in spec["native_sources"].items():
            need(Path(pin["path"])==root/"source"/name,"dedicated native source path")
        entry_pin=spec["native_sources"]["run_count_union_native.py"]
        entry_raw=regular(entry_pin["path"],262144)
        need(len(entry_raw)==entry_pin["bytes"] and sha(entry_raw)==entry_pin["sha256"],"whole own outer source pin")
        boot_raw=regular(root/"ROOT_BOOTSTRAP.json",262144)
        boot=parse(boot_raw)
        need(boot["schema"]=="N10.actual-native-bootstrap.v1" and
             boot["input_sha256"]==args.input_sha256 and boot["native_source_pins"]==spec["native_sources"] and
             boot["all_staged_files_whole_readback"] is True and
             type(boot["bootstrap_start_monotonic"]) is float and math.isfinite(boot["bootstrap_start_monotonic"]) and
             0<boot["bootstrap_start_monotonic"]<=ENTRY,
             "actual same-unit bootstrap, source verification and real start clock")
        START=boot["bootstrap_start_monotonic"]
        rpin=spec["source_closure"]["original_runtime"]
        rraw=regular(rpin["path"],262144)
        need((len(rraw),sha(rraw))==(RUNTIME_BYTES,RUNTIME_SHA) and
             (rpin["bytes"],rpin["sha256"])==(RUNTIME_BYTES,RUNTIME_SHA),"unchanged original bounded Runtime source")
        R=library("N10_ROOT_original_runtime",rraw,rpin["path"]);R.START=START
        need(spec["budget"]==R.BUDGETS["warm"],"original warm envelope not enlarged")
        signal.setitimer(signal.ITIMER_REAL,max(.01,1200-(time.monotonic()-START)))
        resource.setrlimit(resource.RLIMIT_CPU,(930,931));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        class NativeRuntime(R.Runtime):
            def check(self):
                try: super().check()
                except ValueError as failure: raise BudgetStop(str(failure)) from failure
        runtime=NativeRuntime(spec,raw)
        need(runtime.cgroup.name==boot["own_unit"],"same actual ROOT bootstrap and native H unit")
        runtime.remember(rpin["path"],rraw)
        runtime.remember(root/"ROOT_BOOTSTRAP.json",boot_raw)
        runtime.remember(entry_pin["path"],entry_raw)
        with runtime.phase("whole_source_syntax","full original26 plus3 new whole source files"):
            source_pin=compile_complete_sources(spec,runtime)
        apin=spec["native_sources"]["count_union_native_adapter.py"]
        araw=runtime.read_pin(apin)
        need((len(araw),sha(araw))==(ADAPTER_BYTES,ADAPTER_SHA),"frozen source-only native adapter")
        adapter=library("N10_ROOT_single_candidate_adapter",araw,apin["path"])
        result=adapter.run_single_warm(spec,runtime)
        with runtime.phase("postimages","every complete admitted input and created evidence unchanged"):
            runtime.postimages()
        status,code="complete",0
    except BaseException as failure:
        error=dict(type=type(failure).__name__,message=str(failure),traceback=traceback.format_exc()[-16000:])
    finally:
        if runtime is not None:
            try: publish(runtime,result,status,error,args.input_sha256,code,source_pin)
            except BaseException as failure:
                print(canonical(dict(publication_failed=str(failure),original_exit=code,
                    actual_native_scientific_success_not_inferred=True)).decode().strip(),flush=True)
                code=code or 1
        else:
            print(canonical(dict(admission_failed_before_output=True,error=error)).decode().strip(),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    return code

if __name__=="__main__":
    raise SystemExit(main())
