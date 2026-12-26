// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Source-join boundary fixtures only; zero provider, native process or model.
use super::*;
use crate::mcp::hia_provider::{canonical, mutation_owner_key};

fn request(count: usize) -> PatchParams {
    let hash="a".repeat(64);
    let map=vec![TensorMapEntry {tensor_name:"A".into(),dtype:"F32",shape:vec![count as u64]}];
    let plan=serde_json::from_value(json!({"schema":"hepta.weight-edit-plan.v1",
        "execution_scope":"isolated_immutable_artifact","numeric_profile":"f32-storage-cohort-3072-v1",
        "training_policy":"inference_only",
        "identity":{"code_sha256":hash,"tensor_map_sha256":super::super::edit_plan_v1::tensor_map_sha256(&map).unwrap(),
            "data_manifest_sha256":hash,"objective_sha256":hash,"dependency_manifest_sha256":hash},
        "origin":{"kind":"caller_proposal","proposal_sha256":hash},
        "effective_weight_control":{"policy":"not_evaluated"},"scientific_quality":{"policy":"not_evaluated"}})).unwrap();
    PatchParams {request_id:hash.clone(),path:"/fixture/base.safetensors".into(),expected_sha256:hash,
        plan,members:vec![Member {tensor_name:"A".into(),expected_shape:vec![count as u64],
            edits:(0..count).map(|i| ExactElementEdit {index:i as u64,expected_hex:"00000000".into(),replacement_hex:"0000803f".into()}).collect(),
            maximum_stored_update_l2_norm:64.0}],maximum_stored_update_l2_norm:64.0,
        hia_origin:OriginRequest {evaluation_arguments:json!({"request_key":"fixture-only"}),
            evaluation_receipt_path:"/fixture/receipt.json".into(),measurements_path:"/fixture/measurements.json".into(),
            full_cost_ledger_path:"/fixture/cost.json".into(),workload_path:"/fixture/workload.json".into()}}
}

// This synthetic record can exercise retention validation only. No RPC accepts
// it and this test never constructs the sealed authenticated forward proposal.
fn recorded_fixture(params: &PatchParams) -> Value {
    let hash="a".repeat(64);let reference=json!({"id":"fixture","sha256":hash,"uri":"hia://artifacts/fixture"});
    let map=json!({"schema":"hepta.weight.hia-word-map.v1","source_sha256":params.expected_sha256,
        "order":"tensor_name_then_flat_index","words":targets(params)});
    json!({"schema":"hepta.weight.hia-word-admission.v1","kind":"authenticated_retained_hia_forward",
        "profile":"fixed_f32_word_payload_v1","function":"wsp_f32_word_payload_v1",
        "core_sha256":"54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d",
        "owner":{"schema":"hepta.weight.retained-hia-owner.v1",
            "owner_key":mutation_owner_key("hia_evaluate",&params.hia_origin.evaluation_arguments).unwrap().unwrap(),
            "owner_sha256":hash,"native_request_digest":hash,"worker_request_sha256":hash,
            "profile_sha256":hash,"response_sha256":hash,
            "installation":{"catalog_sha256":hash,"worker_sha256":hash,"backend_sha256":hash},
            "transport_arguments_sha256":crate::mcp::hia_contract::sha256(&canonical(&params.hia_origin.evaluation_arguments).unwrap()),
            "observation_only":true,"new_dispatch_authorized":false,"terminal_lease_consumed":false},
        "evaluation_receipt":reference,"measurements":reference,"full_cost_ledger":reference,"workload":reference,
        "source_sha256":params.expected_sha256,"mapping_sha256":crate::mcp::hia_contract::sha256(&canonical(&map).unwrap()),
        "mapped_words":targets(params).len(),"all_actual_return_words_match":true,"observed_at_admission":true,
        "new_hia_execution":false,"effective_parent_budget_verified":false,"behavior_quality_qualified":false,
        "full_search_cost_complete":false,"external_costs_complete":false,"net_optimization_benefit_proved":false,
        "production_eligible":false})
}

#[test]
fn hia_cohort_request_cannot_supply_authenticated_record_or_host() {
    let params=request(1);let mut value=serde_json::to_value(&params).unwrap();
    value["hia_origin_admission"]=recorded_fixture(&params);
    assert!(serde_json::from_value::<PatchParams>(value).is_err());
    let mut value=serde_json::to_value(&params).unwrap();value["hia_origin"]["host"]=json!("other");
    assert!(serde_json::from_value::<PatchParams>(value).is_err());
    let mut value=serde_json::to_value(&params).unwrap();value["hia_origin"]["verified"]=json!(true);
    assert!(serde_json::from_value::<PatchParams>(value).is_err());
}

#[test]
fn hia_cohort_keeps_total_cap_and_rejects_positive_quality() {
    let mut params=request(3072);assert!(validate(&mut params).is_ok());
    let mut too_many=request(3073);assert!(validate(&mut too_many).is_err());
    let mut value=serde_json::to_value(request(1)).unwrap();
    value["plan"]["scientific_quality"]=json!({"policy":"require_verified","evidence_sha256":"a".repeat(64)});
    let mut params:PatchParams=serde_json::from_value(value).unwrap();assert!(validate(&mut params).is_err());
    let mut value=serde_json::to_value(request(1)).unwrap();
    value["plan"]["effective_weight_control"]=json!({"policy":"require_verified","mapping_sha256":"a".repeat(64),"maximum_effective_update_l2_norm":1.0});
    let mut params:PatchParams=serde_json::from_value(value).unwrap();assert!(validate(&mut params).is_err());
}

#[test]
fn hia_cohort_retained_inverse_binds_forward_and_denies_new_hia_claim() {
    let mut forward=request(2);validate(&mut forward).unwrap();let record=recorded_fixture(&forward);
    validate_origin(&forward,&record,None,None).unwrap();
    let original=forward.expected_sha256.clone();let parent=format!("whiav1_{}","b".repeat(64));
    let mut inverse=forward.clone();inverse.expected_sha256="c".repeat(64);
    for member in &mut inverse.members {for edit in &mut member.edits {std::mem::swap(&mut edit.expected_hex,&mut edit.replacement_hex);}}
    let inverse_record=json!({"schema":"hepta.weight.hia-native-inverse.v1",
        "kind":"native_inverse_of_authenticated_hia_forward","forward_artifact_id":parent,
        "forward_manifest_sha256":"d".repeat(64),"forward_source_sha256":original,
        "forward_target_sha256":inverse.expected_sha256,"forward_origin":record,
        "new_hia_execution":false,"inverse_words_hia_evaluated":false,
        "behavior_quality_qualified":false,"production_eligible":false});
    validate_origin(&inverse,&inverse_record,Some(&parent),Some(&original)).unwrap();
    let mut changed=inverse_record.clone();changed["inverse_words_hia_evaluated"]=json!(true);
    assert!(validate_origin(&inverse,&changed,Some(&parent),Some(&original)).is_err());
    let mut changed=inverse.clone();changed.members[0].edits[0].replacement_hex="00000040".into();
    assert!(validate_origin(&changed,&inverse_record,Some(&parent),Some(&original)).is_err());
    assert!(validate_origin(&inverse,&inverse_record,Some(&parent),Some(&"e".repeat(64))).is_err());
}

#[test]
fn hia_cohort_plan_proposal_is_separate_from_authenticated_origin() {
    let mut params=request(1);let proposal=validate(&mut params).unwrap();
    assert_eq!(proposal["hia_owner_verified"],false);
    assert_eq!(proposal["effective_weight_budget_verified"],false);
    let record=recorded_fixture(&params);validate_origin(&params,&record,None,None).unwrap();
    let mut changed=record.clone();changed["owner"]["owner_sha256"]=json!("caller-asserted");
    assert!(validate_origin(&params,&changed,None,None).is_err());
    let mut changed=record.clone();changed["production_eligible"]=json!(true);
    assert!(validate_origin(&params,&changed,None,None).is_err());
}
