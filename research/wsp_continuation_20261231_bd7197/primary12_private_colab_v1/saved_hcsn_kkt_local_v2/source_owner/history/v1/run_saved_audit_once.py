"""Root-only one-process saved HCSN KKT audit. No proposer/model/SDK or child spawn."""
import time
START=time.monotonic()
import os,sys,signal,resource
def terminate(signum,unused):
    try:os.write(2,b"PRIMARY12_AUDIT_HARD_STOP; retain complete raw actual_once prefix\n")
    finally:os._exit(124 if signum in (signal.SIGALRM,signal.SIGTERM) else 125)
for _s in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM):
    signal.signal(_s,terminate)
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.setitimer(signal.ITIMER_REAL,max(.001,START+30-time.monotonic()))
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import argparse,hashlib,json,stat,types,traceback
from pathlib import Path

ROOT=Path("/workspace/scratch/bd719729a748/shadow_artifacts/primary12_saved_kkt_local_v1")
KEY="wsp-bd719729-primary12-hcsn-saved-kkt-local-once-v1"
ARCHIVE=Path("/workspace/scratch/bd719729a748/wsp_active_20270101/recovered_r29/Primary12_First_Run_Complete_Failure_v1.private.zip")
ARCHIVE_ID={"bytes":1592042,"sha256":"d91afbe430736aefd9d98c46ded79d2717832da2e1e4884a200edc813b292f93"}
PLAN_FREEZE_SHA="ce0cbfea8fbe916f04b3d2b5229840ccd44705d0b0199c40e1b7d6fb7f90f45c"
MODULES={
 "saved_custody":("source/saved_custody.py",8424,"d85d4e4747a676ad5fbf71ae831cc546b653ec10f57dae523a0b0767fca577e7"),
 "saved_kkt_core":("source/saved_kkt_core.py",17093,"babb8afb36bf36c6321421836b39c453f92ac8b79278f233d41d7732b44af5b2")}
RESOURCE={"work_wall_s":25,"process_alarm_direct_exit_s":30,"outer_SIGKILL_s":35,
 "cpu_soft_hard_s":[20,21],"address_space_bytes":256<<20,"cpu_cores":1,
 "input_read_bytes":128<<20,"output_bytes":8<<20,"file_bytes":4<<20,
 "record_bytes":2<<20,"output_files":64,"mathematical_records":1186}
READ_BYTES=0
def need(ok,msg):
    if not ok:raise ValueError(msg)
def due():
    need(time.monotonic()<START+25,"WORK_PREFIX_DEADLINE")
def cleanup_due():
    need(time.monotonic()<START+29.5,"FINALIZATION_DEADLINE")
def wire(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"DUPLICATE_JSON_KEY");out[k]=v
    return out
def parse(b):
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda s:(_ for _ in ()).throw(ValueError("NONFINITE_JSON")))
def descriptor(b):return {"bytes":len(b),"sha256":sha(b)}
def safe_rel(s):
    need(type(s) is str and 0<len(s)<=512 and "\0" not in s,"RELATIVE_PATH_TYPE")
    p=Path(s)
    need(not p.is_absolute() and p.as_posix()==s and all(x not in ("",".","..") for x in p.parts),"CANONICAL_RELATIVE_PATH")
    return p
def read_file(p,cap,clock=due):
    global READ_BYTES
    p=Path(p);need(p.is_absolute() and p.resolve(strict=True)==p,"CANONICAL_REGULAR_PATH")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and 0<=a.st_size<=cap,"REGULAR_FILE_SIZE")
        chunks=[];n=0
        while True:
            clock();b=os.read(fd,min(1<<20,cap-n+1))
            if not b:break
            n+=len(b);READ_BYTES+=len(b)
            need(n<=cap and READ_BYTES<=RESOURCE["input_read_bytes"],"READ_BYTE_LIMIT")
            chunks.append(b)
        z=os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
             (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and n==a.st_size,"STABLE_OPENED_FILE")
        return b"".join(chunks)
    finally:os.close(fd)
def bound(p,d,cap=4<<20,clock=due):
    need(type(d) is dict and type(d.get("bytes")) is int and type(d.get("sha256")) is str,"EXACT_DESCRIPTOR")
    b=read_file(p,cap,clock);need(descriptor(b)=={"bytes":d["bytes"],"sha256":d["sha256"]},"CONSUMED_BYTE_IDENTITY")
    return b
def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def verify_inventory(sf):
    need(type(sf.get("files")) is list and 1<=len(sf["files"])<=64,"FROZEN_SOURCE_COUNT")
    rows=sf["files"];seen=set();total=0;raws={}
    for d in rows:
        p=safe_rel(d["path"]);need(str(p) not in seen,"UNIQUE_FROZEN_PATH");seen.add(str(p))
        total+=d["bytes"];need(total<=2<<20,"SOURCE_BYTE_EXTENT")
        raws[str(p)]=bound(ROOT/p,d)
    need({"source/run_saved_audit_once.py","source/saved_custody.py","source/saved_kkt_core.py",
          "RUNTIME_BINDING.json","INPUT_BINDINGS.json","basis/SOURCE_PLAN_FREEZE.json"}<=seen,"OWNER_EXECUTION_CLOSURE")
    return raws
def runtime_check(env):
    need(env.get("schema")=="hepta.primary12-hcsn.local-runtime-binding.v1","RUNTIME_SCHEMA")
    need(sys.version==env["python_version"] and list(sys.version_info[:3])==env["version_info"]==
         [3,12,16] and sys.executable==env["nominal_executable"],"EXACT_INTERPRETER")
    need(str(Path(sys.executable).resolve(strict=True))==env["regular_executable"],"NOMINAL_TO_REGULAR_EXECUTABLE")
    leaf=os.readlink(sys.executable) if Path(sys.executable).is_symlink() else None
    need(leaf==env["nominal_executable_leaf_symlink"],"NOMINAL_EXECUTABLE_LINK_IDENTITY")
    need(sys.platform==env["platform"]=="linux" and sys.byteorder==env["byteorder"]=="little" and
         os.uname().machine==env["machine"]=="x86_64","HOST_ABI")
    flags={"isolated":sys.flags.isolated,"dont_write_bytecode":sys.flags.dont_write_bytecode,"optimize":sys.flags.optimize}
    need(flags==env["startup_flags"]=={"isolated":1,"dont_write_bytecode":1,"optimize":0} and
         list(sys.path)==env["startup_sys_path"],"ISOLATED_FROZEN_IMPORT_ROUTE")
    need(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_LIBRARY_PATH"),"NO_EXTERNAL_LOADER_OVERRIDE")
    rows=env["runtime_key_files"];need(type(rows) is list and 1<=len(rows)<=512,"RUNTIME_COUNT")
    seen=set();total=0
    for d in rows:
        p=d["path"];need(type(p) is str and p not in seen,"UNIQUE_RUNTIME_FILE");seen.add(p)
        total+=d["bytes"];need(total<=64<<20,"RUNTIME_BYTE_EXTENT")
        bound(Path(p),d,64<<20)
    need(len(rows)==env["runtime_key_file_count"] and total==env["runtime_key_file_bytes"],"RUNTIME_AGGREGATES")
    for name,module in tuple(sys.modules.items()):
        top=name.split(".")[0]
        need(top not in {"numpy","scipy","torch","jax","tensorflow","hepta","heptaruntime"},"NO_MODEL_OR_NUMERIC_FRAMEWORK_IMPORT")
        p=getattr(module,"__file__",None)
        if p and name!="__main__":
            need(Path(p).is_file(),"LOADED_MODULE_REQUIRES_REGULAR_FILE")
            q=str(Path(p).resolve(strict=True))
            need(q in seen,"LOADED_MODULE_FILE_NOT_BOUND")
    return {"files":len(rows),"bytes":total,"all_hashes_equal":True,"sys_path_equal":True,
            "cpu_affinity":sorted(os.sched_getaffinity(0)),"full_OS_or_atomic_filesystem_claim":False}
def outer_binding(env,args):
    pid=os.getppid()
    raw=Path("/proc/"+str(pid)+"/cmdline").read_bytes()
    need(0<len(raw)<=8192 and raw.endswith(b"\0"),"BOUND_OUTER_COMMAND")
    argv=[x.decode() for x in raw[:-1].split(b"\0")]
    expected=["/usr/bin/timeout","--signal=KILL","35s",env["nominal_executable"],
              "-I","-B",str(ROOT/"source/run_saved_audit_once.py"),
              "--admission",str(ROOT/"ROOT_ADMISSION.json"),"--admission-sha256",args.admission_sha256]
    need(argv==expected,"EXACT_ROOT_TIMEOUT_COMMAND")
    exe=Path("/proc/"+str(pid)+"/exe").resolve(strict=True)
    ds={d["path"]:d for d in env["runtime_key_files"]}
    need(str(exe) in ds and str(exe)==str(Path("/usr/bin/timeout").resolve(strict=True)),"BOUND_TIMEOUT_EXECUTABLE")
    bound(exe,ds[str(exe)],4<<20)
    need(env["timeout_version_stdout"].startswith("timeout (GNU coreutils) "),"OBSERVED_GNU_TIMEOUT")
    return {"pid_observed":pid,"argv":argv,"executable":ds[str(exe)],"SIGKILL_after_s":35,
            "outside_provider_observation_still_required":True}
class Output:
    def __init__(self,root):
        self.root=root;self.written=0;self.created=0
    def reserve(self,n,new=False):
        need(type(n) is int and 0<=n<=RESOURCE["file_bytes"],"OUTPUT_FILE_SIZE")
        need(self.written+n<=RESOURCE["output_bytes"],"OUTPUT_TOTAL_BYTE_LIMIT")
        if new:need(self.created<RESOURCE["output_files"],"OUTPUT_FILE_COUNT")
    def create(self,name,raw):
        cleanup_due();need(Path(name).name==name and type(raw) is bytes,"FLAT_OUTPUT")
        self.reserve(len(raw),True);p=self.root/name
        fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            view=memoryview(raw);done=0
            while done<len(raw):
                n=os.write(fd,view[done:]);need(n>0,"OUTPUT_WRITE_PROGRESS");done+=n
            os.fsync(fd)
        finally:os.close(fd)
        self.written+=len(raw);self.created+=1;fsync_dir(self.root)
        return {"path":name,**descriptor(raw)}
class Journal:
    ALLOWED={"ANCHOR_SLACK","POINT_SLACK","COMPLEMENTARITY","STATIONARITY","PRIMAL_DUAL"}
    def __init__(self,out):
        self.out=out;self.fd=None;self.part=-1;self.part_bytes=0;self.part_hash=None
        self.count=0;self.previous="0"*64;self.parts=[];self.events={}
        self.write_in_progress=False;self.close_failed=False;self.name=None
    def open_part(self):
        self.out.reserve(0,True);self.part+=1
        name="KKT_RECORDS."+format(self.part,"04d")+".private.jsonl"
        self.fd=os.open(self.out.root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        self.out.created+=1;self.part_bytes=0;self.part_hash=hashlib.sha256();self.name=name
        fsync_dir(self.out.root)
    def close_part(self):
        if self.fd is not None:
            fd=self.fd;self.fd=None
            try:os.fsync(fd)
            except BaseException:
                self.close_failed=True
                raise
            finally:os.close(fd)
            self.parts.append({"path":self.name,"bytes_after_last_successful_fsync":self.part_bytes,
                "sha256_of_completed_prefix":self.part_hash.hexdigest(),
                "whole_file_identity_confirmed":not self.write_in_progress})
            fsync_dir(self.out.root)
    def emit(self,event,payload):
        due();need(event in self.ALLOWED and type(payload) is dict and self.count<1186,"FIXED_MATH_RECORD")
        raw=wire({"schema":"hepta.primary12-hcsn.saved-kkt-record.v1","execution_id":KEY,
             "ordinal":self.count+1,"previous_record_sha256":self.previous,"event":event,"payload":payload})
        need(len(raw)<=RESOURCE["record_bytes"],"RECORD_BYTE_LIMIT");self.out.reserve(len(raw))
        if self.fd is None:self.open_part()
        if self.part_bytes+len(raw)>RESOURCE["file_bytes"]:
            self.close_part();self.open_part()
        self.write_in_progress=True
        view=memoryview(raw);done=0
        while done<len(raw):
            n=os.write(self.fd,view[done:]);need(n>0,"RECORD_WRITE_PROGRESS");done+=n
        os.fsync(self.fd)
        self.part_bytes+=len(raw);self.part_hash.update(raw)
        self.out.written+=len(raw);self.previous=sha(raw);self.count+=1
        self.events[event]=self.events.get(event,0)+1
        self.write_in_progress=False
    def close(self):
        self.close_part()
    def snapshot(self):
        return {"durable_records":self.count,"last_durable_chain":self.previous,
                "completed_event_counts":dict(self.events),"closed_parts":list(self.parts),
                "open_part":None if self.fd is None else {"path":self.name,"bytes_after_last_successful_fsync":self.part_bytes},
                "current_part_name":self.name,"part_close_failed":self.close_failed,
                "partial_trailing_record_possible":self.write_in_progress or self.close_failed}

def inventory(out):
    cleanup_due();items=[];total=0
    with os.scandir(out) as it:
        for e in it:
            need(len(items)<64,"FINAL_OUTPUT_FILE_COUNT")
            st=e.stat(follow_symlinks=False)
            need(stat.S_ISREG(st.st_mode) and not e.is_symlink(),"ONLY_REGULAR_OUTPUT_FILES")
            need(0<=st.st_size<=4<<20,"FINAL_OUTPUT_FILE_BYTES")
            total+=st.st_size;need(total<=8<<20,"FINAL_COMPLETE_OUTPUT_BYTE_LIMIT")
            b=read_file(Path(e.path),4<<20,cleanup_due)
            items.append({"path":e.name,**descriptor(b)})
    return sorted(items,key=lambda x:x["path"])
def load_new_module(name,raw):
    relative,size,digest=MODULES[name]
    need(descriptor(raw)=={"bytes":size,"sha256":digest},"UNCHANGED_AUDIT_MODULE")
    module=types.ModuleType("_primary12_"+name)
    module.__file__=str(ROOT/relative);module.__package__=""
    code=compile(raw,module.__file__,"exec",dont_inherit=True,optimize=0)
    exec(code,module.__dict__)
    need(module.__file__==str(ROOT/relative),"AUDIT_MODULE_FILE_IDENTITY")
    return module
def bindings(args):
    admission_raw=read_file(ROOT/"ROOT_ADMISSION.json",65536)
    need(sha(admission_raw)==args.admission_sha256 and len(args.admission_sha256)==64,"ROOT_ADMISSION_IDENTITY")
    ad=parse(admission_raw)
    need(ad.get("schema")=="hepta.primary12-hcsn.saved-domain-local-admission.v1" and
         ad.get("execution_id")==KEY and ad.get("root")==str(ROOT) and
         ad.get("saved_data_audit_admitted") is True and
         ad.get("model_or_original_science_admitted") is False and
         ad.get("automatic_retry") is False and ad.get("resources")==RESOURCE,"EXACT_ROOT_SAVED_ONLY_SCOPE")
    source_raw=read_file(ROOT/"SOURCE_FREEZE.json",65536)
    need(sha(source_raw)==ad["source_freeze_sha256"],"SOURCE_FREEZE_IDENTITY")
    sf=parse(source_raw)
    need(sf.get("schema")=="hepta.primary12-hcsn.saved-domain-owner-freeze.v1" and
         sf.get("execution_id")==KEY,"FROZEN_OWNER_SOURCE_SCHEMA")
    raws=verify_inventory(sf)
    need(sha(raws["basis/SOURCE_PLAN_FREEZE.json"])==PLAN_FREEZE_SHA,"UNCHANGED_SOURCE_PLAN")
    ib=parse(raws["INPUT_BINDINGS.json"])
    need(sha(raws["INPUT_BINDINGS.json"])==ad["input_bindings_sha256"] and
         ib.get("schema")=="hepta.primary12-hcsn.saved-audit-input-bindings.v1" and
         ib["outer_archive"]["local_path"]==str(ARCHIVE) and
         {k:ib["outer_archive"][k] for k in ("bytes","sha256")}==ARCHIVE_ID,"EXACT_SAVED_ARCHIVE_ROLE")
    env=parse(raws["RUNTIME_BINDING.json"])
    need(sha(raws["RUNTIME_BINDING.json"])==ad["runtime_binding_sha256"],"RUNTIME_BINDING_IDENTITY")
    review_raw=bound(ROOT/safe_rel(ad["source_review"]["path"]),ad["source_review"])
    review=parse(review_raw)
    need(review.get("schema")=="hepta.primary12-hcsn.saved-domain-owner-source-review.v1" and
         review.get("review_pass") is True and review.get("owner_source_eligible") is True and
         review.get("source_freeze_sha256")==sha(source_raw) and
         review.get("input_bindings_sha256")==ad["input_bindings_sha256"],"INDEPENDENT_OWNER_SOURCE_REVIEW")
    md_raw=bound(ROOT/safe_rel(ad["metadata_result"]["path"]),ad["metadata_result"])
    md=parse(md_raw)
    need(md.get("schema")=="hepta.primary12-hcsn.saved-domain-metadata.v1" and
         md.get("metadata_success") is True and md.get("source_freeze_sha256")==sha(source_raw) and
         md.get("input_bindings_sha256")==ad["input_bindings_sha256"] and
         md.get("runtime_binding_sha256")==ad["runtime_binding_sha256"] and
         md.get("original_archive")==ARCHIVE_ID and md.get("target_calls")==0,"ACTUAL_METADATA_RESULT")
    bound(ROOT/safe_rel(ad["metadata_external_observation"]["path"]),ad["metadata_external_observation"])
    need(ad.get("metadata_external_exit_verified_by_root") is True,"ACTUAL_METADATA_EXTERNAL_SUCCESS")
    observation=runtime_check(env)
    outer=outer_binding(env,args)
    ids={"source_freeze":descriptor(source_raw),"input_bindings":descriptor(raws["INPUT_BINDINGS.json"]),
         "runtime_binding":descriptor(raws["RUNTIME_BINDING.json"]),"root_admission":descriptor(admission_raw),
         "source_review":descriptor(review_raw),"metadata_result":descriptor(md_raw),
         "metadata_external_observation":ad["metadata_external_observation"]}
    return sf,raws,env,ids,observation,outer
def public_result(result,ids,journal,calls):
    return {"schema":"hepta.primary12-hcsn.saved-domain-public-result.v1","execution_id":KEY,
      "status":"COMPLETED_SAVED_ONLY_KKT_AUDIT","completed":True,
      "original_execution_status":"failed","original_failure_preserved":True,
      "audited_representation":"hcsn","audited_points":2,"EWMA":"NOT_INCLUDED",
      "continuous_KKT_on_saved_domain_verified":True,"L1_uniqueness":"NOT_ANALYZED",
      "L2_unique_on_saved_domain":True,"raw_input_to_domain_recomputed":False,
      "original_solver_calls":0,"original_checker_calls":0,"F32_rounding":0,
      "new_candidates":0,"model_forward_gradient":0,"task_RNG_calls":0,"SDK_VM_native":0,
      "stdlib_import_initialization_RNG_not_exhaustively_instrumented":True,
      "counts":result["counts"],"returned_rational_component_bit_peak":result["observed_Fraction_numerator_denominator_bit_peak"],
      "new_audit_entry_calls":calls,"durable_mathematical_records":journal.count,
      "bindings":ids,"actual_F64_readout_checked":False,"quality_or_NDU_improvement_claimed":False,
      "production_adoption_admitted":False,"authoritative_external_exit_still_required":True}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--admission",required=True)
    parser.add_argument("--admission-sha256",required=True)
    args=parser.parse_args()
    need(Path(__file__).resolve()==ROOT/"source/run_saved_audit_once.py" and
         Path(args.admission)==ROOT/"ROOT_ADMISSION.json" and ROOT.resolve(strict=True)==ROOT,"FIXED_OWNER_NAMESPACE")
    outpath=ROOT/"actual_once"
    need(not outpath.exists(),"CREATE_ONLY_NO_REENTRY")
    outpath.mkdir(mode=0o700);fsync_dir(ROOT)
    out=Output(outpath);journal=Journal(out)
    phase="binding";code=1;ids={};runtime_before=None;outer=None
    result=None;failure=None
    calls={"new_module_exec_attempted":0,"new_module_exec_completed":0,
           "saved_custody_attempted":0,"saved_custody_completed":0,
           "saved_KKT_attempted":0,"saved_KKT_completed":0}
    usage0=resource.getrusage(resource.RUSAGE_SELF)
    out.create("INTENT.json",wire({"schema":"hepta.primary12-hcsn.saved-domain-intent.v1",
      "execution_id":KEY,"root_admission_sha256":args.admission_sha256,
      "original_archive":ARCHIVE_ID,"original_execution_status":"failed",
      "resources":RESOURCE,"automatic_retry":False,"new_process_started":True,
      "CPU_measurement_origin":"process birth; wall origin is first module monotonic sample",
      "CPU_at_intent":usage0.ru_utime+usage0.ru_stime,
      "actual_external_exit_still_required":True,"production_adoption_admitted":False}))
    try:
        sf,raws,env,ids,runtime_before,outer=bindings(args)
        out.create("BINDINGS_BEFORE.json",wire({"bindings":ids,"runtime":runtime_before,"outer":outer,
           "original_failed_archive":ARCHIVE_ID,"target_calls_before":0}))
        phase="saved_archive_bytes"
        raw=bound(ARCHIVE,ARCHIVE_ID,2<<20)
        phase="new_audit_module_load"
        calls["new_module_exec_attempted"]+=1
        custody=load_new_module("saved_custody",raws["source/saved_custody.py"])
        calls["new_module_exec_completed"]+=1
        calls["new_module_exec_attempted"]+=1
        core=load_new_module("saved_kkt_core",raws["source/saved_kkt_core.py"])
        calls["new_module_exec_completed"]+=1
        need(custody.read_saved_archive.__code__.co_filename==str(ROOT/"source/saved_custody.py") and
             core.audit_saved_hcsn.__code__.co_filename==str(ROOT/"source/saved_kkt_core.py"),"ACTUAL_BOUND_FUNCTION_OBJECTS")
        phase="original_byte_and_chain_audit"
        calls["saved_custody_attempted"]+=1
        records,custody_report=custody.read_saved_archive(raw,due)
        calls["saved_custody_completed"]+=1
        out.create("BYTE_CUSTODY.json",wire(custody_report))
        phase="two_saved_HCSN_KKT_points"
        calls["saved_KKT_attempted"]+=1
        result=core.audit_saved_hcsn(records,journal.emit,due)
        calls["saved_KKT_completed"]+=1
        journal.close()
        need(journal.count==1186 and journal.events=={"ANCHOR_SLACK":379,"POINT_SLACK":758,
           "COMPLEMENTARITY":23,"STATIONARITY":24,"PRIMAL_DUAL":2},"EXACT_DURABLE_MATH_COUNTS")
        need(result.get("schema")=="hepta.primary12-hcsn.saved-domain-kkt-result.v1" and
             result.get("status")=="COMPLETED_SAVED_DOMAIN_AUDIT" and
             result.get("original_execution_status")=="failed" and
             result.get("raw_input_to_domain_reconstruction_performed") is False,"RESULT_SCOPE")
        phase="postcheck"
        verify_inventory(sf)
        runtime_after=runtime_check(env)
        need(runtime_after==runtime_before,"RUNTIME_OBSERVATION_UNCHANGED")
        bound(ARCHIVE,ARCHIVE_ID,2<<20)
        bound(ROOT/"ROOT_ADMISSION.json",ids["root_admission"],65536)
        need(os.getppid()==outer["pid_observed"],"SAME_LIVE_TIMEOUT_PARENT")
        due()
        out.create("POSTCHECK.json",wire({"source_inventory_unchanged":True,
           "runtime":runtime_after,"original_archive_unchanged":True,
           "saved_original_failure_unchanged":True,"new_candidates":0,
           "input_read_bytes_through_postcheck":READ_BYTES}))
        result.update({"execution_id":KEY,"bindings":ids,"new_entry_calls":dict(calls),
            "private_record_journal":journal.snapshot(),"outside_exit_required":True})
        out.create("RESULT.private.json",wire(result))
        pub=public_result(result,ids,journal,dict(calls))
        out.create("RESULT.public.json",wire(pub))
        due();phase="completed_saved_only";code=0
    except BaseException as exc:
        failure={"schema":"hepta.primary12-hcsn.saved-domain-failure.v1","execution_id":KEY,
            "phase":phase,"exception_type":type(exc).__name__,"message":str(exc)[:2048],
            "traceback":traceback.format_exc(limit=8)[-16000:],"calls":dict(calls),
            "durable_records_before_cleanup":journal.snapshot(),"bindings":ids,
            "original_execution_status":"failed","original_failure_preserved":True,
            "counts_are_completed_lower_bounds":True,
            "Fraction_operation_counts_on_failed_entry":"UNKNOWN_NOT_RECOVERED_FROM_RETURN",
            "no_retry":True,"collect_entire_raw_actual_once_even_without_terminal":True}
        code=1
    finally:
        try:journal.close()
        except BaseException as exc:
            code=1
            if failure is None:failure={"phase":"journal_close","error":repr(exc),"calls":dict(calls)}
        try:
            cleanup_due()
            if failure is not None:
                failure["durable_records_after_cleanup"]=journal.snapshot()
                out.create("FAILURE.private.json",wire(failure))
            listed=inventory(outpath)
            md=out.create("ARTIFACT_MANIFEST.private.json",wire({
                "schema":"hepta.primary12-hcsn.saved-domain-output-manifest.v1","execution_id":KEY,
                "scope":"All files before this manifest and TERMINAL; final whole-tree bound is checked afterwards.",
                "files":listed,"original_execution_status":"failed"}))
            usage=resource.getrusage(resource.RUSAGE_SELF)
            out.create("TERMINAL.json",wire({"schema":"hepta.primary12-hcsn.saved-domain-terminal.v1",
              "execution_id":KEY,"intended_exit_code":code,"audit_completed":code==0,
              "phase":phase,"calls":dict(calls),"journal":journal.snapshot(),
              "original_execution_status":"failed","output_manifest":md,
              "elapsed_before_terminal_fsync":time.monotonic()-START,
              "CPU_process_birth_to_before_terminal_fsync":usage.ru_utime+usage.ru_stime,
              "input_read_bytes_before_final_inventory":READ_BYTES,
              "cost_measurement_origins_differ_do_not_add":True,
              "authoritative_external_exit_still_required":True,"production_adoption_admitted":False}))
            final=inventory(outpath);fsync_dir(outpath);cleanup_due()
            usage=resource.getrusage(resource.RUSAGE_SELF)
            need(usage.ru_utime+usage.ru_stime<20,"FINAL_CPU_SUCCESS_BOUND")
            print(wire({"schema":"hepta.primary12-hcsn.saved-domain-local-exit.v1",
              "execution_id":KEY,"intended_exit_code":code,"audit_completed":code==0,
              "durable_mathematical_records":journal.count,"evidence_files":len(final),
              "evidence_bytes":sum(x["bytes"] for x in final),"input_read_bytes":READ_BYTES,
              "elapsed_after_final_fsync":time.monotonic()-START,
              "CPU_since_process_birth":usage.ru_utime+usage.ru_stime,
              "original_execution_status":"failed","outside_exit_required":True}).decode(),end="",flush=True)
        except BaseException as exc:
            try:os.write(2,("FINALIZATION_FAILED "+type(exc).__name__+"\n").encode())
            finally:code=1
    return code

if __name__=="__main__":
    raise SystemExit(main())
