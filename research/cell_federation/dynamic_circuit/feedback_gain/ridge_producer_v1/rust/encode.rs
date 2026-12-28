//! Lossless evidence encoding for the original public numerical result.
use codex_hepta_neuron::MemoryCellArtifactV1;
use codex_hepta_neuron::MemoryCellRidgeObjectiveV1;
use codex_hepta_neuron::MemoryCellRidgeProposalReceiptV1;
use codex_hepta_neuron::MemoryCellRidgeSnapshotV1;
use codex_hepta_neuron::MEMORY_CELL_RIDGE_PROFILE_V1;
use codex_hepta_neuron::MEMORY_CELL_RIDGE_SOLVER_PROFILE_V1;
use codex_hepta_types::Digest32;
use serde_json::json;
use serde_json::Value;

pub fn artifact(value: &MemoryCellArtifactV1) -> Value {
    json!({"weights_digest": value.digest().to_string(),
        "head_digest": value.head_digest().to_string(),
        "input_dimension": value.input_dimension(), "hidden_width": value.hidden_width(),
        "output_bits": value.output_bits(), "port_output_width": value.output_width()})
}

pub fn snapshot(value: &MemoryCellRidgeSnapshotV1) -> Value {
    json!({"epoch_binding": value.epoch_binding.to_string(),
        "contribution_set": value.contribution_set.to_string(), "revision": value.revision,
        "active_identities": value.active_identities, "lifetime_identities": value.lifetime_identities,
        "statistics_bytes": value.statistics_bytes})
}

fn bits(value: f64) -> String {
    format!("{:016x}", value.to_bits())
}

fn objective(value: &MemoryCellRidgeObjectiveV1) -> Value {
    json!({"data": value.data.to_string(), "anchor": value.anchor.to_string(),
           "total": value.total.to_string()})
}

pub fn limits() -> Value {
    json!({"lambda_raw": 16777216, "observation_weight": 1, "identity_capacity": 1,
        "maximum_delta_l2_binary64_hex": bits(3.0 / 4096.0),
        "maximum_raw_logit_delta_q24": 16384,
        "maximum_constraint_residual_q24": 8192,
        "minimum_objective_improvement": "402653184",
        "maximum_native_public_calls": 7, "maximum_full_predictions": 1,
        "maximum_ridge_proposals": 1,
        "internal_counts_are_source_derived_not_release_telemetry": true})
}

pub fn receipt(value: &MemoryCellRidgeProposalReceiptV1) -> Value {
    let constraints = value
        .integer_constraints
        .iter()
        .map(|row| {
            json!({
                "input_digest": row.input_digest.to_string(),
                "source_logits_q24": row.source_logits_q24,
                "target_logits_q24": row.target_logits_q24,
                "candidate_logits_q24": row.candidate_logits_q24,
                "source_value": row.source_value, "candidate_value": row.candidate_value,
                "maximum_absolute_residual_q24": row.maximum_absolute_residual_q24,
            })
        })
        .collect::<Vec<_>>();
    let bound = &value.head_bound;
    json!({
        "request_digest": value.request_digest.to_string(),
        "state": snapshot(&value.state),
        "anchor_digest": value.anchor_digest.to_string(),
        "active_digest": value.active_digest.to_string(),
        "active_generation": value.active_generation,
        "candidate_digest": value.candidate_digest.to_string(),
        "hard_guard_request_digest": value.hard_guard_request_digest.to_string(),
        "anchor_objective": objective(&value.anchor_objective),
        "active_objective": objective(&value.active_objective),
        "candidate_objective": objective(&value.candidate_objective),
        "float_delta_l2_binary64_hex": bits(value.float_delta_l2),
        "quantized_delta_l2_binary64_hex": bits(value.quantized_delta_l2),
        "head_bound": {
            "source_weights_digest": bound.source_weights_digest.to_string(),
            "candidate_weights_digest": bound.candidate_weights_digest.to_string(),
            "quantization_digest": bound.quantization_digest.to_string(),
            "drive_profile_digest": bound.drive_profile_digest.to_string(),
            "raw_logit_delta_bound_q24": bound.raw_logit_delta_bound_q24,
            "drive_delta_bound_q24": bound.drive_delta_bound_q24,
        },
        "integer_constraints": constraints,
        "solver": {
            "feature_width_with_bias": value.solver.feature_width_with_bias,
            "output_bits": value.solver.output_bits,
            "maximum_relative_residual_binary64_hex": bits(value.solver.maximum_relative_residual),
            "factor_wall_nanos": value.solver.factor_wall_nanos.to_string(),
            "solve_wall_nanos": value.solver.solve_wall_nanos.to_string(),
            "diagnostic_wall_nanos": value.solver.diagnostic_wall_nanos.to_string(),
        },
        "prepare_guards_wall_nanos": value.prepare_guards_wall_nanos.to_string(),
        "finalize_wall_nanos": value.finalize_wall_nanos.to_string(),
        "objective_wall_nanos": value.objective_wall_nanos.to_string(),
        "total_wall_nanos": value.total_wall_nanos.to_string(),
        "ridge_profile_digest": Digest32::of_bytes(MEMORY_CELL_RIDGE_PROFILE_V1).to_string(),
        "solver_profile_digest": Digest32::of_bytes(MEMORY_CELL_RIDGE_SOLVER_PROFILE_V1).to_string(),
        "f64_encoding": "16-lowercase-hex-binary64-bits",
        "wide_integer_encoding": "canonical-base10-string",
        "phase_wall_times_are_not_process_cpu": true,
    })
}
