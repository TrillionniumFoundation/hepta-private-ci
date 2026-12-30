import json,hashlib,os
from pathlib import Path
P=json.loads("{\"C\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229\",\"A\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/direct_stem_compatibility_actual_rog_v1\",\"Q\":{\"bytes\":1781354,\"path\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/direct_stem_compatibility_actual_rog_v1/public_review/results/QUALIFICATION.json\",\"sha256\":\"cf74e11b989b8bd06c741231570e73380bf35f3a4dc7b49ca6627ae71181ba0e\"},\"review\":{\"bytes\":103279,\"path\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/direct_stem_compatibility_actual_observations_v1/ARTIFACT_REVIEW_V1.json\",\"sha256\":\"edde4f07d4238f00f0393f8b65c95da066519abdd1c636f6051180fe6b2b2ded\"},\"run\":{\"bytes\":38649,\"path\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/direct_stem_compatibility_actual_rog_v1/direct_stem_compatibility_work/RUN_RECEIPT.json\",\"sha256\":\"95bdba8c61c24e3c36ab9adb1aa235aef06e112b5b4f1bcd9d3d1e820fc11f51\"},\"freeze\":{\"path\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/direct_stem_compatibility_bundle_v1/RUN_FREEZE_V1.json\",\"bytes\":15240,\"sha256\":\"9672796f576544796f7332a64fa77b2f958086e3cb1820802c6b154bba833a49\"}}")

def ident(path):
 p=Path(path)
 if p.is_symlink() or not p.is_file():raise ValueError("regular original required:"+str(p))
 h=hashlib.sha256();size=0
 with p.open("rb") as f:
  for b in iter(lambda:f.read(65536),b""):h.update(b);size+=len(b)
 return {"path":str(p),"bytes":size,"sha256":h.hexdigest()}
checks=[]
def verify(pin,path=None):
 actual=ident(path or pin["path"])
 if (actual["bytes"],actual["sha256"])!=(pin["bytes"],pin["sha256"]):raise ValueError("identity mismatch:"+actual["path"])
 checks.append(actual);return actual
def read(pin):verify(pin);return json.loads(Path(pin["path"]).read_bytes())
def must(ok,message):
 if not ok:raise ValueError(message)
C=Path(P["C"]);A=Path(P["A"]);W=A/"direct_stem_compatibility_work";PUB=A/"public_review"
q=read(P["Q"]);r=read(P["review"]);u=read(P["run"]);f=read(P["freeze"]);z=q["result"];ch=z["child"];cz=ch["result"]
must(all(x["passed"] is True for x in (q,z,ch,cz,r,u)),"actual pass status")
must(u["scientific_passed"] is True and u["transport_invariants_passed"] is True and u["supervisor_returncode"]==0,"science/transport conjunction")
expected=dict(f["sources"]);expected["transport/RUN_FREEZE_V1.json"]={k:P["freeze"][k] for k in ("bytes","sha256")}
must(u["source_before"]==u["source_after"]==expected and len(expected)==47,"final 47 packet identity")
for rel,pin in expected.items():verify(pin,W/rel)
for entry,expected_module_count in ((q,18),(ch,14)):
 must(entry["sources_before"]==entry["sources_after"] and len(entry["sources_before"])==20,"20 science sources")
 must(entry["module_paths_before"]==entry["module_paths_after"] and len(entry["module_paths_before"])==expected_module_count,"module paths")
 for pin in entry["sources_before"]:
  verify(pin,W/"science_repo"/pin["path"])
  must(expected["science_repo/"+pin["path"]]=={k:pin[k] for k in ("bytes","sha256")},"source-final crosslink")
 for module in entry["module_paths_before"]:
  rel=Path(module["path"]);must(not rel.is_absolute() and ".." not in rel.parts,"relative scientific module path")
  must(module["path"] in {v["path"] for v in entry["sources_before"]},"module is frozen science source")
  base=module["path"][:-12] if module["path"].endswith("/__init__.py") else module["path"][:-3]
  must(base.replace("/",".")==module["module"],"relative module/name crosslink")
 must(entry["environment"]=={"device":"cpu","dtype":"float32","interop_threads":1,"numpy":"2.3.5","python":"3.12.3","torch":"2.9.1+cpu","torch_threads":1},"environment")
 must(entry["resources"]["affinity"]==[0] and entry["resources"]["rlimit_as"]==[17179869184]*2,"process resources")
must(u["expected_environment"]==f["expected_environment"]==u["child_preflight"]["actual_environment"],"seven environment fields")
meter={"cell_updates":6400,"dense_macs":1830400,"linear_entries":96,"returned_tensor_bytes":30688,"root_completed":6,"root_entries":6}
must(z["combined_meter"]==z["expected_meter"]==u["actual_meter"]==meter,"fixed work")
must({k:z["parent_meter"]["totals"][k]+cz["meter"]["totals"][k] for k in meter}==meter,"parent-child counters")
must([z[k] for k in ("analytic_build_calls","actual_loader_calls","assigned_scalars","model_parameter_export_calls")]==[1,4,148848,1],"build/load/export")
must([z["inventory"][k] for k in ("parameters","parameter_tensors","buffers")]==[37212,32,0],"inventory")
must(z["backward_calls"]==z["optimizer_steps"]==z["native_calls"]==0,"unexpected science")
must(z["original_parameters_before"]==z["original_parameters_after"] and z["cpu_rng_unchanged"] and z["input_and_initial_state_unchanged"],"parent invariants")
must(cz["parameter_before"]==cz["parameter_after"] and cz["cpu_rng_unchanged"],"child invariants")
must(q["pid"]==z["parent_pid"]==cz["parent_pid"] and ch["pid"]==z["child_pid"]==cz["pid"] and q["pid"]!=ch["pid"],"fresh PID")
must(cz["prefix_generator_calls"]==0 and cz["raw_prefix_read_allowed"] is False and len(cz["input_reads"])==1 and cz["input_reads"][0]["label"]=="suffix_only","suffix-only reader")
must(cz["snapshot_receipt"]==z["state_export"] and z["state_export"]["next_event_index"]==2,"snapshot")

for name,t in z["comparisons"].items():
 must(t["passed"] is True and len(t["outputs"])==9 and all(x["passed"] is True for x in t["outputs"].values()),"comparison")
 if name.startswith("cold_"):must(t["exact"] and t["atol"]==t["rtol"]==0 and all(x["maximum_absolute_difference"]==0 for x in t["outputs"].values()),"cold exactness")
 else:must(t["atol"]==0.0002 and t["rtol"]==0.00002,"comparison tolerance")
rej=z["rejections"]
must(rej["passed"] and rej["expected_count"]==len(rej["records"])==24 and rej["additional_model_forward_calls"]==0,"24 rejections")
must(all(x["passed"] and x["before"]==x["after"] and x["exception"]["type"] in ("ValueError","ArtifactError") for x in rej["records"]),"refusal mutation")
ad=z["import_admission"];ar=ad["rejection"]
must(ad["passed"] and ad["positive_admissions"]==1 and len(ad["entrypoint_trace"])==2 and ad["graph_forwards_added"]==ad["native_constructor_or_step_entries"]==0,"admission")
must(ar["passed"] and ar["before"]==ar["after"] and ar["cached_modules_unchanged"] and ar["sys_path_unchanged"],"cached-root refusal")
must(z["total_rejection_cases"]==25 and z["historical_payload_qualified"] is False and z["historical_manifest"]["status"]=="not_supplied","historical scope")
s=u["supervision"]
must(s["passed"] and s["scientific_exit_code"]==0 and s["complete_tree_quiescent"] and s["subreaper_readback"] and not s["scientific_timeout"] and not s["leader_left_descendants"] and s["cleanup"]["complete"],"complete tree")
for k in ("retention_errors","preservation_errors","inventory_errors"):must(u[k]==[],"preservation failure")
must(u["transport_error"] is None and u["whole_tree_quiescent_before_artifact_io"],"transport completion")
must(r["authoritative_job"]=="1a2c64a072f-49c7-200a0" and r["actual_artifact_count"]==29,"artifact identity")
for pin in r["artifacts"]:verify(pin)
must(sum(p["bytes"] for p in r["artifacts"])==r["actual_user_bytes_including_manifest"]==895615,"artifact total")
must(max(p["bytes"] for p in r["artifacts"])<=4194304 and r["total_with_reserved_maximum_bytes"]<=100663296,"capacity")
public_rel=set()
for kind,group in r["groups"].items():
 must(group["passed"] and group["member_crc_and_sha_verified"] and group["tensor_deserialization"] is False,"group verification")
 must(len(group["members"])==group["member_count"]=={"public":64,"private":142}[kind],"group count")
 for pin in group["members"]:
  relative=pin["relative_path"];source_alias=kind=="public" and relative.startswith("sources/")
  original_relative=relative[8:] if source_alias else relative
  if source_alias:must(original_relative in expected and {k:pin[k] for k in ("bytes","sha256")}==expected[original_relative],"public source alias to final47")
  must(Path(pin["path"])==W/original_relative,"original member mapping")
  verify(pin)
  if kind=="public":verify(pin,PUB/pin["relative_path"]);public_rel.add(pin["relative_path"])
must({str(p.relative_to(PUB)) for p in PUB.rglob("*") if p.is_file()}==public_rel,"exact public set")
must(u["input_before"]==u["input_after"]==u["provided_input_after"]=={} and f["no_external_private_inputs"],"input scope")
record={"schema":"hepta.root-direct-stem-actual-review.v1","passed":True,"reviewer":"/root",
 "actual_job":{"id":"1a2c64a072f-49c7-200a0","authoritative_state":"succeeded","exit_code":0},
 "scope":"Current V2 analytical smoke load/forward/state/export and cached-root refusal; no historical payload or semantic quality qualification.",
 "identity_checks":checks,"identity_check_count":len(checks),"source_members":47,"scientific_source_members":20,
 "public_members":64,"private_members_hashed_without_deserialization":142,"actual_artifacts":29,"actual_user_bytes":895615,
 "reserved_provider_actual_bytes":None,"aggregate_cgroup_enforcement_established":False,
 "actual_work":meter,"loaders":4,"assigned_scalars":148848,"rejection_cases":25,
 "comparisons":z["comparisons"],
 "resume":{"parent_pid":q["pid"],"child_pid":ch["pid"],"prefix_generator_calls":0,"raw_prefix_read_allowed":False,"scope":"Input-reader contract, not OS isolation or production owner restoration."},
 "scientific_seconds":s["scientific_seconds"],"driver_seconds_before_receipt":u["driver_seconds_before_receipt"],
 "root_review_scientific_executions":0,"legacy_payload_execution_qualified":False,
 "canonical_source_fix_authorized_after_current_main_conflict_check":True,"public_evidence_publication_authorized":True,
 "private_tensors_inputs_artifacts_not_authorized_for_git":True}
out=C/"root_direct_stem_actual_review_v1"/"ROOT_ACTUAL_GATE_V1.json";out.parent.mkdir(parents=True,exist_ok=True)
raw=(json.dumps(record,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
if out.exists():must(out.read_bytes()==raw,"immutable gate conflict")
else:
 with out.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps(ident(out)))
