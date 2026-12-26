"""Observe this provider image; never claim it is the old ROG/local image.

No dependency installation, environment probe child, numerical test or mutable
floating control state. The caller supplies its exact sources and input paths.
"""
import ctypes
import hashlib
import importlib.util
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import sysconfig

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def raw_pin(path, count):
    path = Path(path).resolve(strict=True)
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= 134217728
             and not before.st_mode & 0o022, "ordinary bounded non-writable runtime origin")
        h, total = hashlib.sha256(), 0
        while True:
            block = f.read(1048576)
            if not block: break
            total += len(block); h.update(block)
        after = os.fstat(f.fileno())
    fields = ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_uid","st_gid")
    need(total == before.st_size and all(getattr(before,k)==getattr(after,k) for k in fields),
         "stable runtime origin while hashing")
    count["runtime_file_hash_checks"] = count.get("runtime_file_hash_checks",0)+1
    count["runtime_file_bytes_hashed"] = count.get("runtime_file_bytes_hashed",0)+total
    return {"path":str(path), "bytes":total, "sha256":h.hexdigest(),
            "uid":before.st_uid, "gid":before.st_gid, "mode":stat.S_IMODE(before.st_mode)}

def executable_mappings():
    paths = set()
    with open("/proc/self/maps","r") as f:
        for line in f:
            fields = line.rstrip().split(None,5)
            if len(fields)==6 and "x" in fields[1] and fields[5].startswith("/"):
                need(not fields[5].endswith(" (deleted)"),"no deleted executable mapping")
                paths.add(str(Path(fields[5]).resolve(strict=True)))
    return paths

def early_deny_network_and_process():
    denied = []
    def hook(event,args):
        if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork",
                "os.forkpty","os.posix_spawn","os.posix_spawnp","os.exec"):
            denied.append({"event":event,"details":str(args[:2])[:500]})
            raise PermissionError("normal scientific child has no network or new process")
    sys.addaudithook(hook)
    return denied

class Runtime:
    def __init__(self, task_paths, output_root, count):
        self.count, self.task_paths = count, {str(Path(p).resolve()) for p in task_paths}
        self.output_root = str(Path(output_root).resolve())
        self.denials, self.absent_reads, self.snapshots = [], [], []
        self.images, self.absent, self.installed_audit = {}, set(), False
        need(sys.implementation.name=="cpython" and sys.byteorder=="little"
             and os.uname().sysname=="Linux" and os.uname().machine=="x86_64"
             and struct.calcsize("P")==8 and sys.float_info.radix==2
             and sys.float_info.mant_dig==53 and sys.float_info.max_exp==1024,
             "actual CPython Linux x86_64 binary64 platform")
        for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS",
                     "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"):
            os.environ[name]="1"
        sys.dont_write_bytecode=True
        mappings=executable_mappings()
        libc=[p for p in mappings if Path(p).name=="libc.so.6"]
        libm=[p for p in mappings if Path(p).name=="libm.so.6"]
        need(len(libc)==len(libm)==1,"one actual already-loaded glibc and libm image")
        self.libc_path,self.libm_path=libc[0],libm[0]
        self.libc,self.libm=ctypes.CDLL(libc[0]),ctypes.CDLL(libm[0])
        self.getround=self.libm.fegetround;self.getround.argtypes=[];self.getround.restype=ctypes.c_int
        self.getenv=self.libm.fegetenv;self.getenv.argtypes=[ctypes.c_void_p];self.getenv.restype=ctypes.c_int
        self.observe()

    def observe(self):
        frame=(ctypes.c_ubyte*32)()
        self.count["fegetround_metadata_calls"]=self.count.get("fegetround_metadata_calls",0)+1
        rounding=self.getround()
        self.count["fegetenv_metadata_calls"]=self.count.get("fegetenv_metadata_calls",0)+1
        status=self.getenv(ctypes.addressof(frame))
        mxcsr=struct.unpack("<I",bytes(frame)[28:32])[0]
        need(status==0 and rounding==0 and mxcsr&0x6000==0 and mxcsr&0x8040==0
             and mxcsr&0x1f80==0x1f80,"RNE, gradual subnormals, masked SSE exceptions")
        item={"rounding":rounding,"mxcsr":mxcsr,"control_bits":mxcsr&0xffc0,
              "floating_control_modified":False,"sticky_status_flags_not_required_equal":True}
        self.snapshots.append(item)
        return item

    def import_numeric(self):
        # Import-only bootstrap, before the task file audit; network/process denial
        # was installed by the outer entry before this function. No warmup arrays.
        import numpy as np
        import numpy.lib.format
        import fractions
        import pickle
        import tempfile
        import warnings
        import threadpoolctl
        need("torch" not in sys.modules and "scipy" not in sys.modules,"no Torch/SciPy dependency or training")
        need(np.dtype("<f8").itemsize==8 and np.dtype("<i8").itemsize==8
             and callable(np.load) and callable(np.savez) and callable(np.isfinite),"required NumPy APIs and types")
        cache=threadpoolctl.ThreadpoolController._system_libraries
        if "libc" in cache:
            need(str(Path(cache["libc"]._name).resolve())==self.libc_path,"same pre-existing libc cache")
        else:
            cache["libc"]=self.libc
        self.controller=threadpoolctl.ThreadpoolController()
        self.np,self.threadpoolctl=np,threadpoolctl
        return np

    def freeze_runtime_origins(self):
        """Record this run's actual allowable files, not a past image's manifest."""
        stdlibs={Path(sysconfig.get_path(k)).resolve() for k in ("stdlib","platstdlib")}
        package=Path(self.np.__file__).resolve().parent
        roots=stdlibs|{package}
        library=package.parent/"numpy.libs"
        if library.is_dir(): roots.add(library.resolve())
        files=set(executable_mappings())|{str(Path(sys.executable).resolve()),str(Path(self.threadpoolctl.__file__).resolve())}
        files.update(self.task_paths)
        for root in sorted(roots):
            for folder,dirs,names in os.walk(root,followlinks=False):
                dirs[:]=sorted(d for d in dirs if d not in ("site-packages","dist-packages")
                               and not (Path(folder)/d).is_symlink())
                for name in sorted(names):
                    p=Path(folder)/name
                    if p.is_symlink(): continue
                    if p.is_file(): files.add(str(p.resolve()))
                    need(len(files)<=8192,"finite runtime filename inventory")
        for module in list(sys.modules.values()):
            value=getattr(module,"__file__",None)
            if value and os.path.isabs(value) and Path(value).is_file():
                files.add(str(Path(value).resolve()))
        total=0
        for path in sorted(files-self.task_paths):
            item=raw_pin(path,self.count); total+=item["bytes"]
            need(total<=536870912 and len(self.images)<8192,"512MiB/8192 actual runtime origins cap")
            self.images[path]=item
        # Exact absent import probes only, derived from bound .py origins and
        # the interpreter's conventional standard ZIP. No writable cache roots.
        for path in self.images:
            if path.endswith(".py"):
                cached=importlib.util.cache_from_source(path,optimization="")
                if not Path(cached).exists(): self.absent.add(str(Path(cached).resolve()))
        for standard in stdlibs:
            standard_zip=standard.parent/("python%d%d.zip"%sys.version_info[:2])
            if str(standard_zip) in sys.path and not standard_zip.exists():
                self.absent.add(str(standard_zip.resolve()))
        need(len(self.absent)<=8192,"finite declared absent import probes")
        return self.snapshot()

    def snapshot(self):
        modules=[]
        for name,module in sorted(sys.modules.items()):
            path=getattr(module,"__file__",None)
            if not path or not os.path.isabs(path): continue
            p=str(Path(path).resolve())
            if p in self.images:
                modules.append({"module":name,"path":p,"sha256":self.images[p]["sha256"]})
            elif p in self.task_paths:
                modules.append({"module":name,"path":p,"identity_scope":"separate frozen task source"})
            else:
                raise RuntimeError("unexpected actual module origin: "+name+":"+p)
        mappings=executable_mappings()
        need(mappings<=set(self.images),"every actual executable mapping in observed origin manifest")
        pools=self.controller.info()
        need(pools and all(x.get("num_threads")==1 and str(Path(x["filepath"]).resolve()) in self.images
                           for x in pools),"actual one-thread numerical pools with whole-byte origins")
        return {"python_version":sys.version,"python_executable":str(Path(sys.executable).resolve()),
                "numpy_version":self.np.__version__,"threadpoolctl_version":self.threadpoolctl.__version__,
                "same_as_old_ROG_or_local_runtime_claimed":False,
                "uname":list(os.uname()),"floating_point":self.observe(),
                "numpy_error_settings":self.np.geterr(),"threadpools":pools,
                "module_origins":modules,"executable_mappings":sorted(mappings),
                "origin_manifest":list(self.images.values()),"declared_absent_import_probes":sorted(self.absent),
                "current_PID_maps":os.path.realpath('/proc/self/maps'),
                "libc_cache_binding":{"path":self.libc_path,"find_library_subprocess":False},
                "all_transitive_system_files_claimed":False}

    def install_audit(self):
        need(not self.installed_audit,"one task audit installation")
        maps=os.path.realpath('/proc/self/maps')
        need(maps=='/proc/%d/maps'%os.getpid(),"exact current PID maps alias")
        allowed=set(self.images)|self.task_paths|{'/proc/self/maps',maps}
        def deny(event,details):
            if len(self.denials)<128:self.denials.append({"event":event,"details":str(details)[:1000]})
            raise PermissionError("rowspace fixed task audit: "+event)
        def hook(event,args):
            if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.fork',
                    'os.forkpty','os.posix_spawn','os.posix_spawnp','os.exec','os.remove','os.rename','os.rmdir'):
                deny(event,args[:2])
            if event=='open':
                path,mode,flags=args
                if isinstance(path,int): return
                p=os.path.realpath(os.fsdecode(path))
                own=p.startswith(self.output_root+'/')
                write=flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)
                if write and not own:deny(event,p)
                if not write and not own and p not in allowed:
                    if p in self.absent and not os.path.lexists(p):
                        need(len(self.absent_reads)<256,"bounded absent import read diagnostics")
                        self.absent_reads.append({"path":p,"mode":mode,"flags":flags,"absent_at_probe":True})
                    else:deny(event,p)
            if event=='os.mkdir':
                p=os.path.realpath(os.fsdecode(args[0]))
                if not p.startswith(self.output_root+'/'):deny(event,p)
        sys.addaudithook(hook)
        self.installed_audit=True

    def finish(self):
        changed=[]
        for path,expected in self.images.items():
            observed=raw_pin(path,self.count)
            if observed!=expected:changed.append({"before":expected,"after":observed})
        newly_present=[p for p in sorted(self.absent) if os.path.lexists(p)]
        after=self.snapshot()
        after.update(ending_origin_changes=changed,declared_absent_paths_became_present=newly_present,
                     absent_import_read_diagnostics=list(self.absent_reads),audit_denials=list(self.denials))
        after['ending_passed']=not changed and not newly_present and not self.denials and 'torch' not in sys.modules and 'scipy' not in sys.modules
        after['Torch_or_SciPy_imported']='torch' in sys.modules or 'scipy' in sys.modules
        return after
