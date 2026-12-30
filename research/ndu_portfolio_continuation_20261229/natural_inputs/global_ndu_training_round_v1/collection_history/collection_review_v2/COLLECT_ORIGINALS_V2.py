import hashlib,json,os,pathlib,resource,stat,sys,time,zipfile
cfg=json.load(sys.stdin); began=time.monotonic()
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:1])
A=pathlib.Path(cfg["actual"]); W=pathlib.Path(cfg["work"]); B=pathlib.Path(cfg["bundle"])
D=A/"collection_review_v2"; D.mkdir(mode=0o700,exist_ok=False)
def data_id(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def file_id(p):
 s=p.lstat(); assert stat.S_ISREG(s.st_mode) and s.st_nlink==1, str(p)
 h=hashlib.sha256(); n=0
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""): h.update(b); n+=len(b)
 assert n==s.st_size and p.stat().st_size==n
 return {"bytes":n,"sha256":h.hexdigest()}
def exact(p,want):
 got=file_id(p); assert got=={k:want[k] for k in ("bytes","sha256")},str(p)
 return got
def doc(p,x):
 b=(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
 with p.open("xb") as f:f.write(b)
 os.chmod(p,0o600); return dict(path=str(p),**data_id(b))
def namecheck(n):
 p=pathlib.PurePosixPath(n)
 assert n and not p.is_absolute() and ".." not in p.parts and "\\" not in n
 return p
with (A/"collection_review_v1"/"COLLECT_ORIGINALS_V1.py").open("xb") as f:f.write(cfg["prior_collector_source"].encode())
with (D/"COLLECT_ORIGINALS_V2.py").open("xb") as f:f.write(cfg["collector_source"].encode())
doc(D/"COLLECTION_REVISION_V2.json",{"reason":"V1 collector assumed work/inputs; frozen actual scientific_argv names work/private_inputs. V2 derives input path from the retained actual argv and applies the same mapping to input ZIP members. No scientific source, result, archive, input or threshold changes.","prior_source":data_id(cfg["prior_collector_source"].encode()),"current_source":data_id(cfg["collector_source"].encode()),"prior_failure":file_id(A/"collection_review_v1"/"FAILURE.json"),"scientific_reruns":0})
try:
 s=cfg["official_status"]
 assert s["state"]=="succeeded" and s["exit_code"]==0 and s["output_complete"] and s["output_durable"]
 assert not s["timed_out"] and cfg["stdout_eof"] and cfg["stderr_eof"]
 pins={n:exact(W/n,v) for n,v in cfg["pins"].items()}
 run=json.loads((W/"RUN_RECEIPT.json").read_text()); m=json.loads((W/"artifacts/training_artifact_manifest.json").read_text())
 sup=json.loads((W/"SUPERVISOR_RECEIPT.json").read_text())
 assert sup["complete_tree_quiescent"] is True and sup["cleanup"]["complete"] is True and sup["passed"] is True
 assert run["whole_tree_quiescent_before_artifact_io"] is True
 assert m["whole_scientific_tree_quiescent_before_io"] is True
 assert run["source_before"]==run["source_after"] and len(run["source_before"])==52
 sources={n:exact(W/namecheck(n),v) for n,v in run["source_before"].items()}
 assert run["input_before"]==run["input_after"]==run["provided_input_after"] and len(run["input_before"])==14
 inputs={}
 for n,v in run["input_before"].items():
  namecheck(n); assert pathlib.PurePosixPath(n).name==n
  inputs[n]={"work":exact(pathlib.Path(run["scientific_argv"][run["scientific_argv"].index("--inputs")+1])/n,v),"provided":exact(B/"private_inputs"/n,v),"original":exact(pathlib.Path(cfg["original_inputs"])/n,v)}
 expected={x["file"]:x for x in m["artifact_files"]}
 assert len(expected)==28 and len(m["artifact_files"])==28
 expected["training_artifact_manifest.json"]=cfg["pins"]["artifacts/training_artifact_manifest.json"]
 assert {p.name for p in (W/"artifacts").iterdir()}==set(expected)
 delivered={n:exact(W/"artifacts"/n,v) for n,v in sorted(expected.items())}
 total=sum(v["bytes"] for v in delivered.values())
 assert len(delivered)==29 and total==m["actual_user_delivery_bytes"]
 assert total==m["artifact_payload_bytes"]+m["manifest_bytes"]
 assert all(v["bytes"]<=4194304 for v in delivered.values())
 assert total<=88*1024**2 and total+8*1024**2<=96*1024**2
 assert total+8*1024**2==m["total_with_reserved_upper_bound_bytes"]
 archive_review={}; volume_names=set()
 for kind,rec in m["archives"].items():
  p=W/"archive_originals"/rec["file"]; ident=exact(p,rec)
  assert rec["archive_complete"] and rec["delivery"]["available"]
  h=hashlib.sha256(); consumed=0; vols=[]
  with p.open("rb") as original:
   for v in rec["delivery"]["volumes"]:
    q=W/"artifacts"/v["file"]; exact(q,v); assert v["file"] not in volume_names
    volume_names.add(v["file"])
    with zipfile.ZipFile(q) as z:
     assert z.testzip() is None
     assert z.namelist()==(["fragment.bin"] if v["used"] else [])
     b=z.read("fragment.bin") if v["used"] else b""
    if v["used"]:
     assert v["original_offset"]==consumed and data_id(b)==v["original_fragment"]
     assert b==original.read(len(b)); h.update(b); consumed+=len(b)
    else: assert v["original_offset"] is None and v["original_fragment"] is None
    vols.append(dict(file=v["file"],used=v["used"],bytes=v["bytes"],sha256=v["sha256"],original_fragment=v["original_fragment"]))
   assert original.read(1)==b""
  assert {"bytes":consumed,"sha256":h.hexdigest()}==ident
  members={}
  with zipfile.ZipFile(p) as z:
   assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
   assert set(z.namelist())==set(rec["members"])
   for n in z.namelist():
    namecheck(n); info=z.getinfo(n); assert not info.is_dir() and info.file_size<=16*1024**2
    raw=z.read(n); assert data_id(raw)==rec["members"][n]
    orig=(W/n.removeprefix("sources/") if n.startswith("sources/") else pathlib.Path(run["scientific_argv"][run["scientific_argv"].index("--inputs")+1])/n.removeprefix("inputs/") if n.startswith("inputs/") else W/n)
    assert file_id(orig)==data_id(raw),str(orig)
    members[n]=dict(original_path=str(orig),**data_id(raw))
  assert len(members)==(95 if kind=="public" else 42)
  archive_review[kind]={"path":str(p),**ident,"crc_passed":True,"members":members,"member_count":len(members),"volumes":vols,"reassembly_exact":True}
 assert volume_names==set(expected)-{"training_artifact_manifest.json"}
 assert len(m["private_tensor_names"])==28 and not m["private_pending_names"] and not m["private_unlisted_names"]
 assert set(archive_review["private"]["members"])==({"results/"+n for n in m["private_tensor_names"]}|{"inputs/"+n for n in m["private_input_names"]})
 public=A/"public_review"; public.mkdir(mode=0o700,exist_ok=False)
 with zipfile.ZipFile(pathlib.Path(archive_review["public"]["path"])) as z:
  for n in sorted(z.namelist()):
   p=public/namecheck(n); p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
   with p.open("xb") as f:f.write(z.read(n))
   os.chmod(p,0o600); exact(p,m["archives"]["public"]["members"][n])
 assert len([p for p in public.rglob("*") if p.is_file()])==95
 report={"schema":"hepta.global-ndu-training-original-artifact-review.v1","passed":True,"scientific_reruns":0,"tensor_deserializations":0,"public_review":str(public),"public_members":95,"private_members":42,"private_tensor_files":28,"private_input_files":14,"source_files":52,"sources":sources,"inputs":inputs,"archives":archive_review,"delivery_files":delivered,"actual_user_delivery_bytes_including_manifest":total,"reserved_provider_actual_bytes":None,"reserved_provider_upper_bound_bytes":8*1024**2,"inclusive_upper_bound_bytes":total+8*1024**2,"individual_delivery_cap_bytes":4194304,"inclusive_delivery_cap_bytes":96*1024**2,"all_caps_passed":True,"original_pins":pins,"private_payload_remains_on_rog":True,"whole_tree_quiescent_confirmed_before_read":True,"collection_elapsed_seconds":time.monotonic()-began}
 artifact=doc(A/"ARTIFACT_REVIEW.json",report)
 env=json.loads((W/"results/ENVIRONMENT.json").read_text())
 receipt={"schema":"hepta.global-ndu-training-rog-run-receipt.v1","authoritative_status":s,"invocation":cfg["official_start"],"official_stdout":cfg["stdout"],"official_stderr":cfg["stderr"],"streams_complete":True,"raw_tool_secret_fields_excluded":True,"scientific_reruns":0,"run_receipt":dict(path=str(W/"RUN_RECEIPT.json"),**pins["RUN_RECEIPT.json"]),"result":dict(path=str(W/"results/RESULT.json"),**pins["results/RESULT.json"]),"artifact_manifest":dict(path=str(W/"artifacts/training_artifact_manifest.json"),**pins["artifacts/training_artifact_manifest.json"]),"artifact_review":artifact,"resources":run["resources"],"scientific_environment":{"python":env["python"],"torch":env["torch"],"torch_cuda":env["torch_cuda"],"affinity":env["affinity"],"address_space":env["address_space"],"threads":env["threads"],"interop_threads":env["interop_threads"],"cgroup_observation":env["cgroup_observation"]},"supervision":sup,"external_full_task_elapsed_seconds":None,"external_full_task_elapsed_note":"Authoritative terminal status and original stdout are retained; driver or supervisor durations are not presented as full transport wall time.","migration_214_science_executed":False}
 rog=doc(A/"ROG_RUN_RECEIPT.json",receipt)
 result=json.loads((W/"results/RESULT.json").read_text())
 scalar={k:v for k,v in result.items() if not isinstance(v,(dict,list))}
 arms=[]
 for arm in result["arms"]:
  arms.append({"arm":arm["arm"],"accepted_updates":arm["accepted_updates"],"common_ndu_change":arm.get("common_ndu_change"),"initial_keys":list(arm["initial"]),"final_keys":list(arm["final"]),"initial_sample_schema":{k:list(v) if isinstance(v,dict) else type(v).__name__ for k,v in arm["initial"].items()},"quality_is_separate_from_functional_update":True})
 summary=doc(D/"RESULT_FIELDS_V1.json",{"schema":"hepta.global-ndu-training-result-field-summary.v1","raw_result":receipt["result"],"scalars":scalar,"actual_work":result["actual_work"],"arms":arms,"no_new_numeric_experiment":True})
 doc(D/"COLLECTION_COMPLETE.json",{"passed":True,"artifact_review":artifact,"rog_receipt":rog,"result_fields":summary,"seconds":time.monotonic()-began})
 print(json.dumps({"passed":True,"artifact_review":artifact,"rog_receipt":rog,"result_fields":summary,"public_members":95,"private_members":42,"delivery_files":29,"inclusive_user_bytes":total,"inclusive_reserved_upper_bound_bytes":total+8*1024**2,"arm_quality_changes":arms},sort_keys=True))
except BaseException as e:
 doc(D/"FAILURE.json",{"passed":False,"type":type(e).__name__,"message":str(e),"scientific_reruns":0})
 raise
