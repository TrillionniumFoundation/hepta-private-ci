// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Pure document fixtures, NOT retained-owner or HIA execution qualification.
//! No fixture constructs AuthenticatedEvaluation or VerifiedWeightProposal.
use super::*;

struct Fixture {
    result: Value, arguments: Value, owner: Value, receipt: Value,
    measurements: Value, cost: Value, workload: Value, targets: Vec<WordTarget>,
}

fn reference(letter: char) -> Value {
    json!({"id":format!("fixture-{letter}"),"sha256":letter.to_string().repeat(64),
        "uri":format!("hia://artifacts/fixture-{letter}")})
}

fn fixture() -> Fixture {
    let image = reference('a'); let context = json!({"id":"fixture-context","sha256":"b".repeat(64)});
    let arguments = json!({"request_key":"fixture-only-never-dispatched",
        "baseline_artifact":image,"candidate_artifact":image,"context":context,
        "build_receipt":reference('f'),"verification_receipts":[reference('b')]});
    let installation = json!({"catalog_sha256":"c".repeat(64),
        "worker_sha256":"d".repeat(64),"backend_sha256":"e".repeat(64)});
    let owner = json!({"schema":"hepta.weight.retained-hia-owner.v1",
        "owner_key":crate::mcp::hia_provider::mutation_owner_key("hia_evaluate",&arguments).unwrap().unwrap(),"owner_sha256":"a".repeat(64),
        "job_id":"fixture-only","host":"fixture-only","native_request_digest":"b".repeat(64),
        "worker_request_sha256":"c".repeat(64),"profile_sha256":"d".repeat(64),
        "transport_arguments_sha256":sha256(&canonical(&arguments).unwrap()),
        "response_sha256":"e".repeat(64),"installation":installation,
        "native_helpers_sha256":null,"observation_only":true,
        "new_dispatch_authorized":false,"terminal_lease_consumed":false});
    let result = json!({"baseline_artifact":image,"candidate_artifact":image,
        "evaluation_receipt":reference('b'),"measurements":reference('c'),
        "full_cost_ledger":reference('d'),"outcome":"unchanged"});
    let receipt = json!({"schema":"hepta.hia.agent.evaluation.v1",
        "baseline_artifact":image,"candidate_artifact":image,
        "measurements":reference('c'),"full_cost_ledger":reference('d'),
        "baseline_core_sha256":CORE_SHA256,"candidate_core_sha256":CORE_SHA256,
        "installation":installation,"context":context,"report_complete":true,
        "build_receipt":reference('f'),"verification_receipts":[reference('b')],
        "planned_workload_complete":true,"termination_confirmed":true,
        "adopted":false,"outcome":"unchanged"});
    let before = 0_u32; let after = 1.0_f32.to_bits();
    let native = json!({"status":"returned","values":[after],"mismatch":false,"elapsed_ns":"1"});
    let vm = json!({"status":"returned","values":[after],"ledger":{
        "schema":"hepta.hia.program-execution.v1","function":FUNCTION,
        "input_sha256":CORE_SHA256,"program_sha256":CORE_SHA256,
        "source_used":false,"status":"returned","values":[after]}});
    let native_run = json!({"started":true,"status":"returned","returncode":0,
        "termination_confirmed":true,"report":{
        "schema":"hepta.hia.agent.native-observation.v1","artifact_sha256":image["sha256"],
        "complete":true,"completed_cases":1,"planned_cases":1,"measured_calls":1,
        "repetitions":1,"warmup":0,"observations":[native]}});
    let vm_run = json!({"started":true,"status":"returned","returncode":0,
        "termination_confirmed":true,"report":{
        "schema":"hepta.hia.agent.reference-observation.v1","artifact_sha256":CORE_SHA256,
        "complete":true,"completed_cases":1,"planned_cases":1,
        "repetitions":1,"warmup":0,"native_code_executed":false,"observations":[vm]}});
    let measurements = json!({"schema":"hepta.hia.agent.measurements.v1",
        "baseline_artifact":image,"candidate_artifact":image,
        "context":context,"workload":reference('e'),"planned_cases":1,
        "planned_workload_complete":true,"outcome":"unchanged",
        "observations":[{"index":0,"function":FUNCTION,"arguments":[before,before,after],
            "baseline_native":native,"candidate_native":native,"baseline_vm":vm,"candidate_vm":vm}],
        "native_runs":{"baseline":{"normal":native_run,"traps":[]},
            "candidate":{"normal":native_run,"traps":[]}},
        "reference_runs":{"baseline":vm_run,"candidate":vm_run}});
    let workload = json!({"schema":"hepta.hia.agent.workload.v1","repetitions":1,"warmup_iterations":0,
        "cases":[{"function":FUNCTION,"arguments":[before,before,after],
            "expected":{"status":"returned","values":[after]}}]});
    let cost = json!({"schema":"hepta.hia.agent.cost-ledger.v1","context":context,
        "entries_truncated":false,"failed_attempts_retained":true,
        "full_search_cost_complete":false,"external_costs_complete":false});
    let targets = vec![WordTarget {tensor_name:"A".into(),shape:vec![1],index:0,
        expected_hex:"00000000".into(),replacement_hex:"0000803f".into()}];
    Fixture {result,arguments,owner,receipt,measurements,cost,workload,targets}
}

fn check(f: &Fixture) -> Result<Value> {
    verify_documents(&f.result,&f.arguments,&f.owner,&f.receipt,&f.measurements,
        &f.cost,&f.workload,&"a".repeat(64),&f.targets)
}

#[test]
fn hia_word_join_complete_document_fixture() {
    let f=fixture(); let admitted=check(&f).unwrap();
    assert_eq!(admitted["mapped_words"],1);
    assert_eq!(admitted["behavior_quality_qualified"],false);
    assert_eq!(admitted["effective_parent_budget_verified"],false);
    assert_eq!(admitted["production_eligible"],false);
    assert_eq!(admitted["full_search_cost_complete"],false);
    let request=OriginRequest {evaluation_arguments:f.arguments.clone(),
        evaluation_receipt_path:"/fixture/receipt.json".into(),measurements_path:"/fixture/measurements.json".into(),
        full_cost_ledger_path:"/fixture/cost.json".into(),workload_path:"/fixture/workload.json".into()};
    validate_retained(&admitted,&request,&"a".repeat(64),&f.targets).unwrap();
}

#[test]
fn hia_word_join_full_bytes_and_unique_json() {
    let bytes=b"{\"a\":1}"; let mut issued=reference('a');issued["sha256"]=json!(sha256(bytes));
    assert!(parse_bound(bytes,&issued,bytes.len() as u64).is_ok());
    assert!(parse_bound(b"{\"a\":2}",&issued,100).is_err());
    assert!(parse_bound(bytes,&issued,bytes.len() as u64-1).is_err());
    let duplicate=b"{\"a\":1,\"a\":2}";issued["sha256"]=json!(sha256(duplicate));
    assert!(parse_bound(duplicate,&issued,100).is_err());
}

#[test]
fn hia_word_join_rejects_missing_extra_and_reordered_cases() {
    let mut f=fixture();f.measurements["observations"]=json!([]);assert!(check(&f).is_err());
    let mut f=fixture();let extra=f.workload["cases"][0].clone();
    f.workload["cases"].as_array_mut().unwrap().push(extra);assert!(check(&f).is_err());
    let mut f=fixture();f.measurements["observations"][0]["index"]=json!(1);assert!(check(&f).is_err());
    let mut f=fixture();f.measurements["planned_cases"]=json!(2);assert!(check(&f).is_err());
}

#[test]
fn hia_word_join_actual_old_new_words_and_refusal_codes() {
    let mut f=fixture();f.workload["cases"][0]["arguments"][1]=json!(1);assert!(check(&f).is_err());
    let mut f=fixture();f.measurements["observations"][0]["candidate_native"]["values"]=json!([4294967297_u64]);
    assert!(check(&f).is_err());
    for bad in [json!(-1),json!(1.5),json!("1065353216"),json!(18446744073709551615_u64)] {
        let mut f=fixture();f.measurements["observations"][0]["candidate_native"]["values"]=json!([bad]);
        assert!(check(&f).is_err());
    }
    let mut f=fixture();f.targets[0].replacement_hex="00000040".into();assert!(check(&f).is_err());
}

#[test]
fn hia_word_join_requires_original_native_and_vm_agreement() {
    let mut f=fixture();f.measurements["native_runs"]["candidate"]["normal"]["report"]["observations"][0]["values"]=json!([0]);
    assert!(check(&f).is_err());
    let mut f=fixture();f.measurements["reference_runs"]["candidate"]["report"]["observations"][0]["values"]=json!([0]);
    assert!(check(&f).is_err());
    let mut f=fixture();f.measurements["observations"][0]["candidate_native"]["mismatch"]=json!(true);
    assert!(check(&f).is_err());
    let mut f=fixture();f.measurements["native_runs"]["baseline"]["normal"]["termination_confirmed"]=json!(false);
    assert!(check(&f).is_err());
    let mut f=fixture();f.measurements["native_runs"]["baseline"]["normal"]["report"]["measured_calls"]=json!(0);
    assert!(check(&f).is_err());
}

#[test]
fn hia_word_join_pins_core_installation_and_artifact() {
    let mut f=fixture();f.receipt["candidate_core_sha256"]=json!("0".repeat(64));assert!(check(&f).is_err());
    let mut f=fixture();f.receipt["installation"]["worker_sha256"]=json!("0".repeat(64));assert!(check(&f).is_err());
    let mut f=fixture();f.measurements["candidate_artifact"]["sha256"]=json!("0".repeat(64));assert!(check(&f).is_err());
    let mut f=fixture();f.cost["entries_truncated"]=json!(true);assert!(check(&f).is_err());
    let mut f=fixture();f.workload["repetitions"]=json!(2);assert!(check(&f).is_err());
}

#[test]
fn hia_word_join_finite_unique_cumulative_mapping() {
    let f=fixture();let mut targets=f.targets.clone();
    targets.push(targets[0].clone());assert!(mapping(&"a".repeat(64),&targets).is_err());
    for value in ["0000807f","000080ff","0100807f"] {
        let mut targets=f.targets.clone();targets[0].replacement_hex=value.into();
        assert!(mapping(&"a".repeat(64),&targets).is_err());
    }
    let mut targets:Vec<_>=(0..3073).map(|i| WordTarget {tensor_name:"A".into(),shape:vec![3073],index:i,
        expected_hex:"00000000".into(),replacement_hex:"0000803f".into()}).collect();
    assert!(mapping(&"a".repeat(64),&targets).is_err());targets.pop();
    assert!(mapping(&"a".repeat(64),&targets).is_ok());
}

#[test]
fn hia_word_join_retention_cannot_promote_quality_or_swap_source() {
    let f=fixture();let record=check(&f).unwrap();
    let request=OriginRequest {evaluation_arguments:f.arguments.clone(),
        evaluation_receipt_path:"/fixture/r".into(),measurements_path:"/fixture/m".into(),
        full_cost_ledger_path:"/fixture/c".into(),workload_path:"/fixture/w".into()};
    for field in ["behavior_quality_qualified","effective_parent_budget_verified",
                  "net_optimization_benefit_proved","production_eligible","new_hia_execution"] {
        let mut changed=record.clone();changed[field]=json!(true);
        assert!(validate_retained(&changed,&request,&"a".repeat(64),&f.targets).is_err());
    }
    assert!(validate_retained(&record,&request,&"b".repeat(64),&f.targets).is_err());
    let mut changed=request.clone();changed.evaluation_arguments["request_key"]=json!("different");
    assert!(validate_retained(&record,&changed,&"a".repeat(64),&f.targets).is_err());
}
