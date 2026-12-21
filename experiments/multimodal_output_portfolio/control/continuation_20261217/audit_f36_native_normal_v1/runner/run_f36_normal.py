"""ROOT isolated snapshots, original formatting gate, six std-only builds, normal parity."""
import hashlib,json,os,resource,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/f36-native-functional-v1")
RUST=Path("/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin")
JUST="/home/qian-qi/.cargo/bin/just";GIT="/usr/bin/git"
T=time.monotonic();checks=0;receipts=[]
def need(v,m):
 global checks
 checks+=1
 if not v: raise ValueError(m)
 if checks>20000 or time.monotonic()-T>230: raise RuntimeError("F36 work bound")
def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def verify(b,p):
 q=pin(b)
 for k in ("bytes","sha256","git_blob"):
  if k in p: need(q[k]==p[k],"identity "+k)
 return q
def put(p,b):
 need(ROOT in p.parents and p.resolve(strict=False)==p,"exclusive task child")
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f: f.write(b);f.flush();os.fsync(f.fileno())
 return verify(p.read_bytes(),pin(b))
def save(name,x): return put(ROOT/name,(json.dumps(x,sort_keys=True,indent=2)+"\n").encode())
ENV=dict(os.environ);ENV["PATH"]=str(RUST)+":/home/qian-qi/.cargo/bin:/usr/bin:/bin";ENV["PYTHONDONTWRITEBYTECODE"]="1";ENV["LANG"]="C.UTF-8";ENV["LC_ALL"]="C.UTF-8"
def run(name,args,cwd,extra=None):
 need(True,"command budget")
 env=dict(ENV);env.update(extra or {})
 start=time.monotonic()
 p=subprocess.run(args,cwd=cwd,env=env,capture_output=True,timeout=max(1,230-(time.monotonic()-T)),check=False)
 need(len(p.stdout)<=1048576 and len(p.stderr)<=1048576,"bounded command logs")
 put(ROOT/"logs"/(name+".stdout"),p.stdout);put(ROOT/"logs"/(name+".stderr"),p.stderr)
 r={"name":name,"argv":args,"cwd":str(cwd),"env_delta":extra or {},"returncode":p.returncode,"stdout":pin(p.stdout),"stderr":pin(p.stderr),"wall_seconds":time.monotonic()-start}
 receipts.append(r);save("logs/"+name+".receipt.json",r)
 need(p.returncode==0,"command failed "+name);return p
raw=sys.stdin.buffer.read((1<<20)+1);need(len(raw)<=1<<20,"envelope cap");E=json.loads(raw)
need(not ROOT.exists(),"new isolated F36 task");ROOT.mkdir(mode=0o700)
try:
 for label in ("original","patched"):
  base=ROOT/label;base.mkdir();(base/"codex-rs").mkdir()
  for f in E["snapshot_files"]:
   b=f["content"].encode();verify(b,f);put(base/f["path"],b)
 for f in E["package_files"]:
  b=f["content"].encode();verify(b,f);put(ROOT/"package"/f["path"],b)
 for label in ("original","patched"): (ROOT/(label+"_output")).mkdir()
 patched=ROOT/"patched"
 run("git_init",[GIT,"init","-q"],patched)
 run("git_add_baseline",[GIT,"add","--all"],patched)
 run("git_baseline",[GIT,"-c","user.name=Hepta Audit","-c","user.email=hepta-audit@localhost","commit","-q","-m","Isolated original F36 source snapshot"],patched)
 for f in E["production_postimages"]:
  p=patched/f["path"];verify(p.read_bytes(),f["original"]);b=f["content"].encode();verify(b,f)
  with p.open("wb") as out: out.write(b);out.flush();os.fsync(out.fileno())
  verify(p.read_bytes(),f)
 changed=run("git_changed_scope",[GIT,"diff","--name-only","-z","HEAD","--"],patched)
 need(sorted(x.decode() for x in changed.stdout.split(b"\0") if x)==sorted(x["path"] for x in E["production_postimages"]),"exact two-file formatting scope")
 run("rustc_identity",[str(RUST/"rustc"),"--version","--verbose"],ROOT)
 run("just_fmt",[JUST,"fmt"],patched/"codex-rs")
 for f in E["production_postimages"]: verify((patched/f["path"]).read_bytes(),f)
 for f in E["snapshot_files"]:
  if not any(x["path"]==f["path"] for x in E["production_postimages"]): verify((patched/f["path"]).read_bytes(),f)
 order=["checkpoint.rs","core.rs","events.rs","events_main.rs","lib.rs","prepared.rs","sha256.rs"]
 base_rel="tools/hcsn/identified_content_r13_20261101/native"
 for label in ("original","patched"):
  repo=ROOT/label;native=repo/base_rel;output=ROOT/(label+"_output")
  digest=hashlib.sha256(b"".join((native/n).read_bytes() for n in order)).hexdigest()
  need(digest==E["r13_source_digests"][label],"actual seven-file source identity")
  run(label+"_r13_library",[str(RUST/"rustc"),"--edition=2021","-C","opt-level=2","--crate-type","cdylib","--crate-name","hcsn_r13_prepared","lib.rs","-o",str(output/"libhcsn_r13_prepared.so")],native)
  run(label+"_r13_events",[str(RUST/"rustc"),"--edition=2021","-C","opt-level=2","--crate-name","hcsn_events_r13","events_main.rs","-o",str(output/"hcsn-events-r13")],native,{"HCSN_NATIVE_SOURCE_SHA256":digest})
  run(label+"_r19_forward",[str(RUST/"rustc"),"--edition=2021","-C","opt-level=2","--crate-name","hcsn_learned_r19","tools/hcsn/learned_native_r19_20261102/main.rs","-o",str(output/"hcsn-learned-r19")],repo)
 argv=["/usr/bin/python3","-I","-B","-u",str(ROOT/"package"/"verify_normal.py")]
 for label in ("original","patched"):
  for role,name in (("r13-library","libhcsn_r13_prepared.so"),("r13-events","hcsn-events-r13"),("r19-forward","hcsn-learned-r19")):
   argv.extend(["--"+label+"-"+role,str(ROOT/(label+"_output")/name)])
 argv.extend(["--fixtures",str(ROOT/"package"/"fixtures"),"--work",str(ROOT/"regression")])
 run("normal_regression",argv,ROOT)
 result=json.loads((ROOT/"regression"/"RESULT.json").read_bytes());need(result["passed"] is True and result["training_run"] is False,"real normal regression")
 post=[]
 for label in ("original","patched"):
  for f in E["snapshot_files"]:
   expected=next((x for x in E["production_postimages"] if x["path"]==f["path"]),f) if label=="patched" else f
   b=(ROOT/label/f["path"]).read_bytes();q=verify(b,expected);post.append({"snapshot":label,"path":f["path"],**q})
 for f in E["package_files"]: verify((ROOT/"package"/f["path"]).read_bytes(),f)
 resource_now=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
 report={"schema":"ROOT-F36-actual-native-normal-functional.v1","normal":True,"checks":checks,"regression":result,"commands":receipts,"source_postimages":post,"wall_seconds":time.monotonic()-T,"self_cpu_seconds":resource_now.ru_utime+resource_now.ru_stime,"children_cpu_seconds":children.ru_utime+children.ru_stime,"self_peak_rss_bytes":resource_now.ru_maxrss*1024,"max_child_rss_bytes":children.ru_maxrss*1024,"full_workspace_test":False,"new_dependencies":0,"original_blank_reproduction":False,"aggregate_overflow_reproduction":False,"isolated_source_snapshots_not_full_repository_worktrees":True,"shared_checkout_changed":False,"ref_changed":False}
 save("RESULT.json",report);print(json.dumps({"normal":True,"checks":checks,"functional_checks":result["checks"],"builds":6,"just_fmt":True,"wall_seconds":report["wall_seconds"]}),flush=True)
except BaseException as exc:
 failure={"normal":False,"error":str(exc),"type":type(exc).__name__,"traceback":traceback.format_exc(),"checks":checks,"commands":receipts,"wall_seconds":time.monotonic()-T,"shared_checkout_changed":False,"ref_changed":False}
 try: save("FAILURE.json",failure)
 except BaseException: pass
 print(json.dumps(failure),flush=True);raise
