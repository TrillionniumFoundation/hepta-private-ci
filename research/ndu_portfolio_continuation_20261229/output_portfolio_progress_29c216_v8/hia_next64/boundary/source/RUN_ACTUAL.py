import hashlib,json,os,resource,signal,subprocess,sys,time
from pathlib import Path
S=Path(__file__).resolve().parent;B=S.parents[1]
A=S.parent/"actual_v1"
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def stable(p):
 st=p.stat();b=p.read_bytes();after=p.stat()
 assert (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
 assert st.st_nlink==1 and not p.is_symlink()
 return b
def write(p,b):
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert stable(p)==b
source=json.loads(stable(S/"SOURCE_MANIFEST.json"))
for name,v in source["files"].items():assert pin(stable(S/name))==v
before={n:pin(stable(S/n)) for n in source["files"]}
A.mkdir(exist_ok=False)
protocol=json.loads(stable(S/"PROTOCOL.json"))
origin=B/"runtime_hia/hia_cash_neighbor_bridge_v1_static_actual/NATIVE_OBJECT.o"
obj=stable(origin);assert pin(obj)["sha256"]==protocol["object_sha256"]
write(A/"NATIVE_OBJECT.original.o",obj)
fixture=stable(B/"runtime_hia/hia_cash_neighbor_bridge_v1/contracts/BOUNDARY_FIXTURES.json")
write(A/"FIXTURES.original.json",fixture)
cases=json.loads(fixture)["cases"];assert len(cases)==32
inp=("32\n"+"".join(f"{i} {c['bits']} {c['direction']}\n" for i,c in enumerate(cases))).encode("ascii")
write(A/"native.stdin",inp)
cores=os.sched_getaffinity(0);core=min(cores);stages=[]
def limits(cpu):
 os.sched_setaffinity(0,{core});os.nice(15)
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu+2))
 resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
 resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
def run(name,argv,timeout,cpu,data=None):
 start=time.monotonic_ns()
 p=subprocess.Popen(argv,cwd=A,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,preexec_fn=lambda:limits(cpu),env=dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1"))
 timed=False
 try:out,err=p.communicate(data,timeout=timeout)
 except subprocess.TimeoutExpired:
  timed=True;os.killpg(p.pid,signal.SIGKILL);out,err=p.communicate()
 end=time.monotonic_ns()
 assert len(out)+len(err)<=2097152
 write(A/(name+".stdout"),out);write(A/(name+".stderr"),err)
 rec=dict(stage=name,argv=argv,pid=p.pid,parent_pid=os.getpid(),returncode=p.returncode,timed_out=timed,start_ns=start,end_ns=end,elapsed_ns=end-start,stdout=pin(out),stderr=pin(err),complete_pipe_eof=True,single_cpu=core,cpu_limit=[cpu,cpu+2],as_limit=268435456)
 write(A/(name+".PROCESS.json"),(json.dumps(rec,sort_keys=True)+"\n").encode());stages.append(rec)
 if timed or p.returncode!=0:raise RuntimeError(name+" failed")
 return out
try:
 run("compile",["/usr/bin/gcc","-std=c11","-O2","-Wall","-Wextra","-Werror","-fno-fast-math","-no-pie",str(S/"HARNESS.c"),str(A/"NATIVE_OBJECT.original.o"),"-o",str(A/"harness")],40,20)
 executable=pin(stable(A/"harness"));write(A/"EXECUTABLE_PIN.json",(json.dumps(executable)+"\n").encode())
 run("native",[str(A/"harness")],10,3,inp)
 saved=run("reader",[sys.executable,"-E","-s","-S","-B",str(S/"READ_SAVED.py"),str(A)],10,3)
 result=json.loads(saved);assert result["passed"] and result["count"]==32
 assert pin(stable(A/"harness"))==executable and stable(origin)==obj
 after={n:pin(stable(S/n)) for n in source["files"]};assert before==after
 summary=dict(schema="hepta-hia-next64-boundary-actual-v1",passed=True,source_manifest=pin(stable(S/"SOURCE_MANIFEST.json")),hia_object=pin(obj),executable=executable,source_before_after=before,stages=stages,reader=result,native_calls=32,reference_model_calls=0,scope=protocol["scope"])
 write(A/"RESULT.json",(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode())
 print(json.dumps(dict(passed=True,result=pin(stable(A/"RESULT.json")),native_calls=32,stage_seconds={x["stage"]:x["elapsed_ns"]/1e9 for x in stages}),sort_keys=True))
except BaseException as exc:
 failure=dict(schema="hepta-hia-next64-failure-v1",passed=False,error=type(exc).__name__,message=str(exc),stages=stages)
 write(A/"FAILURE.json",(json.dumps(failure,sort_keys=True)+"\n").encode())
 raise
