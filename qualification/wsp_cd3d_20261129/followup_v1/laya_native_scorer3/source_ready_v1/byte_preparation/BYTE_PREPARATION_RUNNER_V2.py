import base64,hashlib,json,os,resource,signal,stat,subprocess,sys,time
from pathlib import Path
signal.alarm(120)
ROOT=Path("/home/qq/.local/share/hepta-research/laya-s3-fixed-prefix-qualification-20261129-v2")
ROOT.mkdir(mode=0o700,exist_ok=False)
payload=json.loads(sys.argv[1]);began=time.monotonic()
result={"schema":"hepta.laya.scorer3.byte-preparation-environment.v1","status":"INCOMPLETE","numeric_decodes_by_export":0,"suffix_calls":0,"encoder_calls":0,"labels_read":0,"compiler_calls":0,"inputs":[],"processes":[]}
def require(v,m):
 if not v:raise ValueError(m)
def sha(v):return hashlib.sha256(v).hexdigest()
def write(name,raw):
 path=ROOT/name
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 d=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}
def pin_file(path,expected,expected_size):
 path=Path(path);before=path.stat(follow_symlinks=False)
 require(path.is_absolute() and path.resolve()==path and stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==expected_size,"regular canonical pinned file")
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,"rb") as f:
  opened=os.fstat(f.fileno());d=hashlib.sha256()
  while b:=f.read(1048576):d.update(b)
  after=os.fstat(f.fileno())
 end=path.stat(follow_symlinks=False)
 identity=lambda s:(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 require(identity(before)==identity(opened)==identity(after)==identity(end) and d.hexdigest()==expected,"pinned complete bytes")
 return {"path":str(path),"bytes":expected_size,"sha256":expected}
def child(name,argv,wall,cpu,as_bytes,rss_bytes):
 out=ROOT/(name+".stdout.log");err=ROOT/(name+".stderr.log")
 def limits():
  resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu))
  resource.setrlimit(resource.RLIMIT_AS,(as_bytes,as_bytes))
  resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024**2,32*1024**2))
  resource.setrlimit(resource.RLIMIT_CORE,(0,0))
  resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
 env=os.environ.copy();env.update({"OMP_NUM_THREADS":"2","MKL_NUM_THREADS":"2","CUDA_VISIBLE_DEVICES":"","HIP_VISIBLE_DEVICES":"","ROCR_VISIBLE_DEVICES":"","PYTHONDONTWRITEBYTECODE":"1"})
 start=time.monotonic();peak=0;reason=None
 with out.open("xb") as fo,err.open("xb") as fe:
  proc=subprocess.Popen(argv,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=fo,stderr=fe,start_new_session=True,preexec_fn=limits,env=env)
  while True:
   got,status,usage=os.wait4(proc.pid,os.WNOHANG)
   if got:
    proc.returncode=os.waitstatus_to_exitcode(status);break
   try:
    for line in Path("/proc/"+str(proc.pid)+"/status").read_text().splitlines():
     if line.startswith("VmRSS:"):peak=max(peak,int(line.split()[1])*1024)
   except FileNotFoundError:pass
   if reason is None and (time.monotonic()-start>wall or peak>rss_bytes):
    reason="wall" if time.monotonic()-start>wall else "rss"
    os.killpg(proc.pid,signal.SIGKILL)
   time.sleep(0.02)
  fo.flush();fe.flush();os.fsync(fo.fileno());os.fsync(fe.fileno())
 rec={"name":name,"argv":argv,"pid":proc.pid,"returncode":proc.returncode,"reaped":True,"external_wall_seconds":time.monotonic()-start,"cpu_user_seconds":usage.ru_utime,"cpu_system_seconds":usage.ru_stime,"rusage_peak_rss_bytes":usage.ru_maxrss*1024,"sampled_peak_rss_bytes":peak,"limit_kill_reason":reason,"limits":{"wall_seconds":wall,"cpu_seconds":cpu,"address_space_bytes":as_bytes,"rss_bytes":rss_bytes},"stdout":pin_file(out,sha(out.read_bytes()),out.stat().st_size),"stderr":pin_file(err,sha(err.read_bytes()),err.stat().st_size)}
 result["processes"].append(rec)
 write(name+".PROCESS.json",(json.dumps(rec,indent=2,sort_keys=True)+"\n").encode())
 require(proc.returncode==0 and reason is None and usage.ru_maxrss*1024<=rss_bytes,"child did not pass")
try:
 for x in payload["sources"]:
  raw=x["content"].encode();require(len(raw)==x["bytes"] and sha(raw)==x["sha256"],"exact source transport")
  result["inputs"].append(write(x["name"],raw))
 for x in payload["adapters"]:
  raw=base64.b64decode(x["base64"],validate=True);require(len(raw)==x["bytes"] and sha(raw)==x["sha256"],"exact original adapter transport")
  result["inputs"].append(write(x["name"],raw))
 for x in payload["runtime_files"]:result["inputs"].append(pin_file(x["path"],x["sha256"],x["bytes"]))
 base="/home/qq/.local/share/hepta-research/laya-fixed-base-byte-recovery-cd3d-20261129-v1/base3_raw_v1/"
 exporter=ROOT/"export_packet.py"
 argv=["/usr/bin/python3.14","-I","-B",str(exporter),"--archive","/home/qq/.local/share/hepta-research/wsp-library-source-cd3d-20261129-attempt4/Hepta_WSP_Actual_Checkpoint_20261128.zip","--archive-sha256","4009eb07ca22df1a209cd19393f4bae05c15f873830ad168d67e8ab774131e26","--custody",base+"BASE3_RAW_CUSTODY_V1.json","--weight",base+"scorer.3.weight.raw","--bias",base+"scorer.3.bias.raw","--parent",str(ROOT/"actual_laya_parent.safetensors"),"--candidate",str(ROOT/"actual_laya_direct_last_1.0.safetensors"),"--expected-self-sha256","b78dd0df6820482456b6bee113a33f8580f475bfff6d585820ceb83e808d9720","--output",str(ROOT/"FROZEN_PACKET.bin"),"--receipt",str(ROOT/"PACKET_EXPORT_RESULT_V1.json")]
 child("BYTE_EXPORT",argv,45,15,512*1024**2,256*1024**2)
 export=json.loads((ROOT/"PACKET_EXPORT_RESULT_V1.json").read_text())
 require(export["status"]=="PASS_BYTE_DERIVATION_ONLY_NO_MODEL_CALLS","export outcome")
 result["packet"]=pin_file(export["packet"]["path"],export["packet"]["sha256"],22072137)
 argv=["/home/qq/.venvs/rocm10/bin/python","-I","-B",str(ROOT/"independent_reference.py"),"preflight","--expected-self-sha256","8828e98494b11ec9f03d93b64248c8225917cbf13cc84a702d4be827f45abd73","--expected-python-sha256","52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41","--expected-torch-version","2.13.0+rocm10.0.0","--receipt",str(ROOT/"TORCH_ENVIRONMENT_PREFLIGHT_V1.json")]
 child("TORCH_PREFLIGHT",argv,45,20,16*1024**3,2*1024**3)
 preflight=json.loads((ROOT/"TORCH_ENVIRONMENT_PREFLIGHT_V1.json").read_text())
 require(preflight["status"]=="PASS_ENVIRONMENT_ONLY_ZERO_SUFFIX_CALLS" and all(v==0 for v in preflight["counts"].values()),"zero-suffix environment outcome")
 result["environment"]=preflight["environment"]
 result["status"]="PASS_BYTE_PACKET_AND_ENVIRONMENT_ONLY_NO_SUFFIX_CALLS"
except BaseException as e:
 result["status"]="FAIL";result["error"]={"type":type(e).__name__,"message":str(e)}
 raise
finally:
 result["wall_seconds"]=time.monotonic()-began
 receipt=write("PREPARATION_RESULT_V2.json",(json.dumps(result,indent=2,sort_keys=True)+"\n").encode())
 print(json.dumps({"status":result["status"],"receipt":receipt,"packet":result.get("packet"),"suffix_calls":0}))
