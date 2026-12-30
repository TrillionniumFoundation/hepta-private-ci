import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import sys

p=json.load(sys.stdin)
A=Path(p["root"])
out=Path(p["out"])
originals={}
data={}
checks=[]
def identity(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular evidence file required")
    b=path.read_bytes()
    if len(b)>2*1024*1024:
        raise ValueError("bounded evidence input")
    return b,dict(path=str(path),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read_pin(pin):
    b,got=identity(pin["path"])
    if got["bytes"]!=pin["bytes"] or got["sha256"]!=pin["sha256"]:
        raise ValueError("evidence identity mismatch: "+pin["path"])
    originals[pin["path"]]=got
    return b
for pin in p["pins"]:
    b=read_pin(pin)
    if pin["path"].endswith(".json"):
        data[pin["path"]]=json.loads(b)
def get(relative):
    return data[str(A/relative)]
def check(name,passed,observed=None):
    row=dict(name=name,passed=bool(passed))
    if observed is not None:row["observed"]=observed
    checks.append(row)
P=get("public_readout_v2/ACTUAL_SUMMARY_V2.json")
T=get("public_readout_v2/CASE_OBSERVATIONS_V1.json")
K=get("public_readout_v2/COST_ACCOUNTING_PUBLIC_V1.json")
S=get("public_readout_v2/BOUNDED_PROOF_SCOPES_V1.json")
R=get("public_readout_v2/READOUT_RECEIPT_V1.json")
M=get("retained_artifacts_v1/MEASUREMENTS.json")
E=get("retained_artifacts_v1/EVALUATION_RECEIPT.json")
B=get("retained_artifacts_v1/BUILD_RECEIPT.json")
V=get("retained_artifacts_v1/NATIVE_VERIFICATION.json")
C=get("retained_artifacts_v1/CONTEXT_MANIFEST.json")
G=get("retained_artifacts_v1/ACTUAL_CANONICAL_CORE.json")
RT=get("retained_artifacts_v1/RETENTION_RECEIPT.json")
stage=get("STAGE_SUMMARY_V2.json")
history=get("readout_history_v1/FAILURE_AND_CORRECTION_V1.json")
source=Path(P["authored_core"]["path"]).parent
W=data[str(source/"WORKLOAD_V1.json")]
O=data[str(source/"OBJECTIVE_V1.json")]
CP=data[str(source/"COST_POLICY_V1.json")]
plan=data[str(source/"QUALIFICATION_PLAN_V1.json")]
F=data[str(source/"SOURCE_FREEZE_V1.json")]
auth=data[P["authored_core"]["path"]]
old=data[P["old_300s_error_retained"]["path"]]
check("canonical_authored_structural_identity",G==auth)
check("single_scalar_side_effect_free_entry",
 len(G["functions"])==1 and G["functions"][0]["name"]=="admit_generation"
 and G["functions"][0]["effects"]==[]
 and [a["type"] for a in G["functions"][0]["params"]]==["u64"]*6
 and G["functions"][0]["returns"]==["u64"])
check("fixed_original_workload_identity",
 originals[str(source/"WORKLOAD_V1.json")]["sha256"]==C["workload"]["sha256"]==M["workload"]["sha256"])
check("fixed_objective_identity",
 originals[str(source/"OBJECTIVE_V1.json")]["sha256"]==C["objective"]["sha256"]==M["objective"]["sha256"])
check("fixed_cost_policy_identity",
 originals[str(source/"COST_POLICY_V1.json")]["sha256"]==C["budget"]["cost_policy"]["sha256"])
for row in F["files"]:
    path=str(source/row["path"])
    if path in originals:
        check("frozen_original:"+row["path"],
            originals[path]["bytes"]==row["bytes"] and originals[path]["sha256"]==row["sha256"])
for key,pin in P["official_original_artifacts"].items():
    check("official_retained_pin:"+key,originals.get(pin["path"])==pin)
for row in RT["files"]:
    check("official_retention_receipt:"+row["name"],
        originals[row["path"]]["bytes"]==row["bytes"]
        and originals[row["path"]]["sha256"]==row["sha256"]==row["reference"]["sha256"])
check("five_official_artifacts",len(P["official_original_artifacts"])==len(RT["files"])==5)
check("six_readout_originals_include_canonical_core",R["original_artifact_count"]==6)
for row in R["outputs"]:
    check("readout_output_pin:"+Path(row["path"]).name,originals.get(row["path"])==row)
check("measurement_build_verification_links",
 E["measurements"]["sha256"]==originals[str(A/"retained_artifacts_v1/MEASUREMENTS.json")]["sha256"]
 and E["build_receipt"]["sha256"]==originals[str(A/"retained_artifacts_v1/BUILD_RECEIPT.json")]["sha256"]
 and E["verification_receipts"][1]["sha256"]==originals[str(A/"retained_artifacts_v1/NATIVE_VERIFICATION.json")]["sha256"])
check("same_artifact_control",
 M["baseline_artifact"]==M["candidate_artifact"]==E["baseline_artifact"]
 ==E["candidate_artifact"]==B["native_artifact"]==V["subject"]["native_artifact"])
check("same_core_all_stages",
 E["baseline_core_sha256"]==E["candidate_core_sha256"]==B["core_sha256"]
 ==V["candidate_core_sha256"]==originals[str(A/"retained_artifacts_v1/ACTUAL_CANONICAL_CORE.json")]["sha256"])
check("immutable_context",E["context"]==M["context"]==B["context"]==V["context"]==P["context"])
check("unchanged_is_allowed_functional_outcome",
 O["metric"]==M["metric"]==P["metric"]=="artifact_bytes"
 and O["allow_unchanged"] is True and O["require_net_benefit"] is False
 and M["baseline_value"]==M["candidate_value"]==P["baseline_value"]==P["candidate_value"]=="13720"
 and B["native_build"]["artifact_bytes"]==13720 and M["improvement_ratio"]==0
 and M["outcome"]==E["outcome"]==P["outcome"]=="unchanged")
check("no_adopt_no_net_claim",
 E["adopted"] is False and E["net_optimization_benefit_proved"] is False
 and P["adopted"] is False and P["optimization_improvement_claimed"] is False
 and P["net_optimization_benefit_proved"] is False and stage["adopted"] is False)
check("actual_authoritative_evaluation",
 p["authoritative"]["job_id"]==P["authoritative_evaluation"]["job_id"]
 and p["authoritative"]["state"]=="succeeded" and p["authoritative"]["exit_code"]==0
 and p["authoritative"]["timed_out"] is False)
check("reported_completion",
 M["planned_workload_complete"] is True and E["planned_workload_complete"] is True
 and E["report_complete"] is True and E["termination_confirmed"] is True)
expected_values=[1,1,1,0,0,0,0,0,0,0,0,1,0,1,0,0]
check("sixteen_original_cases",len(W["cases"])==len(M["observations"])==len(T["rows"])==16)
check("zero_warmup_one_repetition",W["warmup_iterations"]==0 and W["repetitions"]==1)
native_calls=vm_cases=native_wall=vm_wall=0
timings={}
case_rows=[]
for side in ("baseline","candidate"):
    nr=M["native_runs"][side];normal=nr["normal"];report=normal["report"]
    vr=M["reference_runs"][side];vm=vr["report"]
    check(side+":native_process_termination",
        normal["started"] is True and normal["returncode"]==0
        and normal["termination_confirmed"] is True and nr["traps"]==[])
    check(side+":native_complete_counts",
        report["complete"] is True and report["planned_cases"]==report["completed_cases"]
        ==report["measured_calls"]==len(report["observations"])==16
        and report["warmup"]==0 and report["repetitions"]==1)
    check(side+":VM_process_and_counts",
        vr["started"] is True and vr["returncode"]==0 and vr["termination_confirmed"] is True
        and vm["complete"] is True and vm["planned_cases"]==vm["completed_cases"]
        ==len(vm["observations"])==16 and vm["native_code_executed"] is False
        and vm["warmup"]==0 and vm["repetitions"]==1)
    ns=sum(int(row["elapsed_ns"]) for row in report["observations"])
    check(side+":per_call_cost_sum",
        ns==int(nr["total_native_ns"])==int(report["total_native_ns"])
        ==int(P["sides"][side]["native_call_ns"]))
    check(side+":artifact_roles",
        report["artifact_sha256"]==B["native_artifact"]["sha256"]
        and vm["artifact_sha256"]==B["core_sha256"])
    native_calls+=report["measured_calls"];vm_cases+=vm["completed_cases"]
    native_wall+=int(normal["wall_ns"]);vm_wall+=int(vr["wall_ns"])
    timings[side]=dict(native_calls=report["measured_calls"],native_call_ns=str(ns),
        native_process_wall_ns=normal["wall_ns"],VM_cases=vm["completed_cases"],VM_process_wall_ns=vr["wall_ns"])
for i,(decl,row,table) in enumerate(zip(W["cases"],M["observations"],T["rows"])):
    args=row["arguments"]
    check("case%02d:input_identity"%i,
        row["index"]==table["index"]==i and row["function"]==decl["function"]==table["function"]
        and args==decl["arguments"] and table["arguments_u64_decimal"]==[str(a) for a in args])
    check("case%02d:exact_u64_and_expected"%i,
        len(args)==6 and all(type(a) is int and 0<=a<2**64 for a in args)
        and decl["expected"]==dict(status="returned",values=[expected_values[i]]))
    for side in ("baseline","candidate"):
        n=row[side+"_native"];v=row[side+"_vm"]
        check("case%02d:%s_native_link"%(i,side),
            n==M["native_runs"][side]["normal"]["report"]["observations"][i]
            and n["status"]=="returned" and n["values"]==decl["expected"]["values"]
            and n["mismatch"] is False and table[side+"_native_ns"]==n["elapsed_ns"])
        check("case%02d:%s_VM_link"%(i,side),
            v==M["reference_runs"][side]["report"]["observations"][i]
            and v["status"]=="returned" and v["values"]==decl["expected"]["values"]
            and v["ledger"]["program_sha256"]==B["core_sha256"]
            and v["ledger"]["word_bits"]==64 and v["ledger"]["source_used"] is False)
    check("case%02d:four_equal_public_table"%i,
        table["returned_values"]==[expected_values[i]] and table["four_observations_equal"] is True
        and len({tuple(row[k]["values"]) for k in ("baseline_native","baseline_vm","candidate_native","candidate_vm")})==1)
    case_rows.append(dict(index=i,arguments_u64_decimal=[str(a) for a in args],
        expected_values=[expected_values[i]],all_four_observations_match=all(row[k]["status"]=="returned" and row[k]["values"]==[expected_values[i]] for k in ("baseline_native","baseline_vm","candidate_native","candidate_vm"))))
check("wide_boundary_distinguished",
 W["cases"][11]["arguments"][2]==2**64-1
 and W["cases"][12]["arguments"][3]==2**64-2
 and W["cases"][13]["arguments"][4]==2**64-1
 and W["cases"][14]["arguments"][5]==2**64-2
 and W["cases"][15]["arguments"][0]==2**64-1)
check("32_native_plus32_VM_separate",
 native_calls==P["native_measurement_calls"]==32 and vm_cases==P["VM_reference_cases"]==32
 and P["native_measurement_processes"]==P["VM_reference_processes"]==2)
check("separate_reference_wall_fields",
 str(vm_wall)==P["VM_child_wall_sum_ns"]
 and M["reference_wall_ns"]==P["reported_reference_wall_ns"]
 and str(int(M["reference_wall_ns"])-vm_wall)==history["difference_ns"]=="1235146"
 and P["reference_wall_fields_not_assumed_equal"] is True)
check("native_proof_original_projected_exact",S["checks"][1:]==V["checks"])
check("three_claims_one_validation_profile",
 [x["claim"] for x in S["checks"]]==O["required_claims"]
 ==["core_admission","encoding_check","lowering_refinement"]
 and all(x["status"]=="proved" for x in S["checks"])
 and all(x["profile"]==V["validation_profile"] for x in S["checks"]))
check("no_global_or_execution_authority",
 S["global_safety_proved"] is False
 and all(x["global_safety_proved"] is False and x["execution_authority_granted"] is False for x in S["checks"])
 and C["context_is_execution_authority"] is False and C["resource_reservation_held"] is False)
check("core_claim_projection_marked",
 S["core_admission_result_is_typed_response_projection"] is True
 and [{k:x[k] for k in ("claim","domain","status")} for x in S["checks"][:1]]==stage["core_checks"])
check("same_implementation_encoding_not_refinement",
 V["checks"][0]["checker"]["method"]=="complete_native_rederivation"
 and "same_implementation_rederivation" in {x["id"] for x in V["checks"][0]["assumptions"]}
 and "independent_encoding_semantics" in {x["id"] for x in V["checks"][0]["unproved_obligations"]})
lower=V["checks"][1]
check("lowering_declared_scalar_domain",
 lower["checker"]["method"]=="independent_safe_core_machine_validation"
 and lower["checker"]["solver"]["name"]=="Z3"
 and "one unsigned scalar acyclic function" in lower["domain"]
 and "agent_scalar_projection" in {x["id"] for x in lower["assumptions"]}
 and {"complete_hardware_isa_refinement","caller_ffi_loader_validity","resources_outside_machine_model",
      "whole_language_soundness","concurrency_and_side_channels"}.issubset({x["id"] for x in lower["unproved_obligations"]}))
check("formal_and_finite_evidence_separate",
 M["universal_equivalence_or_native_refinement_proved"] is False
 and B["native_build"]["claims"]["native_execution_qualified"] is False
 and B["native_build"]["status"]=="native_emitted_not_executed")
check("proof_subjects_exact",
 all(x["subject"]["candidate_core_sha256"]==B["core_sha256"] and x["subject"]["context"]==P["context"]
     for x in S["checks"])
 and all(x["subject"]["native_artifact"]==B["native_artifact"] for x in S["checks"][1:]))
L=json.loads(read_pin(P["full_cost_ledger_private"]))
check("private_ledger_original_identity",
 P["full_cost_ledger_private"]==K["original_full_ledger"]
 and E["full_cost_ledger"]["sha256"]==P["full_cost_ledger_private"]["sha256"]
 ==R["raw_ledger_sha256"])
check("ledger_complete_not_cost_complete",
 L["entries_truncated"] is False and len(L["entries"])==K["original_entries"]==7470
 and L["full_search_cost_complete"] is False and L["external_costs_complete"] is False)
stage_ids={x["request_id"]:name for name,x in P["stages"].items()}
matched=[dict(row,stage=stage_ids[row["request_id"]]) for row in L["entries"] if row["request_id"] in stage_ids]
check("six_exact_request_projection",
 matched==K["matched_request_entries"] and len(matched)==6
 and len({x["request_id"] for x in matched})==6
 and {x["stage"] for x in matched}==set(P["stages"])-{"evaluate"})
pre=sum(int(row["wall_ns"]) for row in matched)
scoped=sum(int(row["wall_ns"]) for row in matched if row["context_id"]==P["context"]["id"])
check("request_prefix_and_context_cost",
 str(pre)==K["request_matched_pre_evaluation_wall_ns"]=="4933818084"
 and str(scoped)==K["context_tool_wall_ns_before_evaluation"]==L["context_tool_wall_ns_before_evaluation"]=="3555886263")
check("evaluation_and_prefix_cost",
 str(pre+int(L["evaluation_wall_ns_through_report"]))==K["request_matched_worker_wall_plus_evaluation_ns"]=="6632280096"
 and L["evaluation_wall_ns_through_report"]==K["evaluation_wall_ns_through_report"]=="1698462012")
check("native_process_wall_ledger",
 str(native_wall)==K["native_child_wall_ns"]==L["native_child_wall_ns"]=="424812868")
for key in ("external_costs","external_cost_source","external_costs_complete","full_search_cost_complete",
 "adoption_wall_ns","future_execution_count","failed_attempts_retained","net_optimization_benefit_proved",
 "unattributed_discovery_artifact_read_wall_ns"):
    check("ledger_metadata:"+key,K[key]==L[key])
check("unknowns_remain_null",
 all(K["external_costs"][key] is None for key in ("model_tokens","model_wall_ns","discovery_wall_ns"))
 and K["adoption_wall_ns"] is None and K["full_search_cost_complete"] is False
 and K["external_costs_complete"] is False)
check("no_nested_cost_double_add_claim",
 K["nested_costs_must_not_be_added_twice"] is True
 and K["ledger_snapshot_does_not_include_later_collection_reads"] is True
 and P["controller_wall_not_a_native_benchmark"] is True
 and P["controller_orchestration_wall_ms"]==stage["controller_wall_ms"]==97706)
check("old_failure_unknown_counts_preserved",
 old["original_error"]["code"]=="E_HIA_BUDGET"
 and old["observed_case_count"] is None and old["observed_native_invocation_count"] is None
 and old["measurement_receipt"] is None and P["old_native_calls"] is None
 and P["old_completed_cases"] is None and P["old_counts_null_not_zero"] is True)
check("new_context_not_mutated_old_budget",
 C["budget"]["max_total_wall_ms"]==900000 and old["retained_context_budget"]["max_total_wall_ms"]==300000
 and dict(C["budget"],max_total_wall_ms=300000)==old["retained_context_budget"]
 and C["budget"]==P["immutable_budget"]==stage["budget"]
 and old["context"]!=P["context"] and old["context_unchanged"] is True and stage["old_task_unchanged"] is True)
check("readout_failure_retained_not_scientific_reexecution",
 history["state"]=="failed" and history["exit_code"]==1
 and history["HIA_evaluate_or_native_repeated"] is False
 and history["source_artifacts_unchanged"] is True
 and "AssertionError" in history["stderr"]
 and history["original_VM_child_wall_sum_ns"]==str(vm_wall)
 and history["original_reference_wall_ns"]==M["reference_wall_ns"])
old_src=(A/"readout_history_v1/READOUT_CHECKER_V1.py").read_text()
new_src=(A/"public_readout_v2/READOUT_CHECKER.py").read_text()
patch=(A/"readout_history_v1/READOUT_REVISION_V2.patch").read_text()
expected_patch="".join(difflib.unified_diff(old_src.splitlines(True),new_src.splitlines(True),
 fromfile="READOUT_CHECKER_V1.py",tofile="READOUT_CHECKER_V2.py"))
check("exact_reader_revision_patch",patch==expected_patch)
ast.parse(old_src);ast.parse(new_src)
check("no_new_native_from_readout",R["new_native_or_model_calls"]==0 and RT["new_hia_or_native_calls"]==0)
public_proof_scope=[dict(claim=x["claim"],domain=x["domain"],profile=x["profile"],
 status=x["status"],checker_method=x["checker"]["method"],
 assumptions=[y["id"] for y in x["assumptions"]],
 unproved_obligations=[y["id"] for y in x["unproved_obligations"]],
 global_safety_proved=x["global_safety_proved"],execution_authority_granted=x["execution_authority_granted"])
 for x in S["checks"]]
b07=p["b07"]
read_pin(b07["review_pin"]);read_pin(b07["theorem_pin"])
after=[]
for pin in list(originals.values()):
    _,actual=identity(pin["path"])
    check("unchanged:"+str(Path(pin["path"]).relative_to(Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229"))),
          actual==pin)
    after.append(actual)
passed=all(row["passed"] for row in checks)
out.mkdir(parents=True,mode=0o700,exist_ok=False)
def assert_public(value):
    if isinstance(value,dict):
        if any(key in {"private_tokens","access_token","password","secret","credential","session_key"} for key in value):
            raise ValueError("private credential key in public output")
        for item in value.values():assert_public(item)
    elif isinstance(value,(list,tuple)):
        for item in value:assert_public(item)
def encoded(value):
    assert_public(value)
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode("utf-8")
def save(directory,name,body):
    path=directory/name
    with path.open("xb") as stream:
        os.chmod(path,0o600);stream.write(body);stream.flush();os.fsync(stream.fileno())
    return identity(path)[1]
audit=dict(schema="hepta.hia-generation-admission.independent-public-readonly-audit.v1",
 status="PASSED_READONLY_PUBLIC_EVIDENCE_AUDIT" if passed else "FAILED_READONLY_PUBLIC_EVIDENCE_AUDIT",
 passed=passed,checks=checks,check_count=len(checks),
 failed_checks=[row["name"] for row in checks if not row["passed"]],
 execution_scope="Only JSON/byte/identity arithmetic over existing artifacts; no candidate interpreter, native, VM, proof solver, model or training.",
 new_calls=dict(hia_mutations=0,candidate=0,native=0,VM=0,SMT=0,model=0,training=0),
 original_actual=dict(planned_cases=16,native_measured_calls=native_calls,VM_cases=vm_cases,
  native_processes=2,VM_processes=2,outcome=M["outcome"],adopted=E["adopted"],
  metric=M["metric"],baseline_value=M["baseline_value"],candidate_value=M["candidate_value"]),
 exact_u64_case_records=case_rows,process_cost_layers=timings,
 timing=dict(native_call_sum_ns=str(sum(int(x["native_call_ns"]) for x in timings.values())),
  native_process_wall_sum_ns=str(native_wall),VM_process_wall_sum_ns=str(vm_wall),
  reported_reference_wall_ns=M["reference_wall_ns"],
  difference_without_causal_attribution_ns=str(int(M["reference_wall_ns"])-vm_wall),
  request_matched_prefix_wall_ns=str(pre),context_matched_prefix_wall_ns=str(scoped),
  evaluation_wall_ns_through_report=L["evaluation_wall_ns_through_report"],
  controller_orchestration_wall_ms=P["controller_orchestration_wall_ms"],
  nested_layers_not_additive=True),
 proof_claims=public_proof_scope,
 scope_notes=p["manual"],
 coverage_limits=[
  "The complete core_admission verification receipt is not among the five retained official artifacts reviewed here; its explicitly identified typed-response projection and same-stage summary were checked. No original proof artifact was fabricated or overwritten.",
  "No native ELF, machine checker, SMT proof or the sixteen cases were re-executed. Official bounded proof results are inspected, not independently re-proved.",
  "The six-argument predicate does not perform atomic owner debit/epoch/state transactions and no production adoption is evidenced.",
  "Old V1 observed counts and unmeasured external costs remain null. No global search-cost or net-improvement conclusion is supplied.",
  "Budget declarations are not upgraded to a whole-machine memory/resource safety proof."
 ],
 private_ledger_review=dict(identity=P["full_cost_ledger_private"],entry_count=len(L["entries"]),
  exactly_matched_public_request_count=len(matched),all_other_entries_not_serialized=True,
  raw_ledger_not_copied=True),
 authoritative_existing_evaluation_observation=p["authoritative"],
 original_pins=list(originals.values()),after_pins=after,
 all_originals_unchanged=all(a==b for a,b in zip(originals.values(),after)),
 original_reader_failure_preserved=dict(path=str(A/"readout_history_v1/FAILURE_AND_CORRECTION_V1.json"),
  sha256=originals[str(A/"readout_history_v1/FAILURE_AND_CORRECTION_V1.json")]["sha256"]),
 authority="DENY_ALL")
audit_pin=save(out,"PUBLIC_AUDIT_V1.json",encoded(audit))
review=dict(schema="hepta.hia-generation-admission.independent-actual-scope-review.v1",
 status=audit["status"],passed=passed,public_audit=audit_pin,
 manual_scope_review=p["manual"],manual_scope_check_count=len(p["manual"]),
 official_original_count=5,additional_canonical_core_count=1,
 mechanical_check_count=len(checks),failed_checks=audit["failed_checks"],
 scope_limits=audit["coverage_limits"],source_or_official_artifact_modified=False,
 no_new_scientific_execution=True,authority="DENY_ALL")
review_pin=save(out,"INDEPENDENT_REVIEW_V1.json",encoded(review))
readout="""# HIA generation admission V2：独立只读复核

本次审阅核对已存在原件，没有重新执行 candidate、native、VM 或证明求解器。公开核验结果见 PUBLIC_AUDIT_V1.json；这不是一次新的16案例科学作业。

原工作负载逐字 SHA 与 context/measurement 一致。16个六u64案例与两路native、两路VM返回逐项相符；最大u64与最大值减1用Python任意精度整数核对，原JSON字节未被重写。两侧各16 native测量调用、各16 VM案例，分别来自两个native进程和两个VM进程。

baseline/candidate是同一产物，artifact_bytes均13720，unchanged且adopted=false。目标原先允许unchanged而不要求净收益，所以功能对照通过不能表述为优化提升。该纯谓词也未执行真实owner原子扣费、四轴预算或epoch/state管理。

三项claim共用同一个validation profile，证明内容不同：core_admission只保证已识别检查器接受exact Core；encoding_check核同实现重发射与链接等字节，不能排除共同实现错误；lowering_refinement在单函数unsigned scalar acyclic Core/x86/ELF模型与明确caller/loader/solver前提下报告全输入精化。它们均不授予执行权、不证明全局安全。core_admission完整原始verification receipt不在本次五个retained官方产物中；本审只核已明确标记的typed-response投影和阶段摘要。后两项则与完整native verification原件逐字段一致。本审没有重跑证明。

成本严格按层保留：native调用总计99663ns，两native子进程424812868ns；两VM子进程1002514814ns，独立reference_wall_ns字段1003749960ns。1235146ns差值不猜原因。六个request匹配的评估前worker成本4933818084ns，其中context归属四项3555886263ns；加evaluation已记成本得6632280096ns。以上嵌套层不能再次相加，controller的97706ms也不是native基准。

旧300秒context失败及native/case未知null原样保留；V2为不同900秒context。完整历史账本仍私有，本审只在内存核六个精确request投影，不公开其余条目或私有token。external/model/discovery未测成本为null，full_search_cost_complete=false，未证明净优化收益。

读报V1错误要求两个VM时间字段相等，原AssertionError、旧reader与精确V2 patch均保留。V2更正没有重复evaluate或native，也没有改官方artifact。
"""
readout_pin=save(out,"READOUT_ZH.md",readout.encode("utf-8"))
source_pin=save(out,"AUDIT_PUBLIC_READONLY_V1.py",p["auditor_source"].encode("utf-8"))
ast.parse(p["auditor_source"],filename=source_pin["path"])
manifest_pin=save(out,"REVIEW_MANIFEST_V1.json",encoded(dict(
 schema="hepta.hia-generation-admission.independent-review-manifest.v1",
 passed=passed,files=[audit_pin,review_pin,readout_pin,source_pin],
 original_summary_pin=originals[str(A/"public_readout_v2/ACTUAL_SUMMARY_V2.json")],
 original_measurements_pin=originals[str(A/"retained_artifacts_v1/MEASUREMENTS.json")],
 new_native_VM_or_model_calls=0,authority="DENY_ALL")))
bdir=Path(b07["output"]);bdir.mkdir(parents=True,mode=0o700,exist_ok=False)
bpin=save(bdir,"REPORT_SELECTION_APPENDIX_V1_ZH.md",(b07["text"]+"\n").encode("utf-8"))
bmanifest=save(bdir,"APPENDIX_MANIFEST_V1.json",encoded(dict(
 schema="hepta.conditional-calibration.report-selection-appendix.v1",
 status="SOURCE_ONLY_PAPER_CLARIFICATION",appendix=bpin,
 prior_independent_review=b07["review_pin"],original_theorem=b07["theorem_pin"],
 original_theorem_and_review_unchanged=True,original_review_check_count=22,
 empirical_calibration_observed=False,new_model_or_numerical_calls=0)))
for pin in originals.values():
    _,actual=identity(pin["path"])
    if actual!=pin:raise ValueError("original changed at final readback")
print(json.dumps(dict(passed=passed,check_count=len(checks),failed_checks=audit["failed_checks"],
 review_files=[audit_pin,review_pin,readout_pin,source_pin,manifest_pin],
 appendix_files=[bpin,bmanifest],new_native_VM_or_model_calls=0,
 raw_private_ledger_not_published=True),sort_keys=True))
raise SystemExit(0 if passed else 1)
