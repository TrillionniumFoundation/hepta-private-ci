#!/usr/bin/env python3
"""Dedicated-process owner for exactly 20 frozen scalar NDU cases; no dispatch on import."""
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
EXPECTED_ROOT=Path("/dev/shm/bd719729_wsp/scalar_affine_ndu_fixed20_local_v1")
OUT=ROOT/"actual_once"
EXECUTION_ID="wsp-bd719729-scalar-affine-ndu-fixed20-local-v1"
FIXTURE_FREEZE_SHA="1cabf385dec5399cce47c01036fdf6a79c8f680d0f0744b406fa2bf741e237f2"
ORIGINAL_SOURCE_TREE="1e078c813645ebc4dc30f15922aa2ae5dd48b3b6"
CASE_JSON_SHA="7a7b24b722c7ee67bc246dba6f6e24735580caabd72e68839cf9eec2e0230b08"
FIXTURE_MODULE_SHA="303f724d28808e85b65640da4d47ed48f79fdde7ad36c0dda55381ae4074c450"
AFFINE_SHA="102a7d48531e72ee3f6ad4a7b3f632c5f89bc8faa2a41f5e098e02b1ca33475e"
SCALAR_SHA="c7804180426bc2648fce37000ecf2dc43bb1c451d2678659d31516c86446e6ce"
CASE_IDS=("S01","S02","S03","S04","S05","S06","S07","S08","S09","S10",
          "S11","S12","S13","S14","E01","E02","E03","R01","R02","R03")
RUNTIME_MODULES=("fractions","decimal","numbers","math","json","json.decoder",
                 "json.encoder","hashlib","os","pathlib","signal","resource",
                 "importlib.util","types","stat","traceback","_decimal","_hashlib","_json")
OUTPUT_LIMIT=2097152
RECORD_LIMIT=1048576
FILE_LIMIT=65536
IO={"explicit_read_bytes":0,"explicit_write_bytes":0,
    "scope":"this runner's explicit byte helpers only; import internals excluded"}
COUNTS=None
SOURCE_LOAD_COUNTS={"compile_started":0,"compile_completed":0,"exec_started":0,"exec_completed":0}
OWNED=False
JOURNAL=None
JOURNAL_BYTES=0
JOURNAL_ROWS=0
FROZEN={}
MODULES={}
FIXTURE_BOUNDARY={"entry_attempts":0,"entry_completed":0,"last_emitted_counts":None}
OBSERVED={"case_records":0,"checked_returns":0,"expected_rejections":0,
          "maximizer_API_outcome_records":0,"maximizer_returns":0,
          "radical_API_outcome_records":0,"radical_returns":0,
          "internal_derivative_sign_calls_reported":0,
          "internal_bisection_comparisons_reported":0,
          "internal_objective_difference_calls_reported":0,
          "internal_F32_decodes_reported":0}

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
    need(freeze["schema"]=="hepta.scalar-affine-ndu.fixed20-owner-source-freeze.v1" and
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
    required={"upstream/ORACLE_SOURCE_FREEZE.json":FIXTURE_FREEZE_SHA,
              "upstream/ORACLE_CASES.json":CASE_JSON_SHA,
              "upstream/oracle_source/fixed_scalar_cases.py":FIXTURE_MODULE_SHA,
              "upstream/reviewed_originals/source/exact_affine_planner.py":AFFINE_SHA,
              "upstream/reviewed_originals/source/scalar_affine_ndu.py":SCALAR_SHA}
    for p,sha in required.items():
        need(any(d["path"]==p and d["sha256"]==sha for d in files),"ORIGINAL_INPUT_PIN")
    for p in ("source/run_once.py","source/prepare_environment.py"):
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
    need(type(env) is dict and env["schema"]=="hepta.scalar-affine-ndu.fixed20-owner-environment.v1"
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

def read_frozen(relative,cap=262144):
    need(relative in FROZEN,"UNBOUND_SOURCE_CONSUMPTION")
    desc,raw=file_hash(ROOT/relative,cap,True)
    expected=FROZEN[relative]
    need(desc["bytes"]==expected["bytes"] and desc["sha256"]==expected["sha256"],
         "CONSUMED_FROZEN_BYTES")
    return desc,raw

def load_definitions(relative,name):
    need(name not in sys.modules and name not in MODULES,"MODULE_NAME_ALREADY_PRESENT")
    desc,raw=read_frozen(relative,65536)
    module=types.ModuleType(name)
    module.__file__=str(ROOT/relative)
    SOURCE_LOAD_COUNTS["compile_started"]+=1
    code=compile(raw,str(ROOT/relative),"exec",dont_inherit=True,optimize=0)
    SOURCE_LOAD_COUNTS["compile_completed"]+=1
    sys.modules[name]=module
    MODULES[name]=(module,relative,desc)
    SOURCE_LOAD_COUNTS["exec_started"]+=1
    exec(code,module.__dict__)
    SOURCE_LOAD_COUNTS["exec_completed"]+=1
    need(sys.modules.get(name) is module and module.__file__==str(ROOT/relative),
         "LOADED_MODULE_EXACT_PATH")
    return module

def verify_module_links():
    for name,(module,relative,desc) in MODULES.items():
        need(sys.modules.get(name) is module and module.__file__==str(ROOT/relative),
             "LOADED_MODULE_IDENTITY_CHANGED")
    a=MODULES["exact_affine_planner"][0]
    q=MODULES["scalar_affine_ndu"][0]
    need(q.nonnegative_f32_value is a.nonnegative_f32_value and
         q.MAX_F32_WORD==a.MAX_F32_WORD,"ORIGINAL_IMPORT_BINDING")

def verify_original_package():
    _,raw=read_frozen("upstream/ORACLE_SOURCE_FREEZE.json",32768)
    fixture=parse(raw)
    need(fixture["schema"]=="hepta.scalar-affine-ndu.fixed20-source-freeze.v1" and
         fixture["file_count"]==10 and len(fixture["files"])==10 and
         fixture["fixed_cases"]==20 and fixture["expected_returns"]==17 and
         fixture["expected_rejections"]==3,"ORIGINAL_FIXTURE_FREEZE")
    for row in fixture["files"]:
        relative="upstream/"+row["path"]
        need(relative in FROZEN and row["bytes"]==FROZEN[relative]["bytes"] and
             row["sha256"]==FROZEN[relative]["sha256"],"ORIGINAL_FREEZE_CLOSURE")
    _,raw=read_frozen("upstream/review/INDEPENDENT_SOURCE_REVIEW.json",16384)
    review=parse(raw)
    need(review["schema"]=="hepta.scalar-affine-ndu.independent-source-review.v1" and
         review["review_pass"] is True and review["scientific_execution_admitted"] is False
         and review["original_source_tree"]==ORIGINAL_SOURCE_TREE,"ORIGINAL_PEER_REVIEW")
    _,raw=read_frozen("upstream/ORACLE_CASES.json",16384)
    spec=parse(raw,math_only=True)
    need(spec["schema"]=="hepta.scalar-affine-ndu.hand-oracles.v1" and
         spec["case_count"]==20 and tuple(x["id"] for x in spec["cases"])==CASE_IDS and
         spec["actual_observations"] is None and spec["scientific_execution_admitted"] is False,
         "FIXED_HAND_SPEC")
    return spec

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
    need(ROOT==EXPECTED_ROOT and ROOT.is_dir() and ROOT.resolve()==ROOT,"NEW_DEV_SHM_SOURCE_ROOT")
    d,raw=file_hash(ROOT/"ROOT_ADMISSION.json",65536,True)
    need(d["sha256"]==argument,"ROOT_ADMISSION_BYTES")
    a=parse(raw)
    wanted={"schema","execution_id","source_root","scope","source_freeze_sha256",
            "independent_review","environment","external_limit_binding",
            "component_execution_admitted","production_adoption_admitted","no_replay"}
    need(type(a) is dict and set(a)==wanted,"ADMISSION_FIELDS")
    need(a["schema"]=="hepta.scalar-affine-ndu.fixed20-owner-root-admission.v1" and
         a["execution_id"]==EXECUTION_ID and a["source_root"]==str(ROOT) and
         a["scope"]=="FIXED_20_SCALAR_NDU_CASE_COMPONENT_ONLY","ADMISSION_SCOPE")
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
    need(review["schema"]=="hepta.scalar-affine-ndu.fixed20-owner-source-review.v1" and
         review["review_pass"] is True and review["owner_source_eligible"] is True
         and review["scientific_execution_admitted"] is False
         and review["production_adoption_admitted"] is False,"INDEPENDENT_SOURCE_REVIEW")
    need(review["source_freeze_sha256"]==a["source_freeze_sha256"] and
         review["original_fixture_freeze_sha256"]==FIXTURE_FREEZE_SHA and
          review["fixed_cases_sha256"]==CASE_JSON_SHA and
          review["fixture_module_sha256"]==FIXTURE_MODULE_SHA,"REVIEW_SOURCE_BINDINGS")
    outer=loaded["external_limit_binding"]
    need(outer["schema"]=="hepta.scalar-affine-ndu.fixed20-owner-external-limit.v1" and
         outer["execution_id"]==EXECUTION_ID and outer["source_root"]==str(ROOT),
         "EXTERNAL_LIMIT_IDENTITY")
    need(type(outer["independent_wall_limit_seconds"]) is int and
         outer["independent_wall_limit_seconds"]==10 and
         outer["applies_from"]=="TARGET_PROCESS_CREATION_THROUGH_EXIT" and
         outer["local_outer_reviewed_by_root"] is True and
         outer["raw_actual_once_collection_required"] is True and
         outer["stdout_stderr_collection_required"] is True and
         outer["automatic_retry"] is False,"INDEPENDENT_OUTER_LIMIT_REQUIRED")
    match_descriptor(outer["plan_or_outer_contract_evidence"],262144)
    return a,loaded,d

def emit(record):
    global JOURNAL_BYTES,JOURNAL_ROWS
    need(JOURNAL is not None and JOURNAL_ROWS<20,"JOURNAL_NOT_OPEN_OR_CASE_CAP")
    need(type(record) is dict and record.get("id")==CASE_IDS[JOURNAL_ROWS],
         "FIXED_EMIT_ORDER")
    row={"sequence":JOURNAL_ROWS+1,**record}
    data=(json.dumps(row,sort_keys=True,separators=(",",":"),
                     ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
    need(len(data)<=65536 and JOURNAL_BYTES+len(data)<=RECORD_LIMIT,"RECORD_BUDGET")
    view=memoryview(data)
    while view:
        n=os.write(JOURNAL,view); need(n>0,"JOURNAL_SHORT_WRITE"); view=view[n:]
        IO["explicit_write_bytes"]+=n
    os.fsync(JOURNAL)
    JOURNAL_BYTES+=len(data); JOURNAL_ROWS+=1
    FIXTURE_BOUNDARY["last_emitted_counts"]=dict(record["counts"])
    OBSERVED["case_records"]+=1
    group="radical" if record["id"].startswith("R") else "maximizer"
    OBSERVED[group+"_API_outcome_records"]+=1
    if record["status"]=="CHECKED_RETURN":
        OBSERVED["checked_returns"]+=1
        OBSERVED[group+"_returns"]+=1
        result=record["actual_result"]
        if group=="maximizer":
            counts=result["counts"]
            need(set(counts)=={"derivative_sign_calls","bisection_comparisons",
                              "objective_difference_calls","F32_decodes"} and
                 all(type(x) is int and x>=0 for x in counts.values()),
                 "REPORTED_INTERNAL_COUNT_FIELDS")
            for source_key,target_key in (
                ("derivative_sign_calls","internal_derivative_sign_calls_reported"),
                ("bisection_comparisons","internal_bisection_comparisons_reported"),
                ("objective_difference_calls","internal_objective_difference_calls_reported"),
                ("F32_decodes","internal_F32_decodes_reported")):
                OBSERVED[target_key]+=counts[source_key]
        else:
            need(type(result) is int and result in (-1,0,1),"RADICAL_SIGN_RETURN")
    elif record["status"]=="EXPECTED_REJECTION":
        OBSERVED["expected_rejections"]+=1
    else:
        need(record["status"]=="ORACLE_CHECK_FAILED","EMIT_STATUS")

def main(argument):
    global OWNED,JOURNAL,COUNTS,FROZEN
    a,loaded,admission_descriptor=admission(argument)
    freeze,before_source=verify_source_freeze(a["source_freeze_sha256"])
    FROZEN={x["path"]:x for x in before_source}
    before_runtime=verify_environment(loaded["environment"])
    spec=verify_original_package()
    os.mkdir(OUT,0o700)
    OWNED=True
    fsync_dir(ROOT)
    intent=write_new("INTENT.json",{
        "schema":"hepta.scalar-affine-ndu.fixed20-owner-intent.v1","execution_id":EXECUTION_ID,
        "root_admission":admission_descriptor,"source_freeze_sha256":a["source_freeze_sha256"],
        "original_fixture_freeze_sha256":FIXTURE_FREEZE_SHA,"fixed_cases_sha256":CASE_JSON_SHA,
        "counts_state":"NO_TARGET_MODULE_LOADED_OR_CASE_CALLED",
        "initial_signal_mask":sorted(int(x) for x in INITIAL_SIGNAL_MASK),
        "limits":{"wall_alarm_trigger_seconds":8,"independent_outer_wall_seconds":10,
                  "cpu_soft_hard_seconds":[5,6],"address_space_bytes":268435456,
                  "individual_file_bytes":1048576,"output_tree_bytes":OUTPUT_LIMIT,
                  "record_file_bytes":RECORD_LIMIT,"record_line_bytes":65536,
                  "case_records":20,"one_process":True,"one_cpu_affinity":True},
        "counter_scope":"20 direct API outcomes are separate from returned maximizer internal comparisons/decodes; radical recursion and rejected internals are not instrumented.",
        "external_truth":"Root-bound outer contract must be independently enforced; actual exit remains external.",
        "production_adoption_admitted":False})
    install_limited_audit()
    affine=load_definitions("upstream/reviewed_originals/source/exact_affine_planner.py",
                            "exact_affine_planner")
    scalar=load_definitions("upstream/reviewed_originals/source/scalar_affine_ndu.py",
                            "scalar_affine_ndu")
    fixture=load_definitions("upstream/oracle_source/fixed_scalar_cases.py",
                             "fixed_scalar_cases")
    verify_module_links()
    JOURNAL=os.open(str(OUT/"RECORDS.jsonl"),
        os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    FIXTURE_BOUNDARY["entry_attempts"]+=1
    COUNTS=fixture.execute_fixed_cases(scalar,emit)
    FIXTURE_BOUNDARY["entry_completed"]+=1
    os.fsync(JOURNAL); os.close(JOURNAL); JOURNAL=None
    fsync_dir(OUT)
    need(COUNTS=={"cases_started":20,"cases_completed":20,"returned":17,
                 "expected_rejections":3,"case_records_persisted":20},"FIXTURE_FINAL_COUNTS")
    need(JOURNAL_ROWS==20 and FIXTURE_BOUNDARY["entry_attempts"]==1 and
         FIXTURE_BOUNDARY["entry_completed"]==1,"ONE_COMPONENT_CALL_AND_20_RECORDS")
    expected_observed={"case_records":20,"checked_returns":17,"expected_rejections":3,
        "maximizer_API_outcome_records":17,"maximizer_returns":14,
        "radical_API_outcome_records":3,"radical_returns":3,
        "internal_objective_difference_calls_reported":8}
    need(all(OBSERVED[k]==v for k,v in expected_observed.items()) and
         0<=OBSERVED["internal_bisection_comparisons_reported"]<=124 and
         0<=OBSERVED["internal_derivative_sign_calls_reported"]<=143 and
         0<OBSERVED["internal_F32_decodes_reported"]<=173,
         "OBSERVED_RETURNED_COUNT_BOUNDS")
    verify_module_links()
    _,after_source=verify_source_freeze(a["source_freeze_sha256"])
    after_runtime=verify_environment(loaded["environment"])
    need(before_source==after_source and before_runtime==after_runtime,"POST_IDENTITY_MISMATCH")
    need(SOURCE_LOAD_COUNTS=={"compile_started":3,"compile_completed":3,
        "exec_started":3,"exec_completed":3},"EXPLICIT_DEFINITION_LOAD_COUNTS")
    records=file_hash(OUT/"RECORDS.jsonl",RECORD_LIMIT); records["path"]="RECORDS.jsonl"
    result=write_new("RESULT.json",{
        "schema":"hepta.scalar-affine-ndu.fixed20-owner-result.v1",
        "status":"FIXED_20_CASES_COMPLETED_PENDING_EXTERNAL_EXIT","execution_id":EXECUTION_ID,
        "source_freeze_sha256":a["source_freeze_sha256"],
        "original_fixture_freeze_sha256":FIXTURE_FREEZE_SHA,"fixed_cases_sha256":CASE_JSON_SHA,
        "fixture_counts":COUNTS,"fixture_entry_boundary":dict(FIXTURE_BOUNDARY),
        "observed_returned_object_counts":dict(OBSERVED),
        "source_load_counts":dict(SOURCE_LOAD_COUNTS),
        "source_load_scope":"Explicit compile/exec of three frozen definition modules; entry/stdlib loading excluded.",
        "module_bindings":[{"module":n,"path":str(ROOT/r),"bytes":d["bytes"],"sha256":d["sha256"]}
                           for n,(m,r,d) in MODULES.items()],
        "source_and_listed_runtime_key_bytes_unchanged":True,
        "runtime_binding_scope":before_runtime["key_binding_scope"],
        "source_file_count":len(before_source),"listed_runtime_key_count":len(before_runtime["runtime_key_files"]),
        "records":records,
        "static_only_bounds":{"fixed_input_rational_component_bits":301,
             "conservative_expression_component_bits":32768,
             "scope":"Analytic fixed20 domain only; not measured internal peak or general 4096-bit input/native-u512 qualification."},
        "not_instrumented":["Radical helper recursion and rejected-call internals",
                            "Fraction internal operations and peak integer width"],
        "explicit_io_prefix":dict(IO),"cpu_seconds_from_process_start_prefix":cpu_seconds(),
        "wall_seconds_from_first_monotonic_prefix":time.monotonic()-START_MONOTONIC,
        "candidate_materializations":0,"SDK_VM_HIA_native_model_forward_gradient_RNG_calls":0,
        "actual_F64_consumer_checked":False,"quality_improvement_claimed":False,
        "production_adoption_admitted":False,"authoritative_external_exit_zero_required":True})
    members=[intent,records,result]
    for member in members:
        observed=file_hash(OUT/member["path"],RECORD_LIMIT)
        need(observed["bytes"]==member["bytes"] and observed["sha256"]==member["sha256"],
             "OUTPUT_READBACK_IDENTITY")
    manifest=write_new("ARTIFACT_MANIFEST.json",{
        "schema":"hepta.scalar-affine-ndu.fixed20-owner-artifacts.v1","execution_id":EXECUTION_ID,
        "members":members,"exclusions":"Manifest and later terminal require external byte binding.",
        "failure_collection":"Always collect entire raw actual_once, stdout/stderr and authoritative exit."})
    deadline(); need(cpu_seconds()<5.0,"SUCCESS_CPU_LIMIT")
    terminal=write_new("TERMINAL.json",{
        "schema":"hepta.scalar-affine-ndu.fixed20-owner-terminal.v1",
        "status":"WORKER_COMPLETION_RECORDED_PENDING_EXTERNAL_EXIT","execution_id":EXECUTION_ID,
        "result":result,"artifact_manifest":manifest,"records_durable":JOURNAL_ROWS,
        "cases_completed":20,"cpu_seconds_from_process_start_prefix":cpu_seconds(),
        "wall_seconds_from_first_monotonic_prefix":time.monotonic()-START_MONOTONIC,
        "production_adoption_admitted":False})
    final_inventory=inventory()
    need({x["path"] for x in final_inventory["files"]}==
         {"INTENT.json","RECORDS.jsonl","RESULT.json","ARTIFACT_MANIFEST.json","TERMINAL.json"},
         "SUCCESS_OUTPUT_NAMESPACE")
    fsync_dir(OUT); fsync_dir(ROOT)
    deadline(); need(cpu_seconds()<5.0,"FINAL_SUCCESS_CPU_LIMIT")
    output=data_json({"execution_id":EXECUTION_ID,"worker_exit_intended":0,
        "result":result,"terminal":terminal,"inventory":final_inventory,
        "explicit_io_final_prefix":dict(IO),"authoritative_external_exit_still_required":True})
    need(len(output)<=4096,"STDOUT_CAP")
    view=memoryview(output)
    while view:
        n=os.write(1,view); need(n>0,"STDOUT_SHORT_WRITE"); view=view[n:]
    return 0


def failure(error):
    global JOURNAL
    detail={"schema":"hepta.scalar-affine-ndu.fixed20-owner-failure.v1","execution_id":EXECUTION_ID,
            "exception_type":type(error).__name__,"message":str(error)[:2048],
            "traceback":traceback.format_exc()[-12000:],
            "counts":COUNTS,"source_load_counts":dict(SOURCE_LOAD_COUNTS),
             "fixture_entry_boundary":dict(FIXTURE_BOUNDARY),"observed_returned_prefix":dict(OBSERVED),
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
