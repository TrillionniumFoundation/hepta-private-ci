"""Bounded stdlib/native old33 rank-search process; no model or numerical package imports."""
import ctypes,errno,hashlib,os,resource,struct,sys
from pathlib import Path
def need(value,message):
    if not value:raise ValueError(message)
def checked(pin):
    p=Path(pin["path"]);need(p.is_absolute() and not p.is_symlink(),"absolute pinned runtime file")
    raw=p.read_bytes()
    need(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"whole runtime image pin")
    return raw
def limits():
    expected={resource.RLIMIT_CPU:(45,46),resource.RLIMIT_AS:(1073741824,1073741824),
              resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
    need(all(resource.getrlimit(k)==v for k,v in expected.items()),"new old33 exact process limits")
    affinity=sorted(os.sched_getaffinity(0))
    need(len(affinity)==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"one actual CPU/nice15")
    need(os.uname().sysname=="Linux" and os.uname().machine=="x86_64" and sys.byteorder=="little"
         and struct.calcsize("P")==8 and struct.calcsize("L")==8,"Linux LP64 little-endian x86_64")
    return {"rlimits":{str(k):list(resource.getrlimit(k)) for k in expected},"affinity":affinity,"nice":15}
class RuntimeProfile:
    def __init__(self,pins):
        self.pins=pins;self.calls=0;self.fegetround_calls=0;self.fegetenv_calls=0
        checked(pins["python"]);checked(pins["libm"]);checked(pins["libseccomp"])
        need(Path(sys.executable).resolve()==Path(pins["python"]["path"]).resolve(),"frozen current parser interpreter")
        self.libm=ctypes.CDLL(pins["libm"]["path"])
        self.libm.fegetround.argtypes=[];self.libm.fegetround.restype=ctypes.c_int
        self.libm.fegetenv.argtypes=[ctypes.c_void_p];self.libm.fegetenv.restype=ctypes.c_int
    def __call__(self):
        need(self.calls<2,"two runtime profiles only");self.calls+=1
        actual=self.libm.fegetround();self.fegetround_calls+=1
        buf=(ctypes.c_ubyte*32)();rc=self.libm.fegetenv(ctypes.byref(buf));self.fegetenv_calls+=1
        need(rc==0 and actual==0,"actual glibc FE_TONEAREST before JSON numeric consumption")
        raw=bytes(buf);mxcsr=int.from_bytes(raw[28:32],"little")
        need((mxcsr & (0x6000|0x8000|0x0040))==0,"current RN mode, FTZ and DAZ clear")
        need((mxcsr & 0x1f80)==0x1f80,"all six SSE exception masks enabled")
        need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual process thread")
        need(not ({"numpy","scipy","torch","jax","tensorflow","numba"} & set(sys.modules)),"no numerical package imported")
        return {"python":list(sys.version_info[:3]),"python_executable":sys.executable,
                "python_image":self.pins["python"],"libm_image":self.pins["libm"],"libseccomp_image":self.pins["libseccomp"],
                "byteorder":sys.byteorder,"pointer_bits":64,
                "uname":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),
                "limits":limits(),"FE_TONEAREST":True,"glibc_fenv_raw_hex":raw.hex(),"MXCSR":mxcsr,
                "FTZ":False,"DAZ":False,"SSE_exceptions_masked":True,"profile_observations":self.calls,
                "profile_fegetround_calls":self.fegetround_calls,"profile_fegetenv_calls":self.fegetenv_calls,
                "profile_fesetenv_calls":0,"profile_libm_handle_loads":1,
                "native_call_fenv_counts_separate":True,"same_as_historical_BLAS_claimed":False,
                "new_NumPy_Actor_equivalence_claimed":False}
def install(pins):
    need(not any(x in sys.modules for x in ("numpy","scipy","torch","jax","tensorflow","numba")),"no early numerical imports")
    checked(pins["libseccomp"]);lib=ctypes.CDLL(pins["libseccomp"]["path"])
    lib.seccomp_init.argtypes=[ctypes.c_uint32];lib.seccomp_init.restype=ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p];lib.seccomp_syscall_resolve_name.restype=ctypes.c_int
    lib.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint];lib.seccomp_rule_add.restype=ctypes.c_int
    lib.seccomp_load.argtypes=[ctypes.c_void_p];lib.seccomp_load.restype=ctypes.c_int
    lib.seccomp_release.argtypes=[ctypes.c_void_p];lib.seccomp_release.restype=None
    libc=ctypes.CDLL(None,use_errno=True)
    libc.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong];libc.prctl.restype=ctypes.c_int
    need(libc.prctl(38,1,0,0,0)==0,"no_new_privs")
    names=("fork","vfork","clone","clone3","execve","execveat","socket","socketpair","connect","bind","listen",
           "accept","accept4","sendto","sendmsg","sendmmsg","recvfrom","recvmsg","recvmmsg","shutdown",
           "io_uring_setup","io_uring_enter","io_uring_register")
    ctx=lib.seccomp_init(0x7fff0000);need(bool(ctx),"seccomp context");rules=[]
    try:
        for name in names:
            number=lib.seccomp_syscall_resolve_name(name.encode());need(number>=0,"known syscall "+name)
            need(lib.seccomp_rule_add(ctx,0x00050000|errno.EPERM,number,0)==0,"native deny "+name)
            rules.append({"name":name,"number":number})
        need(lib.seccomp_load(ctx)==0,"native deny filter")
    finally:lib.seccomp_release(ctx)
    need(libc.prctl(39,0,0,0,0)==1 and libc.prctl(21,0,0,0,0)==2,"actual NNP/seccomp")
    denied=[]
    def audit(event,args):
        if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork","os.forkpty","os.posix_spawn","os.exec","pty.spawn"):
            denied.append({"event":event,"kind":"process_or_network"});raise PermissionError("extra process/network forbidden")
        if event=="import" and args:
            top=str(args[0]).split(".",1)[0]
            if top.startswith("hepta_") or top in {"colab_cli","google","googleapiclient","kaggle","boto3","botocore","azure",
                                                  "requests","httpx","numpy","scipy","torch","jax","tensorflow","numba"}:
                denied.append({"event":event,"kind":"SDK_solver_model_import","name":top})
                raise PermissionError("SDK/solver/model import forbidden")
    sys.addaudithook(audit)
    need(len(list(Path("/proc/self/task").iterdir()))==1,"one thread after guard")
    return {"native_process_thread_network_denials":rules,"no_new_privs":1,"seccomp_mode":2,
            "new_local_modules_loaded_from_pinned_bytes_at_real_origins":True,
            "does_not_replace_native_qualification_or_output_checks":True},denied

