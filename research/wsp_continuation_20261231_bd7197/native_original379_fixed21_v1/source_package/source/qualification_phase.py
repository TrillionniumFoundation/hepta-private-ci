"""One admitted 21-case normal SDK qualification; no target work on import."""
import json
from qualification_common import need,wire,sha,create,ROOT,StrictRecordedClient
from fixed21_cases import build_once,EXPECTED_COUNTS,check_observation

PLAN_SHA="d92fe08cdcab2284fd592caf28376d89138bb12b6f42f2299e30480cd61851a2"
def capture(session,descriptor):
    return session.client.result("hia_artifact",session.arguments(context=False,
      artifact_profile=session.profiles["artifact"],source={"kind":"path","path":descriptor["path"],
        "expected_sha256":descriptor["sha256"],"max_bytes":descriptor["bytes"]}))["artifact"]

def check_measurements(value,records):
    need(value["schema"]=="hepta.hia.agent.measurements.v1" and
         value["planned_workload_complete"] is True and value["outcome"]=="unchanged" and
         value["planned_cases"]==21 and len(value["observations"])==21,"COMPLETE_SAME_ARTIFACT_FIXED21")
    rows=[];full=0;input_checks=0;parity=0;status_checks=0;discard=0
    for role in ("baseline","candidate"):
        ref=value["reference_runs"][role];normal=value["native_runs"][role]["normal"]
        need(value["native_runs"][role]["traps"]==[],"NO_EXTRA_TRAP_NATIVE_CALLS")
        need(ref["status"]=="returned" and ref["termination_confirmed"] is True and
             ref["report"]["complete"] is True and ref["report"]["completed_cases"]==21 and
             len(ref["report"]["observations"])==21 and ref["report"]["native_code_executed"] is False,
             "TWENTY_ONE_ACTUAL_VM_CASES")
        need(normal["status"]=="returned" and normal["termination_confirmed"] is True and
             normal["report"]["complete"] is True and normal["report"]["measured_calls"]==21 and
             normal["report"]["warmup"]==0 and normal["report"]["repetitions"]==1 and
             normal["report"]["completed_cases"]==21 and len(normal["report"]["observations"])==21,
             "TWENTY_ONE_ACTUAL_NATIVE_CALLS")
        for index,record in enumerate(records):
            vr=ref["report"]["observations"][index];nr=normal["report"]["observations"][index]
            a=check_observation(vr,record);z=check_observation(nr,record)
            need(nr["mismatch"] is False,"NATIVE_PREPARED_EXPECTATION_MATCH")
            need(sorted(vr["buffers"],key=lambda r:r["argument"])==
                 sorted(nr["buffers"],key=lambda r:r["argument"]),"COMPLETE_VM_NATIVE_BUFFER_PARITY")
            status_checks+=2;full+=a["independent_full_output_hash_checks"]+z["independent_full_output_hash_checks"]
            input_checks+=a["immutable_input_hash_checks"]+z["immutable_input_hash_checks"]
            parity+=len(record["buffer_shape"]);discard+=2*int(record["unsupported_output_discard"])
            combined=value["observations"][index]
            need(combined[role+"_vm"]==vr and combined[role+"_native"]==nr,"MEASUREMENT_INDEX_JOIN")
            rows.append({"role":role,"case_index":index,"id":record["id"],"VM":a,"native":z,
                         "VM_native_full_buffer_hash_parity":True})
    need(status_checks==84 and full==60 and input_checks==72 and parity==78 and discard==24,
         "EXACT_FIXED21_INDEPENDENT_AND_PARITY_COUNTS")
    return {"VM_cases_confirmed":42,"native_calls_confirmed":42,"status_checks":status_checks,
       "full_independent_output_hash_comparisons":full,"input_hash_comparisons":input_checks,
       "VM_native_buffer_parity_comparisons":parity,"unsupported_output_observations_discarded":discard,
       "ten_complete_fields_two_format_three_helper_oracles":True,"rows":rows}

def run(b):
    b.construction_counts={}
    workload,records,expected_descriptor=build_once(
        b.bytes(ROOT/"inputs/CONSTRUCTIVE_CASE_PLAN.json"),PLAN_SHA,b.construction_counts,
        b.write_bytes,b.write_json,b.due,b.record)
    need(len(workload["cases"])==21,"FIXED_TWENTY_ONE_CASES")
    b.planned_cases=json.loads(wire(workload["cases"]))
    core=b.bytes(b.core_descriptor["path"])
    need(len(core)==b.core_descriptor["bytes"] and sha(core)==b.core_descriptor["sha256"],"ACTUAL_REVIEWED_CORE")
    core_path=b.prepare_artifact("GUARD379.core.json",core)
    workload_raw=wire(workload)
    need(len(workload_raw)<=6*1024**2,"FIXED_WORKLOAD_INSIDE_ORIGINAL_EIGHT_MIB_PROFILE")
    workload_path=b.prepare_artifact("GUARD379.WORKLOAD.json",workload_raw)
    from raw_runner_custody import RawRunnerCustody
    b.runner_custody=RawRunnerCustody(b,b.planned_cases,records,workload_path)
    b.make_service()
    from hia_agent_native_qualification import Session
    session=Session(StrictRecordedClient(b),prefix="original379-fixed21-bd719729-v1/one-qualification")
    cost={"schema":"hepta.hia.agent.cost-policy.v1","external_costs":{
      "model_tokens":None,"model_wall_ns":None,"discovery_wall_ns":None},
      "external_costs_complete":False,"expected_invocations":"42"}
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
         tc["VM_planned_cases_at_entry"]==tc["VM_cases_reported"]==42 and
         tc["native_planned_cases_at_entry"]==tc["native_calls_reported"]==42 and
         tc["service_constructor_attempts"]==tc["service_constructor_completed"]==1 and
         not b.unknown and not b.active_frames,"EXACT_ACTUAL_TARGET_COUNTS")
    need(b.access_audit["unbound_task_refusals"]==b.access_audit["source_fd_refusals"]==
         b.access_audit["artifact_fd_refusals"]==b.access_audit["frozen_write_refusals"]==0,"STRICT_BOUND_IO")
    return {"schema":"hepta.original379-fixed21.qualification-result.v1",
      "status":"completed_fixed_arithmetic_qualification",
      "expected_cases":expected_descriptor,"construction_counts":dict(b.construction_counts),
      "planned_counts":EXPECTED_COUNTS,"actual_target_counts":dict(tc),
      "actual_output_comparisons":checked,"measurement_artifact":measurement,
      "runner_return_custody":runner_custody,"full_VM_return_objects_preserved":True,
      "full_native_runner_return_objects_preserved":True,"raw_VM_child_stdout_bytes_preserved":True,
      "raw_native_child_stdout_and_stderr_preserved":True,
      "all_78_raw_native_backings_preserved":True,"raw_VM_memory_backing_bytes_claimed":False,
      "historical_v1_VM_outputs_reconstructed":False,
      "cost_ledger_artifact":costs,"comparison_artifact":compared,"ELF":elf_descriptor,
      "source_freeze":b.source_freeze,"generation_binding":b.generation_binding,
      "generated_core":b.core_descriptor,"run_config":b.config_descriptor,
      "root_admission":b.admission_descriptor,"actual_cgroup":b.cgroup,
      "installation":b.installation,"context":session.context,"candidate":candidate,
      "core_admission":verified,"build":built,"encoding_check":encoded,"evaluation":evaluated,
      "same_native_artifact_as_both_roles":True,"raw_native_output_bytes_preserved":True,
      "all_supported_expected_output_bytes_preserved":True,
      "all_measured_buffer_hashes_preserved":True,
      "unsupported_output_bytes_have_no_independent_arithmetic_oracle":True,
      "arithmetic_overflow_return_3_exercised":True,
      "complete_379_constraints_per_status0_field":379,
      "universal_native_refinement_proved_by_finite_cases":False,
      "actual_original354_rows_used":0,"new_optimization_candidates":0,"new_model_calls":0,
      "new_sampling":0,"gradient_calls":0,"adoption_calls":0,"lease_acquisitions":0,
      "parameter_owner_calls":0,"actual_task_covered":False,
      "production_adoption_admitted":False,
      "meaning":"FINITE_ORIGINAL379_ARITHMETIC_QUALIFICATION_NOT_REAL_FIELD_ACCEPTANCE"}
