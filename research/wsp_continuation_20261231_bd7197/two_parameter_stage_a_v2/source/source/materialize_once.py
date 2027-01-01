"""Create-only ROG transport/metadata; never imports or executes Stage A."""
import time
T0=time.monotonic()
import os,resource,signal,sys
def stopped(signum,frame): raise TimeoutError("Stage A metadata wall/CPU bound")
for sig in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM): signal.signal(sig,stopped)
def lower(k,s,h):
 a,b=resource.getrlimit(k); h=h if b==resource.RLIM_INFINITY else min(b,h)
 s=s if a==resource.RLIM_INFINITY else min(a,s); resource.setrlimit(k,(min(s,h),h))
lower(resource.RLIMIT_CPU,10,12);lower(resource.RLIMIT_AS,256<<20,256<<20)
lower(resource.RLIMIT_FSIZE,4<<20,4<<20);lower(resource.RLIMIT_CORE,0,0)
signal.setitimer(signal.ITIMER_REAL,max(.001,T0+25-time.monotonic()))
import ast,hashlib,json,stat
from pathlib import Path
RUN="wsp-bd719729-two-parameter-stage-a-colab-v2"
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-two-parameter-stage-a-bd719729-colab-v2")
ORIGINAL=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-interval-bd719729-20261231-r1/input_transport_once/original_inputs")
DATA=json.loads("{\"TRAIN_EPISODES.jsonl.gz\":{\"bytes\":183544,\"sha256\":\"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea\"},\"TRAIN_FIELDS.npz\":{\"bytes\":5691,\"sha256\":\"4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06\"},\"ORIGINAL_CONSTRAINTS.json\":{\"bytes\":95551,\"sha256\":\"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4\"},\"ORIGINAL_FIELDS.npz\":{\"bytes\":1798,\"sha256\":\"e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5\"},\"POSTERIOR_FIT_RESULT.json\":{\"bytes\":113446,\"sha256\":\"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718\"},\"POSTERIOR_FIELDS.npz\":{\"bytes\":2606,\"sha256\":\"b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade\"},\"POSTERIOR_JOINT.npy\":{\"bytes\":73856,\"sha256\":\"d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358\"},\"HCSN_FIELDS.npz\":{\"bytes\":1314,\"sha256\":\"2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee\"},\"EWMA_FIELDS.npz\":{\"bytes\":1314,\"sha256\":\"22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261\"}}")
EXPECTED=json.loads("{\"TRAIN_EPISODES.jsonl.gz\":{\"bytes\":183544,\"sha256\":\"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea\"},\"TRAIN_FIELDS.npz\":{\"bytes\":5691,\"sha256\":\"4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06\"},\"ORIGINAL_CONSTRAINTS.json\":{\"bytes\":95551,\"sha256\":\"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4\"},\"ORIGINAL_FIELDS.npz\":{\"bytes\":1798,\"sha256\":\"e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5\"},\"POSTERIOR_FIT_RESULT.json\":{\"bytes\":113446,\"sha256\":\"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718\"},\"POSTERIOR_FIELDS.npz\":{\"bytes\":2606,\"sha256\":\"b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade\"},\"POSTERIOR_JOINT.npy\":{\"bytes\":73856,\"sha256\":\"d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358\"},\"HCSN_FIELDS.npz\":{\"bytes\":1314,\"sha256\":\"2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee\"},\"EWMA_FIELDS.npz\":{\"bytes\":1314,\"sha256\":\"22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261\"},\"two_parameter_contract.py\":{\"bytes\":7754,\"sha256\":\"0b8d7ed76c9058d05486be83d9ae9fece2192b161bf111c222d79023b0516cf7\"},\"STAGE_A_PROTOCOL.json\":{\"bytes\":9510,\"sha256\":\"d3084da7c08e06a715308d183f70c669f4b00c4d6e2961187040089430afd724\"},\"INPUT_DESCRIPTORS.json\":{\"bytes\":3140,\"sha256\":\"cff2c103703ab9b0e7be6b423d3dbb53ef4474bae6c511396ef245b2bb5ae0da\"},\"stage_a_colab.py\":{\"bytes\":43552,\"sha256\":\"50f41bd03455ea88abdc50153236921169197f8a0d997f46796000e8ea13e21f\"},\"SOURCE_FREEZE.json\":{\"bytes\":2463,\"sha256\":\"c87d442ab3300d60dcace4cbfbab2b46465487214529f730ca5595410f79947d\"}}")
SOURCE_FILES=("stage_a_colab.py","two_parameter_contract.py","STAGE_A_PROTOCOL.json","INPUT_DESCRIPTORS.json","SOURCE_FREEZE.json","SOURCE_REVIEW.json","ROOT_ADMISSION.json")
INPUT_FILES=tuple(DATA)+SOURCE_FILES[1:]
FIXED_ROUTE={
 "wrapper":{"path":"/home/qian-qi/.local/bin/hepta-compute","bytes":470,"sha256":"26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8"},
 "bootstrap":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py","bytes":4618,"sha256":"da2aa3d65a4c3c34670bb8e4eb13b42923549e913d301e08a008f91e5eba27f0"},
 "private_protocol":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/colab_private_protocol.py","bytes":15695,"sha256":"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae"}
}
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
 owned=False;counts={"original_files_byte_read":0,"source_files_validated":0,"compile_only":0,"numerical_array_decodes":0,"helper_calls":0,"model_calls":0,"score_calls":0,"solver_calls":0,"RNG_calls":0,"CLI_calls":0,"provider_allocations":0}
 try:
  packet=sys.stdin.buffer.read((512<<10)+1);need(len(packet)<=512<<10,"Bounded metadata stdin")
  p=unique(packet)
  need(set(p)=={"schema","execution_id","files"} and p["schema"]=="hepta.two-parameter-stage-a.materialize-payload.v1" and p["execution_id"]==RUN,"Metadata packet")
  need(type(p["files"]) is list and len(p["files"])==7,"Seven public-source/metadata originals")
  texts={}
  for row in p["files"]:
   need(type(row) is dict and set(row)=={"name","text"} and row["name"] in SOURCE_FILES and row["name"] not in texts and type(row["text"]) is str,"Exact source member")
   b=row["text"].encode();need(len(b)<=128<<10,"Bounded source/metadata")
   if row["name"] in EXPECTED:need(desc(b)==EXPECTED[row["name"]],"Frozen source/member bytes")
   texts[row["name"]]=b;counts["source_files_validated"]+=1
  need(set(texts)==set(SOURCE_FILES),"Complete source/meta set")
  review=unique(texts["SOURCE_REVIEW.json"]);admission=unique(texts["ROOT_ADMISSION.json"])
  need(review["schema"]=="hepta.two-parameter-stage-a.source-review.v1" and review["review_pass"] is True and review["source_freeze_sha256"]==EXPECTED["SOURCE_FREEZE.json"]["sha256"] and review["entry_source_sha256"]==EXPECTED["stage_a_colab.py"]["sha256"],"Independent final source review")
  need(admission["schema"]=="hepta.two-parameter-stage-a.root-admission.v1" and admission["execution_id"]==RUN and admission["analysis_execution_admitted"] is True and admission["source_review_sha256"]==sha(texts["SOURCE_REVIEW.json"]) and admission["source_freeze_sha256"]==EXPECTED["SOURCE_FREEZE.json"]["sha256"] and admission["entry_source_sha256"]==EXPECTED["stage_a_colab.py"]["sha256"] and admission["protocol_sha256"]==EXPECTED["STAGE_A_PROTOCOL.json"]["sha256"] and admission["automatic_retry"] is False,"Root analysis-only admission")
  for k in ("model_execution_admitted","score_execution_admitted","candidate_materialization_admitted","solver_execution_admitted","new_samples_admitted","production_adoption"):need(admission.get(k) is False,"Extra scope forbidden "+k)
  for name in ("stage_a_colab.py","two_parameter_contract.py"):
   ast.parse(texts[name].decode(),filename=name)
   compile(texts[name],name,"exec");counts["compile_only"]+=1
  route={}
  for name,entry in FIXED_ROUTE.items():route[name]={"path":entry["path"],**desc(read(entry["path"],128<<10,entry))}
  data={}
  for name,entry in DATA.items():checktime();data[name]=read(ORIGINAL/name,4<<20,entry);counts["original_files_byte_read"]+=1
  need(not ROOT.exists() and not ROOT.is_symlink(),"New exclusive staging namespace")
  for q in ROOT.parents:need(q.is_dir() and not q.is_symlink(),"Existing nonsymlink parents")
  ROOT.mkdir(mode=0o700,exist_ok=False);owned=True
  create(ROOT/"METADATA_INTENT.json",wire({"schema":"hepta.two-parameter-stage-a.materialize-intent.v1","execution_id":RUN,"source_freeze_sha256":EXPECTED["SOURCE_FREEZE.json"]["sha256"],"packet_sha256":sha(packet),"automatic_retry":False,"scientific_functions_executed":0}))
  inp=ROOT/"inputs";inp.mkdir(mode=0o700,exist_ok=False)
  create(ROOT/"stage_a_colab.py",texts["stage_a_colab.py"])
  allbytes={**data,**{n:texts[n] for n in SOURCE_FILES[1:]}}
  need(len(allbytes)==15 and sum(map(len,allbytes.values()))<=8<<20,"Normal15-private-input contract")
  for name in INPUT_FILES:checktime();create(inp/name,allbytes[name])
  manifest={"schema":"hepta-private-input-manifest-v1","owning_task":RUN,"is_private":True,"license_name":"UserAuthorizedPrivateResearch","total_bytes":sum(map(len,allbytes.values())),"files":[{"name":n,"path":str(inp/n),**desc(allbytes[n])} for n in INPUT_FILES]}
  create(ROOT/"PRIVATE_INPUT_MANIFEST.json",wire(manifest))
  for name,entry in DATA.items():need(read(ORIGINAL/name,4<<20,entry)==data[name],"Original data remains exact")
  for name in INPUT_FILES:
   need(read(inp/name)==allbytes[name],"Staged exact bytes")
   st=(inp/name).stat();need(st.st_uid==os.geteuid() and not st.st_mode&0o077 and st.st_nlink==1,"Normal owner-private single-link input")
  need(read(ROOT/"stage_a_colab.py")==texts["stage_a_colab.py"],"Exact source readback")
  receipt={"schema":"hepta.two-parameter-stage-a.materialize-result.v1","execution_id":RUN,"status":"metadata_completed","original_input_root":str(ORIGINAL),"source_root":str(ROOT),"input_manifest":desc(wire(manifest)),"input_manifest_path":str(ROOT/"PRIVATE_INPUT_MANIFEST.json"),"private_input_count":15,"private_input_total_bytes":manifest["total_bytes"],"stage_files":manifest["files"],"entry_source":{"path":str(ROOT/"stage_a_colab.py"),**desc(texts["stage_a_colab.py"])},"source_freeze":EXPECTED["SOURCE_FREEZE.json"],"source_review":desc(texts["SOURCE_REVIEW.json"]),"root_admission":desc(texts["ROOT_ADMISSION.json"]),"installed_route_before":route,"all_original_before_after_exact":True,"all_staged_readback_exact":True,"counts":counts,"analysis_executed":False,"provider_plan_execute_calls":0,"elapsed_before_receipt_fsync":time.monotonic()-T0}
  create(ROOT/"METADATA_RESULT.json",wire(receipt))
  checktime()
  print(json.dumps({"schema":receipt["schema"],"execution_id":RUN,"status":"metadata_completed","result":desc(wire(receipt)),"manifest":receipt["input_manifest"],"elapsed_after_fsync":time.monotonic()-T0,"analysis_executed":False},sort_keys=True),flush=True)
  return 0
 except BaseException as e:
  fail={"execution_id":RUN,"status":"failed","error_type":type(e).__name__,"message":str(e)[:2048],"counts":counts,"automatic_retry":False,"analysis_executed":False,"elapsed":time.monotonic()-T0}
  if owned:
   try:create(ROOT/"METADATA_FAILURE.json",wire(fail))
   except BaseException:pass
  print(json.dumps(fail,sort_keys=True),file=sys.stderr,flush=True)
  return 1
if __name__=="__main__":raise SystemExit(main())
