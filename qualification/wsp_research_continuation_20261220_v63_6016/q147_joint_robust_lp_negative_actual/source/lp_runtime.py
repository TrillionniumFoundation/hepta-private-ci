"""Pinned current-executor numerical runtime; no numerical imports at module load."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys

def need(ok,why):
    if not ok:raise ValueError(why)
def pin(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read_bound(item,image=False):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"canonical frozen path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size==item["bytes"]
             and a.st_size<=(128 if image else 4)*1048576 and not a.st_mode&0o022,
             "bounded non-writable ordinary input/image")
        if image:
            need((a.st_uid,a.st_gid,stat.S_IMODE(a.st_mode))==
                 (item["uid"],item["gid"],item["mode"]),"actual runtime owner/mode")
        else:need(a.st_uid==os.getuid() and a.st_nlink==1,"owned unique task input")
        raw=f.read(a.st_size+1);b=os.fstat(f.fileno())
    need(all(getattr(a,k)==getattr(b,k) for k in
         ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_uid","st_gid","st_mode"))
         and pin(raw)=={k:item[k] for k in ("bytes","sha256")},"stable full byte identity")
    return raw
def environment(profile,inventory,count):
    need(sys.version_info[:3]==tuple(profile["python_version"]) and sys.byteorder=="little"
         and os.uname().machine=="x86_64" and sys.float_info.radix==2
         and sys.float_info.mant_dig==53 and sys.float_info.max_exp==1024,
         "current actual interpreter and binary64 platform")
    need(str(Path(sys.executable).resolve())==profile["python"]["path"],"same interpreter origin")
    images=inventory["files"]
    need(len(images)==inventory["file_count"] and len({x["path"] for x in images})==len(images),
         "complete unique frozen runtime inventory")
    def recheck():
        for item in images:
            read_bound(item,True)
            count["runtime_whole_file_checks"]=count.get("runtime_whole_file_checks",0)+1
            count["runtime_whole_file_bytes"]=count.get("runtime_whole_file_bytes",0)+item["bytes"]
    recheck()
    libm=ctypes.CDLL(profile["libm"]["path"])
    libc=ctypes.CDLL(profile["libc"]["path"])
    getround=libm.fegetround;getround.argtypes=[];getround.restype=ctypes.c_int
    getenv=libm.fegetenv;getenv.argtypes=[ctypes.c_void_p];getenv.restype=ctypes.c_int
    def observe():
        count["fegetround_metadata_calls"]=count.get("fegetround_metadata_calls",0)+1
        rounding=getround();frame=(ctypes.c_ubyte*32)()
        count["fegetenv_metadata_calls"]=count.get("fegetenv_metadata_calls",0)+1
        status=getenv(ctypes.addressof(frame));mxcsr=struct.unpack("<I",bytes(frame)[28:32])[0]
        need(status==0 and rounding==0 and mxcsr&0x6000==0 and mxcsr&0x8040==0
             and mxcsr&0x1f80==0x1f80,"RNE, gradual subnormals and masked SSE exceptions")
        return {"rounding":rounding,"mxcsr":mxcsr,"control_bits":mxcsr&0xffc0,
                "status_flags_may_change":True,"rounding_mode_modified":False}
    return observe,recheck,libc

def import_numeric(profile,inventory,libc):
    """Ordinary qualified imports; libc cache selection is explicit, not a hidden patch."""
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                 "BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"):
        need(os.environ.get(name)=="1","frozen single-thread process setting")
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
         "explicit -I -S -B; no claim about PYTHONHASHSEED")
    site=profile["site_packages"]
    need(site not in sys.path and Path(site).is_dir(),"one explicit frozen package root")
    sys.path.append(site)
    import numpy as np
    import scipy
    import scipy.linalg
    import scipy.sparse
    from scipy.optimize import linprog
    import scipy.optimize._linprog_highs
    import threadpoolctl
    need(np.__version__==profile["versions"]["numpy"] and scipy.__version__==profile["versions"]["scipy"]
         and threadpoolctl.__version__==profile["versions"]["threadpoolctl"],"exact installed versions")
    cache=threadpoolctl.ThreadpoolController._system_libraries
    need("libc" not in cache,"first explicit libc controller binding")
    cache["libc"]=libc
    controller=threadpoolctl.ThreadpoolController()
    def loaded():
        allowed={x["path"]:x for x in inventory["files"]}
        modules=[]
        for name,module in sorted(sys.modules.items()):
            path=getattr(module,"__file__",None)
            if not path or not os.path.isabs(path):continue
            p=str(Path(path).resolve())
            if p in allowed:
                modules.append({"module":name,"path":p,"sha256":allowed[p]["sha256"]})
            elif name not in ("__main__","lp_runtime","lp_pages"):
                # Task helper modules are checked separately by the source loader.
                need(p in profile["task_source_paths"],"unexpected loaded module origin: "+name)
        mappings=set()
        with open("/proc/self/maps","r") as f:
            for line in f:
                fields=line.rstrip().split(None,5)
                if len(fields)==6 and fields[5].startswith("/") and "x" in fields[1]:
                    path=fields[5]
                    need(not path.endswith(" (deleted)"),"no deleted executable mapping")
                    p=str(Path(path).resolve())
                    need(p in allowed,"unbound executable runtime image: "+p)
                    mappings.add(p)
        info=controller.info()
        need(info and all(x.get("num_threads")==1 for x in info),"actual single-thread numerical pools")
        for x in info:
            need(str(Path(x["filepath"]).resolve()) in allowed,"qualified numerical library path")
        return {"versions":dict(profile["versions"]),"modules":modules,
          "executable_mappings":[{"path":p,"sha256":allowed[p]["sha256"]} for p in sorted(mappings)],
          "threadpool_info":info,
          "threadpoolctl_libc_cache_adapter":{
            "modified_scope":"only class cache libc handle before first inventory query",
            "libc_path":profile["libc"]["path"],"find_library_subprocess_used":False,
            "numeric_library_functions_modified":False},
          "PYTHONHASHSEED_claimed":False,"is_same_image_as_old_Colab_or_ai395":False}
    return np,linprog,loaded

def install_audit(input_paths,output_root,runtime_images):
    allowed=set(input_paths)|{x["path"] for x in runtime_images}|{"/proc/self/maps"}
    out=str(output_root);denials=[]
    def deny(event,detail):
        if len(denials)<128:denials.append({"event":event,"detail":str(detail)[:512]})
        raise PermissionError("fixed LP process audit: "+event)
    def hook(event,args):
        if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork","os.forkpty",
              "os.posix_spawn","os.exec","os.remove","os.rename","os.rmdir"):
            deny(event,args[:2])
        if event=="open":
            path,mode,flags=args
            if isinstance(path,int):return
            path=os.fsdecode(path)
            writable=flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
            own=os.path.isabs(path) and os.path.normpath(path)==path and path.startswith(out+"/")
            if writable and not own:deny(event,path)
            if not writable and not own and os.path.realpath(path) not in allowed:deny(event,path)
        if event=="os.mkdir" and not str(args[0]).startswith(out+"/"):deny(event,args[0])
    sys.addaudithook(hook)
    return denials
