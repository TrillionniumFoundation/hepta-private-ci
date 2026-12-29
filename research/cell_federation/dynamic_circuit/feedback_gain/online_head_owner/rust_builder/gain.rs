//! Derive the complete sixteen-vertex family from the actual borrowed tensors.
use codex_hepta_neuron::MemoryFeedbackGainV1;
use codex_hepta_neuron::MEMORY_CELL_Q12_PROFILE_V1;
use codex_hepta_neuron::MEMORY_FEEDBACK_ERROR_DENOMINATOR_V1;
use codex_hepta_neuron::MEMORY_FEEDBACK_GAIN_PROFILE_V1;
use codex_hepta_types::Digest32;
use serde_json::json;
use serde_json::Value;

use crate::binding::Loaded;
use crate::journal::Api;
use crate::journal::Journal;
use crate::wire::COEFFICIENTS;

fn value(report: &MemoryFeedbackGainV1<'_>) -> Value {
    let vertices = report
        .vertices_q24()
        .iter()
        .map(|row| row.to_vec())
        .collect::<Vec<_>>();
    let raw_vertices = report
        .vertices_q24()
        .iter()
        .flatten()
        .flat_map(|word| word.to_le_bytes())
        .collect::<Vec<_>>();
    let errors = report
        .physical_error_numerators()
        .iter()
        .map(u128::to_string)
        .collect::<Vec<_>>();
    json!({
        "weights_digest": report.artifact().digest().to_string(),
        "function_digest": report.function_digest().to_string(),
        "coefficients": report.coefficients(),
        "anchor_q24": report.anchor_q24(),
        "products": report.memory_products(),
        "noise": report.memory_noise_sums(),
        "vertices_q24": vertices,
        "vertices_digest": Digest32::of_bytes(&raw_vertices).to_string(),
        "vertices_digest_encoding": "row-major-u64le",
        "profile": {"weights_q24": report.common_profile().weights_q24(),
                    "kappa_q24": report.common_profile().kappa_q24()},
        "physical_error_numerators": errors,
        "physical_error_denominator": MEMORY_FEEDBACK_ERROR_DENOMINATOR_V1.to_string(),
        "gain_profile_digest": Digest32::of_bytes(MEMORY_FEEDBACK_GAIN_PROFILE_V1).to_string(),
        "q12_profile_digest": Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1).to_string(),
        "native_vertices_checked": 16,
        "physical_weight_for_native_word_q": 1,
    })
}

pub fn derive(loaded: &Loaded, anchor: [i32; 4], journal: &mut Journal) -> Result<Value, String> {
    let (call_id, report) = journal.call(
        Api::FeedbackGain,
        json!({"role": loaded.binding["role"],
            "weights_digest": loaded.artifact().digest().to_string(),
            "coefficients": COEFFICIENTS, "anchor_q24": anchor}),
        || MemoryFeedbackGainV1::derive(loaded.artifact(), COEFFICIENTS, anchor),
        value,
    )?;
    Ok(json!({"call_id": call_id, "returned": value(&report)}))
}
