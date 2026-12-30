//! Exact source semantics for the supported Sparse/Q24 single-head profile.
//! Head values/generation and calibration measurements are separate components.
//! These bytes neither construct a next-generation runtime nor map readout rows
//! to the model port's distinct drive/prediction contract.
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;

use super::TerminalHeadSuccessorErrorV1;

pub struct TerminalHeadSourceProfilesV1 {
    pub numeric: Vec<u8>,
    pub output: Vec<u8>,
    pub state: Vec<u8>,
}

/// Encode actual, validated Sparse definition semantics without substituting
/// model identities or copying a fixture's kernel defaults. Excluding bundle,
/// head values and generation avoids circular pins and describes the preserved
/// transition law; the exact definition pin still binds those identities.
pub fn terminal_head_source_profiles_v1(
    definition: &CellDefinitionV1,
    head: &CellHeadV1,
) -> Result<TerminalHeadSourceProfilesV1, TerminalHeadSuccessorErrorV1> {
    definition.semantic_digest()?;
    let runtime = &definition.runtime;
    if runtime.head_digest != head.head_digest()
        || runtime.encoder_digest != head.encoder_digest()
        || runtime.generation != head.generation()
        || definition.cell_id != *head.cell_id()
        || runtime.input_feature_dimension != head.input_width()
        || definition.candidates.len() != head.action_width()
    {
        return Err(TerminalHeadSuccessorErrorV1::Binding(
            "source profile definition/head",
        ));
    }
    let mut numeric = b"hepta.agentd.sparse-single-head-numeric.v1\0".to_vec();
    numeric.extend_from_slice(b"signed-q24;checked-i128-affine-accumulation;divide-toward-zero;reject-overflow-and-range\0");
    numeric.extend_from_slice(&MAX_CELL_HEAD_Q24_V1.to_be_bytes());
    for digest in [
        runtime.quantization_digest,
        runtime.normalization_digest,
        runtime.preprocessor_digest,
    ] {
        numeric.extend_from_slice(digest.as_array());
    }
    let mut output = b"hepta.agentd.sparse-single-head-output.v1\0".to_vec();
    output.extend_from_slice(b"sorted-head-action-rows,value,nonnegative-uncertainty;abstain-if-uncertainty-above-threshold;cell-activation-map-is-separate;no-drive-prediction-adapter\0");
    output.extend_from_slice(&head.abstain_threshold_q24().to_be_bytes());
    for size in [
        head.input_width(),
        head.action_width(),
        runtime.state_width,
        runtime.modulator_dimension,
    ] {
        output.extend_from_slice(&(size as u64).to_be_bytes());
    }
    let mut candidates = definition.candidates.iter().enumerate().collect::<Vec<_>>();
    candidates.sort_by(|left, right| left.1.candidate_id.cmp(&right.1.candidate_id));
    for (priority, candidate) in candidates {
        let id = candidate.candidate_id.as_str().as_bytes();
        output.extend_from_slice(&(id.len() as u32).to_be_bytes());
        output.extend_from_slice(id);
        // Cell::decide_cell retains original definition order for equal scores.
        output.extend_from_slice(&(priority as u64).to_be_bytes());
        output.extend_from_slice(&(candidate.activation_index as u64).to_be_bytes());
        output.push(match candidate.kind {
            CellCandidateKindV1::Action => 0,
            CellCandidateKindV1::Abstain => 1,
            CellCandidateKindV1::SlowPath => 2,
        });
    }
    let native = &definition.native;
    let mut state = b"hepta.agentd.sparse-state-semantics.v1\0".to_vec();
    state.extend_from_slice(b"q24-sparse-v1;scope-and-config-bound-checkpoint;temporal-activation-activity-threshold-eligibility;generation-change-requires-owner-cutover\0");
    state.extend_from_slice(definition.state_schema_digest.as_array());
    state.extend_from_slice(native.normalization_digest.as_array());
    for value in [
        native.width as i64,
        native.top_k as i64,
        native.temporal_decay_q24,
        native.inhibition_gain_q24,
        native.activity_decay_q24,
        native.target_activity_q24,
        native.threshold_rate_q24,
        native.threshold_min_q24,
        native.threshold_max_q24,
        native.eligibility_decay_q24,
    ] {
        state.extend_from_slice(&value.to_be_bytes());
    }
    let mut edges = native.inhibition.clone();
    edges.sort();
    state.extend_from_slice(&(edges.len() as u32).to_be_bytes());
    for edge in edges {
        state.extend_from_slice(&(edge.source as u64).to_be_bytes());
        state.extend_from_slice(&(edge.target as u64).to_be_bytes());
        state.extend_from_slice(&edge.weight_q24.to_be_bytes());
    }
    Ok(TerminalHeadSourceProfilesV1 {
        numeric,
        output,
        state,
    })
}
