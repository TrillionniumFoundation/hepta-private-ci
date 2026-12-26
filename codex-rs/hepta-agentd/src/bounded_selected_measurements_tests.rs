//! Numerical protocol checks using an explicitly artificial constant readout.
//! These rows never construct an execution qualification or an authority fact.

use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

fn encode(rows: &[Value], report: &mut Value) -> Vec<u8> {
    let bytes: Vec<u8> = rows
        .iter()
        .flat_map(|row| {
            let mut bytes = serde_json::to_vec(row).unwrap();
            bytes.push(b'\n');
            bytes
        })
        .collect();
    let digest = Digest32::of_bytes(&bytes).to_string();
    report["observations_sha256"] = json!(digest);
    report["host_replay"]["host_observations_sha256"] = report["observations_sha256"].clone();
    bytes
}

fn mathematical_fixture() -> (Value, Value, Value, Vec<Value>) {
    let protocol = json!({"selected_pair_prior":0.5,
        "gates":{"minimum_pairs_per_population":60,"minimum_pairs_per_context":20,"calibration_bins":10,
            "maximum_ece":0.1,"maximum_brier_excess_over_development_selected_prior":0.02,
            "require_both_populations":true,"selector_and_checkpoint_exact":true,"no_missing_cases":true},
        "confirmation_populations":[{"groups_per_family":10,"seed":944701,"slot_base":128},
            {"groups_per_family":10,"seed":944703,"slot_base":160}]});
    let head = json!({"kind":"trained_frozen_feature_logistic_readout","base_sha256":"protocol-only",
        "feature_count":1024,"bias":0.0,"mean":vec![0.0;1024],"scale":vec![1.0;1024],"coefficients":vec![0.0;1024]});
    let checkpoint = json!({"base_sha256":"protocol-only","heads":[head.clone(),head],
        "encoder_identity":{},"calibration":{"slope":1.0,"bias":0.0}});
    let counters = json!({"assessments":240,"forward_passes":240,"input_tokens":2400});
    let mut report = json!({"measurement_status":"MEASUREMENTS_PASS","fitting_steps":0,"iid_claim":false,
        "calibration_statistical_certificate":false,"semantic_ood_false_acceptance":null,
        "actual_counters":counters,"actual_program_executions":240,"operations_sha256":"protocol-operations",
        "audit_gates":{},"host_replay":{"schema":"hepta.selected-software-host-replay.v1","status":"COMPLETED",
            "measurement_status":"MEASUREMENTS_PASS","new_independent_cases":0,"fitting_steps":0,
            "gates":{},"actual_counters":counters,"actual_program_executions":240,
            "host_operations_sha256":"protocol-operations","maximum_absolute_feature_difference":0.0,
            "maximum_absolute_raw_risk_difference":0.0,"maximum_absolute_selected_risk_difference":0.0}});
    for name in [
        "unique_operations",
        "unique_groups",
        "unique_cases",
        "all_operations_completed",
        "exact_source_case_coverage",
        "feature_origin",
        "actual_outcome",
        "prediction_reproduced",
        "selection_before_outcomes",
        "exact_frozen_selector",
    ] {
        report["audit_gates"][name] = json!(true);
    }
    for name in [
        "original_measurements_pass",
        "host_measurements_pass",
        "exact_selector",
        "exact_exported_checkpoint",
        "exact_encoder",
        "exact_case_inputs",
        "all_outcomes_reproduced",
        "all_selected_actions_reproduced",
        "complete_actual_forwards",
        "complete_actual_executions",
    ] {
        report["host_replay"]["gates"][name] = json!(true);
    }
    let mut rows = Vec::new();
    let mut populations = Vec::new();
    for seed in [944701, 944703] {
        let name = format!("pair-confirmation/{seed}");
        for group in 0..60 {
            let context = ["numeric", "sequence", "text"][group / 20];
            let mut pair = Vec::new();
            for index in 0..2 {
                let view = json!({"schema":"hepta.software-view.v1","context":context,
                    "specification":format!("artificial protocol {seed}/{group}"),"source":format!("artificial {index}")});
                let id = Digest32::of_bytes(&public_canonical_bytes(&view).unwrap()).to_string();
                let source_group = format!("{name}/protocol/{group}");
                pair.push(json!({"task_id":id,"source_group":source_group,"population":name,
                    "case":{"task_id":id,"source_group":source_group,"public":view},"encoder_identity":{},
                    "target":(group%2) as f64,"features":vec![0.0;1024],"raw_score":0.5,"evidence_sha256":id,
                    "feature_operation_id":format!("feature:{id}"),"outcome_operation_id":format!("outcome:{id}"),
                    "selected":false,"selected_pair_score":null}));
            }
            let winner = usize::from(
                pair[1]["evidence_sha256"].as_str() < pair[0]["evidence_sha256"].as_str(),
            );
            pair[winner]["selected"] = json!(true);
            pair[winner]["selected_pair_score"] = json!(0.5);
            rows.extend(pair);
        }
        let bins:Vec<_>=(0..10).map(|index| json!({"lower":index as f64/10.0,"upper":(index+1) as f64/10.0,
            "count":if index==5 {60}else{0},"mean_predicted_error":if index==5 {Some(0.5)}else{None},
            "observed_error_frequency":if index==5 {Some(0.5)}else{None}})).collect();
        populations.push(json!({"population":name,"source_groups":60,
            "selected":{"bins":bins,"ece":0.0,"metrics":{"n":60,"brier":0.25},"prior_metrics":{"brier":0.25}}}));
    }
    report["populations"] = json!(populations);
    (protocol, report, checkpoint, rows)
}

#[test]
fn numerical_recomputation_rejects_changed_labels_even_with_updated_content_hash() {
    let (protocol, mut report, checkpoint, mut rows) = mathematical_fixture();
    let bytes = encode(&rows, &mut report);
    assert_eq!(
        require_measurements(&protocol, &report, &checkpoint, &bytes).unwrap(),
        0
    );
    let row = rows.iter_mut().find(|row| row["selected"] == true).unwrap();
    row["target"] = json!(1.0);
    let bytes = encode(&rows, &mut report);
    assert!(require_measurements(&protocol, &report, &checkpoint, &bytes).is_err());
}

#[test]
fn an_empirical_ece_failure_cannot_be_rescued_by_a_passing_brier_gate() {
    let (protocol, mut report, checkpoint, mut rows) = mathematical_fixture();
    for row in &mut rows {
        row["target"] = json!(1.0);
    }
    for population in report["populations"].as_array_mut().unwrap() {
        population["selected"]["bins"][5]["observed_error_frequency"] = json!(1.0);
        population["selected"]["ece"] = json!(0.5);
    }
    let bytes = encode(&rows, &mut report);
    let error = require_measurements(&protocol, &report, &checkpoint, &bytes).unwrap_err();
    assert!(error.to_string().contains("unchanged empirical gates"));
}

#[test]
fn calibration_cannot_be_transferred_to_the_other_program() {
    let (protocol, mut report, checkpoint, mut rows) = mathematical_fixture();
    let row = rows
        .iter_mut()
        .find(|row| row["selected"] == false)
        .unwrap();
    row["selected"] = json!(true);
    row["selected_pair_score"] = json!(0.5);
    let bytes = encode(&rows, &mut report);
    let error = require_measurements(&protocol, &report, &checkpoint, &bytes).unwrap_err();
    assert!(error.to_string().contains("frozen raw-selector winner"));
}

/// Original Kaggle confirmation, not a synthetic failed-model fixture. No
/// host replay or additional forward is claimed by this admission regression.
#[test]
fn actual_failed_selected_confirmation_stays_hold_before_any_host_replay() {
    let protocol: Value = serde_json::from_slice(include_bytes!(
        "../tests/fixtures/registered_software_hold/protocol.json"
    ))
    .unwrap();
    let failed: Value = serde_json::from_slice(include_bytes!(
        "../tests/fixtures/registered_software_hold/qualification.json"
    ))
    .unwrap();
    let error = require_measurements(&protocol, &failed, &Value::Null, &[]).unwrap_err();
    assert!(
        error
            .to_string()
            .contains("failed predeclared selected-policy gates")
    );
}
