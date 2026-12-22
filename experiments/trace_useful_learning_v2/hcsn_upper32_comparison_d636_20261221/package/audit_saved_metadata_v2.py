#!/usr/bin/env python3
"""Consistency of published metadata and our saved readback. No model or solver calls."""
import ast,hashlib,json,math,pathlib,time
start=time.monotonic(); cpu=time.process_time()
root=pathlib.Path(__file__).resolve().parent;src=root/"sources"
def read(name):return json.loads((src/name).read_text())
checks=[]
def check(name,ok):checks.append({"name":name,"passed":bool(ok)})
manifest=json.loads((root/"FETCHED_SOURCES.json").read_text())
for row in manifest["files"]:
 raw=(src/row["name"]).read_bytes()
 check("source:"+row["name"],len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"] and hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"])
plan=read("RUN_PLAN.json");protocol=read("EXECUTION_PROTOCOL.json")
identity=read("RESULT_IDENTITY.json");cloud=read("CLOUD_EXECUTION_RECEIPT.json")
s=read("SAVED_RECORDS_AUDIT.json");r=read("saved_audits/records/RESULTS.json")
direct=read("saved_audits/direct/REPORT.json");realization=read("saved_audits/realization/REPORT.json")
check("protocol_sha_matches_plan",hashlib.sha256((src/"EXECUTION_PROTOCOL.json").read_bytes()).hexdigest()==plan["protocol_sha256"])
embedded=json.loads(ast.literal_eval(ast.parse((src/"cloud_request_v1.py").read_text()).body[0].value))
check("embedded_plan_equal",embedded==plan)
check("cloud_source_identity",hashlib.sha256((src/"cloud_request_v1.py").read_bytes()).hexdigest()==cloud["source_sha256"])
check("same_request",plan["attempt_identity"]==cloud["request_id"])
check("one_submission_and_collected",cloud["result"]["submit_attempts"]==1 and cloud["state"]=="COLLECTED" and cloud["result"]["cloud_execution_stopped"] and cloud["effect_statuses"]["release"]["status"]=="confirmed")
check("completed_no_retry",identity["scientific_status"]=="completed" and identity["artifact_complete"] and identity["scientific_retries"]==0)
own=json.loads((root/"saved-original-local-v2/RETRIEVAL_RECEIPT.json").read_text())
specs=[r["archive"],s["archive"],cloud["outputs"][0],own]
check("archive_identity_agreement",all(x["bytes"]==identity["bytes"] and x["sha256"]==identity["sha256"] for x in specs))
check("own_actual_readback_completed",own["status"]=="verified" and own["members"]==2076 and own["artifact_manifest_entries_verified"]==2075 and own["cross_arm_files_equal"]==28 and own["actual_candidate_checkpoint_frozen134_arrays_verified"]==462)
tree=json.loads((root/"D636_TOOLS_SELECTION.json").read_text())
raw_entry=[x for x in tree["selected"] if x["path"]=="hcsn/reflected_comparison_20261221/RAW_RESULTS.zip"]
check("complete_fixed_tree_identity",tree["truncated"] is False and len(raw_entry)==1 and raw_entry[0]["size"]==identity["bytes"] and raw_entry[0]["sha"]==own["git_blob"])
check("normalized_directory_absence",tree["normalized"]==[] and tree["total_tree_entries"]==837)
check("coordinate_roster",len(set(protocol["coordinates"]["mutable_raw_indices"]))==32 and protocol["coordinates"]["frozen_raw_parameters"]==134)
science=r["results"]["science"]
for key in ["initial","paired"]:check("summary_equals_full:"+key,s[key]==science[key])
for name,arm in s["arms"].items():
 full=science["arms"][name]; rounds=full["rounds"]
 check("arm_common_fields:"+name,all(arm[k]==full[k] for k in ["details","reconstructed_work","timing"]))
 native=json.loads((root/"saved-original-local-v2/selected"/name/"SUMMARY.json").read_text())
 check("actual_native_summary:"+name,arm["details"]==native["details"] and arm["reconstructed_work"]==native["work"])
 candidates=[c for rr in rounds for c in rr["selection"].get("candidates",[])]
 check("derived_candidate_acceptance:"+name,arm["acceptable_candidates"]==sum(bool(c["acceptable"]) for c in candidates))
 counts=None
 if name!="plain_bp":
  counts={}
  for rr in rounds:
   tau=str(rr["selection"]["selected_tau"]);counts[tau]=counts.get(tau,0)+1
 check("derived_tau_counts:"+name,arm["selected_tau_counts"]==counts)
 check("derived_round_timing_sums:"+name,all(math.isclose(sum(rr["timing"][key] for rr in rounds),value,abs_tol=2e-14) for key,value in arm["round_component_sums"].items()))
 installations=[x for rr in rounds for x in rr["selection"]["installation_checks"]]
 for key in ["maximum_gain_raw_ulp_difference","maximum_effective_installation_error"]:
  check("derived_installation_bound:"+name+":"+key,arm[key]==max(x[key] for x in installations))

check("direct_receipts_equal",s["direct_operations"]==r["results"]["direct_receipts"])
check("timing_equal",s["execution_timing"]==r["results"]["timing"])
check("published_audits_report_zero_failures",r["passed"] and r["inconsistencies"]==0 and direct["passed"] and direct["failed_checks"]==0 and realization["consistency_passed"] and realization["consistency_failures"]==0)
for name,j in [("records",r),("direct",direct),("realization",realization)]:
 check("offline_audit_scope:"+name,all(j["operations"][key]==0 for key in ["model_forwards","body_vjp","body_jvp","new_model_finite_differences","training_updates"]))
initial=s["initial"]["metrics"];arms=s["arms"]
for name,arm in arms.items():
 check("rounds:"+name,arm["details"]["rounds"]==24)
 for split,count in [("fit",256),("development",1495)]:
  end=arm["details"]["final_"+split];paired=s["paired"][split+":initial->"+name]
  check("paired_delta:"+name+":"+split,math.isclose(end["mean_ce"]-initial[split]["mean_ce"],paired["mean_ce_change"],abs_tol=2e-15) and end["correct"]-initial[split]["correct"]==paired["correct_change"] and end["examples"]==count)
check("BP_end_metrics_equal_plain",all(arms["bp_search"]["details"][key]==arms["plain_bp"]["details"][key] for key in ["final_fit","final_development"]))
cross=read("CROSS_ARM_IDENTITY.json")
check("declared_28_cross_files",len(cross["checks"])==28 and cross["all_equal"])
actual=json.loads((root/"saved-original-local-v2/CROSS_ARM_IDENTITY.json").read_text())
for i,(d,a) in enumerate(zip(cross["checks"],actual["checks"])):
 check("actual_cross_file:"+str(i),d["relative_file"]==a["path"] and d["equal_bytes"] and d["bytes_left"]==d["bytes_right"]==a["bytes"] and d["bp_search_sha256"]==d["plain_bp_sha256"]==a["sha256"])
phases=s["scientific_phase_receipts"]
check("five_successful_phases",len(phases)==5 and all(x["exit_code"]==0 and x["native_work_complete"] and not x["unknown_work_after_last_receipt"] for x in phases))
work=[x["native_work"] for x in phases]
forwards=sum(x["retained_forward_successes"]+x["omitted_forward_successes"] for x in work);vjps=sum(x["vjp_successes"] for x in work)
check("total_forwards",forwards==21725);check("total_vjps",vjps==1537);check("total_candidates",sum(x["candidate_evaluated"] for x in work)==384)
old=read("CLOUD_METADATA_LIFECYCLE_FINAL.json")
check("old_lifecycle_not_rewritten",old["state"]=="RETIRED_REMOTE_ABSENT" and old["original_release_effect"]["status"]=="unknown" and old["reservation_retirement"]["remote_mutation_performed"] is False and old["reservation_retirement"]["evidence"]["assignment_count"]==0)
out={"schema":"joint-upper32-saved-metadata-consistency-v2","scope":"Published metadata agreement and comparison with the independent archive byte readback; not a rerun of any original model or original algebra audit","passed":all(x["passed"] for x in checks),"check_count":len(checks),"failed_count":sum(not x["passed"] for x in checks),"checks":checks,"scientific_model_calls":0,"new_solvers":0,"training_updates":0,"declared_totals":{"forwards":forwards,"vjps":vjps},"wall_seconds":time.monotonic()-start,"cpu_seconds":time.process_time()-cpu}
(root/"METADATA_CONSISTENCY_V2.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"passed":out["passed"],"checks":len(checks),"failed":[x for x in checks if not x["passed"]],"wall_seconds":out["wall_seconds"],"cpu_seconds":out["cpu_seconds"]}))
raise SystemExit(0 if out["passed"] else 1)
