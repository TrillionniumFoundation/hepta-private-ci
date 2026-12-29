//! Ignored single-invocation experiment; the external driver owns the 96-run order.

use std::fs::File;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

use super::MemoryCellArtifactV1;
use super::MemoryCellEditConstraintV1;
use super::MemoryCellEditGoalV1;
use super::MemoryCellEditRequestV1;
use super::Q12;
use super::head_edit;
use crate::compile_affine_weight_edit_v1;
use codex_hepta_types::Digest32;

#[path = "memory_head_comparison_cases.rs"]
mod cases;
#[path = "memory_head_comparison_gradient.rs"]
mod gradient;

#[derive(Deserialize)]
struct CaseFile {
    common: Common,
    cases: Vec<Case>,
}

#[derive(Deserialize)]
struct Common {
    maximum_delta_l2: f64,
    maximum_constraint_residual_q24: i64,
    gradient_step: f64,
    gradient_maximum_updates: usize,
    float_residual_limit: f64,
    repeat_count: usize,
}

#[derive(Deserialize)]
struct Case {
    id: String,
    dimensions: [usize; 3],
    first_layer: Vec<Vec<i16>>,
    source_head: Vec<Vec<i16>>,
    constraints: Vec<Constraint>,
    maximum_raw_logit_delta_q24: i64,
}

#[derive(Deserialize)]
struct Constraint {
    input: Vec<i16>,
    goal: Goal,
}

#[derive(Deserialize)]
enum Goal {
    PreserveLogits,
    ReplaceLogitsQ24(Vec<i64>),
}

#[derive(Clone, Copy)]
enum Arm {
    Q,
    G,
}

struct TrialFailure {
    stage: &'static str,
    error: String,
}

fn elapsed(start: Instant) -> u128 {
    start.elapsed().as_nanos()
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|value| format!("{value:02x}")).collect()
}

fn timed<T>(
    stage: &'static str,
    phases: &mut Vec<Value>,
    run: impl FnOnce() -> Result<T, String>,
) -> Result<T, TrialFailure> {
    let started = Instant::now();
    let result = run();
    phases.push(json!({
        "stage": stage,
        "wall_ns": elapsed(started),
        "completed_successfully": result.is_ok(),
    }));
    result.map_err(|error| TrialFailure { stage, error })
}

fn fixture(case: &Case, common: &Common) -> Result<(Vec<u8>, MemoryCellEditRequestV1), String> {
    let [inputs, hidden, bits] = case.dimensions;
    if case.first_layer.len() != inputs + 1
        || case.first_layer.iter().any(|row| row.len() != hidden)
        || case.source_head.len() != hidden + 1
        || case.source_head.iter().any(|row| row.len() != bits)
    {
        return Err("fixture matrix dimensions".into());
    }
    let mut bytes = b"HMCELL3\0".to_vec();
    for value in [1, inputs, hidden, bits] {
        bytes.extend_from_slice(
            &u16::try_from(value)
                .map_err(|error| error.to_string())?
                .to_le_bytes(),
        );
    }
    bytes.extend_from_slice(&(Q12 as u32).to_le_bytes());
    let count = (inputs + 1) * hidden + (hidden + 1) * bits;
    bytes.extend_from_slice(
        &u32::try_from(count)
            .map_err(|error| error.to_string())?
            .to_le_bytes(),
    );
    for word in case.first_layer.iter().chain(&case.source_head).flatten() {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    let request = MemoryCellEditRequestV1 {
        encoder_digest: Digest32::of_bytes(b"hepta.memory-head-comparison.synthetic-encoder.v1"),
        objective_digest: Digest32::of_parts(&[
            b"hepta.memory-head-comparison.synthetic-objective.v1",
            case.id.as_bytes(),
        ]),
        constraints: case
            .constraints
            .iter()
            .map(|row| MemoryCellEditConstraintV1 {
                input_q12: row.input.clone(),
                goal: match &row.goal {
                    Goal::PreserveLogits => MemoryCellEditGoalV1::PreserveLogits,
                    Goal::ReplaceLogitsQ24(values) => {
                        MemoryCellEditGoalV1::ReplaceLogitsQ24(values.clone())
                    }
                },
            })
            .collect(),
        maximum_delta_l2: common.maximum_delta_l2,
        maximum_raw_logit_delta_q24: case.maximum_raw_logit_delta_q24,
        maximum_constraint_residual_q24: common.maximum_constraint_residual_q24,
    };
    Ok((bytes, request))
}

fn execute(
    case: &Case,
    common: &Common,
    arm: Arm,
    phases: &mut Vec<Value>,
    report: &mut Value,
) -> Result<(), TrialFailure> {
    let (source_bytes, request) =
        timed("fixture_materialization", phases, || fixture(case, common))?;
    report["source_artifact_hex"] = json!(hex(&source_bytes));
    let source = timed("source_decode", phases, || {
        MemoryCellArtifactV1::from_bytes(&source_bytes).map_err(|error| error.to_string())
    })?;
    let prepared = timed("prepare", phases, || {
        head_edit::prepare_memory_cell_edit(&source, &request).map_err(|error| error.to_string())
    })?;
    report["completed_prepared_rows"] = json!(prepared.affine_rows.len());
    report["preparation_count_scope"] =
        json!("completed rows; one actual hidden extraction per row in the bound source");
    report["optimizer_invocation_attempts"] = json!(1);
    let mut optimizer = Value::Null;
    let parameter_result = timed("optimizer_composite", phases, || match arm {
        Arm::Q => {
            let value = compile_affine_weight_edit_v1(
                &prepared.head,
                &prepared.affine_rows,
                common.maximum_delta_l2,
            )
            .map_err(|error| format!("{error:?}"))?;
            optimizer = json!({
                "algorithm": "existing_twice_reorthogonalized_row_qr",
                "actual_rank": value.rank,
                "represented_delta_l2": value.delta_l2,
                "maximum_output_residual": value.maximum_output_residual,
                "source_head_content_id": hex(value.source_head_digest.as_array()),
                "request_content_id": hex(value.request_digest.as_array()),
                "candidate_content_id": hex(value.candidate_digest.as_array()),
            });
            Ok(value.parameters)
        }
        Arm::G => {
            let run = gradient::solve(
                &prepared.head,
                &prepared.affine_rows,
                common.maximum_delta_l2,
            );
            optimizer = json!({
                "algorithm": "fixed_feature_full_batch_gradient_step_1",
                "update_attempts": run.stats.update_attempts,
                "completed_updates": run.stats.completed_updates,
                "quality_check_attempts": run.stats.quality_check_attempts,
                "completed_quality_checks": run.stats.completed_quality_checks,
                "final_float_validation_calls": run.stats.final_float_validation_calls,
                "maximum_output_residual": run.stats.maximum_output_residual,
            });
            match run.result {
                Ok(value) => {
                    optimizer["represented_delta_l2"] = json!(value.delta_l2);
                    optimizer["maximum_output_residual"] = json!(value.maximum_output_residual);
                    Ok(value.parameters)
                }
                Err(gradient::GradientFailure::Affine(error)) => Err(format!("Affine({error:?})")),
                Err(gradient::GradientFailure::IterationBudgetExhausted) => {
                    Err("finite_iteration_budget_exhausted".into())
                }
                Err(gradient::GradientFailure::NumericalStagnation) => {
                    Err("numerical_stagnation_without_acceptance".into())
                }
            }
        }
    });
    report["optimizer"] = optimizer;
    let parameters = parameter_result?;
    report["represented_float_parameters"] = json!(&parameters);
    let mut partial = Vec::new();
    let finalization = timed("integer_finalize_composite", phases, || {
        head_edit::finalize_memory_cell_edit(&source, &request, prepared, &parameters, |event| {
            match event {
                head_edit::FinalizationEvent::CandidateBytes(bytes) => {
                    partial.push(json!({"candidate_artifact_hex": hex(bytes)}));
                }
                head_edit::FinalizationEvent::HeadBound(bound) => {
                    partial.push(json!({
                        "whole_head_raw_bound_q24": &bound.raw_logit_delta_bound_q24,
                    }));
                }
                head_edit::FinalizationEvent::IntegerRow(row) => {
                    partial.push(json!({
                        "source_logits_q24": &row.source_logits_q24,
                        "target_logits_q24": &row.target_logits_q24,
                        "candidate_logits_q24": &row.candidate_logits_q24,
                        "source_value": row.source_value,
                        "candidate_value": row.candidate_value,
                        "residual_q24": row.maximum_absolute_residual_q24,
                    }));
                }
            }
        })
        .map_err(|error| error.to_string())
    });
    report["actual_finalization_prefix"] = json!(partial);
    let finished = finalization?;
    report["candidate_artifact_hex"] = json!(hex(&finished.candidate_artifact));
    report["request_content_id"] = json!(hex(finished.request_digest.as_array()));
    report["edit_profile_content_id"] = json!(hex(finished.edit_profile_digest.as_array()));
    report["quantized_delta_l2"] = json!(finished.quantized_delta_l2);
    report["whole_head_raw_bound_q24"] = json!(&finished.head_bound.raw_logit_delta_bound_q24);
    report["maximum_integer_residual_q24"] = json!(finished.maximum_integer_residual_q24);
    let mut readouts = Vec::new();
    let mut source_calls = 0;
    let mut candidate_calls = 0;
    let audit = timed("complete_model_audit", phases, || {
        let candidate = MemoryCellArtifactV1::from_bytes(&finished.candidate_artifact)
            .map_err(|error| error.to_string())?;
        if request.constraints.len() != finished.integer_constraints.len() {
            return Err("complete integer row count mismatch".into());
        }
        for (input, expected) in request
            .constraints
            .iter()
            .zip(&finished.integer_constraints)
        {
            source_calls += 1;
            let original = source
                .predict_q12(&input.input_q12)
                .map_err(|error| error.to_string())?;
            candidate_calls += 1;
            let actual = candidate
                .predict_q12(&input.input_q12)
                .map_err(|error| error.to_string())?;
            readouts.push(json!({
                "input_q12": &input.input_q12,
                "source_logits_q24": &original.logits_q24,
                "candidate_logits_q24": &actual.logits_q24,
                "target_logits_q24": &expected.target_logits_q24,
                "source_value": original.value,
                "candidate_value": actual.value,
            }));
            if original.logits_q24 != expected.source_logits_q24
                || actual.logits_q24 != expected.candidate_logits_q24
                || actual.logits_q24 != expected.target_logits_q24
                || original.value != expected.source_value
                || actual.value != expected.candidate_value
            {
                return Err("actual complete model readout mismatch".into());
            }
        }
        Ok(())
    });
    report["full_source_predict_attempts"] = json!(source_calls);
    report["full_candidate_predict_attempts"] = json!(candidate_calls);
    report["actual_full_readouts"] = json!(readouts);
    audit
}

fn publish(path: &Path, report: &Value) -> Result<Value, String> {
    if !path.is_absolute() {
        return Err("absolute owned output path required".into());
    }
    let serialize_start = Instant::now();
    let mut bytes = serde_json::to_vec_pretty(report).map_err(|error| error.to_string())?;
    bytes.push(b'\n');
    let serialize_wall_ns = elapsed(serialize_start);
    if bytes.len() > 4 * 1024 * 1024 {
        return Err("bounded comparison report exceeded".into());
    }
    let publish_start = Instant::now();
    let content_id = hex(Digest32::of_bytes(&bytes).as_array());
    // The outer driver preserves incomplete files and nonzero process exits.
    // No overwrite, truncation, automatic retry, or observation replacement.
    let mut file = File::options()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(|error| error.to_string())?;
    file.write_all(&bytes).map_err(|error| error.to_string())?;
    file.sync_all().map_err(|error| error.to_string())?;
    let parent = path.parent().ok_or("output has no parent")?;
    File::open(parent)
        .and_then(|directory| directory.sync_all())
        .map_err(|error| error.to_string())?;
    let publish_wall_ns = elapsed(publish_start);
    // These durations are emitted separately: do not reserialize the report to
    // insert its own serialization/publication time or subtract another run.
    Ok(json!({
        "report_path": path,
        "report_content_id": content_id,
        "report_bytes": bytes.len(),
        "serialization_wall_ns": serialize_wall_ns,
        "publication_and_identity_wall_ns": publish_wall_ns,
        "publication_complete": true,
    }))
}

fn selected_trial() -> Result<(), String> {
    let invocation_start = Instant::now();
    let case_id = std::env::var("HEPTA_HEAD_COMPARE_CASE").map_err(|error| error.to_string())?;
    let arm_name = std::env::var("HEPTA_HEAD_COMPARE_ARM").map_err(|error| error.to_string())?;
    let output = std::env::var("HEPTA_HEAD_COMPARE_OUTPUT").map_err(|error| error.to_string())?;
    let repetition = std::env::var("HEPTA_HEAD_COMPARE_REPETITION")
        .map_err(|error| error.to_string())?
        .parse::<usize>()
        .map_err(|error| error.to_string())?;
    let arm = match arm_name.as_str() {
        "Q" => Arm::Q,
        "G" => Arm::G,
        _ => return Err("unknown declared arm".into()),
    };
    let case_file: CaseFile =
        serde_json::from_str(cases::JSON).map_err(|error| error.to_string())?;
    let common = &case_file.common;
    if common.maximum_delta_l2.to_bits() != 0.015625_f64.to_bits()
        || common.maximum_constraint_residual_q24 != 0
        || common.gradient_step.to_bits() != 1.0_f64.to_bits()
        || common.gradient_maximum_updates != 4096
        || common.float_residual_limit.to_bits() != 1e-10_f64.to_bits()
        || common.repeat_count != 6
        || repetition >= common.repeat_count
    {
        return Err("frozen protocol constants differ".into());
    }
    let case = case_file
        .cases
        .iter()
        .find(|candidate| candidate.id == case_id)
        .ok_or("unknown declared case")?;
    let mut report = json!({
        "schema": "hepta.memory-head-fixed-feature-trial.v1",
        "case_id": case_id,
        "arm": arm_name,
        "repetition": repetition,
        "pid": std::process::id(),
        "base_source": "23d4fa4a5917475272c445976a004580cb9823a5",
        "cases_content_id": hex(Digest32::of_bytes(cases::JSON.as_bytes()).as_array()),
        "scope": "fixed feature head; synthetic exact targets; no production authority",
        "within_request_feature_cache": "separate and fully charged per arm",
        "uninvoked_service_paths": {"model_port": 0, "cell_owner": 0, "hia_backend": 0},
        "test_executable": std::env::current_exe().map_err(|error| error.to_string())?,
        "completed_prepared_rows": null,
        "optimizer": null,
        "optimizer_invocation_attempts": 0,
        "full_source_predict_attempts": 0,
        "full_candidate_predict_attempts": 0,
        "actual_full_readouts": [],
        "accepted": false,
    });
    let mut phases = Vec::new();
    let method_start = Instant::now();
    let outcome = execute(case, common, arm, &mut phases, &mut report);
    report["method_to_outcome_wall_ns"] = json!(elapsed(method_start));
    let planned = [
        "fixture_materialization",
        "source_decode",
        "prepare",
        "optimizer_composite",
        "integer_finalize_composite",
        "complete_model_audit",
    ];
    report["not_attempted_computational_phases"] = json!(
        planned
            .iter()
            .filter(|stage| !phases.iter().any(|phase| phase["stage"] == **stage))
            .map(|stage| json!({"stage": stage, "reason": "earlier stage refused"}))
            .collect::<Vec<_>>()
    );
    report["phases"] = json!(phases);
    match outcome {
        Ok(()) => {
            report["accepted"] = json!(true);
            report["terminal"] = json!("accepted_by_full_common_gate");
        }
        Err(failure) => {
            report["terminal"] = json!("refused");
            report["failure_stage"] = json!(failure.stage);
            report["failure"] = json!(failure.error);
        }
    }
    report["invocation_to_report_ready_wall_ns"] = json!(elapsed(invocation_start));
    let mut publication = publish(Path::new(&output), &report)?;
    publication["invocation_to_durable_report_wall_ns"] = json!(elapsed(invocation_start));
    println!("\nHEPTA_HEAD_COMPARISON_PUBLICATION_V1 {publication}");
    Ok(())
}

#[test]
#[ignore = "requires the separately reviewed fixed 96-invocation experiment protocol"]
fn fixed_feature_head_comparison_trial_v1() {
    if let Err(error) = selected_trial() {
        panic!("head comparison invocation failed: {error}");
    }
}
