"""One authorized normal-import origin diagnostic, no model input or solver calls."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

B=Path("/tmp/wsp601614-q147-normal-import-diagnostic-20261221-v1")
P=Path("/workspace/scratch/601614ff46a5/neuron_q147_lp_preparation_v1")
KEY="wsp601614-q147-normal-import-origin-20261221-v1"
def need(ok,why):
    if not ok:raise ValueError(why)
def stop(signum,frame):raise TimeoutError("bounded import diagnostic signal "+str(signum))
def pin(p):
    p=Path(p).resolve();st=p.stat()
    need(stat.S_ISREG(st.st_mode) and st.st_size<=128*1048576,"ordinary bounded runtime image")
    raw=p.read_bytes()
    return {"path":str(p),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "uid":st.st_uid,"gid":st.st_gid,"mode":stat.S_IMODE(st.st_mode)}
def save(name,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    need(len(raw)<=4*1048576,"bounded diagnostic output")
    fd=os.open(B/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);need(n>0,"progress");at+=n
        os.fsync(fd)
    finally:os.close(fd)
    return {"path":str(B/name),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def main():
    start_cpu=time.process_time_ns();start_wall=time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CPU,(4,5))
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1048576,4*1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    os.sched_setaffinity(0,{0});os.setpriority(os.PRIO_PROCESS,0,15)
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);signal.alarm(10)
    need(B.is_dir() and not (B/"CLAIM.json").exists(),"new one-attempt metadata claim")
    save("CLAIM.json",{"key":KEY,"one_import_sequence_max":1,"automatic_retry":False,
                       "CPU_soft_hard":[4,5],"wall_alarm_seconds":10})
    profile_raw=(P/"RUNTIME_PROFILE_FROZEN.json").read_bytes()
    inv_raw=(P/"RUNTIME_FILES_FROZEN.json").read_bytes()
    need(hashlib.sha256(profile_raw).hexdigest()=="9e8abb5535ad5d8f5c179723fdeee701be0dff6c5c70d0a4cb9dc105a34da0b5"
         and hashlib.sha256(inv_raw).hexdigest()=="bef119ce01995e083a36df99eb0764f4798c3ccc5cfc855eb7b7ae6ad060153c",
         "same actual failed-attempt runtime metadata")
    profile=json.loads(profile_raw);inventory=json.loads(inv_raw)
    need(str(Path(sys.executable).resolve())==profile["python"]["path"],"same original interpreter")
    need(pin(sys.executable)==profile["python"] and pin(profile["libc"]["path"])==profile["libc"],
         "exact interpreter and explicit libc cache source")
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                 "BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"):
        need(os.environ.get(name)=="1","same normal single-thread setting")
    denied=[]
    def audit(event,args):
        if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork",
            "os.forkpty","os.posix_spawn","os.exec","os.remove","os.rename","os.rmdir"):
            denied.append({"event":event,"detail":str(args[:2])[:512]})
            raise PermissionError("normal-import diagnostic forbids network/process/mutation")
        if event=="open":
            path,mode,flags=args
            if not isinstance(path,int) and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                p=os.fsdecode(path)
                if not p.startswith(str(B)+"/"):
                    denied.append({"event":event,"detail":p[:512]})
                    raise PermissionError("write outside diagnostic output")
    sys.addaudithook(audit)
    errors=[];versions={};info=[];sequence=[]
    try:
        need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
             "normal -I -S -B")
        site=profile["site_packages"];need(site not in sys.path,"explicit original package root")
        sys.path.append(site)
        sequence.append("numpy");import numpy as np
        sequence.append("scipy");import scipy
        sequence.append("scipy.linalg");import scipy.linalg
        sequence.append("scipy.sparse");import scipy.sparse
        sequence.append("scipy.optimize.linprog import only");from scipy.optimize import linprog
        sequence.append("scipy.optimize._linprog_highs import only");import scipy.optimize._linprog_highs
        sequence.append("threadpoolctl");import threadpoolctl
        libc=ctypes.CDLL(profile["libc"]["path"])
        need("libc" not in threadpoolctl.ThreadpoolController._system_libraries,"same explicit cache initialization")
        threadpoolctl.ThreadpoolController._system_libraries["libc"]=libc
        info=threadpoolctl.ThreadpoolController().info()
        need(info and all(x.get("num_threads")==1 for x in info),"actual numerical pools single-thread")
        versions={"numpy":np.__version__,"scipy":scipy.__version__,"threadpoolctl":threadpoolctl.__version__}
    except BaseException as exc:
        errors.append({"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
    paths=set();modules=[]
    for name,module in sorted(sys.modules.items()):
        origin=getattr(module,"__file__",None);cached=getattr(module,"__cached__",None)
        item={"module":name,"origin":origin,"cached":cached}
        for field,value in (("origin",origin),("cached",cached)):
            if value and os.path.isabs(value) and Path(value).is_file():
                p=str(Path(value).resolve());paths.add(p);item[field+"_canonical"]=p
        modules.append(item)
    maps=Path("/proc/self/maps").read_text()
    mappings=[]
    for line in maps.splitlines():
        fields=line.split(None,5)
        if len(fields)==6 and fields[5].startswith("/") and "x" in fields[1]:
            p=str(Path(fields[5]).resolve())
            need(not fields[5].endswith(" (deleted)"),"no deleted runtime executable")
            paths.add(p);mappings.append({"path":p,"permissions":fields[1]})
    old={x["path"]:x for x in inventory["files"]};files=[pin(p) for p in sorted(paths)]
    missing=[x for x in files if x["path"] not in old and x["path"]!=str(Path(__file__).resolve())]
    different=[x for x in files if x["path"] in old and x!=old[x["path"]]]
    evidence=save("COMPLETE_LOADED_ORIGINS.json",{"key":KEY,"modules":modules,"file_pins":files,
        "executable_mappings":mappings,"threadpool_info":info,"versions":versions,
        "new_observed_file_pins_missing_from_V1":missing,"V1_observed_different_files":different,
        "production_whitelist_modified":False,"task_model_or_scientific_helper_imports":0})
    result={"key":KEY,"completed":not errors and not denied and not different,
        "import_sequence_started":sequence,"errors":errors,"denied_events":denied,"evidence":evidence,
        "loaded_modules":len(modules),"distinct_observed_files":len(files),"new_missing_files":len(missing),
        "different_files":len(different),"CPU_ns":time.process_time_ns()-start_cpu,
        "wall_ns":time.monotonic_ns()-start_wall,
        "explicit_model_inputs":0,"explicit_RNG_calls":0,"solver_calls":0,"forward_calls":0,
        "training_calls":0,"preprocessing_calls":0,"posteriors":0,
        "normal_library_import_initialization_cost_included":True,
        "no_install_or_allow_arbitrary_production_paths":True}
    save("RESULT.json",result);signal.alarm(0)
    print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result["completed"] else 2
if __name__=="__main__":raise SystemExit(main())

