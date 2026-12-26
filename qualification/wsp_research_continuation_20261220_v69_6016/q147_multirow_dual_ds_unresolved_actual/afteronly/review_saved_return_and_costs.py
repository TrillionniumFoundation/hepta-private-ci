"""AFTER-ONLY: saved JSON/byte identities and integer counters; no LP or coefficient decoding."""
from pathlib import Path
from decimal import Decimal
import hashlib,json,os
R=Path("/home/agent/wsp601614-q147-multirow-farkas-execution-20261221-v1")
S=R/"work/scientific"
C=Path("/home/agent/wsp601614-q147-multirow-closeout-20261221-v1")
def load(n):return json.loads((S/n).read_bytes())
def pin(p):
 b=p.read_bytes();return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def need(v,m):
 if not v:raise ValueError(m)
res=load("RESULT.json");cost=load("COST_AND_COUNTS.json")
returned=load("DUAL_SOLVER_RETURN_ORIGINAL.json");selection=load("SOLE_DUAL_SUPPORT_SELECTION.json")
problem=load("DUAL_ACTUAL_PROBLEM.json");bound=load("BOUND_DUAL_INPUTS.json")
index=load("OUTPUT_INDEX.json");process=json.loads((R/"PROCESS_RECEIPT.json").read_bytes())
need(res["counts"]==cost["counts"],"same all actual counters")
count=res["counts"];fields=returned["fields"]
need(fields["status"]==1 and fields["success"] is False and fields["nit"]==1000
 and fields["crossover_nit"]==0 and fields["x"] is None and fields["fun"] is None,
 "actual sole iteration-limited return")
for n in ["eqlin","ineqlin","lower","upper"]:
 need(fields[n]["marginals"] is None and fields[n]["residual"] is None,"no actual dual or residual vector")
need(res["scientific_completed"] is True and not res["errors"] and not res["denied_events"]
 and process["overall_passed"] and process["collection_complete"],"completed unresolved experiment")
need(selection==res["report"]["selection"] and not selection["eligible_for_one_exact_refinement"]
 and not selection["complete_F64_vector"] and not selection["selected_original_row_indices"],
 "no support selected or refined")
need(problem["method"]=="highs-ds" and problem["coefficient_matrix_shape"]==[148,18545]
 and len(problem["equality_rows"])==148,"saved exact numerical problem shape")
names=[]
arrays=problem["equality_rows"]+[problem["objective_array"],problem["rhs_array"]]
sizes=[]
for ordinal,a in enumerate(arrays):
 expected=18545 if ordinal<149 else 148
 need(a["shape"]==[expected] and a["dtype"]=="<f8" and a["bytes"]==8*expected,"plain saved array schema")
 need(sum(x["bytes"] for x in a["parts"])==a["bytes"],"parts cover array")
 for part in a["parts"]:
  need(part["complete"] and part["fsync_completed"],"array part durable")
  need(pin(S/part["name"])=={k:part[k] for k in ("bytes","sha256")},"saved part whole bytes")
  names.append(part["name"])
 sizes.append(a["bytes"])
need(len(names)==len(set(names))==150,"all 148 eq + objective + rhs")
need(sum(sizes)==count["retained_numeric_array_bytes"]==22106824,"all saved numerical input bytes")
need(count["dual_solver_calls_started"]==count["dual_solver_calls_returned"]==1,"exact one observed LP")
need(count["raw_source_row_reads"]==18545
 and count["dual_saved_coefficient_words_copied"]==18251*147
 and count["dual_box_unit_coefficients_assigned"]==294
 and count["dual_normalization_coefficients_assigned"]==18545,"full row assembly counters")
need(count["runtime_whole_file_checks"]==2*4141
 and count["runtime_whole_file_bytes"]==2*276764065,"both original runtime hash gates")
events=[json.loads(x) for x in (S/"PHASE_EVENTS.jsonl").read_text().splitlines()]
entered=[x["stage"] for x in events if x.get("phase")=="ENTER"]
finished=[x["stage"] for x in events if x.get("phase")=="RETURN"]
expected=["runtime_before_inputs","bind_original_rows_and_identity","dual_input_assembly",
          "sole_dual_solver","sole_return_retention"]
need(entered==finished==expected,"exact phase prefix and no refinement phase")
need([x["stage"] for x in cost["completed_and_partial_stages"]]==expected
 and all(x["completed"] and not x["phase_CPU_cap_exceeded"] for x in cost["completed_and_partial_stages"])
 and not cost["phase_overruns"],"completed stage cost prefix")
unexecuted=["one_exact_support_refinement","independent_original_byte_verification"]
for n in ["new_Actor_calls","new_B_dot_calls","new_DP_calls","new_H_calls","new_RN32_calls",
          "new_candidates","new_forward_calls","new_native_calls","new_reserve_products",
          "new_training_calls","old_opposed_row_scans","old_primal_solver_reruns"]:
 need(count[n]==0,"no repeated or unrelated science "+n)
need(not (S/"SOLE_RETURNED_LAMBDA_18545.f64le").exists(),"absent lambda is not zero lambda")
work_bytes=sum(x["bytes"] for x in process["retained_outputs"])
need(work_bytes==process["raw_output_bytes"],"whole retained output byte accounting")
child=Decimal(str(process["child_wait4"]["ru_utime"]))+Decimal(str(process["child_wait4"]["ru_stime"]))
parent=Decimal(process["parent_cpu_increment_ns_after_archive"])/Decimal(10**9)
stage_sum=sum(x["CPU_ns"] for x in cost["completed_and_partial_stages"])
review={
 "schema":"Q147-multirow-sole-return-afteronly-v1","status":"COMPLETE_DIAGNOSTIC_UNRESOLVED",
 "all_original_byte_review":pin(C/"COMPLETE_BYTE_REVIEW.json"),
 "original_result":pin(S/"RESULT.json"),"original_solver_return":pin(S/"DUAL_SOLVER_RETURN_ORIGINAL.json"),
 "original_process":pin(R/"PROCESS_RECEIPT.json"),
 "retained_numerical_problem":{"matrix_shape":[148,18545],"arrays":150,"bytes":sum(sizes),
   "raw_coefficients_redecoded_or_reassembled_during_afteronly":False},
 "solver_fields":fields,"warnings":returned["warnings"],"observed_calls":1,
 "no_complete_returned_lambda":True,"no_exact_support_or_adjoint_was_executed":True,
 "zero_support_classification_counters_mean_no_vector_was_available":True,
 "stages_not_entered":unexecuted,"strict_original_or_reserve_obstruction_obtained":False,
 "no_feasibility_or_infeasibility_inference_from_limit":True,
 "count_checks":count,"stage_costs_original":cost["completed_and_partial_stages"],
 "worker_CPU_ns":cost["worker_CPU_ns"],"worker_wall_ns":cost["worker_wall_ns"],
 "completed_stage_CPU_sum_ns":stage_sum,
 "worker_CPU_outside_named_stages_ns":cost["worker_CPU_ns"]-stage_sum,
 "child_wait4_original":process["child_wait4"],
 "child_wait4_CPU_seconds":str(child),"parent_after_archive_CPU_seconds":str(parent),
 "observed_child_plus_parent_CPU_seconds":str(child+parent),
 "parent_before_archive_rusage_snapshot_preserved":process["parent_final_rusage"],
 "parent_initial_rusage":process["parent_initial_rusage"],
 "parent_wall_ns_after_archive":process["parent_wall_ns_after_archive"],
 "cost_scope":"named worker stages, whole worker, wait4 child and parent have different boundaries; no added clocks",
 "work_files":len(process["retained_outputs"]),"work_bytes":work_bytes,
 "scientific_files":len(index["files"])+3,
 "controls_passed":{"runtime_before_after":res["runtime_qualified"],"zero_errors_denials":True,
     "full_scientific_manifest":process["full_scientific_manifest_verified"],
     "ending_source_readback":process["ending_source_readback_passed"],
     "collection_complete":process["collection_complete"],"timeout":process["timeout"],
     "unknown_launch_outcome":process["unknown_launch_outcome"]},
 "afteronly_operations":"existing JSON schemas/counters and full saved bytes; no target import/LP/Fraction elimination/model/DP",
 "afteronly_scientific_reexecution":0
}
b=(json.dumps(review,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
p=C/"SAVED_RETURN_COUNTS_AND_COST_REVIEW.json"
with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
print(json.dumps({"path":str(p),**pin(p),"child_CPU":str(child),"parent_CPU":str(parent),
 "total_observed_CPU":str(child+parent),"scientific_files":len(index["files"])+3,
 "work_files":len(process["retained_outputs"]),"raw_work_bytes":work_bytes},sort_keys=True))

