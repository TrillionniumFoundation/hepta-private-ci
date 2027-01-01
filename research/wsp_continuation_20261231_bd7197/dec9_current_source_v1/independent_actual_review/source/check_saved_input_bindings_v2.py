"""Join saved Dec9 input/authority descriptors. No tensor or image decoding."""
import hashlib,io,json,os,pathlib,sys,time,zipfile
START=time.monotonic()
def need(x,m):
 if not x:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def exact(b,d):need(len(b)==d["bytes"] and sha(b)==d["sha256"],"descriptor original bytes")
p=pathlib.Path("/dev/shm/bd719729_wsp/dec9_colab_actual_v1/DEC9_CURRENT_SOURCE_COMPLETE.private.zip")
raw=p.read_bytes();need(sha(raw)=="a554fcdd591bf27be0f884bca8f303e4731056f48a8a983197b6b1acc29b7a28","original outer")
with zipfile.ZipFile(io.BytesIO(raw)) as outer:
 cfg=json.loads(outer.read("RUN_CONFIG.json"));sfraw=outer.read("SOURCE_FREEZE.json");sf=json.loads(sfraw)
 infraw=outer.read("preparation_once/INPUT_FREEZE.json");inf=json.loads(infraw)
 fixed=json.loads(outer.read("FIXED_INPUTS.json"));ad=json.loads(outer.read("ROOT_ADMISSION.json"));review=json.loads(outer.read("FINAL_EXECUTION_REVIEW.json"))
 owner=json.loads(outer.read("execution_once/OWNER_TERMINAL.json"))
 task=pathlib.PurePosixPath(cfg["source_freeze"]["path"]).parent
 items=list(inf["files"])+[dict(path=str(task/"RUN_CONFIG.json"),bytes=len(outer.read("RUN_CONFIG.json")),sha256=sha(outer.read("RUN_CONFIG.json"))),dict(path=str(task/"ROOT_ADMISSION.json"),bytes=len(outer.read("ROOT_ADMISSION.json")),sha256=sha(outer.read("ROOT_ADMISSION.json"))),cfg["source_freeze"],cfg["input_freeze"],cfg["final_review"]]+[dict(d,path=str(task/d["path"])) for d in sf["files"]]
 by={}
 for d in items:
  d={k:d[k] for k in ("path","bytes","sha256")};need(d["path"] not in by or by[d["path"]]==d,"same-path descriptor identity");by[d["path"]]=d
 need(len(by)==2983,"original load_contract combined unique input closure")
 need(sum(d["bytes"] for d in by.values())==647564713,"original bound bytes")
 known={str(task/"preparation_once/INPUT_FREEZE.json"):("preparation_once/INPUT_FREEZE.json",infraw)}
 for n in outer.namelist():
  if n in ("CLOUD_EXPORT_MANIFEST.json",) or n.startswith(("execution_once/","transport_once/","preparation_once/")):continue
  known[str(task/n)]=(n,outer.read(n))
 for key,n in [("source_freeze","SOURCE_FREEZE.json"),("input_freeze","preparation_once/INPUT_FREEZE.json"),("final_review","FINAL_EXECUTION_REVIEW.json"),("fixed_inputs","FIXED_INPUTS.json"),("cloud_metadata","CLOUD_METADATA.json")]:exact(outer.read(n),cfg[key])
 need(ad["scientific_execution_admitted"] is True and review["review_pass"] is True and review["scientific_execution_admitted"] is True,"original separate admissions")
 need(ad["execution_id"]==cfg["execution_id"]==cfg["science_key"]==inf["execution_id"],"one execution identity")
 need(ad["source_freeze_sha256"]==review["source_freeze_sha256"]==inf["source_freeze_sha256"]==sha(sfraw),"source admission joins")
 need(ad["independent_review_sha256"]==sha(outer.read("FINAL_EXECUTION_REVIEW.json")),"review bound by root")
 for d in sf["files"]:exact(outer.read(d["path"]),d)
 innerraw=outer.read("execution_once/DIAGNOSIS_CURRENT_SOURCE_EVIDENCE.private.zip")
 with zipfile.ZipFile(io.BytesIO(innerraw)) as z:
  public=[]
  for d in fixed["transport"]:
   q=d["output"];member="fixed_public_inputs/"+q["sha256"]+"/"+pathlib.PurePosixPath(q["path"]).name
   b=z.read(member);exact(b,q);absolute=str(task/q["path"]);need(absolute in by,"transport bound");exact(b,by[absolute]);known[absolute]=(member,b)
   public.append({"member":member,"bytes":len(b),"sha256":sha(b)})
  need(len(public)==33 and {d["member"] for d in public}=={n for n in z.namelist() if n.startswith("fixed_public_inputs/")},"complete original public inputs")
  source_bundle=[]
  for n in z.namelist():
   if not n.startswith("source_bundle/"):continue
   rel=n[len("source_bundle/"):];on="preparation_once/INPUT_FREEZE.json" if rel=="INPUT_FREEZE.json" else rel
   need(z.read(n)==outer.read(on),"source-bundle original bytes");source_bundle.append(n)
  matched=[];unavailable=[];task_missing=[]
  for path,d in by.items():
   if path in known:exact(known[path][1],d);matched.append(path)
   else:
    unavailable.append(path)
    if pathlib.PurePosixPath(path).is_relative_to(task):task_missing.append(path)
  need(not task_missing,"all bound task source/data original bytes available")
  need(owner["result"]["input_precheck"]==owner["result"]["input_postcheck"]=={"files":2983,"bytes":647564713},"reported before/after closure")
  need(inf["complete_runtime_image_claimed"] is False,"no full runtime image assertion")
  result={"schema":"hepta.dec9.saved-input-authority-binding-review.v1","review_pass":True,"source_freeze_sha256":sha(sfraw),"input_freeze_sha256":sha(infraw),"source_freeze_files_verified":len(sf["files"]),"source_bundle_original_copies_verified":len(source_bundle),"public_original_inputs_verified":public,"all_bound_descriptors":2983,"all_bound_bytes":647564713,"available_bound_files_original_bytes_verified":len(matched),"runtime_bound_files_not_available_for_independent_rehash":len(unavailable),"runtime_unavailable_bytes":sum(by[k]["bytes"] for k in unavailable),"all_bound_task_sources_inputs_available_and_verified":True,"actual_environment_record":inf["actual_environment"],"original_root_review_config_joins_pass":True,"original_model_checkpoint_bytes_hashed_but_not_decoded":9,"array_decodes":0,"model_calls":0,"RNG_calls":0,"H_calls":0,"limits":["Unavailable runtime files are supported by original producer pre/post receipts and saved metadata, not a new after-release runtime hash audit.","Original checkpoint .pt bytes are verified as opaque members; no model is loaded."]}
need(not any(x in sys.modules for x in ("torch","numpy","scipy","torchvision")),"stdlib only")
target=pathlib.Path("/dev/shm/bd719729_wsp/dec9_saved_only_audit_v1/INPUT_AUTHORITY_BINDING_REVIEW.v2.json");out=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
with target.open("xb") as f:f.write(out);f.flush();os.fsync(f.fileno())
fd=os.open(target.parent,os.O_RDONLY);os.fsync(fd);os.close(fd)
print(json.dumps({"file":str(target),"bytes":len(out),"sha256":sha(out),"elapsed_after_fsync_s":time.monotonic()-START,"available_bound_files":len(matched),"unavailable_runtime_files":len(unavailable),"array_decodes":0}))
