"""SOURCE_ONLY runtime binding and process guards for the fixed tap diagnostic."""
import ctypes
import hashlib
import json
import os
import resource
import signal
import stat
import struct
import sys
import time

EMPTY_SHA256 = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
WORKSPACE_CACHE_ROOT = '/tmp/q147-semantic-workspace-v78-601614/science/actual/.pycache-empty'
METADATA_CACHE_ROOT = '/tmp/q147-semantic-workspace-v76-601614/metadata/actual/.pycache-empty'

def need(ok, why):
    if not ok: raise ValueError(why)

def image(path, checkpoint, allow_empty_source=False):
    path=os.path.realpath(path)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        empty_source = (allow_empty_source and a.st_size == 0
                        and path.endswith('.py') and not (a.st_mode & 0o111))
        need(stat.S_ISREG(a.st_mode) and a.st_size<=64<<20
             and (a.st_size>0 or empty_source),
             "bounded regular runtime file or exact empty bound Python source")
        h=hashlib.sha256();n=0
        while True:
            b=os.read(fd,65536)
            if not b:break
            n+=len(b);h.update(b);checkpoint("runtime_file",n)
        z=os.fstat(fd)
        need(n==a.st_size and
             (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
             (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),
             "unchanged runtime original bytes")
        digest=h.hexdigest()
        if empty_source: need(n==0 and digest==EMPTY_SHA256,"exact empty source SHA")
        return {"path":path,"bytes":n,"sha256":digest}
    finally:os.close(fd)

def maps_paths():
    path=os.path.realpath("/proc/self/maps")
    need(path=="/proc/%d/maps"%os.getpid(),"exact current PID maps alias")
    with open(path,"r",encoding="utf-8") as stream:raw=stream.read((1<<20)+1)
    need(len(raw)<=1<<20,"bounded current mappings")
    paths=[]
    for line in raw.splitlines():
        fields=line.split(None,5)
        if len(fields)==6 and fields[5].startswith("/"):
            need(not fields[5].endswith(" (deleted)"),"no deleted mapped runtime")
            paths.append(os.path.realpath(fields[5]))
    return sorted(set(paths))

class Budget:
    def __init__(self):
        self.cpu_start=time.process_time()
        self.wall_start=time.monotonic()
        self.checks=0
        self.last_phase=None
        self.expired=False
    def checkpoint(self,phase,item):
        self.checks+=1;self.last_phase={"phase":phase,"item":item}
        if time.process_time()-self.cpu_start>6.0 or time.monotonic()-self.wall_start>13.0:
            self.expired=True
            raise TimeoutError("fixed total cooperative CPU/wall boundary")
    def snapshot(self):
        return {"self_cpu_since_entry_seconds":time.process_time()-self.cpu_start,
                "elapsed_since_entry_seconds":time.monotonic()-self.wall_start,
                "checkpoints":self.checks,"last_phase":self.last_phase,
                "cooperative_expired":self.expired,
                "cost_scope":"entry process; local supervisor wait/cost recorded separately"}

def set_limits():
    def lower(kind,soft,hard):
        a,b=resource.getrlimit(kind)
        cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
        h=cap(b,hard);resource.setrlimit(kind,(min(cap(a,soft),h),h))
        return list(resource.getrlimit(kind))
    actual={"CPU":lower(resource.RLIMIT_CPU,7,8),
            "AS":lower(resource.RLIMIT_AS,256<<20,256<<20),
            "FSIZE":lower(resource.RLIMIT_FSIZE,4<<20,4<<20),
            "NOFILE":lower(resource.RLIMIT_NOFILE,64,64),
            "CORE":lower(resource.RLIMIT_CORE,0,0)}
    def alarm(signum,frame):raise TimeoutError("fixed 15 second entry alarm")
    signal.signal(signal.SIGALRM,alarm);signal.alarm(15)
    need(len(os.sched_getaffinity(0))==1 and os.nice(0)>=15,
         "normal single CPU/nice process profile retained")
    return {"rlimits":actual,"alarm_seconds":15,
            "affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0)}

class Runtime:
    def __init__(self,expected,source_paths,entry_origin,checkpoint):
        self.expected=expected;self.checkpoint=checkpoint
        self.sources=set(map(os.path.realpath,source_paths))
        self.entry_origin=os.path.realpath(entry_origin)
        self.records=[];self.denied=[]
        self.pins={}
        need(expected["schema"]=="semantic-taps-runtime-image-metadata-workspace-v2"
             and expected["status"]=="METADATA_ONLY","actual frozen metadata profile")
        need(expected["registered_filename_codecs"]=={"cp437":"cp437"},
             "actual metadata registered the fixed ZIP filename codec")
        policy=expected["import_policy"]
        need(policy["isolated"] is True and policy["no_site"] is True
             and policy["dont_write_bytecode"] is True
             and policy["empty_cache_before_preloads"] is True
             and policy["empty_cache_after_preloads"] is True
             and policy["pycache_prefix"]==METADATA_CACHE_ROOT,
             "actual isolated metadata import policy")
        for pin in expected["file_pins"]:
            need(set(pin)=={"path","bytes","sha256"} and os.path.isabs(pin["path"])
                 and os.path.realpath(pin["path"])==pin["path"]
                 and pin["path"] not in self.pins,"exact runtime pin fields/paths")
            self.pins[pin["path"]]=pin
        self.empty_sources=set(expected["empty_bound_python_module_sources"])
        module_paths={row["path"] for row in expected["module_origins"]}
        mapped={os.path.realpath(path) for path in expected["mapped_absolute_files"]}
        need(self.empty_sources=={path for path,pin in self.pins.items() if pin["bytes"]==0}
             and len(self.empty_sources)==len(expected["empty_bound_python_module_sources"]),
             "all zero-size runtime pins explicitly classified")
        for path in self.empty_sources:
            need(path in module_paths and path.endswith('.py') and path not in mapped
                 and path!=expected["executable"]
                 and self.pins[path]["sha256"]==EMPTY_SHA256,
                 "only bound nonmapped Python module sources may be empty")
        need(1<=len(self.pins)<=256 and
             sum(p["bytes"] for p in self.pins.values())<=256<<20,
             "bounded frozen runtime inventory")
        need(sys.implementation.name==expected["implementation"]=="cpython"
             and sys.version==expected["python"]
             and list(sys.version_info)==expected["version_info"]
             and sys.byteorder==expected["byteorder"]=="little"
             and struct.calcsize("P")==expected["pointer_bytes"]==8
             and os.uname().machine=="x86_64" and sys.platform=="linux"
             and os.path.realpath(sys.executable)==expected["executable"],
             "actual same Python binary64 numerical profile")
        need({k:getattr(sys.float_info,k) for k in
              ("radix","mant_dig","max_exp","min_exp","rounds")}==expected["float_info"],
             "same binary64 float metadata")
        for path,pin in sorted(self.pins.items()):
            need(image(path,checkpoint,path in self.empty_sources)==pin,
                 "whole runtime pin before semantic inputs")
        libm=expected["libm_path"]
        need(libm in self.pins and os.path.basename(libm)=="libm.so.6",
             "bound glibc libm")
        self.lib=ctypes.CDLL(libm)
        self.getround=self.lib.fegetround
        self.getround.argtypes=[];self.getround.restype=ctypes.c_int
        self.getenv=self.lib.fegetenv
        self.getenv.argtypes=[ctypes.c_void_p];self.getenv.restype=ctypes.c_int
        self.profile_before=self.verify_loaded("before_semantic_inputs")

    def fenv(self,label):
        buf=ctypes.create_string_buffer(32)
        pointer=ctypes.addressof(buf)
        rc=self.getenv(pointer);rounding=self.getround()
        need(rc==0,"fenv getter succeeded")
        mxcsr=struct.unpack_from("<I",buf.raw,28)[0]
        x87=struct.unpack_from("<H",buf.raw,0)[0]
        need(rounding==0 and (mxcsr&0x6000)==0 and not(mxcsr&0x8040)
             and (mxcsr&0x1f80)==0x1f80 and (x87&0x0c00)==0
             and (x87&0x003f)==0x003f,
             "RNE/gradual underflow/masked exceptions throughout")
        out={"label":label,"environment_hex":buf.raw.hex(),"mxcsr":mxcsr,
             "x87_control":x87,"fegetround":rounding,
             "control_modes_qualified":True,
             "sticky_flags_retained_not_required_unchanged":True}
        self.records.append(out)
        return out

    def verify_loaded(self,label):
        need(sys.flags.isolated==1 and sys.flags.no_site==1
             and sys.dont_write_bytecode is True
             and sys.pycache_prefix==WORKSPACE_CACHE_ROOT
             and os.path.isdir(WORKSPACE_CACHE_ROOT)
             and not os.path.islink(WORKSPACE_CACHE_ROOT)
             and os.listdir(WORKSPACE_CACHE_ROOT)==[],
             "same isolated import policy and own empty cache namespace")
        modules=[]
        for name,module in sorted(sys.modules.items()):
            filename=getattr(module,"__file__",None)
            if filename and os.path.isabs(filename):
                path=os.path.realpath(filename)
                need(path in self.pins or path in self.sources
                     or (name=="__main__" and path==self.entry_origin),
                     "unexpected loaded module origin: "+name)
                modules.append({"name":name,"path":path})
        mapped=maps_paths()
        need(all(path in self.pins for path in mapped),"only frozen mapped images")
        return {"label":label,"modules":modules,"mapped_images":mapped,
                "fenv":self.fenv(label),"all_origins_bound":True,
                "import_policy":{"isolated":True,"no_site":True,
                    "dont_write_bytecode":True,"empty_cache":True,
                    "pycache_prefix":WORKSPACE_CACHE_ROOT}}

    def install_audit(self,read_paths,read_roots,write_roots):
        read_paths={os.path.realpath(p) for p in read_paths}|set(self.pins)|self.sources
        read_paths.add(self.entry_origin)
        current_maps=os.path.realpath("/proc/self/maps")
        need(current_maps=="/proc/%d/maps"%os.getpid(),"fixed current PID maps alias")
        read_paths.add(current_maps)
        read_roots=tuple(os.path.realpath(p) for p in read_roots)
        write_roots=tuple(os.path.realpath(p) for p in write_roots)
        def inside(path,roots):
            return any(path==root or path.startswith(root+os.sep) for root in roots)
        def denied(event,path=None,module=None):
            if len(self.denied)<64:
                record={"event":event,"path":str(path)[:512]}
                if module is not None:record["module"]=module
                self.denied.append(record)
            raise PermissionError("fixed diagnostic audit denied "+event)
        def hook(event,args):
            if event=="open":
                path=args[0]
                if isinstance(path,int):return
                try:path=os.path.realpath(os.fsdecode(path))
                except BaseException:denied(event,"unrepresentable")
                mode=args[1] if len(args)>1 else None
                flags=args[2] if len(args)>2 and type(args[2]) is int else 0
                writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
                if isinstance(mode,str):writing=writing or any(c in mode for c in "wax+")
                if writing:
                    if not inside(path,write_roots):denied(event,path)
                elif path not in read_paths and not inside(path,read_roots):
                    denied(event,path)
            elif event in ("os.mkdir","os.remove","os.rmdir","os.truncate",
                           "os.chmod","os.chown","os.utime"):
                path=args[0]
                if isinstance(path,int):denied(event,"fd mutation")
                path=os.path.realpath(os.fsdecode(path))
                if not inside(path,write_roots):denied(event,path)
            elif event in ("os.rename","os.link","os.symlink"):
                denied(event,"rename/link not needed")
            elif event=="import":
                name=args[0] if args else None
                safe=(name if type(name) is str and name.isascii() and 0<len(name)<=256
                      and all(part.isidentifier() for part in name.split('.'))
                      else '<unavailable>')
                denied(event,module=safe)
            elif (event.startswith("socket.") or event.startswith("subprocess.")
                  or event in ("os.system","os.fork","os.forkpty","os.exec","os.posix_spawn",
                               "ctypes.dlopen","ctypes.dlsym")):
                denied(event)
        sys.addaudithook(hook)
        return {"mechanism":"CPython audit; not an OS seccomp boundary",
                "read_paths":sorted(read_paths),"read_roots":list(read_roots),
                "write_roots":list(write_roots),"current_pid_maps":current_maps,
                "process_network_new_import_and_dlopen_denied":True}

    def finish(self):
        final=self.verify_loaded("after_semantic_inputs")
        for path,pin in sorted(self.pins.items()):
            need(image(path,self.checkpoint,path in self.empty_sources)==pin,
                 "whole runtime pin after diagnostic")
        need(not self.denied,"zero audit denials")
        return {"before":self.profile_before,"after":final,
                "fenv_samples":self.records,"audit_denials":self.denied,
                "full_runtime_files_unchanged":True}
