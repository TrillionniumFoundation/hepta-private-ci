#!/usr/bin/env python3
"""Metadata only: four original input byte identities plus source and runtime.
No task module import, array decode, or numerical API call.
"""
import os
import sys
import time
import signal
import resource
START=time.monotonic()
def stop(sig,frame): os._exit(124 if sig==signal.SIGALRM else 152)
signal.signal(signal.SIGALRM,stop); signal.signal(signal.SIGXCPU,stop)
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
signal.setitimer(signal.ITIMER_REAL,8.0)
import hashlib
import importlib
import json
import stat
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
EXPECTED_ROOT=Path("/dev/shm/bd719729_wsp/real_anchor_fixed_recovery_v1")
META=ROOT/"metadata_once"
EXECUTION_ID="wsp-bd719729-real-two-field-fixed-recovery-v1"
RUNTIME_MODULES=("fractions","decimal","numbers","math","json","json.decoder",
 "json.encoder","hashlib","os","pathlib","signal","resource","importlib.util","types",
 "stat","traceback","_decimal","_hashlib","_json","io","struct","_struct","ast",
 "zipfile","gzip","zlib","bz2","lzma","_bz2","_lzma","_compression",
 "encodings.cp437","encodings.utf_8","encodings.ascii")
READ_BYTES=0
METADATA_OWNED=False
def need(ok,message):
    if not ok: raise ValueError(message)
def deadline():
    need(time.monotonic()-START<8,"METADATA_WALL")
def sha_file(path,cap):
    global READ_BYTES
    path=Path(path)
    need(path.is_absolute(),"ABSOLUTE_PATH")
    fd=os.open(str(path),os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        first=os.fstat(fd); need(stat.S_ISREG(first.st_mode) and first.st_size<=cap,"REGULAR_CAP")
        sha=hashlib.sha256(); n=0
        while True:
            deadline(); chunk=os.read(fd,65536)
            if not chunk: break
            n+=len(chunk); READ_BYTES+=len(chunk)
            need(n<=cap and READ_BYTES<=150994944,"READ_BYTE_CAP")
            sha.update(chunk)
        last=os.fstat(fd)
        need((first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns,first.st_ctime_ns)==
             (last.st_dev,last.st_ino,last.st_size,last.st_mtime_ns,last.st_ctime_ns) and
             n==first.st_size,"FILE_CHANGED")
        return {"path":str(path),"bytes":n,"sha256":sha.hexdigest()}
    finally: os.close(fd)
def read_small(path,cap):
    global READ_BYTES
    desc=sha_file(path,cap)
    fd=os.open(str(path),os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        parts=[]; total=0
        while True:
            chunk=os.read(fd,min(65536,cap+1-total))
            if not chunk: break
            total+=len(chunk); READ_BYTES+=len(chunk); parts.append(chunk)
            need(total<=cap and READ_BYTES<=150994944,"READ_BYTE_CAP")
        raw=b"".join(parts)
        need(len(raw)==desc["bytes"] and hashlib.sha256(raw).hexdigest()==desc["sha256"],
             "SMALL_READ_IDENTITY")
        return desc,raw
    finally: os.close(fd)
def sync_dir(p):
    fd=os.open(str(p),os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
    try: os.fsync(fd)
    finally: os.close(fd)
def write_new(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
    need(len(raw)<=65536,"METADATA_OUTPUT_CAP")
    fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view); need(n>0,"SHORT_WRITE"); view=view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    sync_dir(Path(path).parent)
    return sha_file(path,65536)
def observe():
    modules={}
    for name in RUNTIME_MODULES:
        obj=importlib.import_module(name)
        origin=getattr(obj,"__file__",None)
        if origin is not None:
            nominal=str(Path(origin).absolute())
            modules[name]={"kind":"file","nominal":nominal,
                           "regular":str(Path(nominal).resolve(strict=True))}
        else:
            modules[name]={"kind":"builtin_or_frozen","origin":getattr(obj.__spec__,"origin",None)}
    return {"python_version":sys.version,"version_info":list(sys.version_info),
            "implementation":sys.implementation.name,"byteorder":sys.byteorder,
            "machine":os.uname().machine,"system":os.uname().sysname,
            "python_executable_nominal":sys.executable,
            "python_executable_regular":str(Path(sys.executable).resolve(strict=True)),
            "modules":modules}
def main(wanted):
    global METADATA_OWNED
    need(ROOT==EXPECTED_ROOT and ROOT.is_dir() and ROOT.resolve()==ROOT,"NEW_DEV_SHM_SOURCE_ROOT")
    need(len(wanted)==64 and all(x in "0123456789abcdef" for x in wanted),"FREEZE_SHA_ARG")
    need(sys.flags.isolated==1 and sys.flags.dont_write_bytecode==1 and
         sys.flags.optimize==0,"REQUIRED_FLAGS")
    fd,raw=read_small(ROOT/"SOURCE_FREEZE.json",32768)
    need(fd["sha256"]==wanted,"FREEZE_SHA")
    freeze=json.loads(raw)
    need(freeze["schema"]=="hepta.real-anchor-fixed-recovery.source-freeze.v1" and
         freeze["execution_id"]==EXECUTION_ID,"FREEZE_IDENTITY")
    files=freeze["files"]
    need(type(files) is list and 1<=len(files)<=40,"SOURCE_COUNT")
    seen=set(); source_total=0
    for d in files:
        p=Path(d["path"])
        need(not p.is_absolute() and ".." not in p.parts and "." not in p.parts and
             str(p)==d["path"] and str(p) not in seen,"SOURCE_PATH")
        seen.add(str(p)); source_total+=d["bytes"]
        need(source_total<=1048576,"SOURCE_TOTAL")
        got=sha_file(ROOT/p,262144)
        need(got["bytes"]==d["bytes"] and got["sha256"]==d["sha256"],"SOURCE_IDENTITY")
    need(not (ROOT/"actual_once").exists(),"TARGET_ALREADY_HAS_OUTPUT")
    need("INPUT_BINDINGS.json" in seen,"EXPLICIT_INPUT_BINDINGS")
    _,binding_raw=read_small(ROOT/"INPUT_BINDINGS.json",65536)
    bindings=json.loads(binding_raw)
    need(bindings["schema"]=="hepta.real-anchor-fixed-recovery.input-bindings.v1" and
         bindings["execution_id"]==EXECUTION_ID,"INPUT_BINDINGS_IDENTITY")
    inputs=bindings["inputs"]
    need(type(inputs) is dict and set(inputs)==
         {"stage_a","hcsn_projection","ewma_projection","old_result"},"FOUR_INPUTS")
    before_inputs={}
    for role,d in inputs.items():
        need(type(d) is dict and set(d)=={"path","bytes","sha256"} and
             type(d["bytes"]) is int and 0<d["bytes"]<=4194304,"INPUT_DESCRIPTOR")
        got=sha_file(Path(d["path"]),4194304)
        need(got==d,"EXACT_INPUT_BYTES")
        before_inputs[role]=got
    os.mkdir(META,0o700)
    METADATA_OWNED=True
    sync_dir(ROOT)
    identity=observe()
    need(identity["system"]=="Linux" and identity["implementation"]=="cpython","RUNTIME_KIND")
    paths={identity["python_executable_regular"]}
    paths.update(m["regular"] for m in identity["modules"].values() if m["kind"]=="file")
    need(len(paths)<=64,"RUNTIME_PATH_CAP")
    keys=[sha_file(Path(p),33554432) for p in sorted(paths)]
    need(sum(k["bytes"] for k in keys)<=67108864,"RUNTIME_TOTAL_CAP")
    cpus=sorted(os.sched_getaffinity(0)); need(cpus,"NO_CPU")
    chosen=cpus[0]
    os.sched_setaffinity(0,{chosen})
    need(os.sched_getaffinity(0)=={chosen},"ONE_CPU")
    env={"schema":"hepta.real-anchor-fixed-recovery.environment.v1",
         "execution_id":EXECUTION_ID,"runtime_identity":identity,"runtime_key_files":keys,
         "selected_cpu":chosen,"original_available_cpus":cpus,
         "binding_scope":"listed interpreter and stdlib module files; not complete OS/libc closure",
         "input_descriptors":before_inputs,
         "input_read_scope":"Byte hash only, no archive/array/numeric parsing",
         "target_source_imports":0,"component_API_calls":0,
         "model_forward_gradient_RNG_H_SDK_VM_HIA_native_calls":0,
         "stdlib_import_requests_for_identity":len(RUNTIME_MODULES),
         "native_stdlib_support_may_be_loaded":True,
         "scientific_execution_admitted":False,"production_adoption_admitted":False}
    env_descriptor=write_new(ROOT/"ENVIRONMENT.json",env)
    for d in keys: need(sha_file(d["path"],33554432)==d,"RUNTIME_POST_IDENTITY")
    for d in before_inputs.values(): need(sha_file(d["path"],4194304)==d,"INPUT_POST_IDENTITY")
    for d in files:
        got=sha_file(ROOT/d["path"],262144)
        need(got["bytes"]==d["bytes"] and got["sha256"]==d["sha256"],"SOURCE_POST_IDENTITY")
    result=write_new(META/"METADATA_RESULT.json",{
        "schema":"hepta.real-anchor-fixed-recovery.metadata-result.v1",
        "status":"METADATA_COMPLETED_PENDING_EXTERNAL_EXIT",
        "execution_id":EXECUTION_ID,"source_freeze":fd,"environment":env_descriptor,
        "verified_source_files":len(files),"source_bytes":source_total,
        "verified_runtime_key_files":len(keys),"runtime_key_bytes":sum(x["bytes"] for x in keys),
        "read_bytes_helper_prefix":READ_BYTES,
        "elapsed_wall_prefix_seconds":time.monotonic()-START,
        "cpu_seconds_from_process_creation_prefix":time.process_time(),
        "verified_input_files":4,"input_bytes":sum(x["bytes"] for x in before_inputs.values()),
        "input_before_after_equal":True,"source_before_after_equal":True,
        "target_source_imports":0,"component_API_calls":0,"cases_executed":0,
        "scientific_execution_admitted":False,"production_adoption_admitted":False})
    sync_dir(ROOT); sync_dir(META)
    deadline(); need(time.process_time()<5,"METADATA_SUCCESS_CPU")
    print(json.dumps({"metadata_result":result,"environment":env_descriptor,
                     "target_execution":False},sort_keys=True),flush=True)
    return 0
if __name__=="__main__":
    try:
        need(len(sys.argv)==2,"ONE_FREEZE_SHA_ARGUMENT")
        status=main(sys.argv[1])
    except BaseException as error:
        if METADATA_OWNED:
            try:
                write_new(META/"FAILURE.json",{"error_type":type(error).__name__,
                    "error":str(error)[:4096],"cases_executed":0,
                    "read_bytes_helper_prefix":READ_BYTES,"no_retry":True})
            except BaseException: pass
        print(json.dumps({"status":"METADATA_FAILURE","error":str(error)[:2048],
                          "target_execution":False}),file=sys.stderr,flush=True)
        status=1
    raise SystemExit(status)
