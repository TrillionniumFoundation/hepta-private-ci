"""Process-only guards for exact saved-value diagnosis; no numerical libraries."""
import ctypes,errno,os,resource,sys
from pathlib import Path
def need(v,m):
    if not v:raise ValueError(m)
def limits():
    expected={resource.RLIMIT_CPU:(5,6),resource.RLIMIT_AS:(268435456,268435456),
        resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
    need(all(resource.getrlimit(k)==v for k,v in expected.items()),"frozen independent diagnostic limits")
    need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"one CPU/nice15")
    need(os.uname().sysname=="Linux" and os.uname().machine=="x86_64" and sys.byteorder=="little","declared saved-word ABI")
    return {"rlimits":{str(k):list(resource.getrlimit(k)) for k in expected},
        "affinity":sorted(os.sched_getaffinity(0)),"nice":15}
def install():
    need(not any(k in sys.modules for k in ("numpy","scipy","torch","tensorflow","jax")),"no early numerical library")
    lib=ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes=[ctypes.c_uint32];lib.seccomp_init.restype=ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p];lib.seccomp_syscall_resolve_name.restype=ctypes.c_int
    lib.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint];lib.seccomp_rule_add.restype=ctypes.c_int
    lib.seccomp_load.argtypes=[ctypes.c_void_p];lib.seccomp_load.restype=ctypes.c_int
    lib.seccomp_release.argtypes=[ctypes.c_void_p];lib.seccomp_release.restype=None
    c=ctypes.CDLL(None,use_errno=True)
    c.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong];c.prctl.restype=ctypes.c_int
    need(c.prctl(38,1,0,0,0)==0,"no_new_privs")
    names=("fork","vfork","clone","clone3","execve","execveat","socket","socketpair","connect","bind","listen",
        "accept","accept4","sendto","sendmsg","sendmmsg","recvfrom","recvmsg","recvmmsg","shutdown",
        "io_uring_setup","io_uring_enter","io_uring_register")
    ctx=lib.seccomp_init(0x7fff0000);need(bool(ctx),"seccomp context");native=[]
    try:
        for name in names:
            nr=lib.seccomp_syscall_resolve_name(name.encode());need(nr>=0,"known syscall "+name)
            need(lib.seccomp_rule_add(ctx,0x00050000|errno.EPERM,nr,0)==0,"process/network deny "+name)
            native.append({"name":name,"number":nr})
        need(lib.seccomp_load(ctx)==0,"native filter loaded")
    finally:lib.seccomp_release(ctx)
    need(c.prctl(39,0,0,0,0)==1 and c.prctl(21,0,0,0,0)==2,"actual NNP and filter")
    attempts=[]
    def audit(event,args):
        if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork","os.forkpty","os.posix_spawn","os.exec","pty.spawn"):
            attempts.append(event);raise PermissionError("extra process/network forbidden")
        if event=="import" and args:
            top=str(args[0]).split(".",1)[0]
            if top.startswith("hepta_") or top in {"numpy","scipy","torch","tensorflow","jax","colab_cli","google","googleapiclient","kaggle","boto3","botocore","azure","requests","httpx"}:
                attempts.append("numerical/SDK import:"+top);raise PermissionError("model, solver, or SDK import forbidden")
    sys.addaudithook(audit)
    need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual thread")
    lm=ctypes.CDLL("libm.so.6",mode=os.RTLD_NOLOAD)
    fe=lm.fegetround;fe.argtypes=[];fe.restype=ctypes.c_int
    need(fe()==0,"FE_TONEAREST for original JSON F64 interpretation")
    return {"FE_TONEAREST":True,"native_process_thread_network_denials":native,"no_new_privs":1,"seccomp_mode":2,
        "numpy_and_model_libraries_forbidden":True,"Fraction_only_for_matrix_and_projection_arithmetic":True,
        "python":list(sys.version_info[:3]),"python_executable":sys.executable,
        "uname":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),
        "limits":limits(),"not_a_provider_attestation":True},attempts
