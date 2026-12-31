from pathlib import Path
import csv,hashlib,io,json,statistics,zipfile
ROOT=Path("/tmp/pft-hia-unit9-source-20261231")
OUT=ROOT/"public"
OUT.mkdir(exist_ok=False)
raw=(ROOT/"PFT_HIA_Unit9_ACTUAL_ROG_20261231.private.zip").read_bytes()
if hashlib.sha256(raw).hexdigest()!="3b6cc81969c83bb1f33b04729a9b3b528c550110faaea176abcece3f2b4e28ec":raise ValueError("archive identity")
archive=zipfile.ZipFile(io.BytesIO(raw))
def read(name):return archive.read(name)
def obj(name):return json.loads(read(name))
def save(name,raw):
 p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(raw)
def dump(name,value):save(name,(json.dumps(value,sort_keys=True,indent=2)+"\n").encode())
protocol=obj("candidate/protocol.private.json")
for item in protocol["inputs"]:
 if item["path"].startswith("candidate/"):save(item["path"],read(item["path"]))
phase_results={p:obj("candidate/run/"+p+"/result.private.json") for p in ("prepare","build","qualify","actual")}
qual=phase_results["qualify"];actual=phase_results["actual"]
calls=obj("candidate/run/actual/NATIVE_CALLS.private.json")["calls"]
parents=[]
cost_windows=[]
for parent in actual["parents"]:
 public={k:v for k,v in parent.items() if k!="source_header"}
 selected=[x for x in calls if x["label"].startswith("measurement/"+parent["parent"]+"/")]
 native=[x for x in parent["samples"] if x["algorithm"]=="native_unit9"]
 ffi_total=sum(x["native_wall_ns"] for x in selected)
 total=sum(x["including_serialization_wall_ns"] for x in native)
 serialized=sum(x["serialization_wall_ns"] for x in native)
 public["observed_window_cost"]={"FFI_wall_median_ns":statistics.median(x["native_wall_ns"] for x in selected),
   "FFI_wall_sum_ns":ffi_total,"all_native_path_wall_sum_ns":total,
   "FFI_aggregate_fraction":ffi_total/total,"serialization_aggregate_fraction":serialized/total,
   "remaining_host_aggregate_fraction":(total-ffi_total-serialized)/total,
   "scope":"Existing stored sample arithmetic only; FFI includes wrapper+native body+ctypes boundary, not separately identified."}
 parents.append(public)
cost=[]
for phase,result in phase_results.items():
 outer=obj("candidate/observers/"+phase+"-v1/COST.private.json")
 cost.append({"phase":phase,"native_invocations":result["native_invocations"],
  "worker_cpu_seconds":result["cpu_seconds"],"worker_wall_seconds":result["wall_seconds"],
  "worker_peak_rss_bytes":result["peak_rss_bytes"],
  "recursive_children_cpu_seconds":outer["children_cpu_seconds"]["total_delta"],
  "observer_self_cpu_seconds":outer["observer_self_cpu_seconds"],"observer_wall_seconds":outer["wall_seconds"],
  "result_identity":{"bytes":len(read("candidate/run/"+phase+"/result.private.json")),
     "sha256":hashlib.sha256(read("candidate/run/"+phase+"/result.private.json")).hexdigest()},
  "terminal_confirmed":True})
public={"schema":"pft.hia-unit-f64-gram9-public-result.v1","status":"COMPLETE_FINITE_CORRECTNESS_WITH_NEGATIVE_PERFORMANCE_RESULT",
 "scope":{"unit_weights_only":True,"odd_significand_bits_at_most":53,"source_exponent":124,
  "Gram_denominator_exponent":248,"original_B_prefix_shape":[32,32],"m_max":32,"k_max":33,
  "general124_support":False,"full_physical_prior_complete":False,"Typed_source_admission_replaced":False,
  "self_hosted_compiler":False,"statistical_significance_claimed":False,
  "cold_start_or_training_speedup_claimed":False,"Colab_or_Kaggle_admission":False},
 "protocol_sha256":"6c508369bce379e29cb500d67df665c0c8e79ec7e532d2e988b67a94f7412279",
 "compiler_commit":protocol["compiler_commit"],
 "new_build":{"artifact_bytes":phase_results["build"]["build"]["artifact_bytes"],
  "artifact_sha256":phase_results["build"]["build"]["artifact_sha256"],
  "exports":phase_results["build"]["build"]["exports"],
  "binary_inventory":phase_results["build"]["build"]["binary_inventory"]},
 "qualification":{"valid":24,"external_refusals":42,"all66passed":all(x["pass"] for x in qual["cases"]),
  "host_refusals":qual["host_refusals"],
  "cases":[{k:x[k] for k in ("name","kind","pass","ABI_status","Core_status",
       "canonical_prefix_matches","input_whole_allocation_unchanged",
       "output_outside_workspace_unchanged","output_whole_allocation_unchanged",
       "effective_pointer_relation")} for x in qual["cases"]]},
 "parents":parents,"cost_by_phase":cost,
 "new_native_invocations":76,"new_bigint_Gram_evaluations":44,"new_HIA_build_invocations":1,
 "new_model_loads":0,"new_model_forwards":0,"new_training_steps":0,
 "historical_full48_plus4_or_trigram_R2_repeated":False,
 "recursive_children_cpu_seconds_total":sum(x["recursive_children_cpu_seconds"] for x in cost),
 "observer_cpu_seconds_total":sum(x["observer_self_cpu_seconds"] for x in cost),
 "observer_wall_seconds_sum":sum(x["observer_wall_seconds"] for x in cost),
 "worker_cost_nested_in_observer_children_not_added_twice":True,
 "packaging_cost_separate":{"cpu_seconds":0.407228392,"wall_seconds":0.446501302998513},
 "raw_artifact_archive_identity":{"bytes":899199,"sha256":hashlib.sha256(raw).hexdigest()},
 "raw_source_B_and_allocation_bytes_public":False}
dump("RESULTS.json",public)
keys=("index","label","packed_status","ABI_status","Core_status","native_wall_ns",
 "input_whole_unchanged","output_outside_unchanged","output_whole_unchanged",
 "live_backing_allocations_disjoint","effective_pointer_relation","input_payload_identity",
 "workspace_identity","canonical_prefix_sha256")
dump("NATIVE_WINDOW_COSTS.json",{"schema":"pft.unit9-existing-native-window-costs.v1",
 "scope":"Ten stored actual calls including two warmups. No new timing execution.",
 "calls":[{k:x[k] for k in keys} for x in calls]})
csvout=io.StringIO(newline="")
fields=("parent","sample_kind","repetition","order_index","algorithm","native_calls",
 "path_wall_ns","path_cpu_ns","serialization_wall_ns","serialization_cpu_ns",
 "including_serialization_wall_ns","including_serialization_cpu_ns","output_sha256")
writer=csv.DictWriter(csvout,fieldnames=fields);writer.writeheader()
for parent in actual["parents"]:
 for i,row in enumerate(parent["warmups"]):
  writer.writerow({k:({"parent":parent["parent"],"sample_kind":"warmup","repetition":-1,"order_index":i}|row).get(k) for k in fields})
 for row in parent["samples"]:
  writer.writerow({k:({"parent":parent["parent"],"sample_kind":"measured"}|row).get(k) for k in fields})
save("COST_SAMPLES.csv",csvout.getvalue().encode())
profile_keys=("schema","candidate_id","state_at_freeze","compiler_commit","compiler_manifest",
 "external_exports","internal_helpers_exported","internal_helpers_require_main_producer_preconditions",
 "native_call_cap","qualification_calls","valid_cases","external_refusals","host_refusals","actual_native_calls",
 "warmups_per_parent","measured_repetitions","warmup_order","measured_order","unit_weights",
 "source_exponent","denominator_exponent","m_max","k_max","domain","general124_domain",
 "packed_reserved_high_bits","canonical_zero_word","workspace_bytes","canonical_words","scratch_words",
 "source_input_max_bytes","output_radix_bits","output_limbs","top_digit_strict_bound",
 "per_product_absolute_strict_bound","any_32row_signed_prefix_absolute_strict_bound",
 "arbitrary_weights_supported","phases","artifact_total_limit_bytes","max_artifact_bytes",
 "artifact_counting","cost_scope","explicit_nonclaims","failure_policy")
projection={k:protocol[k] for k in profile_keys}
projection["source_inputs"]=[x for x in protocol["inputs"] if x["path"].startswith("candidate/")]
projection["original_B_records"]=[{k:x[k] for k in ("path","bytes","sha256")} for x in protocol["records"]]
projection["private_complete_protocol_sha256"]=public["protocol_sha256"]
projection["projection_not_original_protocol_bytes"]=True
dump("FROZEN_PROFILE.public.json",projection)
save("PRE_RUN_SOURCE_CHECK.json",(ROOT/"SOURCE_MANIFEST.json").read_bytes())
save("PRE_RUN_STRUCTURE_CHECK.json",(ROOT/"SOURCE_STRUCTURE_CHECK.json").read_bytes())
for name in ("STATIC_ARITHMETIC_PEER_ZH.md","STATIC_PEER_RESULT.json","PUBLIC_MANIFEST.json"):
 p=Path("/tmp/pft-unit9-static-peer-v1")/name
 if p.is_file():save("independent_static_peer/"+name,p.read_bytes())
for name in ("review_saved_results.py","review_saved_native_bytes.py"):
 p=Path("/tmp/pft-unit9-peer")/name
 if p.is_file():save("independent_actual_peer/"+name,p.read_bytes())
for name in ("RESULT_AND_COST_REVIEW.json","NATIVE_BYTE_REVIEW.json"):
 peer_path=Path("/tmp/pft-unit9-peer")/name
 if not peer_path.is_file():raise ValueError("independent peer incomplete")
 peer_raw=peer_path.read_bytes();peer=json.loads(peer_raw)
 for row in peer.get("phases",[]):row.pop("external_job_id",None)
 peer["public_projection_of_private_sha256"]=hashlib.sha256(peer_raw).hexdigest()
 peer["external_H_job_ids_removed"]=True
 dump("independent_actual_peer/"+name.replace(".json",".public.json"),peer)
print(json.dumps({"public_directory":str(OUT),"files":len([p for p in OUT.rglob("*") if p.is_file()]),
 "parents":[{"parent":x["parent"],"ratio":x["native_over_best_python_including_serialization"],
 "window":x["observed_window_cost"]} for x in parents],
 "cost_total":{"recursive_cpu":public["recursive_children_cpu_seconds_total"],
 "observer_cpu":public["observer_cpu_seconds_total"],"observer_wall_sum":public["observer_wall_seconds_sum"]},
 "new_native_calls":0,"new_Gram_evaluations":0}))
