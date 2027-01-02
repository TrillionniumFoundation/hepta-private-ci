"""Exactly one standard SDK code qualification for the original 16 NDU requests."""
import json
from ndu_common import need,wire,sha,create,ROOT,CORE_SHA,StrictRecordedClient
from fixed_finite_cases import build_finite_workload, EXPECTED_COUNTS
from independent_reference import check_saved_observation

def capture(session,descriptor):
    return session.client.result("hia_artifact",session.arguments(context=False,
      artifact_profile=session.profiles["artifact"],source={"kind":"path","path":descriptor["path"],
        "expected_sha256":descriptor["sha256"],"max_bytes":descriptor["bytes"]}))["artifact"]

def check_measurements(value,workload):
    need(value["schema"]=="hepta.hia.agent.measurements.v1" and
         value["planned_workload_complete"] is True and value["outcome"]=="unchanged" and
         value["planned_cases"]==9 and len(value["observations"])==9,
         "COMPLETE_SAME_ARTIFACT_WORKLOAD")
    rows=[]
    for role in ("baseline","candidate"):
        ref=value["reference_runs"][role]
        normal=value["native_runs"][role]["normal"]
        need(value["native_runs"][role]["traps"]==[],"NO_EXTRA_TRAP_NATIVE_CALLS")
        need(ref["status"]=="returned" and ref["termination_confirmed"] is True and
             ref["report"]["complete"] is True and ref["report"]["completed_cases"]==9 and
             len(ref["report"]["observations"])==9 and
             ref["report"]["native_code_executed"] is False,"NINE_ACTUAL_VM_CASES")
        need(normal["status"]=="returned" and normal["termination_confirmed"] is True and
             normal["report"]["complete"] is True and normal["report"]["measured_calls"]==9 and
             normal["report"]["warmup"]==0 and normal["report"]["repetitions"]==1 and
             normal["report"]["completed_cases"]==9 and len(normal["report"]["observations"])==9,
             "NINE_ACTUAL_NATIVE_CALLS")
        for i,case in enumerate(workload["cases"]):
            vr=ref["report"]["observations"][i];nr=normal["report"]["observations"][i]
            a=check_saved_observation(vr,case["expected"])
            z=check_saved_observation(nr,case["expected"])
            need(nr["mismatch"] is False,"NATIVE_DECLARED_EXPECTATION_MATCH")
            combined=value["observations"][i]
            need(combined[role+"_vm"]==vr and combined[role+"_native"]==nr,
                 "MEASUREMENT_INDEX_JOIN")
            rows.append({"role":role,"case_index":i,"VM":a,"native":z})
    return {"VM_cases_confirmed":18,"native_calls_confirmed":18,
            "full_input_output_hash_comparisons":36,"buffer_identities_compared":72,
            "raw_native_output_bytes_preserved":False,"rows":rows}

def run(b):
    b.construction_counts={}
    materialized=build_finite_workload(
      b.bytes(ROOT/"inputs/ORIGINAL_16_CASES.json"),b.construction_counts)
    expected_descriptor=b.write_json("EXPECTED_CASES.json",materialized)
    workload=materialized["workload"]
    need(len(workload["cases"])==9,"ORIGINAL_FIXED_NINE_CORE_CASES")
    core=b.bytes(ROOT/"source/ndu_conditional_bound.core.json")
    need(len(core)==292299 and sha(core)==CORE_SHA,"FROZEN_CORE_BYTES")
    core_path=b.prepare_artifact("NDU.core.json",core)
    workload_path=b.prepare_artifact("NDU.WORKLOAD.json",wire(workload))
    b.make_service()
    from hia_agent_native_qualification import Session
    session=Session(StrictRecordedClient(b),prefix="ndu-u512-bd719729-v1/one-qualification")
    cost={"schema":"hepta.hia.agent.cost-policy.v1","external_costs":{
      "model_tokens":None,"model_wall_ns":None,"discovery_wall_ns":None},
      "external_costs_complete":False,"expected_invocations":"18"}
    cost_ref=session.artifact(cost)
    objective={"schema":"hepta.hia.agent.objective.v1","metric":"artifact_bytes",
       "required_claims":["core_admission","encoding_check"],
       "allow_unchanged":True,"min_improvement_ratio":0.0}
    workload_ref=capture(session,workload_path)
    objective_ref=session.artifact(objective)
    frozen=session.client.result("hia_context",session.arguments(context=False,
      compiler_profile=session.profiles["compiler"],target_profile=session.profiles["target"],
      baseline_program=None,workload=workload_ref,objective=objective_ref,budget={
        "max_candidates":1,"max_model_tokens":0,"max_total_wall_ms":120000,
        "max_native_wall_ms":10000,"max_memory_bytes":"536870912","cost_policy":cost_ref}))
    session.context=frozen["context"]
    core_ref=capture(session,core_path)
    candidate=session.client.result("hia_candidate",session.arguments(change={
      "kind":"import","format":"core-json","source":core_ref}))["candidate"]
    b.due(15)
    verified=session.verify(candidate)
    need(all(x["status"]=="proved" for x in verified["checks"]),"ORIGINAL_CORE_ADMISSION")
    built=session.emit(candidate,receipts=[verified["verification_receipt"]])
    b.due(15)
    encoded=session.encoding(candidate,built)
    need(all(x["status"]=="proved" for x in encoded["checks"]),"ORIGINAL_ENCODING_CHECK")
    b.due(15)
    receipts=[verified["verification_receipt"],encoded["verification_receipt"]]
    evaluated=session.evaluate(built,built,receipts=receipts)
    need(evaluated["report_complete"] is True and evaluated["planned_workload_complete"] is True
         and evaluated["termination_confirmed"] is True and evaluated["outcome"]=="unchanged",
         "REAL_STANDARD_EVALUATION_COMPLETE")
    # Session.read validates each issued artifact's complete byte hash.
    measurement_raw=session.read(evaluated["measurements"])
    cost_raw=session.read(evaluated["full_cost_ledger"])
    measurement=create(b.out/"MEASUREMENTS.private.json",measurement_raw)
    costs=create(b.out/"SDK_COST_LEDGER.private.json",cost_raw)
    checked=check_measurements(json.loads(measurement_raw),workload)
    compared=b.write_json("SAVED_OUTPUT_COMPARISONS.json",checked)
    # Preserve the actual emitted ELF bytes through the ordinary artifact reader.
    elf=session.read(built["native_artifact"])
    elf_descriptor=create(b.out/"ndu_conditional_bound.actual.so",elf)
    need(elf_descriptor["sha256"]==built["native_artifact"]["sha256"],"ACTUAL_ELF_BYTE_CUSTODY")
    tc=b.target_counts
    need(tc["compile_entries"]==tc["compile_returned_tuples"]==2 and
         tc["reference_runner_entries"]==tc["reference_runner_terminal_returns"]==2 and
         tc["native_runner_entries"]==tc["native_runner_terminal_returns"]==2 and
         tc["VM_planned_cases_at_entry"]==tc["VM_cases_reported"]==18 and
         tc["native_planned_cases_at_entry"]==tc["native_calls_reported"]==18 and
         tc["service_constructor_attempts"]==tc["service_constructor_completed"]==1 and
         not b.unknown and not b.active_frames,"EXACT_ACTUAL_TARGET_COUNTS")
    need(b.access_audit["unbound_task_refusals"]==b.access_audit["source_fd_refusals"]==
         b.access_audit["artifact_fd_refusals"]==b.access_audit["frozen_write_refusals"]==0,
         "STRICT_BOUND_IO")
    # No adoption, lease, parameter writes, model or policy evaluation exists here.
    result={"schema":"hepta.ndu-u512.qualification-result.v1",
      "status":"completed_fixed_arithmetic_qualification",
      "expected_cases":expected_descriptor,"construction_counts":dict(b.construction_counts),
      "planned_counts":EXPECTED_COUNTS,"actual_target_counts":dict(tc),
      "actual_output_comparisons":checked,"measurement_artifact":measurement,
      "cost_ledger_artifact":costs,"comparison_artifact":compared,"ELF":elf_descriptor,
      "source_freeze":b.source_freeze,"run_config":b.config_descriptor,
      "root_admission":b.admission_descriptor,"actual_cgroup":b.cgroup,
      "installation":b.installation,"context":session.context,"candidate":candidate,
      "core_admission":verified,"build":built,"encoding_check":encoded,"evaluation":evaluated,
      "same_native_artifact_as_both_roles":True,"raw_native_output_bytes_preserved":False,
      "all_expected_output_bytes_preserved":True,"all_measured_buffer_hashes_preserved":True,
      "universal_native_refinement_proved_by_finite_cases":False,
      "new_optimization_candidates":0,"new_model_calls":0,"new_sampling":0,"gradient_calls":0,
      "adoption_calls":0,"lease_acquisitions":0,"parameter_owner_calls":0,
      "actual_task_epsilon_or_eta_established":False,"production_adoption_admitted":False,
      "actual_task_covered":False,"meaning":"ARITHMETIC_FACT_ONLY_NOT_POLICY_ACCEPTANCE"}
    return result
