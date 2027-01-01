"""Owned, gated scientific child. No numerical import before resource admission."""
import ctypes
import json
import os
import pathlib
import platform
import resource
import runpy
import signal
import sys

(root,source,output,commit,parent_pid,parent_ticks,cpu,gate_fd)=sys.argv[1:]
root,source=pathlib.Path(root),pathlib.Path(source)
parent_pid,parent_ticks,cpu,gate_fd=map(int,(parent_pid,parent_ticks,cpu,gate_fd))
WORKER_BYTES,FILE_BYTES=1<<30,64<<20
WORKER_CPU=(185,190)
limits={"status":"started","pid":os.getpid(),"expected_parent_pid":parent_pid,
    "expected_parent_start_ticks":parent_ticks,"expected_cpu":cpu,
    "numpy_already_loaded":"numpy" in sys.modules,"entry_attempted":False,
    "peak_rss_before_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}

def require(condition,message):
    if not condition:
        raise RuntimeError(message)

def identity(pid):
    tail=pathlib.Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")",1)[1].split()
    return {"pid":pid,"pgid":os.getpgid(pid),"start_ticks":int(tail[19])}

def pin_threads():
    for _ in range(3):
        for item in pathlib.Path("/proc/self/task").iterdir():
            try:
                os.sched_setaffinity(int(item.name),{cpu})
            except ProcessLookupError:
                pass
        masks={}
        for item in pathlib.Path("/proc/self/task").iterdir():
            try:
                masks[item.name]=sorted(os.sched_getaffinity(int(item.name)))
            except ProcessLookupError:
                pass
        if masks and all(mask==[cpu] for mask in masks.values()):
            return masks
    raise RuntimeError("All child threads must share the admitted CPU")

def save_limits():
    path=root/"RESOURCE_LIMITS.json"
    temporary=path.with_suffix(".json.new")
    with temporary.open("w",encoding="utf-8") as handle:
        json.dump(limits,handle,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)

libc=None
read_death_signal=None
save_limits()
try:
    require(sys.platform=="linux" and os.getppid()==parent_pid,
            "Registered Linux and still-owning parent required")
    before_parent=identity(parent_pid)
    require(before_parent["start_ticks"]==parent_ticks,"Parent PID identity changed")
    libc=ctypes.CDLL(None,use_errno=True)
    libc.prctl.argtypes=(ctypes.c_int,ctypes.c_void_p,
                        ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong)
    libc.prctl.restype=ctypes.c_int
    # SIGKILL guarantees no live independent session after abrupt parent death.
    if libc.prctl(1,ctypes.c_void_p(int(signal.SIGKILL)),0,0,0)!=0:
        raise OSError(ctypes.get_errno(),"PR_SET_PDEATHSIG")
    def read_death_signal():
        value=ctypes.c_int(0)
        if libc.prctl(2,ctypes.byref(value),0,0,0)!=0:
            raise OSError(ctypes.get_errno(),"PR_GET_PDEATHSIG")
        return int(value.value)
    require(read_death_signal()==int(signal.SIGKILL),"Parent-death signal readback")
    require(os.getppid()==parent_pid and identity(parent_pid)==before_parent,
            "Parent disappeared during PDEATHSIG installation")
    limits.update(parent_identity=before_parent,parent_death_signal="SIGKILL",
        parent_death_signal_readback=read_death_signal(),
        parent_installation_race_check=True)
    resource.setrlimit(resource.RLIMIT_AS,(WORKER_BYTES,WORKER_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU,WORKER_CPU)
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))
    masks=pin_threads()
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[name]="1"
    limits.update(affinity_actual=sorted(os.sched_getaffinity(0)),
        thread_affinities=masks,rlimit_as_actual=list(resource.getrlimit(resource.RLIMIT_AS)),
        rlimit_cpu_actual=list(resource.getrlimit(resource.RLIMIT_CPU)),
        rlimit_fsize_actual=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        set_before_numpy_import="numpy" not in sys.modules,
        identity=identity(os.getpid()))
    require(limits["numpy_already_loaded"] is False
        and limits["set_before_numpy_import"] is True
        and limits["rlimit_as_actual"]==[WORKER_BYTES]*2
        and limits["rlimit_cpu_actual"]==list(WORKER_CPU)
        and limits["rlimit_fsize_actual"]==[FILE_BYTES]*2
        and limits["affinity_actual"]==[cpu]
        and limits["identity"]["pgid"]==os.getpid(),"Child resource admission")
    libc.fegetround.argtypes=()
    libc.fegetround.restype=ctypes.c_int
    limits.update(rounding_mode_before=int(libc.fegetround()),
        rounding_mode_required="glibc FE_TONEAREST (0); checked, never changed",
        libc=list(platform.libc_ver()),
        float_info={name:getattr(sys.float_info,name) for name in
                    ("radix","mant_dig","max_exp","min_exp","rounds")})
    require(limits["libc"][0]=="glibc" and limits["rounding_mode_before"]==0
        and sys.float_info.radix==2 and sys.float_info.mant_dig==53
        and sys.float_info.max_exp==1024 and sys.float_info.min_exp==-1021,
        "Binary64/rounding contract")
    limits["scientific_dependencies"]="Python standard library only"
    owner=json.loads((root/"OWNED_REQUEST.json").read_text())
    require(owner["request_id"]=="hcsn-ctmc-uniform-r7r2-20261231-v2-durable"
        and owner["source_commit"]==commit
        and owner["parent_identity"]==before_parent and owner["cpu"]==cpu,
        "Owned request binding")
    before_modules={name:name in sys.modules for name in ("arithmetic","model")}
    require(not any(before_modules.values()),"Scientific module was imported before gate")
    limits.update(status="ready_before_gate",
        scientific_module_imported_before_gate=any(before_modules.values()),
        scientific_module_presence_before_gate=before_modules)
    save_limits()
    gate=os.read(gate_fd,1)
    os.close(gate_fd)
    require(gate==b"G" and os.getppid()==parent_pid
        and identity(parent_pid)==before_parent
        and read_death_signal()==int(signal.SIGKILL),"Unique live-parent gate")
    handshake=json.loads((root/"RESOURCE_HANDSHAKE.json").read_text())
    parent=handshake["parent"]
    B=handshake["parent_limit_bytes"]
    require(handshake["request_id"]==owner["request_id"]
        and handshake["source_commit"]==commit
        and handshake["child_identity"]==limits["identity"]
        and handshake["child_limit_bytes"]==WORKER_BYTES
        and handshake["total_process_address_limit_bytes"]==B+WORKER_BYTES
        and (256<<20)<=B<=(4096<<20)
        and parent["identity"]==before_parent
        and parent["rlimit_as"]==[B,B]
        and parent["rlimit_fsize"]==[FILE_BYTES]*2
        and parent["rlimit_cpu"]==owner["parent_cpu_limits"]
        and B==owner["parent_limit_bytes"]
        and parent["thread_affinities"]
        and all(mask==[cpu] for mask in parent["thread_affinities"].values()),
        "Actual parent-child resource handshake")
    limits.update(status="completed",science_gate_received=True,
        parent_limit_bytes=B,total_process_address_limit_bytes=B+WORKER_BYTES)
    save_limits()
except BaseException as error:
    limits.update(status="failed",error_type=type(error).__name__,error=str(error))
    try:
        save_limits()
    except BaseException as recording_error:
        print("Resource receipt could not be saved: "+repr(recording_error),
              file=sys.stderr,flush=True)
    raise

module_path=source/"tools"/"hcsn"/"ctmc_uniform_bound_20261231_r7_r2"
require("arithmetic" not in sys.modules and "model" not in sys.modules,
        "Unexpected preloaded scientific module")
sys.path.insert(0,str(module_path))
sys.argv=["qualify","--output",output]
limits["entry_attempted"]=True
save_limits()
try:
    runpy.run_path(str(module_path/"qualify.py"),run_name="__main__")
finally:
    limits.update(arithmetic_module_present_after="arithmetic" in sys.modules,
                  model_module_present_after="model" in sys.modules)
    try:
        limits.update(rounding_mode_after=int(libc.fegetround()),
            affinity_after=sorted(os.sched_getaffinity(0)),thread_affinities_after=pin_threads(),
            rlimit_as_after=list(resource.getrlimit(resource.RLIMIT_AS)),
            rlimit_cpu_after=list(resource.getrlimit(resource.RLIMIT_CPU)),
            rlimit_fsize_after=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            parent_death_signal_after=read_death_signal(),
            parent_pid_after=os.getppid(),
            peak_rss_after_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            numpy_imported_version=getattr(sys.modules.get("numpy"),"__version__",None),
            post_status="completed")
    except BaseException as error:
        limits.update(post_status="failed",post_error_type=type(error).__name__,
                      post_error=str(error))
    try:
        save_limits()
    except BaseException as error:
        print("Final resource receipt could not be saved: "+repr(error),file=sys.stderr,flush=True)
