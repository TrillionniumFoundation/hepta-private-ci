#!/usr/bin/env python3
"""New fixed-tau field recovery owner; original run history remains incomplete."""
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
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
INITIAL_SIGNAL_MASK=signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
signal.setitimer(signal.ITIMER_REAL,30.0)
import hashlib
import importlib
import json
import stat
import traceback
import types
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
EXPECTED_ROOT=Path("/dev/shm/bd719729_wsp/real_anchor_fixed_recovery_v1")
OUT=ROOT/"actual_once"
EXECUTION_ID="wsp-bd719729-real-two-field-fixed-recovery-v1"
TARGET_PINS={"bounded_io.py":"fe1a47ec0c318fe5a859b99e8514394838d7d701be6d28f5c54a88b4479b7170","exact_affine_planner.py":"102a7d48531e72ee3f6ad4a7b3f632c5f89bc8faa2a41f5e098e02b1ca33475e","quantized_anchor_path.py":"e589a51637ce43c8f9347377a347eb2f31f2d21a8c1d17bba0b94bc9c3d04431","fixed_field_recovery.py":"02fa2213959daedfacdd7b0cbb620cc4bfc05dc438af630207d38f378f072660"}
RUNTIME_MODULES=("fractions","decimal","numbers","math","json","json.decoder",
 "json.encoder","hashlib","os","pathlib","signal","resource","importlib.util","types",
 "stat","traceback","_decimal","_hashlib","_json","io","struct","_struct","ast",
 "zipfile","gzip","zlib","bz2","lzma","_bz2","_lzma","_compression",
 "encodings.cp437","encodings.utf_8","encodings.ascii")
OUTPUT_LIMIT=16777216
FILE_LIMIT=4194304
FINAL_RESERVED_BYTES=262144
IO={"explicit_read_bytes":0,"explicit_write_bytes":0,
    "scope":"runner byte helpers only; import internals excluded"}
SOURCE_LOAD_COUNTS={"compile_started":0,"compile_completed":0,"exec_started":0,"exec_completed":0}
OWNED=False
FROZEN={}
MODULES={}
WRITTEN={}
SCIENCE_BOUNDARY={"entry_attempts":0,"entry_returns":0}
SCIENCE_COUNTS=None

def need(condition,message):
    if not condition: raise ValueError(message)

def deadline():
    need(time.monotonic()-START_MONOTONIC<30.0,"WALL_TRIGGER_REACHED")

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

def write_bytes(name,raw,reserved=False):
    need(OWNED and type(name) is str and Path(name).name==name and
         name not in WRITTEN,"CREATE_ONLY_OWNED_OUTPUT")
    need(type(raw) is bytes and len(raw)<=FILE_LIMIT,"OUTPUT_FILE_CAP")
    ceiling=OUTPUT_LIMIT if reserved else OUTPUT_LIMIT-FINAL_RESERVED_BYTES
    need(sum(d["bytes"] for d in WRITTEN.values())+len(raw)<=ceiling,
         "OUTPUT_TREE_RESERVED_CAP")
    fd=os.open(str(OUT/name),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);need(n>0,"SHORT_WRITE");view=view[n:]
            IO["explicit_write_bytes"]+=n
        os.fsync(fd)
    finally:os.close(fd)
    fsync_dir(OUT)
    got=file_hash(OUT/name,FILE_LIMIT)
    need(got["bytes"]==len(raw) and got["sha256"]==hashlib.sha256(raw).hexdigest(),
         "DURABLE_OUTPUT_READBACK")
    d={"path":name,"bytes":got["bytes"],"sha256":got["sha256"]}
    WRITTEN[name]=d
    return d

def write_new(name,value,reserved=False):
    return write_bytes(name,data_json(value),reserved)

def verify_source_freeze(wanted_sha):
    desc,raw=file_hash(ROOT/"SOURCE_FREEZE.json",65536,True)
    need(desc["sha256"]==wanted_sha,"SOURCE_FREEZE_SHA")
    freeze=parse(raw)
    need(freeze["schema"]=="hepta.real-anchor-fixed-recovery.source-freeze.v1" and
         freeze["execution_id"]==EXECUTION_ID,"SOURCE_FREEZE_IDENTITY")
    files=freeze["files"]
    need(type(files) is list and 1<=len(files)<=40,"SOURCE_FILE_COUNT")
    seen=set();total=0;observed=[]
    for d in files:
        need(type(d) is dict and set(d)=={"path","bytes","sha256"} and
             type(d["bytes"]) is int and 0<=d["bytes"]<=262144,"SOURCE_DESCRIPTOR")
        p=Path(d["path"])
        need(not p.is_absolute() and ".." not in p.parts and "." not in p.parts and
             str(p)==d["path"] and str(p) not in seen,"SOURCE_RELATIVE_PATH")
        seen.add(str(p));total+=d["bytes"];need(total<=1048576,"SOURCE_TOTAL")
        got=file_hash(ROOT/p,262144)
        need(got["bytes"]==d["bytes"] and got["sha256"]==d["sha256"],"SOURCE_BYTE_IDENTITY")
        observed.append({"path":str(p),"bytes":got["bytes"],"sha256":got["sha256"]})
    for p,sha in TARGET_PINS.items():
        need(any(d["path"]=="source/"+p and d["sha256"]==sha for d in files),
             "FIXED_TARGET_SOURCE_PIN")
    need({"source/run_once.py","source/prepare_environment.py","INPUT_BINDINGS.json",
          "PROTOCOL.json"}<=seen,"CONTROL_SOURCE_CLOSURE")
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
    need(type(env) is dict and env["schema"]=="hepta.real-anchor-fixed-recovery.environment.v1"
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
    blocked=("numpy","torch","scipy","sympy","pandas","tensorflow","jax","random","secrets","socket","_socket",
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
    q=MODULES["quantized_anchor_path"][0]
    b=MODULES["bounded_io"][0]
    r=MODULES["fixed_field_recovery"][0]
    need(q.nearest_even_half_word is a.nearest_even_half_word and
         q.nonnegative_f32_value is a.nonnegative_f32_value and
         q.MAX_F32_WORD==a.MAX_F32_WORD and
         r.B is b and r.inspect_decoded is q.inspect_decoded and
         r.nearest_even_half_word is a.nearest_even_half_word and
         r.nonnegative_f32_value is a.nonnegative_f32_value,
         "ALL_ORIGINAL_IMPORT_LINKS")

def input_descriptors():
    _,raw=read_frozen("INPUT_BINDINGS.json")
    spec=parse(raw)
    need(spec["schema"]=="hepta.real-anchor-fixed-recovery.input-bindings.v1" and
         spec["execution_id"]==EXECUTION_ID,"INPUT_BINDING_SCOPE")
    ds=spec["inputs"]
    need(type(ds) is dict and set(ds)=={"stage_a","hcsn_projection","ewma_projection","old_result"},
         "EXACT_FOUR_INPUT_ROLES")
    expected={
      "stage_a":(748086,"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"),
      "hcsn_projection":(345757,"977272215e4e6e36668d7eab4ad9bf88b50d1b2002cb9ff6d0651436a308c03a"),
      "ewma_projection":(345482,"a1502a9cc892188be0bcdd559fb65c648244922cd91d87c301a520cf75be798d"),
      "old_result":(8512,"3eaf328366c6a4037565be1b527d65fcca39d0934548d226be54d96b37b02de7")}
    paths=set()
    for role,d in ds.items():
        need(type(d) is dict and set(d)=={"path","bytes","sha256"} and
             type(d["path"]) is str and Path(d["path"]).is_absolute() and
             d["path"] not in paths and (d["bytes"],d["sha256"])==expected[role],
             "EXACT_INPUT_DESCRIPTOR")
        paths.add(d["path"])
    return ds

def verify_inputs(descriptors,content=False):
    return {role:match_descriptor(d,FILE_LIMIT,content) for role,d in descriptors.items()}

def inventory():
    rows=[];total=0
    with os.scandir(OUT) as entries:
        for item in entries:
            need(len(rows)<40 and item.name==Path(item.name).name,"OUTPUT_NAMESPACE_CAP")
            info=item.stat(follow_symlinks=False)
            need(stat.S_ISREG(info.st_mode) and info.st_size<=FILE_LIMIT,"OUTPUT_MEMBER_CAP")
            total+=info.st_size
            rows.append({"path":item.name,"bytes":info.st_size})
    need(total<=OUTPUT_LIMIT,"FINAL_COMPLETE_OUTPUT_CAP")
    return {"files":sorted(rows,key=lambda x:x["path"]),"total_bytes":total,
            "scope":"Entire actual_once, including manifest and terminal"}

def admission(argument):
    need(type(argument) is str and len(argument)==64 and
         all(x in "0123456789abcdef" for x in argument),"ADMISSION_SHA_ARGUMENT")
    need(ROOT==EXPECTED_ROOT and ROOT.is_dir() and ROOT.resolve()==ROOT,"NEW_SOURCE_ROOT")
    d,raw=file_hash(ROOT/"ROOT_ADMISSION.json",65536,True)
    need(d["sha256"]==argument,"ROOT_ADMISSION_BYTES")
    a=parse(raw)
    wanted={"schema","execution_id","source_root","scope","source_freeze_sha256",
            "independent_review","environment","external_limit_binding",
            "parameter_execution_admitted","consumer_execution_admitted",
            "production_adoption_admitted","no_replay"}
    need(type(a) is dict and set(a)==wanted,"ADMISSION_FIELDS")
    need(a["schema"]=="hepta.real-anchor-fixed-recovery.root-admission.v1" and
         a["execution_id"]==EXECUTION_ID and a["source_root"]==str(ROOT) and
         a["scope"]=="TWO_OLD_HASH_BOUND_FIELDS_FIXED_TAU_HALF_ONLY","ADMISSION_SCOPE")
    need(a["parameter_execution_admitted"] is True and
         a["consumer_execution_admitted"] is False and
         a["production_adoption_admitted"] is False and a["no_replay"] is True,
         "ROOT_NOT_ADMITTED")
    loaded={}
    for key,name in (("independent_review","INDEPENDENT_SOURCE_REVIEW.json"),
                     ("environment","ENVIRONMENT.json"),
                     ("external_limit_binding","EXTERNAL_LIMIT_BINDING.json")):
        need(a[key]["path"]==str(ROOT/name),"CONTROL_PATH_IDENTITY")
        loaded[key]=parse(match_descriptor(a[key],65536,True))
    review=loaded["independent_review"]
    need(review["schema"]=="hepta.real-anchor-fixed-recovery.source-review.v1" and
         review["review_pass"] is True and review["owner_source_eligible"] is True
         and review["scientific_execution_admitted"] is False and
         review["source_freeze_sha256"]==a["source_freeze_sha256"] and
         review["recovery_source_sha256"]==TARGET_PINS["fixed_field_recovery.py"],
         "INDEPENDENT_SOURCE_REVIEW")
    outer=loaded["external_limit_binding"]
    need(outer["schema"]=="hepta.real-anchor-fixed-recovery.external-limit.v1" and
         outer["execution_id"]==EXECUTION_ID and outer["source_root"]==str(ROOT) and
         type(outer["independent_wall_limit_seconds"]) is int and
         outer["independent_wall_limit_seconds"]==40 and
         outer["applies_from"]=="TARGET_PROCESS_CREATION_THROUGH_EXIT" and
         outer["local_outer_reviewed_by_root"] is True and
         outer["raw_actual_once_collection_required"] is True and
         outer["stdout_stderr_collection_required"] is True and
         outer["automatic_retry"] is False,"INDEPENDENT_OUTER_LIMIT_REQUIRED")
    match_descriptor(outer["plan_or_outer_contract_evidence"],262144)
    return a,loaded,d

def main(argument):
    global OWNED,FROZEN,SCIENCE_COUNTS
    a,loaded,admission_descriptor=admission(argument)
    freeze,before_source=verify_source_freeze(a["source_freeze_sha256"])
    FROZEN={x["path"]:x for x in before_source}
    before_runtime=verify_environment(loaded["environment"])
    descriptors=input_descriptors()
    raw=verify_inputs(descriptors,True)
    os.mkdir(OUT,0o700);OWNED=True;fsync_dir(ROOT)
    intent=write_new("INTENT.json",{
        "schema":"hepta.real-anchor-fixed-recovery.intent.v1","execution_id":EXECUTION_ID,
        "root_admission":admission_descriptor,"source_freeze_sha256":a["source_freeze_sha256"],
        "input_bindings":descriptors,"counts_state":"NO_TARGET_MODULE_LOADED",
        "initial_signal_mask":sorted(int(x) for x in INITIAL_SIGNAL_MASK),
        "limits":{"CPython_alarm_trigger_seconds":30,"work_stop_seconds":27,
                  "independent_outer_seconds":40,"cpu_soft_hard":[20,21],
                  "address_space_bytes":536870912,"individual_file_bytes":FILE_LIMIT,
                  "complete_output_tree_bytes":OUTPUT_LIMIT,"one_process":True,
                  "one_CPU_affinity":True,"runtime_file_read_cap_bytes":33554432},
        "actual_external_exit_zero_required":True,"automatic_retry":False,
        "production_adoption_admitted":False})
    write_new("INPUTS_BEFORE.private.json",descriptors)
    for role,name in (("stage_a","ORIGINAL_STAGE_A.private.zip"),
                      ("hcsn_projection","PROJECTION_HCSN_INPUT.private.json"),
                      ("ewma_projection","PROJECTION_EWMA_INPUT.private.json"),
                      ("old_result","RETAINED_ORIGINAL_RESULT.private.json")):
        write_bytes(name,raw[role])
    install_limited_audit()
    b=load_definitions("source/bounded_io.py","bounded_io")
    affine=load_definitions("source/exact_affine_planner.py","exact_affine_planner")
    anchor=load_definitions("source/quantized_anchor_path.py","quantized_anchor_path")
    science=load_definitions("source/fixed_field_recovery.py","fixed_field_recovery")
    verify_module_links()
    need(b.COUNTS=={} and b.WORK_DEADLINE is None,"FRESH_SCIENCE_MODULE_STATE")
    b.WORK_DEADLINE=START_MONOTONIC+27.0
    SCIENCE_BOUNDARY["entry_attempts"]+=1
    write_new("RUN_INTENT.json",{
        "schema":"hepta.real-anchor-fixed-recovery.run-intent.v1","execution_id":EXECUTION_ID,
        "boundary_attempts":dict(SCIENCE_BOUNDARY),"source_load_counts":dict(SOURCE_LOAD_COUNTS),
        "exact_function":"fixed_field_recovery.run","fixed_recoveries":2,
        "fixed_tau":{"numerator":"1","denominator":"2"},"maximum_rounding_calls":24,
        "anchor_path_calls":0,"projection_calls":0,
        "scope":"Boundary intent precedes actual function entry; not a success record."})
    answer=science.run(raw["stage_a"],
                       {"hcsn":raw["hcsn_projection"],"ewma":raw["ewma_projection"]},raw["old_result"],write_bytes)
    SCIENCE_BOUNDARY["entry_returns"]+=1
    SCIENCE_COUNTS=dict(b.COUNTS)
    expected={"fixed_recoveries_completed":2,"fixed_nearest_even_attempts":24,
       "fixed_nearest_even_returns":24,"fixed_decoded_check_attempts":2,"fixed_decoded_check_returns":2,
       "new_twelve_dimensional_protected_rows":708,"new_guard_coefficients":8496,
       "selected_independent_full48_rows":708,
       "selected_independent_full48_margin_products":33984,
       "selected_independent_full48_scale_products":33984,"new_saved_full_field_payloads":2,
       "new_q_feature_decodes_for_12D_guards":9216,"new_RMS_decodes":96,
       "new_current_field_decodes":192,"new_parent_field_decodes":192,
       "new_protected_feature_decodes":16992,"selected_full_field_word_decodes":192,
       "mixed_TRAIN_JSON_rows_decoded":384,"mixed_label_fields_lexically_decoded_not_used":384,
       "mixed_latent_fields_lexically_decoded_not_used":384,"npy_headers_checked":7}
    need(all(SCIENCE_COUNTS.get(k)==v for k,v in expected.items()),"EXACT_COMPLETED_CONTROL_FLOW_COUNTS")
    need(answer["schema"]=="hepta.real-two-field-fixed-recovery.actual.v1" and
         set(answer["representations"])=={"hcsn","ewma"} and
         answer["actual_F64_consumer_checked"] is False and
         answer["new_complete_field_bytes_match_old_hashes"] is True and
         answer["old_runtime_records_recreated"] is False and
         answer["anchor_path_calls"]==answer["projection_calls"]==answer["new_candidates_selected"]==0 and
         answer["production_adoptions"]==answer["live_trades"]==0,
         "RESTRICTED_SCIENCE_RETURN")
    for result in answer["representations"].values():
        need(result["fixed_tau"].numerator==1 and result["fixed_tau"].denominator==2 and
             result["rounded_halfword_calls"]==12 and result["path_search_calls"]==0 and
             result["original_field_hashes_matched"] is True and
             result["old_runtime_records_recovered"] is False and
             result["materialized"]["all_354_full48_guards_pass"] is True and
             result["materialized"]["all_original_48_old_words_unchanged"] is True,
             "FIXED_TAU_RECOVERED_BYTES_AND_NEW_CHECK_SCOPE")
    need(0<=SCIENCE_COUNTS["fixed_binary_search_comparisons"]<=744,
         "BOUNDED_FIXED_ROUNDING_COMPARISONS")
    verify_module_links()
    _,after_source=verify_source_freeze(a["source_freeze_sha256"])
    after_runtime=verify_environment(loaded["environment"])
    after_inputs=verify_inputs(descriptors)
    need(before_source==after_source and before_runtime==after_runtime and
         after_inputs==descriptors,"POST_INPUT_SOURCE_RUNTIME_IDENTITY")
    write_new("INPUTS_AFTER.private.json",after_inputs)
    need(SCIENCE_BOUNDARY=={"entry_attempts":1,"entry_returns":1} and
         SOURCE_LOAD_COUNTS=={"compile_started":4,"compile_completed":4,
                             "exec_started":4,"exec_completed":4},"ONE_CALL_FOUR_SOURCE_LOADS")
    result=write_bytes("RESULT.private.json",b.wire({
        "schema":"hepta.real-anchor-fixed-recovery.owner-result.v1","execution_id":EXECUTION_ID,
        "status":"TWO_FIXED_RECOVERIES_COMPLETED_PENDING_EXTERNAL_EXIT",
        "science":answer,"science_boundary":dict(SCIENCE_BOUNDARY),
        "source_freeze_sha256":a["source_freeze_sha256"],
        "source_load_counts":dict(SOURCE_LOAD_COUNTS),"input_descriptors":descriptors,
        "source_input_and_listed_runtime_bytes_unchanged":True,
        "runtime_binding_scope":before_runtime["key_binding_scope"],
        "source_file_count":len(before_source),
        "listed_runtime_key_count":len(before_runtime["runtime_key_files"]),
        "completed_counts_scope":"Named complete helper loops and returned objects only; not every Fraction/decoder internal operation.",
        "module_import_constant_setup_counted_in_source_loads":True,
        "cpu_seconds_process_start_prefix":cpu_seconds(),
        "wall_seconds_first_monotonic_prefix":time.monotonic()-START_MONOTONIC,
        "explicit_io_prefix":dict(IO),"actual_external_exit_zero_required":True}),True)
    members=[WRITTEN[n] for n in sorted(WRITTEN)]
    manifest=write_new("ARTIFACT_MANIFEST.private.json",{
        "schema":"hepta.real-anchor-fixed-recovery.artifacts.v1","execution_id":EXECUTION_ID,
        "members":members,"exclusions":"Manifest and later terminal bound by outer custody.",
        "failure_collection":"Entire raw actual_once plus stdout/stderr and external terminal; never only RESULT."},True)
    deadline();need(cpu_seconds()<20.0,"SUCCESS_CPU_LIMIT")
    terminal=write_new("TERMINAL.private.json",{
        "schema":"hepta.real-anchor-fixed-recovery.internal-terminal.v1","execution_id":EXECUTION_ID,
        "status":"COMPLETION_RECORDED_PENDING_EXTERNAL_EXIT","result":result,
        "artifact_manifest":manifest,"science_boundary":dict(SCIENCE_BOUNDARY),
        "cpu_seconds_process_start_prefix":cpu_seconds(),
        "wall_seconds_first_monotonic_prefix":time.monotonic()-START_MONOTONIC,
        "production_adoption_admitted":False},True)
    final=inventory()
    need({x["path"] for x in final["files"]}==set(WRITTEN),"ALL_FINAL_OUTPUTS_ACCOUNTED")
    fsync_dir(OUT);fsync_dir(ROOT)
    deadline();need(cpu_seconds()<20.0,"FINAL_SUCCESS_CPU_LIMIT")
    output=data_json({"execution_id":EXECUTION_ID,"worker_exit_intended":0,
        "result":result,"terminal":terminal,"inventory":final,
        "explicit_io_final_prefix":dict(IO),"authoritative_external_exit_still_required":True})
    need(len(output)<=8192,"STDOUT_CAP")
    view=memoryview(output)
    while view:
        n=os.write(1,view);need(n>0,"STDOUT_SHORT_WRITE");view=view[n:]
    return 0

def failure(error):
    b=MODULES.get("bounded_io")
    math_counts=dict(b[0].COUNTS) if b is not None else None
    detail={"schema":"hepta.real-anchor-fixed-recovery.failure.v1","execution_id":EXECUTION_ID,
        "exception_type":type(error).__name__,"message":str(error)[:2048],
        "traceback":traceback.format_exc()[-12000:],
        "science_entry_boundary":dict(SCIENCE_BOUNDARY),
        "source_load_counts":dict(SOURCE_LOAD_COUNTS),
        "completed_science_counts_lower_bound":math_counts,
        "unreturned_recovery_internal_counts":"UNKNOWN, bounded by frozen function scope; not reported zero",
        "durably_recorded_files":dict(WRITTEN),"explicit_io_prefix":dict(IO),
        "cpu_seconds_process_start_prefix":cpu_seconds(),
        "wall_seconds_first_monotonic_prefix":time.monotonic()-START_MONOTONIC,
        "no_retry":True,"earlier_result_or_terminal_does_not_override_external_failure":True}
    d=None
    if OWNED:
        try:d=write_new("FAILURE.private.json",detail,True)
        except BaseException:pass
    try:os.write(2,data_json({"execution_id":EXECUTION_ID,"worker_exit_intended":1,
            "error_type":type(error).__name__,"error":str(error)[:1024],
            "failure":d,"all_raw_prefix_must_be_collected":True}))
    except OSError:pass
    return 1

if __name__=="__main__":
    try:
        need(len(sys.argv)==2,"ONE_ADMISSION_SHA_ARGUMENT")
        code=main(sys.argv[1])
    except BaseException as error:
        code=failure(error)
    raise SystemExit(code)
