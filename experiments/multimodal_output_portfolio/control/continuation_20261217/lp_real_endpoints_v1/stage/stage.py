"""ROOT exclusive metadata staging for fixed LP three-endpoint followup."""
import hashlib,json,os,resource,stat,sys,time,traceback
from pathlib import Path
T0=time.monotonic(); C0=time.process_time()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-lp-endpoints-v1")
BASE=Path("/home/qian-qi/HeptaRuntimeTasks")
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
checks=0; read_bytes=0; writes=[]; seen={}
def need(v,m):
 global checks
 checks+=1
 if not v: raise ValueError(m)
 if checks>20000 or time.monotonic()-T0>40 or time.process_time()-C0>20: raise RuntimeError("metadata stage bound")
def pins(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def verify(b,p):
 got=pins(b)
 for k in ("bytes","sha256","git_blob"):
  if k in p: need(got[k]==p[k],"full bytes mismatch "+k)
 return got
def read(p,path=None):
 global read_bytes
 s=Path(path or p["path"]);need(s.is_absolute() and BASE in s.parents,"bound read path")
 st=s.stat();need(stat.S_ISREG(st.st_mode) and st.st_size<=8388608,"bounded regular input")
 b=s.read_bytes(); aft=s.stat()
 need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)==(aft.st_dev,aft.st_ino,aft.st_size,aft.st_mtime_ns),"unchanged during read")
 got=verify(b,p);read_bytes+=len(b);need(read_bytes<=268435456,"stage read budget")
 if str(s) in seen: need(seen[str(s)]==got,"same repeated pin")
 seen[str(s)]=got;return b
def write(path,b,p=None):
 q=Path(path);need(ROOT in q.parents and q.resolve(strict=False)==q,"exclusive child path")
 q.parent.mkdir(parents=True,exist_ok=True)
 if p is not None: verify(b,p)
 with q.open("xb") as f: f.write(b);f.flush();os.fsync(f.fileno())
 got=verify(q.read_bytes(),pins(b));writes.append({"path":str(q),**got});return got
def walkpins(o):
 if isinstance(o,dict):
  if isinstance(o.get("path"),str) and isinstance(o.get("bytes"),int) and isinstance(o.get("sha256"),str): yield o
  for v in o.values(): yield from walkpins(v)
 elif isinstance(o,list):
  for v in o: yield from walkpins(v)
envraw=sys.stdin.buffer.read((1<<20)+1);need(len(envraw)<=1<<20,"bounded stage envelope")
E=json.loads(envraw)
need(E["root"]==str(ROOT),"fixed task root")
S=json.loads(E["INPUT"]["content"]);P=json.loads(E["PROCESS"]["content"])
need(S["task_root"]==P["task_root"]==str(ROOT),"same task")
need(S["science_output"]==str(ROOT/"actual_one"),"new scientific output")
verify(E["INPUT"]["content"].encode(),E["INPUT"]);verify(E["PROCESS"]["content"].encode(),E["PROCESS"])
need(not ROOT.exists(),"new exclusive task directory")
ROOT.mkdir(mode=0o700)
try:
 for name in ("source","inputs","inputs/lp","tmp","lp_runtime_origin"): (ROOT/name).mkdir(parents=True,exist_ok=True)
 write(ROOT/"INPUT.json",E["INPUT"]["content"].encode(),E["INPUT"])
 write(ROOT/"PROCESS.json",E["PROCESS"]["content"].encode(),E["PROCESS"])
 for name,p in S["sources"].items():
  if name in E["new_sources"]:
   ent=E["new_sources"][name]; b=ent["content"].encode();verify(b,ent)
  else: b=read(p,p["origin_path"])
  write(p["path"],b,p)
 need(len(S["sources"])==12 and sum(p["bytes"] for p in S["sources"].values())==323182,"whole12 sources")
 term=E["terminal"]["content"].encode();verify(term,E["terminal"])
 obs=S["lp_external_observation"];verify(term,obs)
 terminal=json.loads(term)
 need(terminal["job_id"]=="1a296b7f1a6-d253-21d4" and terminal["state"]=="succeeded" and terminal["exit_code"]==0 and terminal["output_complete"] is True and terminal["output_durable"] is True and terminal["terminal_publication_confirmed"] is True and terminal["cancelled"] is False and terminal["timed_out"] is False,"normal original native LP terminal")
 write(obs["origin_path"],term,obs);write(obs["path"],term,obs)
 copies=[S["native_reuse_binding"],S["original_signed_proposal"],*S["lp_publication"].values()]
 for p in copies: write(p["path"],read(p,p["origin_path"]),p)
 for p in walkpins(S):
  if p["path"] not in seen: read(p)
 binding=json.loads(read(S["native_reuse_binding"]))
 for k in ("root_normal","negative_result","original_manifest","original_input","native_metadata"): read(binding[k])
 gm=json.loads(read(binding["original_manifest"]))
 natives=[p for p in gm["files"] if p["name"].startswith("gradients/")]
 need(len(natives)==48 and sum(p["bytes"] for p in natives)==158807616,"complete native48 menu")
 for i,p in enumerate(natives):
  need(p["name"]=="gradients/"+str(i).zfill(2)+".f32le" and p["bytes"]==3308492,"native identity order")
  read(dict(p,path=str(Path(binding["original_gradient_root"])/p["name"])))
 bm=json.loads(read(S["bank_manifest"]));need(len(bm["packets"])==16,"full16 metadata bank")
 allnames=[];training=[]
 for packet in bm["packets"]:
  files=[packet["embedding"],*packet["inputs"],*packet["targets"]]
  need(len(files)==9,"nine packet files")
  allnames.extend(p["name"] for p in files)
  if packet["split"]=="train":
   need(packet["video_id"] in S["train_ids"],"fixed training cohort")
   training.extend(dict(p,path=str(Path(S["bank_root"])/p["name"])) for p in files)
 need(len(allnames)==len(set(allnames))==144 and len(training)==72,"145-file metadata closure and72 train files")
 for p in training: read(p)
 need(not (ROOT/"actual_one").exists(),"science output absent")
 report={"schema":"ROOT-exclusive-LP-endpoint-metadata-stage.v1","normal":True,"metadata_only":True,"checks":checks,"unique_read_files":len(seen),"read_bytes":read_bytes,"written_files":writes,"native_complete_files":48,"native_complete_bytes":158807616,"bank_metadata_closure":145,"train_complete_files":72,"eval_payload_reads":0,"model_solver_codec_import_calls":0,"science_dispatched":False,"actual_one_absent":True,"cpu_seconds":time.process_time()-C0,"wall_seconds":time.monotonic()-T0,"peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
 write(ROOT/"ROOT_STAGE.json",(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
 print(json.dumps({"normal":True,"checks":checks,"read_bytes":read_bytes,"written_files":len(writes),"metadata_only":True}),flush=True)
except BaseException as exc:
 fail={"normal":False,"error":str(exc),"type":type(exc).__name__,"checks":checks,"read_bytes":read_bytes,"written_files":writes,"traceback":traceback.format_exc(),"science_dispatched":False}
 try: write(ROOT/"ROOT_STAGE_FAILURE.json",(json.dumps(fail,sort_keys=True,indent=2)+"\n").encode())
 except BaseException: pass
 print(json.dumps(fail),flush=True);raise
