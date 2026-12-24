"""Read official owned terminal artifacts, then run the frozen complete-byte gate once."""
import ast,hashlib,json,os,subprocess,sys,time,traceback
from pathlib import Path
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def words(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def need(v,m):
 if not v:raise ValueError(m)
def read(p):
 need(not any(x.is_symlink() for x in (p,*p.parents)),"No original symlink")
 return p.read_bytes()
def put(p,b):
 p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 need(read(p)==b,"Complete readback")
def descriptor(p):return {"path":str(p),**ident(read(p))}
os.umask(0o077);P=json.load(sys.stdin);R=Path(P["root"]);R.mkdir(mode=0o700);F=R/"files";F.mkdir(mode=0o700)
put(R/"FETCH_REQUEST.private.json",words(P));put(R/"FETCH_ORIGINALS_READONLY.py",read(Path(__file__)))
start=time.monotonic();receipts=[]
try:
 for key in ("execute_stdout","execute_stderr","native_status_stdout","native_status_stderr"):
  put(R/(key+".original.txt"),P[key].encode())
 E=json.loads(P["execute_stdout"])["result"];N=json.loads(P["native_status_stdout"]);C=N["cloud_receipt"]
 need(E["request_id"]==P["request_id"] and E["adapter_job_id"]==P["job_id"]==N["job_id"]==C["job_id"],"Exact original ownership")
 need(N["code_sha256"]==P["source_sha256"] and E["intent"]["source_sha256"]==P["source_sha256"],"Exact scientific source")
 need(type(N["submit_attempts"])is int and N["submit_attempts"]==1 and type(C["exit_code"])is int,"Single native submit")
 need((C["state"]=="succeeded" and C["exit_code"]==0) or (C["state"] in ("failed","cancelled") and C["exit_code"]!=0),"Native terminal")
 need(C["cloud_execution_stopped"] is True and C["cloud_process_group_alive"] is False,"Native stopped")
 need(E["receipts"]["bind"]["owned_runtime"] is True and E["receipts"]["bind"]["owned_kernel"] is True,"Owned allocation")
 manifest=N["artifacts"];expected={*("actual_backtrack_results.part%02d"%i for i in range(1,25)),"actual_backtrack_artifact_index.json","actual_backtrack_execution_status.json","hepta-input-attestation.json","hepta-process-resources.json","stdout","stderr"}
 need(set(manifest)==expected and len(expected)==30,"Complete native manifest")
 need(sum(v["size"] for v in manifest.values())<=96<<20,"Complete native total")
 for n,v in manifest.items():
  need(type(v["size"])is int and 0<=v["size"]<=((8<<20) if n in ("stdout","stderr") else (4<<20)),"Native file bound")
  need(E["artifact_manifest"][n]=={"size":v["size"],"sha256":v["sha256"]},"Native manifest agreement")
 for i,n in enumerate(sorted(manifest,key=lambda n:(not n.endswith(".json"),n))):
  remaining=600-(time.monotonic()-start);need(remaining>0,"Bounded fetch deadline")
  argv=["/home/qian-qi/.local/bin/hepta-colab-account",P["account"],"--provision-key",P["provision_key"],"run","fetch","--job-id",P["job_id"],"--artifact",n,"--destination",str(F/n)]
  so=R/("%02d_fetch.stdout.original.txt"%i);se=R/("%02d_fetch.stderr.original.txt"%i)
  with so.open("xb") as out,se.open("xb") as err:
   p=subprocess.run(argv,stdout=out,stderr=err,timeout=min(90,remaining),check=False)
   out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
  rec={"name":n,"argv":argv,"returncode":p.returncode,"stdout":ident(read(so)),"stderr":ident(read(se))}
  put(R/("%02d_fetch.PROCESS.json"%i),words(rec));receipts.append(rec)
  need(p.returncode==0,"Original fetch failure; hold")
  need(ident(read(F/n))=={"bytes":manifest[n]["size"],"sha256":manifest[n]["sha256"]},"Fetched byte identity")
  print(json.dumps({"fetched":i+1,"name":n,**ident(read(F/n))}),flush=True)
 V=Path(P["verifier"]["path"]);source=read(V);need(set(P["verifier"])=={"path","bytes","sha256"} and ident(source)=={k:P["verifier"][k] for k in ("bytes","sha256")},"Frozen new collector descriptor");ast.parse(source)
 candidate=Path(P["candidate"])
 gate={"schema":"actual-backtrack-original-collection-request-v1","request_id":P["request_id"],"destination":P["destination"],
 "entry":descriptor(candidate/"ENTRY.py"),"configuration":descriptor(candidate/"CONFIGURATION.json"),
 "source_manifest":descriptor(candidate/"SOURCE_MANIFEST.json"),"private_manifest":descriptor(candidate/"PRIVATE_INPUT_MANIFEST.private.json"),
 "build_receipt":descriptor(candidate/"BUILD_RECEIPT.json"),
 **{k:descriptor(R/(k+".original.txt")) for k in ("execute_stdout","execute_stderr","native_status_stdout","native_status_stderr")},
 "originals":{n:descriptor(F/n) for n in manifest}}
 gp=R/"GATE_REQUEST.private.json";gb=words(gate);put(gp,gb);put(R/"VERIFY_ORIGINALS.original.py",source)
 argv=[sys.executable,"-I","-B",str(V),"--request",str(gp),"--request-sha256",ident(gb)["sha256"]]
 with (R/"gate.stdout.original.txt").open("xb") as out,(R/"gate.stderr.original.txt").open("xb") as err:
  p=subprocess.run(argv,stdout=out,stderr=err,timeout=300,check=False)
  out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
 rec={"argv":argv,"returncode":p.returncode,"source":ident(source),"stdout":ident(read(R/"gate.stdout.original.txt")),"stderr":ident(read(R/"gate.stderr.original.txt"))}
 put(R/"GATE_EXECUTION.original.json",words(rec));need(p.returncode==0,"Complete byte gate failed; hold")
 report=json.loads(read(Path(P["destination"])/"COLLECTION_GATE.private.json"))
 need(report["passed"] is True and report["two_durable_copies_verified"] is True and report["original_files"]==30,"Complete original gate")
 done={"passed":True,"request_id":P["request_id"],"files":30,"original_total_bytes":sum(v["size"] for v in manifest.values()),"whole_seconds":time.monotonic()-start,"gate_exit":0,"gate":descriptor(Path(P["destination"])/"COLLECTION_GATE.private.json"),"ordinary_collect_called":False,"release_called":False,"scientific_replayed":False}
 put(R/"FETCH_AND_GATE_COMPLETE.private.json",words(done));print(json.dumps(done,sort_keys=True),flush=True)
except BaseException:
 put(R/"FETCH_OR_GATE_FAILURE.original.txt",traceback.format_exc().encode());raise
