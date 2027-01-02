"""Create-only metadata and private-input transport; no target module imports."""
import time
T0=time.monotonic()
import os,resource,signal,sys
def stopped(sig,frame):os._exit(124 if sig==signal.SIGALRM else 152)
for sig in (signal.SIGALRM,signal.SIGXCPU):signal.signal(sig,stopped)
def lower(k,s,h):
 a,b=resource.getrlimit(k);h=h if b==resource.RLIM_INFINITY else min(b,h)
 s=s if a==resource.RLIM_INFINITY else min(a,s);resource.setrlimit(k,(min(s,h),h))
lower(resource.RLIMIT_CPU,10,12);lower(resource.RLIMIT_AS,256<<20,256<<20)
lower(resource.RLIMIT_FSIZE,4<<20,4<<20);lower(resource.RLIMIT_CORE,0,0)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
signal.setitimer(signal.ITIMER_REAL,max(.001,T0+25-time.monotonic()))
sys.dont_write_bytecode=True
import ast,hashlib,json,stat
from pathlib import Path
RUN="wsp-bd719729-primary12-ewma-private-colab-v1"
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-primary12-ewma-private-colab-bd719729-v1")
ORIGINAL=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-primary12-original-stage-a-bd719729-v1.private.zip")
ARCHIVE=json.loads("{\"bytes\":748086,\"sha256\":\"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e\"}")
EXPECTED=json.loads("{\"primary12_init.py\":{\"bytes\":81,\"sha256\":\"7c36cd9a9b283cab881ffa0585d7325805156f8ba210226a516541caf7081b76\"},\"two_parameter_contract.py\":{\"bytes\":7754,\"sha256\":\"0b8d7ed76c9058d05486be83d9ae9fece2192b161bf111c222d79023b0516cf7\"},\"primary12_algebra.py\":{\"bytes\":7464,\"sha256\":\"a6d8c6ddd3b943aec1bad860436d2b3ad350c3dd4edd2ff307e2d74b4a3a908c\"},\"exact_active_set.py\":{\"bytes\":7982,\"sha256\":\"e01485df4aa2cf44af19c79e6016f2e1991963d5c2d84b1947c64397c2446a4a\"},\"independent_kkt_check.py\":{\"bytes\":5771,\"sha256\":\"8e783139578f29797bc6e40f10fe84a0f52e16c3fcb62addd28f94a554967ba1\"},\"independent_input_check.py\":{\"bytes\":6902,\"sha256\":\"02d482ae106a4b23fc5f1fbe397c112f6b976643cbceccef8c97039c3448e8ad\"},\"fixed_checker_cases.py\":{\"bytes\":5785,\"sha256\":\"afbc01fabfa2ff3253aa0d68fcdd6bc051a5b7e832bc2f131150e572d2a04788\"},\"bounded_io.py\":{\"bytes\":9707,\"sha256\":\"fe1a47ec0c318fe5a859b99e8514394838d7d701be6d28f5c54a88b4479b7170\"},\"input_adapter.py\":{\"bytes\":7196,\"sha256\":\"93fa487f0b6179d9c5f6cb280942f8c5857b980f494c23e8aca8071742f51259\"},\"PROTOCOL.json\":{\"bytes\":11241,\"sha256\":\"b16819677789adaae82e9bd476d0a8d452d3876c7ec009863b8fef29889f1c3a\"},\"INPUT_DESCRIPTORS.json\":{\"bytes\":3092,\"sha256\":\"cdd41eefe4d9837b9d91ec199334628715f5046a681a70a8ac62ecc26121f5a9\"},\"primary12_colab.py\":{\"bytes\":33376,\"sha256\":\"24a8f0ed747a078256af18a4f1e219578b668a23324fa66d55c869b75c1a48b0\"},\"SOURCE_FREEZE.json\":{\"bytes\":2316,\"sha256\":\"eaeba1eb47f2a22bacb6a31c7499d04a883a9e11dac57b752c5b88e29ea11f18\"}}")
FIXED_ROUTE=json.loads("{\"wrapper\":{\"path\":\"/home/qian-qi/.local/bin/hepta-compute\",\"bytes\":470,\"sha256\":\"26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8\"},\"bootstrap\":{\"path\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py\",\"bytes\":4618,\"sha256\":\"da2aa3d65a4c3c34670bb8e4eb13b42923549e913d301e08a008f91e5eba27f0\"},\"private_protocol\":{\"path\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/colab_private_protocol.py\",\"bytes\":15695,\"sha256\":\"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae\"}}")
MODULE_FILES=tuple(["primary12_init.py","two_parameter_contract.py","primary12_algebra.py","exact_active_set.py","independent_kkt_check.py","independent_input_check.py","fixed_checker_cases.py","bounded_io.py","input_adapter.py"])
CONTROLS=("PROTOCOL.json","INPUT_DESCRIPTORS.json","SOURCE_FREEZE.json","SOURCE_REVIEW.json","ROOT_ADMISSION.json")
SOURCE_FILES=("primary12_colab.py",)+MODULE_FILES+CONTROLS
INPUT_FILES=("ORIGINAL_STAGE_A.private.zip",)+MODULE_FILES+CONTROLS
def need(ok,msg):
 if not ok: raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def desc(raw):return {"bytes":len(raw),"sha256":sha(raw)}
def wire(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def unique(raw):
 def pairs(items):
  v={}
  for k,x in items:need(k not in v,"Duplicate JSON key");v[k]=x
  return v
 def bad(x):raise ValueError("Nonfinite JSON")
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def checktime():
 need(time.monotonic()<T0+25,"Metadata deadline")
def read(path,maximum=4<<20,expected=None):
 p=Path(path);need(p.is_absolute() and ".." not in p.parts,"Absolute input")
 for q in (p,*p.parents):need(not q.is_symlink(),"No path symlinks")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=maximum,"Bounded regular single-link input")
  with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(maximum+1)
  c=os.fstat(fd);n=p.lstat()
  fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
  need(all(getattr(a,k)==getattr(c,k)==getattr(n,k) for k in fields),"Stable input")
  need(len(b)==a.st_size,"Exact read")
  if expected is not None:need(desc(b)=={k:expected[k] for k in ("bytes","sha256")},"Bound exact input")
  return b
 finally:os.close(fd)
def create(path,raw):
 need(len(raw)<=4<<20,"Per-file cap")
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:need(f.write(raw)==len(raw),"Complete write");f.flush();os.fsync(fd)
 finally:os.close(fd)
 fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def main():
 owned=False
 counts={"original_ZIP_byte_reads":0,"source_files_validated":0,"AST_only":0,"compile_only":0,
         "target_module_imports":0,"array_decodes":0,"Fraction_calls":0,"proposal_calls":0,
         "checker_calls":0,"model_calls":0,"score_calls":0,"RNG_calls":0,
         "CLI_calls":0,"provider_allocations":0}
 try:
  packet=sys.stdin.buffer.read((1<<20)+1);need(len(packet)<=1<<20,"Bounded metadata stdin")
  payload=unique(packet)
  need(set(payload)=={"schema","execution_id","files"} and
       payload["schema"]=="hepta.primary12-ewma-private.materialize-payload.v1" and
       payload["execution_id"]==RUN,"Metadata packet identity")
  need(type(payload["files"]) is list and len(payload["files"])==15,"Fifteen source/control members")
  texts={}
  for row in payload["files"]:
   need(type(row) is dict and set(row)=={"name","text"} and
        row["name"] in SOURCE_FILES and row["name"] not in texts and
        type(row["text"]) is str,"Exact source/control member")
   blob=row["text"].encode("utf-8")
   need(len(blob)<=262144,"Individual source/control cap")
   if row["name"] in EXPECTED:need(desc(blob)==EXPECTED[row["name"]],"Frozen source bytes")
   texts[row["name"]]=blob;counts["source_files_validated"]+=1
  need(set(texts)==set(SOURCE_FILES),"Complete source/control closure")
  frozen=unique(texts["SOURCE_FREEZE.json"])
  need(frozen["schema"]=="hepta.primary12-ewma-private.source-freeze.v1" and
       frozen["execution_id"]==RUN and frozen["entry_source"]==desc(texts["primary12_colab.py"]) and
       frozen["private_members"]=={"ORIGINAL_STAGE_A.private.zip":ARCHIVE,
          **{n:desc(texts[n]) for n in MODULE_FILES+("PROTOCOL.json","INPUT_DESCRIPTORS.json")}},
       "Complete scientific freeze")
  review=unique(texts["SOURCE_REVIEW.json"]);admission=unique(texts["ROOT_ADMISSION.json"])
  need(review["schema"]=="hepta.primary12-ewma-private.source-review.v1" and
       review["review_pass"] is True and
       review["source_freeze_sha256"]==EXPECTED["SOURCE_FREEZE.json"]["sha256"] and
       review["entry_source_sha256"]==EXPECTED["primary12_colab.py"]["sha256"],
       "Independent source review")
  need(admission["schema"]=="hepta.primary12-ewma-private.root-admission.v1" and
       admission["execution_id"]==RUN and
       admission["source_freeze_sha256"]==EXPECTED["SOURCE_FREEZE.json"]["sha256"] and
       admission["source_review_sha256"]==sha(texts["SOURCE_REVIEW.json"]) and
       admission["entry_source_sha256"]==EXPECTED["primary12_colab.py"]["sha256"] and
       admission["protocol_sha256"]==EXPECTED["PROTOCOL.json"]["sha256"],
       "Root fixed arithmetic-only admission")
  need(admission.get("exact_proposal_execution_admitted") is True,"Explicit remaining arithmetic permission")
  need(admission.get("continuation_scope")=="EWMA_ONLY_PREVIOUSLY_UNATTEMPTED" and
       admission.get("previous_execution_id")=="wsp-bd719729-primary12-private-colab-v1" and
       admission.get("remaining_original_ordinals")==[3,4],"Exact remaining scope, not a prior-task retry")
  for key in ("fixed_checker_execution_admitted","hcsn_execution_admitted"):
   need(admission.get(key) is False,"No replay of completed work "+key)
  for key in ("model_execution_admitted","score_execution_admitted","candidate_materialization_admitted",
              "new_samples_admitted","production_adoption","automatic_retry"):
   need(admission.get(key) is False,"Extra authority forbidden "+key)
  for key,value in (("maximum_proposal_calls",2),("maximum_iterations_each",64),("fixed_checker_cases",0)):
   need(type(admission.get(key)) is int and admission[key]==value,"Exact call budget "+key)
  need(len(INPUT_FILES)==15 and len(set(INPUT_FILES))==15,"Normal private15 schema")
  for name in ("primary12_colab.py",)+MODULE_FILES:
   checktime();ast.parse(texts[name].decode("utf-8"),filename=name);counts["AST_only"]+=1
   compile(texts[name],name,"exec",dont_inherit=True,optimize=0);counts["compile_only"]+=1
  route={}
  for name,entry in FIXED_ROUTE.items():
   checktime();route[name]={"path":entry["path"],**desc(read(entry["path"],128<<10,entry))}
  data=read(ORIGINAL,4<<20,ARCHIVE);counts["original_ZIP_byte_reads"]+=1
  need(not ROOT.exists() and not ROOT.is_symlink(),"New exclusive task namespace")
  for parent in ROOT.parents:need(parent.is_dir() and not parent.is_symlink(),"Existing nonsymlink parents")
  ROOT.mkdir(mode=0o700,exist_ok=False);owned=True
  create(ROOT/"METADATA_INTENT.json",wire({
       "schema":"hepta.primary12-ewma-private.materialize-intent.v1","execution_id":RUN,
       "source_freeze_sha256":EXPECTED["SOURCE_FREEZE.json"]["sha256"],
       "packet_sha256":sha(packet),"original_ZIP":ARCHIVE,
       "automatic_retry":False,"target_execution":False}))
  inp=ROOT/"inputs";inp.mkdir(mode=0o700,exist_ok=False)
  create(ROOT/"primary12_colab.py",texts["primary12_colab.py"])
  allbytes={"ORIGINAL_STAGE_A.private.zip":data,**{n:texts[n] for n in MODULE_FILES+CONTROLS}}
  need(len(allbytes)==15 and all(0<len(v)<=4<<20 for v in allbytes.values()) and
       sum(map(len,allbytes.values()))<=8<<20,"Existing private15 input limits")
  for name in INPUT_FILES:checktime();create(inp/name,allbytes[name])
  manifest={"schema":"hepta-private-input-manifest-v1","owning_task":RUN,"is_private":True,
       "license_name":"UserAuthorizedPrivateResearch","total_bytes":sum(map(len,allbytes.values())),
       "files":[{"name":n,"path":str(inp/n),**desc(allbytes[n])} for n in INPUT_FILES]}
  create(ROOT/"PRIVATE_INPUT_MANIFEST.json",wire(manifest))
  need(read(ORIGINAL,4<<20,ARCHIVE)==data,"Original Stage A archive remains exact")
  counts["original_ZIP_byte_reads"]+=1
  for name in INPUT_FILES:
   checktime();need(read(inp/name)==allbytes[name],"Staged bytes exact readback")
   st=(inp/name).stat()
   need(st.st_uid==os.geteuid() and not st.st_mode&0o077 and st.st_nlink==1,"Owner-private regular input")
  need(read(ROOT/"primary12_colab.py")==texts["primary12_colab.py"],"Entry exact readback")
  after={n:{"path":d["path"],**desc(read(d["path"],128<<10,d))} for n,d in FIXED_ROUTE.items()}
  need(after==route,"Installed normal route bytes unchanged")
  result={"schema":"hepta.primary12-ewma-private.materialize-result.v1","execution_id":RUN,
       "status":"metadata_completed","source_root":str(ROOT),"original_archive_path":str(ORIGINAL),
       "entry_source":{"path":str(ROOT/"primary12_colab.py"),**desc(texts["primary12_colab.py"])},
       "source_freeze":EXPECTED["SOURCE_FREEZE.json"],"source_review":desc(texts["SOURCE_REVIEW.json"]),
       "root_admission":desc(texts["ROOT_ADMISSION.json"]),
       "private_input_manifest":{"path":str(ROOT/"PRIVATE_INPUT_MANIFEST.json"),**desc(wire(manifest))},
       "private_input_count":15,"private_input_total_bytes":manifest["total_bytes"],
       "stage_files":manifest["files"],"normal_route_before":route,"normal_route_after":after,
       "all_original_archive_and_staged_bytes_verified":True,"counts":counts,
       "target_execution":False,"normal_plan_execute_calls":0,
       "elapsed_before_result_fsync":time.monotonic()-T0}
  create(ROOT/"METADATA_RESULT.json",wire(result));checktime()
  need(read(ROOT/"METADATA_RESULT.json")==wire(result),"Metadata result durable readback")
  print(json.dumps({"schema":result["schema"],"execution_id":RUN,"status":"metadata_completed",
      "result":desc(wire(result)),"input_manifest":result["private_input_manifest"],
      "counts":counts,"target_execution":False,"elapsed_after_readback":time.monotonic()-T0},
      sort_keys=True,allow_nan=False),flush=True)
  return 0
 except BaseException as error:
  fail={"schema":"hepta.primary12-ewma-private.materialize-failure.v1","execution_id":RUN,
       "status":"failed","error_type":type(error).__name__,"message":str(error)[:2048],
       "counts_completed_lower_bounds":counts,"target_execution":False,
       "automatic_retry":False,"elapsed":time.monotonic()-T0}
  if owned:
   try:checktime();create(ROOT/"METADATA_FAILURE.json",wire(fail))
   except BaseException:pass
  print(json.dumps(fail,sort_keys=True),file=sys.stderr,flush=True);return 1
if __name__=="__main__":raise SystemExit(main())
