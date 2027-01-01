#!/usr/bin/env python3
"""One process, one create-only 24-case execution. Definitions are not a dispatch."""
import os
import sys
import time
import signal
import resource

START_MONOTONIC=time.monotonic()
def terminate_now(signum,frame):
    os._exit(124 if signum==signal.SIGALRM else 152)
signal.signal(signal.SIGALRM,terminate_now)
signal.signal(signal.SIGXCPU,terminate_now)
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
INITIAL_SIGNAL_MASK=signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
signal.setitimer(signal.ITIMER_REAL,8.0)

import hashlib
import importlib
import json
import stat
import traceback
import types
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/"actual_once"
EXECUTION_ID="wsp-bd719729-ndu-planner-finite24-v1"
CASE_SOURCE_SHA="7caeb8b0cecaef93890ec169b6b091857a37571826dac7e1e6980288f81c772d"
FIXTURE_SHA="fb562c24facd469e4c76372538556862ff86d317dad350968ef7a316a6016552"
EXPECTED_SHA="b4a4a04d0587f51d879c13f9c34d2c77bd16367a870f33e331279f1a917a6e35"
RUNTIME_MODULES=("fractions","decimal","numbers","math","json","json.decoder",
                 "json.encoder","hashlib","os","pathlib","signal","resource",
                 "importlib.util","types","stat","traceback","_decimal","_hashlib","_json")
OUTPUT_LIMIT=1048576
RECORD_LIMIT=786432
FILE_LIMIT=65536
IO={"explicit_read_bytes":0,"explicit_write_bytes":0,
    "scope":"this runner's explicit byte helpers only; import internals excluded"}
COUNTS=None
SOURCE_LOAD_COUNTS={"compile_started":0,"compile_completed":0,"exec_started":0,"exec_completed":0}
OWNED=False
JOURNAL=None
JOURNAL_BYTES=0
JOURNAL_ROWS=0

def need(condition,message):
    if not condition: raise ValueError(message)

def deadline():
    need(time.monotonic()-START_MONOTONIC<8.0,"WALL_TRIGGER_REACHED")

def cpu_seconds():
    return time.process_time()  # from process creation, not START_MONOTONIC

def unique_object(pairs):
    result={}
    for k,v in pairs:
        need(k not in result,"DUPLICATE_JSON_KEY")
        result[k]=v
    return result

def no_float(value):
    raise ValueError("NONINTEGER_JSON_NUMBER")

def parse(data,math_only=False):
    kwargs={"object_pairs_hook":unique_object,"parse_constant":no_float}
    if math_only: kwargs["parse_float"]=no_float
    return json.loads(data.decode("utf-8"),**kwargs)

def data_json(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True,
                       allow_nan=False)+"\n").encode("ascii")

def file_hash(path,cap,return_bytes=False):
    path=Path(path)
    need(path.is_absolute(),"ABSOLUTE_PATH_REQUIRED")
    fd=os.open(str(path),os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        first=os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and 0<=first.st_size<=cap,"REGULAR_BOUNDED_INPUT")
        total=0; parts=[]; sha=hashlib.sha256()
        while True:
            deadline()
            chunk=os.read(fd,65536)
            if not chunk: break
            total+=len(chunk); IO["explicit_read_bytes"]+=len(chunk)
            need(IO["explicit_read_bytes"]<=150994944,"EXPLICIT_READ_BYTE_CAP")
            need(total<=cap,"INPUT_SIZE_GREW")
            sha.update(chunk)
            if return_bytes: parts.append(chunk)
        last=os.fstat(fd)
        need((first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns,first.st_ctime_ns)==
             (last.st_dev,last.st_ino,last.st_size,last.st_mtime_ns,last.st_ctime_ns) and
             total==first.st_size,"INPUT_IDENTITY_CHANGED")
        desc={"path":str(path),"bytes":total,"sha256":sha.hexdigest()}
        return (desc,b"".join(parts)) if return_bytes else desc
    finally:
        os.close(fd)

def match_descriptor(desc,cap,return_bytes=False):
    need(type(desc) is dict and set(desc)=={"path","bytes","sha256"} and
         type(desc["bytes"]) is int and 0<=desc["bytes"]<=cap,"DESCRIPTOR_FIELDS")
    observed=file_hash(desc["path"],cap,return_bytes)
    need((observed[0] if return_bytes else observed)==desc,"DESCRIPTOR_MISMATCH")
    return observed[1] if return_bytes else observed

def fsync_dir(path):
    fd=os.open(str(path),os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
    try: os.fsync(fd)
    finally: os.close(fd)

def write_new(name,value,cap=FILE_LIMIT):
    need(OWNED and Path(name).name==name,"OUTPUT_OWNERSHIP")
    data=data_json(value)
    need(len(data)<=cap,"OUTPUT_FILE_CAP")
    fd=os.open(str(OUT/name),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(data)
        while view:
            n=os.write(fd,view); need(n>0,"SHORT_WRITE"); view=view[n:]
            IO["explicit_write_bytes"]+=n
        os.fsync(fd)
    finally: os.close(fd)
    fsync_dir(OUT)
    return {"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def verify_source_freeze(wanted_sha):
    desc,raw=file_hash(ROOT/"SOURCE_FREEZE.json",32768,True)
    need(desc["sha256"]==wanted_sha,"SOURCE_FREEZE_SHA")
    freeze=parse(raw)
    need(freeze["schema"]=="hepta.ndu-planner-finite-source-freeze.v1" and
         freeze["execution_id"]==EXECUTION_ID,"SOURCE_FREEZE_IDENTITY")
    files=freeze["files"]
    need(type(files) is list and 1<=len(files)<=40,"SOURCE_FILE_COUNT")
    seen=set(); total=0; observed=[]
    for d in files:
        need(type(d) is dict and set(d)=={"path","bytes","sha256"},"SOURCE_DESCRIPTOR")
        p=Path(d["path"])
        need(not p.is_absolute() and ".." not in p.parts and "." not in p.parts and
             str(p)==d["path"] and str(p) not in seen,"SOURCE_RELATIVE_PATH")
        seen.add(str(p)); total+=d["bytes"]
        need(total<=1048576,"SOURCE_TOTAL_BYTE_CAP")
        got=file_hash(ROOT/p,262144)
        need(got["bytes"]==d["bytes"] and got["sha256"]==d["sha256"],"SOURCE_BYTE_IDENTITY")
        observed.append({"path":str(p),"bytes":got["bytes"],"sha256":got["sha256"]})
    required={"source/planner_bounds.py":CASE_SOURCE_SHA,"FIXED_INPUTS.json":FIXTURE_SHA,
              "EXPECTED_OUTCOMES.json":EXPECTED_SHA}
    for p,sha in required.items():
        need(any(d["path"]==p and d["sha256"]==sha for d in files),"ORIGINAL_INPUT_PIN")
    for p in ("source/run_once.py","source/fixture_checks.py","source/prepare_environment.py"):
        need(p in seen,"EXECUTION_SOURCE_CLOSURE")
    return freeze,observed

def runtime_observation():
    modules={}
    for name in RUNTIME_MODULES:
        obj=importlib.import_module(name)
        origin=getattr(obj,"__file__",None)
        if origin is not None:
            nominal=str(Path(origin).absolute())
            regular=str(Path(nominal).resolve(strict=True))
            modules[name]={"kind":"file","nominal":nominal,"regular":regular}
        else:
            modules[name]={"kind":"builtin_or_frozen","origin":getattr(obj.__spec__,"origin",None)}
    regular=str(Path(sys.executable).resolve(strict=True))
    return {"python_version":sys.version,"version_info":list(sys.version_info),
            "implementation":sys.implementation.name,"byteorder":sys.byteorder,
            "machine":os.uname().machine,"system":os.uname().sysname,
            "python_executable_nominal":sys.executable,"python_executable_regular":regular,
            "modules":modules}

def verify_environment(env):
    need(type(env) is dict and env["schema"]=="hepta.ndu-planner-finite-environment.v1"
         and env["execution_id"]==EXECUTION_ID,"ENVIRONMENT_SCHEMA")
    need(sys.flags.isolated==1 and sys.flags.dont_write_bytecode==1 and
         sys.flags.optimize==0,"REQUIRED_PYTHON_FLAGS")
    got=runtime_observation()
    need(got==env["runtime_identity"] and got["implementation"]=="cpython" and
         got["system"]=="Linux","ACTUAL_RUNTIME_IDENTITY")
    keys=env["runtime_key_files"]
    need(type(keys) is list and 1<=len(keys)<=64,"RUNTIME_KEYS_COUNT")
    required={got["python_executable_regular"]}
    required.update(x["regular"] for x in got["modules"].values() if x["kind"]=="file")
    need(all(type(d) is dict and set(d)=={"path","bytes","sha256"} for d in keys)
         and {d["path"] for d in keys}==required,"RUNTIME_KEY_EXACT_SET_BEFORE_READ")
    total=0; seen=set(); checked=[]
    for d in keys:
        need(d["path"] not in seen,"DUPLICATE_RUNTIME_PATH")
        seen.add(d["path"]); total+=d["bytes"]
        need(total<=67108864,"RUNTIME_KEY_TOTAL_CAP")
        checked.append(match_descriptor(d,33554432))
    required={got["python_executable_regular"]}
    required.update(x["regular"] for x in got["modules"].values() if x["kind"]=="file")
    need(seen==required,"RUNTIME_KEY_EXACT_SET")
    cpu=env["selected_cpu"]
    need(type(cpu) is int and cpu in os.sched_getaffinity(0),"FROZEN_CPU_AVAILABLE")
    os.sched_setaffinity(0,{cpu})
    need(os.sched_getaffinity(0)=={cpu},"ONE_CPU_AFFINITY")
    return {"runtime_identity":got,"runtime_key_files":checked,"selected_cpu":cpu,
            "key_binding_scope":"listed interpreter/module files; not a complete OS/libc dependency closure"}

def install_limited_audit():
    blocked=("numpy","torch","tensorflow","jax","random","secrets","socket","_socket",
             "ssl","requests","urllib.request","http","subprocess","multiprocessing","ctypes")
    def forbidden(name):
        return any(name==p or name.startswith(p+".") for p in blocked)
    need(not any(forbidden(n) for n in sys.modules),"FORBIDDEN_MODULE_ALREADY_LOADED")
    def audit(event,args):
        if event=="import" and args and forbidden(str(args[0])):
            raise RuntimeError("FORBIDDEN_IMPORT")
        if event.startswith(("socket.","subprocess.","ctypes.")) or event in (
            "os.system","os.fork","os.forkpty","os.posix_spawn","os.exec"):
            raise RuntimeError("FORBIDDEN_PROCESS_OR_NETWORK")
        if event=="open" and len(args)>=3 and type(args[2]) is int:
            flags=args[2]
            if flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                path=args[0]
                need(type(path) is str and Path(path).is_absolute() and
                     Path(path).parent==OUT,"WRITE_OUTSIDE_OWNED_OUTPUT")
    sys.addaudithook(audit)

def load_definitions(relative):
    desc,raw=file_hash(ROOT/relative,65536,True)
    module=types.ModuleType("finite_"+Path(relative).stem)
    module.__file__=str(ROOT/relative)
    SOURCE_LOAD_COUNTS["compile_started"]+=1
    code=compile(raw,str(ROOT/relative),"exec",dont_inherit=True,optimize=0)
    SOURCE_LOAD_COUNTS["compile_completed"]+=1
    SOURCE_LOAD_COUNTS["exec_started"]+=1
    exec(code,module.__dict__)
    SOURCE_LOAD_COUNTS["exec_completed"]+=1
    return module,desc

def inventory():
    rows=[]; total=0
    with os.scandir(OUT) as it:
        for item in it:
            need(len(rows)<8 and item.name==Path(item.name).name,"OUTPUT_NAMESPACE_CAP")
            info=item.stat(follow_symlinks=False)
            need(stat.S_ISREG(info.st_mode),"OUTPUT_NOT_REGULAR")
            limit=RECORD_LIMIT if item.name=="RECORDS.jsonl" else FILE_LIMIT
            need(info.st_size<=limit,"OUTPUT_MEMBER_BYTE_CAP")
            total+=info.st_size; rows.append({"path":item.name,"bytes":info.st_size})
    need(total<=OUTPUT_LIMIT,"OUTPUT_TREE_BYTE_CAP")
    return {"files":sorted(rows,key=lambda x:x["path"]),"total_bytes":total,
            "scope":"bounded lstat inventory; does not claim a self-containing hash manifest"}

def admission(argument):
    need(type(argument) is str and len(argument)==64 and
         all(x in "0123456789abcdef" for x in argument),"ADMISSION_SHA_ARGUMENT")
    d,raw=file_hash(ROOT/"ROOT_ADMISSION.json",65536,True)
    need(d["sha256"]==argument,"ROOT_ADMISSION_BYTES")
    a=parse(raw)
    wanted={"schema","execution_id","source_root","scope","source_freeze_sha256",
            "independent_review","environment","external_limit_binding",
            "component_execution_admitted","production_adoption_admitted","no_replay"}
    need(type(a) is dict and set(a)==wanted,"ADMISSION_FIELDS")
    need(a["schema"]=="hepta.ndu-planner-finite-root-admission.v1" and
         a["execution_id"]==EXECUTION_ID and a["source_root"]==str(ROOT) and
         a["scope"]=="FIXED_24_CASE_COMPONENT_ONLY","ADMISSION_SCOPE")
    need(a["component_execution_admitted"] is True and
         a["production_adoption_admitted"] is False and a["no_replay"] is True,
         "ROOT_NOT_ADMITTED")
    loaded={}
    for key,name in (("independent_review","INDEPENDENT_SOURCE_REVIEW.json"),
                     ("environment","ENVIRONMENT.json"),
                     ("external_limit_binding","EXTERNAL_LIMIT_BINDING.json")):
        need(a[key]["path"]==str(ROOT/name),"CONTROL_PATH_IDENTITY")
        loaded[key]=parse(match_descriptor(a[key],65536,True))
    review=loaded["independent_review"]
    need(review["schema"]=="hepta.ndu-planner-finite-source-review.v1" and
         review["review_pass"] is True and review["finite_component_source_eligible"] is True
         and review["scientific_execution_admitted"] is False
         and review["production_adoption_admitted"] is False,"INDEPENDENT_SOURCE_REVIEW")
    need(review["source_freeze_sha256"]==a["source_freeze_sha256"] and
         review["fixed_inputs_sha256"]==FIXTURE_SHA and
         review["expected_outcomes_sha256"]==EXPECTED_SHA,"REVIEW_SOURCE_BINDINGS")
    outer=loaded["external_limit_binding"]
    need(outer["schema"]=="hepta.ndu-planner-finite-external-limit.v1" and
         outer["execution_id"]==EXECUTION_ID and outer["source_root"]==str(ROOT),
         "EXTERNAL_LIMIT_IDENTITY")
    need(type(outer["independent_wall_limit_seconds"]) is int and
         outer["independent_wall_limit_seconds"]==10 and
         outer["applies_from"]=="TARGET_PROCESS_CREATION_THROUGH_EXIT" and
         outer["normal_route_plan_reviewed_by_root"] is True and
         outer["raw_actual_once_collection_required"] is True and
         outer["stdout_stderr_collection_required"] is True and
         outer["automatic_retry"] is False,"INDEPENDENT_OUTER_LIMIT_REQUIRED")
    match_descriptor(outer["plan_or_outer_contract_evidence"],262144)
    return a,loaded,d

def emit(record):
    global JOURNAL_BYTES,JOURNAL_ROWS
    need(JOURNAL is not None,"JOURNAL_NOT_OPEN")
    row={"sequence":JOURNAL_ROWS+1,**record}
    data=(json.dumps(row,sort_keys=True,separators=(",",":"),
                     ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
    need(len(data)<=32768 and JOURNAL_ROWS<100 and
         JOURNAL_BYTES+len(data)<=RECORD_LIMIT,"RECORD_BUDGET")
    view=memoryview(data)
    while view:
        n=os.write(JOURNAL,view); need(n>0,"JOURNAL_SHORT_WRITE"); view=view[n:]
        IO["explicit_write_bytes"]+=n
    os.fsync(JOURNAL)
    JOURNAL_BYTES+=len(data); JOURNAL_ROWS+=1

def main(argument):
    global OWNED,JOURNAL,COUNTS
    a,loaded,admission_descriptor=admission(argument)
    freeze,before_source=verify_source_freeze(a["source_freeze_sha256"])
    before_runtime=verify_environment(loaded["environment"])
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
        os.environ[name]="1"
    os.mkdir(OUT,0o700)  # existing directory is an irrevocable no-replay block
    OWNED=True
    fsync_dir(ROOT)
    intent=write_new("INTENT.json",{
        "schema":"hepta.ndu-planner-finite-intent.v1","execution_id":EXECUTION_ID,
        "root_admission":admission_descriptor,"source_freeze_sha256":a["source_freeze_sha256"],
        "input_sha256":FIXTURE_SHA,"expected_sha256":EXPECTED_SHA,
        "counts_state":"NO_TARGET_CALLS_YET","scope":"FINITE_CONDITIONAL_COMPONENT_ONLY",
        "initial_signal_mask":sorted(int(x) for x in INITIAL_SIGNAL_MASK),
        "unblocked_deadline_signals":["SIGALRM","SIGXCPU"],
        "limits":{"wall_alarm_trigger_seconds":8,"required_independent_outer_wall_seconds":10,
                  "cpu_soft_hard_seconds":[5,6],"address_space_bytes":268435456,
                  "output_tree_bytes":OUTPUT_LIMIT,"record_bytes":RECORD_LIMIT,
                  "record_count":100,"one_process":True,"one_cpu_affinity":True},
        "clock_scope":{"wall":"first module monotonic call; process startup covered externally",
                       "cpu":"whole process CPU since creation; not added to wall"},
        "external_truth":"This process checks a Root-bound plan; authoritative enforcement and exit remain external.",
        "production_adoption_admitted":False})
    install_limited_audit()
    fixtures=parse(file_hash(ROOT/"FIXED_INPUTS.json",131072,True)[1],math_only=True)
    expected=parse(file_hash(ROOT/"EXPECTED_OUTCOMES.json",32768,True)[1],math_only=True)
    checks,checks_descriptor=load_definitions("source/fixture_checks.py")
    COUNTS=checks.fresh_counts()
    validated=checks.validate_inputs(fixtures,expected)
    planner,planner_descriptor=load_definitions("source/planner_bounds.py")
    need(planner_descriptor["sha256"]==CASE_SOURCE_SHA,"ORIGINAL_MODULE_IDENTITY")
    JOURNAL=os.open(str(OUT/"RECORDS.jsonl"),
        os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    run_result=checks.run_fixed(planner,fixtures,expected,emit,COUNTS,deadline)
    os.fsync(JOURNAL)
    os.close(JOURNAL); JOURNAL=None
    fsync_dir(OUT)
    after_freeze,after_source=verify_source_freeze(a["source_freeze_sha256"])
    after_runtime=verify_environment(loaded["environment"])
    need(before_source==after_source and before_runtime==after_runtime,"POST_IDENTITY_MISMATCH")
    need(JOURNAL_ROWS==100 and COUNTS["records_durable"]==100,"JOURNAL_COUNT_MISMATCH")
    need(SOURCE_LOAD_COUNTS=={"compile_started":2,"compile_completed":2,"exec_started":2,"exec_completed":2},
         "SOURCE_LOAD_COUNT_MISMATCH")
    records=file_hash(OUT/"RECORDS.jsonl",RECORD_LIMIT)
    records["path"]="RECORDS.jsonl"
    result=write_new("RESULT.json",{
        "schema":"hepta.ndu-planner-finite-result.v1","status":"COMPONENT_CHECKS_COMPLETED",
        "execution_id":EXECUTION_ID,"source_freeze_sha256":a["source_freeze_sha256"],
        "fixed_inputs_sha256":FIXTURE_SHA,"expected_outcomes_sha256":EXPECTED_SHA,
        "checks":run_result,"validated_fixture_shape":validated,
        "explicit_frozen_module_compile_and_exec_count":2,
        "source_load_counter_scope":"explicit compile/exec of two frozen definition modules; entry and stdlib loading excluded",
        "source_load_counts":dict(SOURCE_LOAD_COUNTS),
        "source_and_listed_runtime_key_bytes_unchanged":True,
        "source_file_count":len(before_source),
        "listed_runtime_key_count":len(before_runtime["runtime_key_files"]),
        "runtime_binding_scope":before_runtime["key_binding_scope"],
        "records":records,
        "counts_not_instrumented":["Fraction internal operation count","internal intermediate bit peak"],
        "explicit_io_prefix":dict(IO),"cpu_seconds_from_process_start_prefix":cpu_seconds(),
        "wall_seconds_from_first_monotonic_prefix":time.monotonic()-START_MONOTONIC,
        "actual_model_forward_gradient_rng_H_SDK_VM_HIA_native_calls":0,
        "uses_cpython_and_stdlib_native_runtime_internals":True,
        "actual_financial_payoff_error_or_utility_improvement_established":False,
        "overall_success_requires_authoritative_external_exit_zero":True,
        "production_adoption_admitted":False})
    members=[intent,records,result]
    for member in members:
        observed=file_hash(OUT/member["path"],RECORD_LIMIT)
        need(observed["bytes"]==member["bytes"] and observed["sha256"]==member["sha256"],
             "OUTPUT_READBACK_IDENTITY")
    manifest=write_new("ARTIFACT_MANIFEST.json",{
        "schema":"hepta.ndu-planner-finite-artifacts.v1","execution_id":EXECUTION_ID,
        "members":members,
        "exclusions":"Manifest itself and later TERMINAL are bound by the external collector.",
        "failure_collection":"Collect the entire raw actual_once directory and stdout/stderr even without these files."})
    deadline()
    need(cpu_seconds()<5.0,"SUCCESS_CPU_LIMIT")
    terminal=write_new("TERMINAL.json",{
        "schema":"hepta.ndu-planner-finite-terminal.v1",
        "status":"WORKER_COMPLETION_RECORDED_PENDING_EXTERNAL_EXIT",
        "execution_id":EXECUTION_ID,"result":result,"artifact_manifest":manifest,
        "records_durable":JOURNAL_ROWS,"fixed_cases_passed":24,
        "cpu_seconds_from_process_start_prefix":cpu_seconds(),
        "wall_seconds_from_first_monotonic_prefix":time.monotonic()-START_MONOTONIC,
        "cost_intervals_are_not_additive":True,
        "independent_outer_exit_required":0,"production_adoption_admitted":False})
    final_inventory=inventory()
    need({x["path"] for x in final_inventory["files"]}==
         {"INTENT.json","RECORDS.jsonl","RESULT.json","ARTIFACT_MANIFEST.json","TERMINAL.json"},
         "SUCCESS_OUTPUT_NAMESPACE")
    fsync_dir(OUT); fsync_dir(ROOT)
    deadline()
    need(cpu_seconds()<5.0,"FINAL_SUCCESS_CPU_LIMIT")
    summary={"execution_id":EXECUTION_ID,"worker_exit_intended":0,
             "result":result,"terminal":terminal,"inventory":final_inventory,
             "explicit_io_final_prefix":dict(IO),
             "cpu_seconds_from_process_start_final_prefix":cpu_seconds(),
             "wall_seconds_from_first_monotonic_final_prefix":time.monotonic()-START_MONOTONIC,
             "authoritative_external_exit_still_required":True}
    output=data_json(summary)
    need(len(output)<=4096,"STDOUT_CAP")
    view=memoryview(output)
    while view:
        n=os.write(1,view); need(n>0,"STDOUT_SHORT_WRITE"); view=view[n:]
    return 0

def failure(error):
    global JOURNAL
    detail={"schema":"hepta.ndu-planner-finite-failure.v1","execution_id":EXECUTION_ID,
            "exception_type":type(error).__name__,"message":str(error)[:2048],
            "traceback":traceback.format_exc()[-12000:],
            "counts":COUNTS,"source_load_counts":dict(SOURCE_LOAD_COUNTS),
            "journal_durable_rows":JOURNAL_ROWS,
            "journal_durable_bytes":JOURNAL_BYTES,"explicit_io_prefix":dict(IO),
            "counts_scope":"boundary starts may precede actual function entry; completed/durable counters are lower bounds after interruption",
            "cpu_seconds_from_process_start_prefix":cpu_seconds(),
            "wall_seconds_from_first_monotonic_prefix":time.monotonic()-START_MONOTONIC,
            "no_retry":True,"earlier_result_or_terminal_does_not_override_external_failure":True,
            "production_adoption_admitted":False}
    if JOURNAL is not None:
        try: os.fsync(JOURNAL)
        except OSError: pass
        try: os.close(JOURNAL)
        except OSError: pass
        JOURNAL=None
    failure_descriptor=None
    if OWNED:
        try: failure_descriptor=write_new("FAILURE.json",detail)
        except BaseException: pass
    summary=data_json({"execution_id":EXECUTION_ID,"worker_exit_intended":1,
                       "error_type":type(error).__name__,"error":str(error)[:1024],
                       "failure_descriptor":failure_descriptor,
                       "raw_prefix_must_be_collected":True})
    try: os.write(2,summary)
    except OSError: pass
    return 1

if __name__=="__main__":
    try:
        need(len(sys.argv)==2,"ONE_ADMISSION_SHA_ARGUMENT")
        code=main(sys.argv[1])
    except BaseException as error:
        code=failure(error)
    raise SystemExit(code)
