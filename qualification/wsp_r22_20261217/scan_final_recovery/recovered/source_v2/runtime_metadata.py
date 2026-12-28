"""Actual runtime metadata only. No checkpoint decoding or model call."""
from __future__ import annotations
import importlib
import os
from pathlib import Path
import resource
import sys
from common import contract, directory_identity, pin, require

THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")

def resource_snapshot(output_root):
    limits = {name:list(resource.getrlimit(getattr(resource,name))) for name in
              ("RLIMIT_AS","RLIMIT_CPU","RLIMIT_FSIZE","RLIMIT_NOFILE")}
    rows = Path("/proc/self/cgroup").read_text().splitlines()
    paths = [r.split(":",2)[2] for r in rows if r.startswith("0::")]
    require(len(paths)==1, "unified cgroup metadata required")
    cg = Path("/sys/fs/cgroup") / paths[0].lstrip("/")
    require(cg.resolve().is_relative_to(Path("/sys/fs/cgroup")), "cgroup path")
    ancestors=[]
    for _ in range(32):
        item={"path":str(cg)}
        for name in ("cpu.max","memory.max","pids.max","cpuset.cpus.effective"):
            p=cg/name
            if p.is_file():
                require(p.stat().st_size <= 65536, "cgroup metadata cap")
                item[name]=p.read_text().strip()
        ancestors.append(item)
        if cg == Path("/sys/fs/cgroup"): break
        cg=cg.parent
    else: raise RuntimeError("cgroup ancestry cap")
    fs=os.statvfs(output_root)
    return {"affinity":sorted(os.sched_getaffinity(0)), "rlimits":limits,
            "cgroup_ancestors":ancestors,"free_disk_bytes":fs.f_bavail*fs.f_frsize,
            "python_version":sys.version,"platform":sys.platform,
            "byteorder":sys.byteorder,"pointer_bits":__import__("struct").calcsize("P")*8}

def actual_profile(plan):
    require(sys.version_info >= (3,12) and not sys.flags.optimize, "original Python contract")
    for name in THREAD_ENV:
        os.environ[name]="2"
    for path in reversed(plan["dependency_paths"]):
        directory_identity(path)
        sys.path.insert(0,path)
    np=importlib.import_module("numpy")
    require(tuple(int(x) for x in np.__version__.split(".")[:2]) >= (2,3), "original NumPy contract")
    core=importlib.import_module("numpy._core._multiarray_umath")
    image=Path(sys.executable).resolve()
    mapped=set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields=line.split(None,5)
        if len(fields)<6 or not fields[5].startswith("/"): continue
        name=fields[5]
        lower=name.lower()
        if any(tag in lower for tag in ("blas","lapack","gfortran","quadmath","numpy.libs/")):
            require(not name.endswith(" (deleted)"), "deleted numerical shared image")
            mapped.add(str(Path(name).resolve()))
    require(mapped, "no numerical backend image observed")
    libraries=[]
    total=0
    for name in sorted(mapped):
        item=pin(name,64<<20);total+=item["bytes"]
        require(total<=256<<20,"numerical dependency metadata hash cap")
        libraries.append({"path":name,**item})
    return {"schema":"hepta.r21.final64.observed_numeric_profile.v1",
            "python":{"entry":plan["python_entry"],"image":str(image),**pin(image,64<<20),
                      "version":sys.version},
            "numpy":{"version":np.__version__,"module":str(Path(np.__file__).resolve()),
                     "module_pin":pin(Path(np.__file__).resolve()),
                     "core":str(Path(core.__file__).resolve()),"core_pin":pin(Path(core.__file__).resolve())},
            "numerical_libraries":libraries,"configured_thread_environment":{x:"2" for x in THREAD_ENV},
            "runtime_threadpool_count_independently_queried":False,
            "new_profile_not_historical_replay_profile":True,
            "additional_numeric_environment":{key:os.environ.get(key) for key in
                 ("OPENBLAS_CORETYPE","OPENBLAS_VERBOSE","MKL_CBWR","NPY_DISABLE_CPU_FEATURES",
                  "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS")}}

def resource_admission(observed, cpus, strict_h_limits=False):
    lim=contract()["limits"]
    require(set(cpus)<=set(observed["affinity"]), "selected CPU not legal now")
    require(observed["free_disk_bytes"]>=lim["minimum_free_disk_bytes"], "disk readiness")
    require(observed["platform"]=="linux" and observed["byteorder"]=="little" and
            observed["pointer_bits"]==64, "Linux64 profile")
    if strict_h_limits:
        for row in observed["cgroup_ancestors"]:
            if row.get("memory.max","max")!="max":
                require(int(row["memory.max"])>=lim["memory_bytes"],"ancestor memory ceiling")
            if "cpu.max" in row:
                q,p=row["cpu.max"].split()
                if q!="max": require(int(q)*100>=lim["cpu_quota_percent"]*int(p),"ancestor CPU quota")
        for name,soft_target,hard_target in (
                ("RLIMIT_AS",lim["address_space_bytes"],lim["address_space_bytes"]),
                ("RLIMIT_CPU",lim["cpu_soft_seconds"],lim["cpu_hard_seconds"]),
                ("RLIMIT_FSIZE",lim["file_bytes"],lim["file_bytes"])):
            soft,hard=observed["rlimits"][name]
            require((soft==resource.RLIM_INFINITY or soft>=soft_target) and
                    (hard==resource.RLIM_INFINITY or hard>=hard_target), "inherited limit too low: "+name)
    return True

def lower_limits(as_bytes,cpu_soft,cpu_hard,file_bytes):
    for name,soft,hard in (("RLIMIT_AS",as_bytes,as_bytes),
                          ("RLIMIT_CPU",cpu_soft,cpu_hard),
                          ("RLIMIT_FSIZE",file_bytes,file_bytes),
                          ("RLIMIT_CORE",0,0)):
        code=getattr(resource,name)
        old_soft,old_hard=resource.getrlimit(code)
        require((old_soft==resource.RLIM_INFINITY or soft<=old_soft) and
                (old_hard==resource.RLIM_INFINITY or hard<=old_hard),"cannot raise inherited "+name)
        resource.setrlimit(code,(soft,hard))
