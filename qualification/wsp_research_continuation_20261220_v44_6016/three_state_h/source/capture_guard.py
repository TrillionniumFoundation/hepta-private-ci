import ctypes,errno,hashlib,math,os,platform,resource,struct,sys
from pathlib import Path
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def limits():
 expected={resource.RLIMIT_CPU:(5,6),resource.RLIMIT_AS:(536870912,536870912),
 resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==v for k,v in expected.items()),"new independent three-state capture process limits")
 need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"single affinity/nice15")
 need(platform.system()=="Linux" and platform.machine()=="x86_64" and sys.byteorder=="little","declared numerical ABI")
 return {"rlimits":{str(k):list(resource.getrlimit(k)) for k in expected},"affinity":sorted(os.sched_getaffinity(0)),"nice":15}

def runtime_denials_and_inventory():
 need("numpy" not in sys.modules,"no early numerical import")
 import threadpoolctl
 module=Path(threadpoolctl.__file__).resolve();raw=module.read_bytes()
 cls=threadpoolctl.ThreadpoolController
 need(cls._system_libraries.get("libc") is None,"fresh actual inventory cache")
 libc=ctypes.CDLL("libc.so.6",mode=os.RTLD_NOLOAD)
 need(hasattr(libc,"dl_iterate_phdr"),"loaded libc inventory")
 cls._system_libraries["libc"]=libc
 need(cls._get_libc() is libc and "numpy" not in sys.modules,"actual loaded libc only; original inspection preserved")
 lib=ctypes.CDLL("libseccomp.so.2")
 lib.seccomp_init.argtypes=[ctypes.c_uint32];lib.seccomp_init.restype=ctypes.c_void_p
 lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p];lib.seccomp_syscall_resolve_name.restype=ctypes.c_int
 lib.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint];lib.seccomp_rule_add.restype=ctypes.c_int
 lib.seccomp_load.argtypes=[ctypes.c_void_p];lib.seccomp_load.restype=ctypes.c_int
 lib.seccomp_release.argtypes=[ctypes.c_void_p];lib.seccomp_release.restype=None
 c=ctypes.CDLL(None,use_errno=True);c.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong];c.prctl.restype=ctypes.c_int
 need(c.prctl(38,1,0,0,0)==0,"no_new_privs")
 denied=("fork","vfork","clone","clone3","execve","execveat","socket","socketpair","connect","bind","listen",
 "accept","accept4","sendto","sendmsg","sendmmsg","recvfrom","recvmsg","recvmmsg","shutdown","io_uring_setup","io_uring_enter","io_uring_register")
 ctx=lib.seccomp_init(0x7fff0000);need(bool(ctx),"seccomp context");native=[]
 try:
  for name in denied:
   nr=lib.seccomp_syscall_resolve_name(name.encode());need(nr>=0,"known syscall "+name)
   need(lib.seccomp_rule_add(ctx,0x00050000|errno.EPERM,nr,0)==0,"native process/network deny "+name);native.append({"name":name,"number":nr})
  need(lib.seccomp_load(ctx)==0,"native deny filter loaded")
 finally:lib.seccomp_release(ctx)
 need(c.prctl(39,0,0,0,0)==1 and c.prctl(21,0,0,0,0)==2,"actual NNP and seccomp mode")
 attempts=[]
 def audit(event,args):
  if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork","os.forkpty","os.posix_spawn","os.exec","pty.spawn"):
   attempts.append(event);raise PermissionError("additional process/network not allowed")
  if event=="import" and args:
   top=str(args[0]).split(".",1)[0]
   if top.startswith("hepta_") or top in {"colab_cli","google","googleapiclient","kaggle","boto3","botocore","azure","requests","httpx","scipy"}:
    attempts.append("SDK/solver import:"+top);raise PermissionError("SDK or solver not allowed")
 sys.addaudithook(audit)
 need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual thread before numerical import")
 return {"threadpoolctl_module":{"path":str(module),"bytes":len(raw),"sha256":sha(raw)},
 "loaded_libc_cache_only":True,"threadpool_info_and_native_num_threads_functions_unchanged":True,
 "native_process_thread_network_denials":native,"no_new_privs":1,"seccomp_mode":2},attempts

def exact_f32_lift_bytes(raw):
 need(len(raw)==4,"one original F32 storage word")
 word=int.from_bytes(raw,"little");sign=(word>>31)<<63;exponent=(word>>23)&255;fraction=word&0x7fffff
 need(exponent!=255,"finite original F32 word")
 if exponent:lift=sign|((exponent+896)<<52)|(fraction<<29)
 elif not fraction:lift=sign
 else:
  k=fraction.bit_length()-1
  lift=sign|((k-149+1023)<<52)|((fraction-(1<<k))<<(52-k))
 return lift.to_bytes(8,"little")

def layout(a):
 return {"shape":list(a.shape),"strides":list(a.strides),"dtype":str(a.dtype),
 "C_CONTIGUOUS":bool(a.flags.c_contiguous),"ALIGNED":bool(a.flags.aligned),"OWNDATA":bool(a.flags.owndata)}

THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
def rounding_check():
 lib=ctypes.CDLL("libm.so.6",mode=os.RTLD_NOLOAD)
 fn=lib.fegetround;fn.argtypes=[];fn.restype=ctypes.c_int
 actual=fn();need(actual==0,"actual FE_TONEAREST")
 return actual

def profile(np):
 from threadpoolctl import threadpool_info
 rounding_check();pools=threadpool_info()
 need(0<len(pools)<=8 and all(x.get("num_threads")==1 for x in pools),"all actual numerical pools single-thread")
 need(all(os.environ.get(k)=="1" for k in THREAD_KEYS),"frozen thread environment")
 libs=[]
 for row in pools:
  p=Path(row["filepath"]).resolve();b=p.read_bytes();need(len(b)<=64*1024*1024,"bounded numerical image")
  libs.append({"path":str(p),"bytes":len(b),"sha256":sha(b),"api":{k:row.get(k) for k in ("user_api","internal_api","num_threads","version","architecture")}})
 core=Path(np._core._multiarray_umath.__file__).resolve();b=core.read_bytes();need(len(b)<=64*1024*1024,"bounded NumPy core")
 need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual numerical thread")
 return {"python":list(sys.version_info[:3]),"python_executable":sys.executable,"numpy":np.__version__,"byteorder":sys.byteorder,
   "pointer_bits":struct.calcsize("P")*8,"machine":platform.machine(),"uname":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),"FE_TONEAREST":True,
   "numpy_core":{"path":str(core),"bytes":len(b),"sha256":sha(b)},"numerical_libraries":libs,
   "thread_environment":{k:os.environ[k] for k in THREAD_KEYS},"limits":limits(),
   "same_as_historical_platform_claimed":False,"DAZ_FTZ_global_domain_qualification_claimed":False}
