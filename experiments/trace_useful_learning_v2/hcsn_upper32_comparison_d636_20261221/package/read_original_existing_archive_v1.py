import json,pathlib,hashlib,time,sys,zipfile,stat,re
root=pathlib.Path("/workspace/scratch/d01ae8c518bc/upper32-d636-independent-review-v1/saved-original-local")
root.mkdir(exist_ok=False)
started=time.monotonic(); cpu=time.process_time()
receipt={"schema":"joint-upper32-existing-original-readback-v1","status":"started","scientific_model_calls":0,"training_updates":0,"attempts":1,"commands":[]}
def save():
 (root/"RETRIEVAL_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
save()
try:
 out=pathlib.Path("/workspace/scratch/da8d4b2df479/audit/reflected_comparison_v1/RESULTS.zip")
 m={"sha":"4f821e45183f41d8a9a2774639934742deb824aa"}
 receipt.update(original_archive=str(out),original_read_only=True,git_blob=m["sha"])
 save()
 value=out.read_bytes();actual=hashlib.sha256(value).hexdigest()
 assert len(value)==21510946 and actual=="68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f"
 assert hashlib.sha1(b"blob "+str(len(value)).encode()+b"\0"+value).hexdigest()==m["sha"]
 rows=[];data={}
 with zipfile.ZipFile(out) as z:
  infos=z.infolist();names=[x.filename for x in infos]
  assert len(names)==len(set(names))==2076
  for i in infos:
   name=i.filename; pp=pathlib.PurePosixPath(name)
   assert not pp.is_absolute() and ".." not in pp.parts and not i.is_dir()
   assert stat.S_IFMT(i.external_attr>>16)!=stat.S_IFLNK
   raw=z.read(name)
   rows.append({"path":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
   if name=="ARTIFACTS.json" or name=="EXECUTION.json" or name.endswith("/SUMMARY.json") or name.endswith("/WORK.json") or name.endswith("/TIMING.json"):data[name]=raw
  a=json.loads(data["ARTIFACTS.json"]);by={x["path"]:x for x in rows}
  assert len(a["files"])==len({x["path"] for x in a["files"]})
  assert set(by)=={x["path"] for x in a["files"]}|{"ARTIFACTS.json"}
  for x in a["files"]:assert by[x["path"]]==x,x["path"]
  e=json.loads(data["EXECUTION.json"])
  assert e["status"]=="completed" and e["changed_package_files"]==[]
  assert [x["phase"] for x in e["phases"]]==["preflight","initial","bp_search","direct_search","plain_bp"]
  for x in e["phases"]:assert x["exit_code"]==0 and x["completion_gate"] and x["native_work_complete"] and not x["unknown_work_after_last_receipt"]
  for name,raw in data.items():
   dest=root/"selected"/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
  cross=[]
  for name in ["INITIAL.f64le"]+[f"UPDATE_{i:02}.f64le" for i in range(24)]+["FINAL.f64le","FINAL_FIT.csv","FINAL_DEVELOPMENT.csv"]:
   left=z.read("bp_search/"+name);right=z.read("plain_bp/"+name)
   assert left==right
   cross.append({"path":name,"bytes":len(left),"sha256":hashlib.sha256(left).hexdigest(),"equal_bytes":True})
  package=json.loads(z.read("provenance/INPUT_MANIFEST.json"))
  source_checks=[]
  for spec in package["files"]:
   if spec["path"]==package["binary_path"]:continue
   name="provenance/source/"+spec["path"]
   raw=z.read(name);assert len(raw)==spec["bytes"] and hashlib.sha256(raw).hexdigest()==spec["sha256"],name
   source_checks.append(name)
  protocol=json.loads(z.read("provenance/source/"+package["protocol_path"]))
  input_checks=[]
  for spec in protocol["parent"]["allowed_input_members"].values():
   name="inputs/"+spec["destination"];raw=z.read(name)
   assert len(raw)==spec["bytes"] and hashlib.sha256(raw).hexdigest()==spec["sha256"],name
   input_checks.append(name)
  baseline=z.read("inputs/initializer.f64le")
  mutable=set(protocol["coordinates"]["mutable_raw_indices"])
  frozen_checks=[]
  for name in names:
   if re.fullmatch(r"(bp_search|direct_search|plain_bp)/(INITIAL|FINAL|UPDATE_\\d{2})\\.f64le",name) or re.fullmatch(r"(bp_search|direct_search)/round_\\d{2}/candidate_\\d/PARAMETERS\\.f64le",name):
    raw=z.read(name);assert len(raw)==1328
    assert all(raw[8*i:8*i+8]==baseline[8*i:8*i+8] for i in range(166) if i not in mutable),name
    frozen_checks.append(name)
  assert len(frozen_checks)==462,len(frozen_checks)
  assert json.loads(z.read("provenance/RUN_PLAN.json"))==json.loads((root.parent/"sources/RUN_PLAN.json").read_text())
  receipt.update(actual_source_files_verified=len(source_checks),actual_input_files_verified=len(input_checks),actual_candidate_checkpoint_frozen134_arrays_verified=len(frozen_checks))
  (root/"FROZEN134_CHECKPOINTS.json").write_text(json.dumps({"count":len(frozen_checks),"all_equal_to_original_on_frozen134":True,"paths":frozen_checks},indent=2)+"\\n")
 (root/"ARCHIVE_MEMBER_MANIFEST.json").write_text(json.dumps({"rows":rows,"count":len(rows),"expanded_bytes":sum(x["bytes"] for x in rows)},indent=2)+"\n")
 (root/"CROSS_ARM_IDENTITY.json").write_text(json.dumps({"all_equal":True,"checks":cross},indent=2)+"\n")
 receipt.update(status="verified",bytes=len(value),sha256=actual,members=len(rows),expanded_bytes=sum(x["bytes"] for x in rows),artifact_manifest_entries_verified=len(a["files"]),cross_arm_files_equal=len(cross),phases=[{"phase":x["phase"],"exit_code":x["exit_code"],"wall_seconds":x["wall_seconds"],"cpu_seconds":x["cpu_seconds"]} for x in e["phases"]])
except BaseException as error:
 receipt.update(status="failed",error_type=type(error).__name__,error=str(error))
 receipt.update(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu);save();print(json.dumps(receipt));raise
receipt.update(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu);save();print(json.dumps(receipt))
