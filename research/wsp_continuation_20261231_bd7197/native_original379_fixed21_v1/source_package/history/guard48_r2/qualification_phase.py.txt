"""One separately admitted 48-case normal-SDK qualification, never run on import."""
import json
from guard_common import need,wire,sha,create,ROOT,StrictRecordedClient
from fixed_finite_cases import build_finite_workload,EXPECTED_COUNTS
from independent_reference import check_observation

def capture(session,descriptor):
    return session.client.result("hia_artifact",session.arguments(context=False,
      artifact_profile=session.profiles["artifact"],source={"kind":"path","path":descriptor["path"],
        "expected_sha256":descriptor["sha256"],"max_bytes":descriptor["bytes"]}))["artifact"]

def check_measurements(value,materialized):
    workload=materialized["workload"];records=materialized["case_records"]
    need(value["schema"]=="hepta.hia.agent.measurements.v1" and
         value["planned_workload_complete"] is True and value["outcome"]=="unchanged" and
         value["planned_cases"]==48 and len(value["observations"])==48,
         "COMPLETE_SAME_ARTIFACT_WORKLOAD")
    rows=[];full=0;input_checks=0;parity=0
    for role in ("baseline","candidate"):
        ref=value["reference_runs"][role]
        normal=value["native_runs"][role]["normal"]
        need(value["native_runs"][role]["traps"]==[],"NO_EXTRA_TRAP_NATIVE_CALLS")
        need(ref["status"]=="returned" and ref["termination_confirmed"] is True and
             ref["report"]["complete"] is True and ref["report"]["completed_cases"]==48 and
             len(ref["report"]["observations"])==48 and
             ref["report"]["native_code_executed"] is False,"FORTY_EIGHT_ACTUAL_VM_CASES")
        need(normal["status"]=="returned" and normal["termination_confirmed"] is True and
             normal["report"]["complete"] is True and normal["report"]["measured_calls"]==48 and
             normal["report"]["warmup"]==0 and normal["report"]["repetitions"]==1 and
             normal["report"]["completed_cases"]==48 and len(normal["report"]["observations"])==48,
             "FORTY_EIGHT_ACTUAL_NATIVE_CALLS")
        for i,record in enumerate(records):
            vr=ref["report"]["observations"][i];nr=normal["report"]["observations"][i]
            a=check_observation(vr,record);z=check_observation(nr,record)
            need(nr["mismatch"] is False,"NATIVE_DECLARED_EXPECTATION_MATCH")
            need(sorted(vr["buffers"],key=lambda r:r["argument"])==
                 sorted(nr["buffers"],key=lambda r:r["argument"]),"FULL_VM_NATIVE_BUFFER_PARITY")
            full+=int(a["full_independent_output_hash_checked"])+int(z["full_independent_output_hash_checked"])
            input_checks+=2;parity+=2
            combined=value["observations"][i]
            need(combined[role+"_vm"]==vr and combined[role+"_native"]==nr,"MEASUREMENT_INDEX_JOIN")
            rows.append({"role":role,"case_index":i,"id":record["id"],"VM":a,"native":z,
                         "VM_native_buffer_hash_parity":True})
    need(full==128 and input_checks==192 and parity==192,"EXACT_INDEPENDENT_AND_PARITY_COUNTS")
    return {"VM_cases_confirmed":96,"native_calls_confirmed":96,
       "full_independent_output_hash_comparisons":full,"input_hash_comparisons":input_checks,
       "VM_native_two_buffer_parity_comparisons":parity,
       "unsupported_output_observations_discarded":64,
       "raw_native_output_bytes_preserved":False,"rows":rows}

def run(b):
    b.construction_counts={}
    materialized=build_finite_workload(b.bytes(ROOT/"inputs/FIXED_CASES.json"),b.construction_counts)
    expected_descriptor=b.write_json("EXPECTED_CASES.json",materialized)
    workload=materialized["workload"]
    need(len(workload["cases"])==48,"FIXED_FORTY_EIGHT_CASES")
    b.planned_cases=json.loads(wire(workload["cases"]))
    from runner_custody import RunnerCustody
    b.runner_custody=RunnerCustody(b,b.planned_cases)
    core=b.bytes(b.core_descriptor["path"])
    need(len(core)==b.core_descriptor["bytes"] and sha(core)==b.core_descriptor["sha256"],"ACTUAL_REVIEWED_CORE")
    core_path=b.prepare_artifact("GUARD48.core.json",core)
    workload_raw=wire(workload);need(len(workload_raw)<=524288,"NORMAL_PATH_WORKLOAD_BYTE_CAP")
    workload_path=b.prepare_artifact("GUARD48.WORKLOAD.json",workload_raw)
    b.make_service()
    from hia_agent_native_qualification import Session
    session=Session(StrictRecordedClient(b),prefix="guard48-finite-bd719729-v2/one-qualification")
    cost={"schema":"hepta.hia.agent.cost-policy.v1","external_costs":{
      "model_tokens":None,"model_wall_ns":None,"discovery_wall_ns":None},
      "external_costs_complete":False,"expected_invocations":"96"}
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
    checked=check_measurements(measurement_value,materialized)
    compared=b.write_json("SAVED_OUTPUT_COMPARISONS.json",checked)
    elf=session.read(built["native_artifact"])
    elf_descriptor=create(b.out/"guard48.actual.so",elf)
    need(elf_descriptor["sha256"]==built["native_artifact"]["sha256"],"ACTUAL_ELF_BYTE_CUSTODY")
    tc=b.target_counts
    need(tc["compile_entries"]==tc["compile_returned_tuples"]==2 and
         tc["reference_runner_entries"]==tc["reference_runner_terminal_returns"]==2 and
         tc["native_runner_entries"]==tc["native_runner_terminal_returns"]==2 and
         tc["VM_planned_cases_at_entry"]==tc["VM_cases_reported"]==96 and
         tc["native_planned_cases_at_entry"]==tc["native_calls_reported"]==96 and
         tc["service_constructor_attempts"]==tc["service_constructor_completed"]==1 and
         not b.unknown and not b.active_frames,"EXACT_ACTUAL_TARGET_COUNTS")
    need(b.access_audit["unbound_task_refusals"]==b.access_audit["source_fd_refusals"]==
         b.access_audit["artifact_fd_refusals"]==b.access_audit["frozen_write_refusals"]==0,"STRICT_BOUND_IO")
    return {"schema":"hepta.guard48-finite.qualification-result.v1",
      "status":"completed_fixed_arithmetic_qualification",
      "expected_cases":expected_descriptor,"construction_counts":dict(b.construction_counts),
      "planned_counts":EXPECTED_COUNTS,"actual_target_counts":dict(tc),
      "actual_output_comparisons":checked,"measurement_artifact":measurement,
      "runner_return_custody":runner_custody,"full_VM_return_objects_preserved":True,
      "full_native_runner_return_objects_preserved":True,"raw_VM_child_stdout_bytes_preserved":False,
      "historical_v1_VM_outputs_reconstructed":False,
      "cost_ledger_artifact":costs,"comparison_artifact":compared,"ELF":elf_descriptor,
      "source_freeze":b.source_freeze,"generation_binding":b.generation_binding,
      "generated_core":b.core_descriptor,"run_config":b.config_descriptor,
      "root_admission":b.admission_descriptor,"actual_cgroup":b.cgroup,
      "installation":b.installation,"context":session.context,"candidate":candidate,
      "core_admission":verified,"build":built,"encoding_check":encoded,"evaluation":evaluated,
      "same_native_artifact_as_both_roles":True,"raw_native_output_bytes_preserved":False,
      "all_supported_expected_output_bytes_preserved":True,
      "all_measured_buffer_hashes_preserved":True,
      "unsupported_output_bytes_have_no_independent_arithmetic_oracle":True,
      "arithmetic_overflow_return_3_exercised":False,
      "universal_native_refinement_proved_by_finite_cases":False,
      "real_708_rows_used":0,"new_optimization_candidates":0,"new_model_calls":0,
      "new_sampling":0,"gradient_calls":0,"adoption_calls":0,"lease_acquisitions":0,
      "parameter_owner_calls":0,"actual_task_covered":False,
      "production_adoption_admitted":False,
      "meaning":"FINITE_GUARD_ARITHMETIC_QUALIFICATION_NOT_REAL_FIELD_ACCEPTANCE"}
