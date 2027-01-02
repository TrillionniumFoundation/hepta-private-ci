"""One fresh real-field guard context, then original isolated owner transactions."""
import json
import sys
from qualification_common import need,wire,sha,create,ROOT,StrictRecordedClient
from real_fields import build_once,EXPECTED_COUNTS,check_observation
from parameter_clone import clone_saved_store

def capture(session,descriptor):
    return session.client.result("hia_artifact",session.arguments(context=False,
      artifact_profile=session.profiles["artifact"],source={"kind":"path","path":descriptor["path"],
        "expected_sha256":descriptor["sha256"],"max_bytes":descriptor["bytes"]}))["artifact"]

def check_measurements(value,records):
    need(value["schema"]=="hepta.hia.agent.measurements.v1" and
         value["planned_workload_complete"] is True and value["outcome"]=="unchanged" and
         value["planned_cases"]==3 and len(value["observations"])==3,"THREE_SAME_ARTIFACT_REAL_CASES")
    rows=[];full=0;input_checks=0;parity=0;status_checks=0
    for role in ("baseline","candidate"):
        ref=value["reference_runs"][role];normal=value["native_runs"][role]["normal"]
        need(value["native_runs"][role]["traps"]==[],"NO_EXTRA_TRAP_NATIVE_CALLS")
        need(ref["status"]=="returned" and ref["termination_confirmed"] is True and
             ref["report"]["complete"] is True and ref["report"]["completed_cases"]==3 and
             len(ref["report"]["observations"])==3 and ref["report"]["native_code_executed"] is False,
             "THREE_ACTUAL_VM_CASES_PER_ROLE")
        need(normal["status"]=="returned" and normal["termination_confirmed"] is True and
             normal["report"]["complete"] is True and normal["report"]["measured_calls"]==3 and
             normal["report"]["warmup"]==0 and normal["report"]["repetitions"]==1 and
             normal["report"]["completed_cases"]==3 and len(normal["report"]["observations"])==3,
             "THREE_ACTUAL_NATIVE_CALLS_PER_ROLE")
        for index,record in enumerate(records):
            vr=ref["report"]["observations"][index];nr=normal["report"]["observations"][index]
            a=check_observation(vr,record);z=check_observation(nr,record)
            need(nr["mismatch"] is False,"NATIVE_PREPARED_EXPECTATION_MATCH")
            need(sorted(vr["buffers"],key=lambda r:r["argument"])==
                 sorted(nr["buffers"],key=lambda r:r["argument"]),"FULL_VM_NATIVE_BUFFER_PARITY")
            status_checks+=2
            full+=a["independent_full_output_hash_checks"]+z["independent_full_output_hash_checks"]
            input_checks+=a["immutable_input_hash_checks"]+z["immutable_input_hash_checks"]
            parity+=len(record["buffer_shape"])
            combined=value["observations"][index]
            need(combined[role+"_vm"]==vr and combined[role+"_native"]==nr,"MEASUREMENT_INDEX_JOIN")
            rows.append({"role":role,"case_index":index,"id":record["id"],"VM":a,"native":z,
                         "VM_native_full_buffer_hash_parity":True})
    need(status_checks==full==input_checks==parity==12,"REAL_THREE_CASE_COMPARISON_COUNTS")
    return {"VM_cases_confirmed":6,"native_calls_confirmed":6,"status_checks":status_checks,
       "full_independent_output_hash_comparisons":full,"input_hash_comparisons":input_checks,
       "VM_native_buffer_parity_comparisons":parity,"rows":rows}

def run(b):
    b.construction_counts={}
    workload,records,expected_descriptor=build_once(b)
    need(len(workload["cases"])==3,"FIXED_THREE_REAL_CASES")
    b.planned_cases=json.loads(wire(workload["cases"]))
    core=b.bytes(b.core_descriptor["path"])
    need(len(core)==b.core_descriptor["bytes"] and sha(core)==b.core_descriptor["sha256"],"ACTUAL_REVIEWED_CORE")
    core_path=b.prepare_artifact("GUARD379.core.json",core)
    workload_raw=wire(workload)
    need(len(workload_raw)<=6*1024**2,"FIXED_WORKLOAD_INSIDE_ORIGINAL_EIGHT_MIB_PROFILE")
    workload_path=b.prepare_artifact("GUARD379.WORKLOAD.json",workload_raw)
    from raw_runner_custody import RawRunnerCustody
    b.runner_custody=RawRunnerCustody(b,b.planned_cases,records,workload_path)
    clone_saved_store(b)
    b.make_service()
    from hia_agent_native_qualification import Session
    session=Session(StrictRecordedClient(b),prefix="original379-real3-bd719729-v2/fresh-context")
    cost={"schema":"hepta.hia.agent.cost-policy.v1","external_costs":{
      "model_tokens":None,"model_wall_ns":None,"discovery_wall_ns":None},
      "external_costs_complete":False,"expected_invocations":"9"}
    cost_ref=session.artifact(cost)
    objective={"schema":"hepta.hia.agent.objective.v1","metric":"artifact_bytes",
       "required_claims":["core_admission","encoding_check"],"allow_unchanged":True,"min_improvement_ratio":0.0}
    workload_ref=capture(session,workload_path)
    objective_ref=session.artifact(objective)
    frozen=session.client.result("hia_context",session.arguments(context=False,
      compiler_profile=session.profiles["compiler"],target_profile=session.profiles["target"],
      baseline_program=None,workload=workload_ref,objective=objective_ref,budget={
        "max_candidates":1,"max_model_tokens":0,"max_total_wall_ms":240000,
        "max_native_wall_ms":10000,"max_memory_bytes":"536870912","cost_policy":cost_ref}))
    session.context=frozen["context"]
    core_ref=capture(session,core_path)
    candidate=session.client.result("hia_candidate",session.arguments(change={
      "kind":"import","format":"core-json","source":core_ref}))["candidate"]
    b.due(15)
    verified=session.verify(candidate)
    need(all(x["status"]=="proved" for x in verified["checks"]),"ACTUAL_CORE_ADMISSION")
    built=session.emit(candidate,receipts=[verified["verification_receipt"]])
    b.due(15)
    encoded=session.encoding(candidate,built)
    need(all(x["status"]=="proved" for x in encoded["checks"]),"ACTUAL_ENCODING_CHECK")
    b.due(15)
    receipts=[verified["verification_receipt"],encoded["verification_receipt"]]
    evaluated=session.evaluate(built,built,receipts=receipts)
    need(evaluated["report_complete"] is True and evaluated["planned_workload_complete"] is True and
         evaluated["termination_confirmed"] is True and evaluated["outcome"]=="unchanged",
         "REAL_STANDARD_EVALUATION_COMPLETE")

    measurement_raw=session.read(evaluated["measurements"])
    cost_raw=session.read(evaluated["full_cost_ledger"])
    measurement=create(b.out/"MEASUREMENTS.private.json",measurement_raw)
    costs=create(b.out/"SDK_COST_LEDGER.private.json",cost_raw)
    measurement_value=json.loads(measurement_raw)
    runner_custody=b.runner_custody.join_measurements(measurement_value)
    checked=check_measurements(measurement_value,records)
    compared=b.write_json("SAVED_OUTPUT_COMPARISONS.json",checked)
    elf=session.read(built["native_artifact"])
    elf_descriptor=create(b.out/"guard379.actual.so",elf)
    need(elf_descriptor["sha256"]==built["native_artifact"]["sha256"],"ACTUAL_ELF_BYTE_CUSTODY")
    tc=b.target_counts
    need(tc["compile_entries"]==tc["compile_returned_tuples"]==2 and
         tc["reference_runner_entries"]==tc["reference_runner_terminal_returns"]==2 and
         tc["native_runner_entries"]==tc["native_runner_terminal_returns"]==2 and
         tc["VM_planned_cases_at_entry"]==tc["VM_cases_reported"]==6 and
         tc["native_planned_cases_at_entry"]==tc["native_calls_reported"]==6 and
         tc["service_constructor_attempts"]==tc["service_constructor_completed"]==1 and
         not b.unknown and not b.active_frames,"EXACT_ACTUAL_TARGET_COUNTS")
    # Fresh public adoption passes the normal context wall gate; no old-context
    # private-method call or former qualification lease is reused.
    sys.setprofile(None)
    b.due(90)
    before=b.service.inspect_slot(b.guard_slot)
    need(before["active_artifact"] is None and before["current"]=={"generation":"0","epoch":"0"} and
         before["in_flight_leases"]==0,"NEW_PRIVATE_GUARD_SLOT")
    b.write_json("GUARD_SLOT_BEFORE.private.json",before)
    adopted=session.client.result("hia_adopt",session.arguments(
        target_slot=b.guard_slot,expected_current=before["current"],
        candidate_artifact=built["native_artifact"],
        evaluation_receipt=evaluated["evaluation_receipt"],verification_receipts=receipts))
    need(adopted["target_slot"]==b.guard_slot and
         adopted["active_artifact"]==built["native_artifact"] and
         adopted["current"]=={"generation":"1","epoch":"1"},"NORMAL_FRESH_CONTEXT_GUARD_ADOPTION")
    b.write_json("ISOLATED_GUARD_ADOPTION.private.json",adopted)
    from real_owner_controller import acquire,run_transactions
    acquire(b,b.service,b.guard_slot,"guard")
    need(b.guard_lease["artifact"]==built["native_artifact"] and
         b.guard_lease["generation"]=="1","EXACT_NEW_GUARD_LEASE")
    owner_result=run_transactions(b)
    need(b.adopt_counts=={"attempts":1,"completed":1},"ONE_PRIVATE_GUARD_CODE_ADOPTION")
    need(b.access_audit["unbound_task_refusals"]==b.access_audit["source_fd_refusals"]==
         b.access_audit["artifact_fd_refusals"]==b.access_audit["frozen_write_refusals"]==0,"STRICT_BOUND_IO")
    return {"schema":"hepta.original379-real3.qualification-result.v1",
      "status":"completed_real3_arithmetic_and_isolated_owner_restoration",
      "expected_cases":expected_descriptor,"construction_counts":dict(b.construction_counts),
      "planned_counts":EXPECTED_COUNTS,"actual_target_counts":dict(tc),
      "actual_output_comparisons":checked,"measurement_artifact":measurement,
      "runner_return_custody":runner_custody,"owner_transactions":owner_result,
      "actual_native_calls_total":24,"qualification_native_calls":6,
      "staged_guard_native_calls":3,"parameter_native_primitives":15,
      "actual_VM_cases_total":6,"actual_guard_compiles":2,
      "private_guard_code_adoption_calls":1,"production_code_adoptions":0,
      "production_parameter_adoptions":0,"positive_quality_acceptance_calls":0,
      "lease_counts":dict(b.lease_counts),"parameter_counts":dict(b.parameter_counts),
      "qualification_raw_backings":12,"owner_raw_backings":18,
      "full_qualification_runner_returns":4,"full_owner_runner_returns":18,
      "all_30_raw_native_backings_preserved":True,"all_44_raw_streams_preserved":True,
      "raw_VM_memory_backing_bytes_claimed":False,
      "cost_ledger_artifact":costs,"comparison_artifact":compared,"ELF":elf_descriptor,
      "source_freeze":b.source_freeze,"generation_binding":b.generation_binding,
      "generated_core":b.core_descriptor,"run_config":b.config_descriptor,
      "root_admission":b.admission_descriptor,"actual_cgroup":b.cgroup,
      "installation":b.installation,"context":session.context,"candidate":candidate,
      "core_admission":verified,"build":built,"encoding_check":encoded,"evaluation":evaluated,
      "same_native_artifact_as_both_qualification_roles":True,
      "actual_original354_unique_rows_used":354,"original379_per_real_field":379,
      "new_optimization_candidates":0,"new_model_calls":0,"new_sampling":0,"gradient_calls":0,
      "original_F32_payload_bits_interpreted_exactly":True,"original_F64_feature_bits_interpreted_exactly":True,
      "full_backend_inference_F32_roundoff_proved":False,"actual_C_score_calls":0,
      "parameter_owner_transactions":3,"all_restored_to_original_current":True,
      "fixed_field_original379_feasibility":{r["field"]:r["guard_math_pass"]
          for r in owner_result["transactions"]},
      "all_fixed_fields_original379_feasible":all(r["guard_math_pass"]
          for r in owner_result["transactions"]),
      "original_store_used_only_as_immutable_archived_clone_seed":True,
      "production_adoption_admitted":False,
      "meaning":"REAL_FIXED_FIELDS_EXACT_GUARD_AND_ISOLATED_NATIVE_OWNER_REJECTION_ROLLBACK"}
