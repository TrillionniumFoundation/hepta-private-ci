"""Create-only public source/authority rendering. No CLI, mathematical import or case execution."""
import time
T0=time.monotonic()
import os,resource,signal,sys
def stop(signum,frame):raise TimeoutError("PUBLIC83_METADATA_BOUND")
for sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU):signal.signal(sig,stop)
def lower(kind,soft,hard):
 a,b=resource.getrlimit(kind);hard=hard if b==resource.RLIM_INFINITY else min(b,hard)
 soft=soft if a==resource.RLIM_INFINITY else min(a,soft)
 resource.setrlimit(kind,(min(soft,hard),hard))
lower(resource.RLIMIT_CPU,10,12);lower(resource.RLIMIT_AS,256<<20,256<<20)
lower(resource.RLIMIT_FSIZE,4<<20,4<<20);lower(resource.RLIMIT_CORE,0,0)
signal.setitimer(signal.ITIMER_REAL,max(.001,T0+25-time.monotonic()))
import ast,base64,hashlib,json,stat,zlib
from pathlib import Path
RUN="wsp-bd719729-ndu83-public90-tomas-v2"
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ndu83-public90-bd719729-v2")
ORIGINAL_FREEZE_SHA="37728332b663af6f854fbbc62ff80c67af92128f77c75208e9b67404f15a2614"
ORIGINAL_REVIEW_SHA="0e1126134e98db84388109c99f13080b7a89d642d74cbef4b8e1077f9e0668a4"
FIXTURES_SHA="1aa5be79fe4afbef4524f892a6b0e60c7d36139af0d0c8f6825fbd4aa2290d4f"
ROUTE={"wrapper":{"path":"/home/qian-qi/.local/bin/hepta-compute","bytes":470,"sha256":"26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8"},"bootstrap":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py","bytes":4618,"sha256":"da2aa3d65a4c3c34670bb8e4eb13b42923549e913d301e08a008f91e5eba27f0"},"hepta_compute_base.py":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/hepta_compute_base.py","bytes":144607,"sha256":"63ec061e19a68196d5fa691f6f81b85565a27551aaf1a5bf987bacc4e8da902f"},"hepta_compute_adoption.py":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/hepta_compute_adoption.py","bytes":27808,"sha256":"577806530f4428a47b3fd2e6349cbfc2584a4951ec94e4228d194c260e15de2d"},"runtime-files.json":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/runtime-files.json","bytes":2488,"sha256":"21d2c184032ea4965f89985304641ca4000d762bbed182b12fcd11e6ffdda2b5"},"resource_profiles.py":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/resource_profiles.py","bytes":14926,"sha256":"c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa"},"colab_account_front":{"path":"/home/qian-qi/.local/bin/hepta-colab-account","bytes":1033,"sha256":"a8992a1de86a90fd5d19f1eb78f6113a23044b92d30fbaf61851ba132cba75eb"},"artifact_scoped_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-artifact-bytes-h8-282018-v2/scoped_artifact_dispatcher.py","bytes":12776,"sha256":"f8f013fa98293961d15dc20fbd9793f8b1dce0922a4bf621b1ebfc7746466a85"},"cpu600_r14_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-family-pon1098-r14-v1/scoped_cpu600_dispatcher.py","bytes":13271,"sha256":"a1c2bbda8bfd1cb78d8d4edb56aef3da4da006bd3b6a5850dc3cd49a56249a4d"},"retained_science_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-science-dispatch-daaea271-v1/release_dispatcher.py","bytes":37996,"sha256":"daaea271e589e639b8cd914773429e1733fac7aa3b5d243b93fab7ca21b7606e"},"cpu600_unit_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-family-pon1098-unit01-v1/scoped_cpu600_dispatcher.py","bytes":13271,"sha256":"31a292fb1001741fcec9a6cc539470958ed1d78ce4a1881ef004c4280fa76b91"},"cpu600_family_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-family-r381-v5/scoped_cpu600_dispatcher.py","bytes":13258,"sha256":"f90a3ffc453eceda1a9d6b40d7b7e38e0a99a1263d48a9a31e3da68565a2a822"},"strict_science_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-strict-dispatch-v3/science_dispatcher.py","bytes":9009,"sha256":"44265d1b1e9b71fde299a8da6a5f89fcf0c3b6241b7ae7c6568354f7d74bce04"},"prechild_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-metadata-prechild-a5fbb143-v1/prechild_dispatcher.py","bytes":8439,"sha256":"b83f593f534dec2873871cdc57b60e344c1536bc8ab004eef46d2b83029c379d"},"wire_science_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-wire-dispatch-v2/science_dispatcher.py","bytes":8755,"sha256":"5f70b04f3a5f496878cff28299e7c777e5c10323fad2341075526ebfc3f648fe"},"connection_dispatcher_r2":{"path":"/home/qian-qi/.hepta-colab-releases/fixed-connection-observation-wire-r2/connection_dispatcher.py","bytes":3565,"sha256":"75e2cc98905811e23f57eba258225ca90126a3449c85160fd4d85b47017c55aa"},"connection_dispatcher_r1":{"path":"/home/qian-qi/.hepta-colab-releases/fixed-connection-observation-wire-r1/connection_dispatcher.py","bytes":3452,"sha256":"b12132742000592ea6c440621db9e98208dcb1dcbdfaff986e727046c9cce407"},"normal_remote_runner":{"path":"/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/remote_runner.py","bytes":42920,"sha256":"2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3"},"normal_colab_adapter":{"path":"/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/hepta_colab.py","bytes":66082,"sha256":"491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756"},"normal_colab_account_launcher":{"path":"/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/account_launcher.py","bytes":10561,"sha256":"6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b"},"colab_release_map":{"path":"/home/qian-qi/.config/hepta-colab/release-map.json","bytes":33181,"sha256":"16a018d9d102060a60e89f18d3b68315778d1d86cca9d40d9bee7176b0cab9d9"},"colab_scoped_new_science_map":{"path":"/home/qian-qi/.config/hepta-colab/scoped-new-science.json","bytes":37242,"sha256":"6a12af020a6abbcc2380cfc33fd1c0c4137db5fccdae0ba1c7194ddc9236c967"}}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def desc(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def wire(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def unique(raw):
 def pairs(items):
  d={}
  for k,v in items:need(k not in d,"DUPLICATE_KEY");d[k]=v
  return d
 def bad(v):raise ValueError("NONFINITE_JSON")
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def check():need(time.monotonic()<T0+25,"METADATA_DEADLINE")
def read(path,maximum=4<<20):
 p=Path(path);need(p.is_absolute() and ".." not in p.parts,"ABSOLUTE_INPUT")
 for q in (p,*p.parents):need(not q.is_symlink(),"NO_PATH_SYMLINK")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=maximum,"BOUNDED_REGULAR")
  with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(maximum+1)
  z=os.fstat(fd);n=p.lstat()
  fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
  need(len(b)==a.st_size and all(getattr(a,k)==getattr(z,k)==getattr(n,k) for k in fields),"STABLE_BYTES")
  return b
 finally:os.close(fd)
def create(p,b):
 need(len(b)<=4<<20,"OUTPUT_CAP")
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:need(f.write(b)==len(b),"COMPLETE_WRITE");f.flush();os.fsync(fd)
 finally:os.close(fd)
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
def main():
 owned=False;counts={"source_members_verified":0,"AST_parse":0,"compile_only":0,"CLI_calls":0,
                    "math_cases_executed":0,"RNG":0,"models":0,"SDK_VM_native":0}
 try:
  raw=sys.stdin.buffer.read((1<<20)+1);need(len(raw)<=1<<20,"ONE_MIB_METADATA_STDIN")
  p=unique(raw)
  need(type(p) is dict and set(p)=={"schema","execution_id","source_freeze_sha256","files",
        "source_review","scientific_admission","transport_admission"} and
        p["schema"]=="hepta.ndu83-public90.materialize-payload.v1" and p["execution_id"]==RUN,"PACKET_SCOPE")
  need(type(p["files"]) is list and 1<=len(p["files"])<=96,"SOURCE_MEMBER_LIMIT")
  files={}
  for r in p["files"]:
   need(type(r) is dict and set(r)=={"path","bytes","sha256","data_base64"},"MEMBER_FIELDS")
   rel=Path(r["path"]);need(not rel.is_absolute() and ".." not in rel.parts and
       r["path"]==rel.as_posix() and r["path"] not in files,"UNIQUE_RELATIVE_SOURCE")
   b=base64.b64decode(r["data_base64"],validate=True);need(len(b)<=2<<20 and
       desc(b)=={k:r[k] for k in ("bytes","sha256")},"EXACT_TRANSPORT_BYTES")
   files[r["path"]]=b;counts["source_members_verified"]+=1
  fr=files["CONTROL_SOURCE_FREEZE.json"]
  need(desc(fr)["sha256"]==p["source_freeze_sha256"],"ROOT_EXPECTED_CONTROL_FREEZE")
  freeze=unique(fr)
  need(freeze["schema"]=="hepta.ndu83-public90.control-freeze.v1" and
       freeze["execution_id"]==RUN and freeze["scientific_execution_admitted"] is False,"CONTROL_FREEZE_SCHEMA")
  rows=freeze["files"]
  need(set(files)=={r["path"] for r in rows}|{"CONTROL_SOURCE_FREEZE.json"} and
       freeze["file_count"]==len(rows) and len({r["path"] for r in rows})==len(rows),"COMPLETE_CLOSURE")
  for r in rows:need(desc(files[r["path"]])=={k:r[k] for k in ("bytes","sha256")},"FROZEN_MEMBER")
  need(freeze["total_bound_bytes"]==sum(len(files[r["path"]]) for r in rows),"FROZEN_BYTE_TOTAL")
  review_raw=base64.b64decode(p["source_review"],validate=True)
  scientific_raw=base64.b64decode(p["scientific_admission"],validate=True)
  transport_raw=base64.b64decode(p["transport_admission"],validate=True)
  need(all(len(x)<=65536 for x in (review_raw,scientific_raw,transport_raw)),"AUTHORITY_DOCUMENT_BOUNDS")
  review,ad,ta=map(unique,(review_raw,scientific_raw,transport_raw))
  template=files["source/cloud_entry.template.py"]
  chain=files["source/normal_cli_chain.py"]
  need(review.get("schema")=="hepta.ndu83-public90.source-review.v1" and review.get("review_pass") is True
       and review.get("control_source_freeze_sha256")==p["source_freeze_sha256"]
       and review.get("cloud_entry_template_sha256")==desc(template)["sha256"]
       and review.get("normal_cli_chain_sha256")==desc(chain)["sha256"],"FINAL_NEW_CONTROL_REVIEW")
  need(set(ad)=={"schema","execution_id","scientific_execution_admitted","production_adoption_admitted",
       "normal_route","provider_external_wall_s","runtime_policy","source_freeze_sha256",
       "source_review_sha256","fixed_cases_sha256","normal_route_observation"},"ORIGINAL_ADMISSION_FIELDS")
  need(ad["schema"]=="hepta.ndu-moment-control.root-admission.v1"
       and ad["execution_id"]=="wsp-bd719729-ndu-moment-control-finite-v2"
       and ad["scientific_execution_admitted"] is True and ad["production_adoption_admitted"] is False
       and ad["normal_route"]=="COLAB_PUBLIC_ML" and ad["provider_external_wall_s"]==90
       and ad["runtime_policy"]=="CPYTHON_3_12_TO_3_14_STDLIB_EXACT_INTEGER"
       and ad["source_freeze_sha256"]==ORIGINAL_FREEZE_SHA and ad["source_review_sha256"]==ORIGINAL_REVIEW_SHA
       and ad["fixed_cases_sha256"]==FIXTURES_SHA,"UNCHANGED_ORIGINAL_SCOPE")
  ob=ad["normal_route_observation"]
  need(type(ob) is dict and set(ob)=={"scope","sha256"} and
       ob["scope"]=="Root-reviewed normal readiness; actual plan is separately verified" and
       type(ob["sha256"]) is str and len(ob["sha256"])==64 and
       all(c in "0123456789abcdef" for c in ob["sha256"]),"PUBLIC_READINESS_REFERENCE_ONLY")
  need(set(ta)=={"schema","execution_id","account","normal_execution_admitted","production_adoption_admitted",
       "automatic_retry","provider_wall_seconds","resource_profile","control_source_freeze_sha256",
       "source_review_sha256","scientific_admission_sha256"},"TRANSPORT_ADMISSION_FIELDS")
  need(ta["schema"]=="hepta.ndu83-public90.root-admission.v1" and ta["execution_id"]==RUN
       and ta["account"]=="tomas" and ta["normal_execution_admitted"] is True
       and ta["production_adoption_admitted"] is False and ta["automatic_retry"] is False
       and ta["provider_wall_seconds"]==90 and ta["resource_profile"]=="public-ml-600s-work1g-art32m-v1"
       and ta["control_source_freeze_sha256"]==p["source_freeze_sha256"]
       and ta["source_review_sha256"]==desc(review_raw)["sha256"]
       and ta["scientific_admission_sha256"]==desc(scientific_raw)["sha256"],"ROOT_NEW_NORMAL_ADMISSION")
  original={k[len("original_finite_v2/"):]:v for k,v in files.items() if k.startswith("original_finite_v2/")}
  need(len(original)==24 and desc(original["SOURCE_FREEZE.json"])["sha256"]==ORIGINAL_FREEZE_SHA,
       "ORIGINAL_COMPLETE24")
  original["INDEPENDENT_SOURCE_REVIEW.json"]=files["reviews/ORIGINAL_FINITE_SOURCE_REVIEW.json"]
  need(desc(original["INDEPENDENT_SOURCE_REVIEW.json"])["sha256"]==ORIGINAL_REVIEW_SHA,"ORIGINAL_REVIEW")
  cp={"schema":"hepta.ndu83-public90.cloud-payload.v1","execution_id":RUN,
      "files":[{"path":k,"data_base64":base64.b64encode(v).decode()} for k,v in sorted(original.items())],
      "scientific_admission":base64.b64encode(scientific_raw).decode(),
      "transport_admission":base64.b64encode(transport_raw).decode(),
      "control_review":base64.b64encode(review_raw).decode(),
      "template_sha256":desc(template)["sha256"],"control_freeze_sha256":p["source_freeze_sha256"]}
  token=b"__PUBLIC83_PAYLOAD_B64__"
  need(template.count(token)==1,"ONE_RENDER_SLOT")
  raw_payload=wire(cp);need(len(raw_payload)<=1<<20,"BOUNDED_PUBLIC_UNCOMPRESSED_PAYLOAD")
  compressed=zlib.compress(raw_payload,9)
  need(zlib.decompress(compressed)==raw_payload,"COMPRESSED_TRANSPORT_ROUNDTRIP")
  rendered=template.replace(token,base64.b64encode(compressed))
  need(0<len(rendered)<=262144,"NORMAL_ADAPTER_PUBLIC_SOURCE_MAX256K")
  for path,b in list(files.items())+[("cloud_entry.py",rendered)]:
   if path.endswith(".py"):
    ast.parse(b,filename=path);counts["AST_parse"]+=1
    compile(b,path,"exec");counts["compile_only"]+=1
  routes={}
  for k,r in ROUTE.items():
   check();b=read(r["path"],256<<10);need(desc(b)=={q:r[q] for q in ("bytes","sha256")},"INSTALLED_NORMAL_ROUTE")
   routes[k]={"path":r["path"],**desc(b)}
  need(not ROOT.exists() and not ROOT.is_symlink(),"CREATE_ONLY_METADATA_NAMESPACE")
  for parent in ROOT.parents:need(parent.is_dir() and not parent.is_symlink(),"EXISTING_SAFE_PARENTS")
  ROOT.mkdir(mode=0o700);owned=True
  create(ROOT/"METADATA_INTENT.json",wire({"execution_id":RUN,"packet":desc(raw),"counts":counts,
       "scientific_functions_executed":0,"automatic_retry":False}))
  for path,b in files.items():
   check();pout=ROOT/path;pout.parent.mkdir(mode=0o700,parents=True,exist_ok=True);create(pout,b)
  for name,b in (("CONTROL_SOURCE_REVIEW.json",review_raw),("ROOT_SCIENTIFIC_ADMISSION.json",scientific_raw),
                 ("ROOT_TRANSPORT_ADMISSION.json",transport_raw),("cloud_entry.py",rendered)):
   create(ROOT/name,b)
  for path,b in files.items():check();need(read(ROOT/path)==b,"FULL_SOURCE_READBACK")
  for name,b in (("CONTROL_SOURCE_REVIEW.json",review_raw),("ROOT_SCIENTIFIC_ADMISSION.json",scientific_raw),
                 ("ROOT_TRANSPORT_ADMISSION.json",transport_raw),("cloud_entry.py",rendered)):
   need(read(ROOT/name)==b,"AUTHORITY_AND_RENDER_READBACK")
  for k,r in ROUTE.items():need(desc(read(r["path"],256<<10))=={q:r[q] for q in ("bytes","sha256")},"ROUTE_POSTCHECK")
  result={"schema":"hepta.ndu83-public90.metadata-result.v1","status":"metadata_completed",
     "execution_id":RUN,"control_freeze_sha256":desc(fr)["sha256"],
     "control_review_sha256":desc(review_raw)["sha256"],
     "root_transport_admission_sha256":desc(transport_raw)["sha256"],
     "root_scientific_admission_sha256":desc(scientific_raw)["sha256"],
     "cloud_entry":{"path":str(ROOT/"cloud_entry.py"),**desc(rendered)},
     "source_members":len(files),"original_public_files":25,"all_staged_readback_exact":True,
     "installed_route_before":routes,"installed_route_after_equal":True,
     "counts":counts,"math_cases_executed":0,"CLI_calls":0,
     "python_nominal":sys.executable,"python_resolved":str(Path(sys.executable).resolve()),
     "sys_version":sys.version,"prefix":sys.prefix,"base_prefix":sys.base_prefix,
     "runtime_observation_scope":"metadata interpreter only; cloud runtime records itself",
     "elapsed_before_result_fsync":time.monotonic()-T0}
  create(ROOT/"METADATA_RESULT.json",wire(result));check()
  print(json.dumps({"status":result["status"],"metadata_result":desc(wire(result)),
       "cloud_entry":result["cloud_entry"],"elapsed_after_fsync":time.monotonic()-T0}),flush=True)
  check();return 0
 except BaseException as exc:
  failure={"execution_id":RUN,"status":"failed_metadata","error_type":type(exc).__name__,
    "message":str(exc)[:2048],"counts":counts,"automatic_retry":False,
    "math_cases_executed":0,"elapsed":time.monotonic()-T0}
  if owned:
   try:create(ROOT/"METADATA_FAILURE.json",wire(failure))
   except BaseException:pass
  print(json.dumps(failure),file=sys.stderr,flush=True);return 1
if __name__=="__main__":raise SystemExit(main())
