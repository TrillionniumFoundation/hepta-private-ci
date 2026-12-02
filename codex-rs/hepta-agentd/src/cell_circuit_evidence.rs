//! Canonical data evidence for a witnessed Observe Cell and typed Decide head.
//! Capture validates data; the caller authenticates the actual producing owner.

use codex_hepta_neuron::CellActionHeadAttemptV1;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellWitnessedCheckpointV1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

#[path = "cell_circuit_evidence_codec.rs"]
mod codec;
pub(crate) use codec::failure;

pub const CELL_CIRCUIT_OBSERVATION_PROFILE_V1: &str = "cell-circuit-activation-observation-v1";
pub const CELL_CIRCUIT_ATTEMPT_PROFILE_V1: &str = "cell-circuit-dense-head-attempt-v1";
pub const MAX_CELL_CIRCUIT_EVIDENCE_BYTES_V1: usize = 65_536;

#[derive(Clone, Debug, Eq, PartialEq, thiserror::Error)]
pub enum CellCircuitEvidenceErrorV1 {
    #[error("Cell Circuit evidence byte limit")]
    ByteLimit,
    #[error("Cell Circuit evidence encoding")]
    Encoding,
    #[error("Cell Circuit evidence semantic mismatch")]
    Semantic,
    #[error("Cell Circuit evidence digest mismatch")]
    Digest,
    #[error("Cell Circuit evidence is not canonical")]
    NonCanonical,
}

/// Necessary activation projection and source commitments, not a full checkpoint.
/// Neither a digest nor a deserialized observation authenticates a source owner.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellCircuitObservationV1 {
    pub profile: String,
    pub agent_id: String,
    pub cell_id: String,
    pub run_id: String,
    pub principal_digest: [u8; 32],
    pub definition_digest: [u8; 32],
    pub source_frontier: [u8; 32],
    pub writer_epoch: u64,
    pub revision: u64,
    pub journal_header_digest: [u8; 32],
    pub shared_frame_sequence: u64,
    pub shared_frame_digest: [u8; 32],
    pub checkpoint_digest: [u8; 32],
    pub checkpoint_sequence: u64,
    pub checkpoint_monotonic_micros: u64,
    pub operation_id: String,
    pub semantic_request_digest: [u8; 32],
    pub operation_digest: [u8; 32],
    pub model_output_digest: [u8; 32],
    pub bundle_digest: [u8; 32],
    pub activation_q24: Vec<i64>,
    pub input_digest: [u8; 32],
    pub authority: u8,
    pub semantic_digest: [u8; 32],
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellCircuitFeaturesV1 {
    pub feature_digest: [u8; 32],
    pub values_q24: Vec<i64>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellCircuitSuccessV1 {
    pub action_logits_q24: Vec<i64>,
    pub value_q24: i64,
    pub uncertainty_q24: i64,
    pub abstain: bool,
    pub action_digest: [u8; 32],
}

/// Versioned finite stage/code with bounded diagnostic data; never an A error.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellCircuitFailureV1 {
    pub stage: u8,
    pub code: u8,
    pub detail: String,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellCircuitCostV1 {
    pub encoder_owner_attempts: u64,
    pub head_attempts: u64,
    pub elapsed_nanos: u128,
}

/// Evidence values cannot reconstruct a SharedFeatureBatch or execution authority.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellCircuitAttemptV1 {
    pub profile: String,
    pub head_binding_digest: [u8; 32],
    pub head_artifact_digest: [u8; 32],
    pub head_cell_id: String,
    pub head_generation: u64,
    pub head_digest: [u8; 32],
    pub source_profile_digest: [u8; 32],
    pub source_input_width: usize,
    pub feature_generation: u64,
    pub feature_space_digest: [u8; 32],
    pub feature_width: usize,
    pub candidate_ids: Vec<String>,
    pub request_digest: Option<[u8; 32]>,
    pub features: Option<CellCircuitFeaturesV1>,
    pub success: Option<CellCircuitSuccessV1>,
    pub failure: Option<CellCircuitFailureV1>,
    pub cost: CellCircuitCostV1,
    pub authority: u8,
    pub semantic_digest: [u8; 32],
}

impl CellCircuitObservationV1 {
    /// The caller must obtain this value through the real admitted evidence owner.
    pub fn capture(source: &CellWitnessedCheckpointV1) -> Result<Self, CellCircuitEvidenceErrorV1> {
        let snapshot = &source.partition_snapshot;
        let receipt = &source.receipt;
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellCircuitEvidenceErrorV1::Semantic)?;
        let activation = source
            .activation_q24()
            .ok_or(CellCircuitEvidenceErrorV1::Semantic)?;
        if receipt.scope != snapshot.scope
            || receipt.source_frontier != snapshot.source_frontier
            || receipt.checkpoint_after != checkpoint.digest()
            || !(5..=256).contains(&activation.len())
        {
            return Err(CellCircuitEvidenceErrorV1::Semantic);
        }
        Self {
            profile: CELL_CIRCUIT_OBSERVATION_PROFILE_V1.into(),
            agent_id: snapshot.scope.agent_id.to_string(),
            cell_id: snapshot.scope.cell_id.to_string(),
            run_id: snapshot.scope.run_id.to_string(),
            principal_digest: snapshot.scope.principal_digest.into_array(),
            definition_digest: snapshot.definition_digest.into_array(),
            source_frontier: snapshot.source_frontier.into_array(),
            writer_epoch: snapshot.writer_epoch,
            revision: snapshot.revision,
            journal_header_digest: source.journal_header_digest.into_array(),
            shared_frame_sequence: source.shared_frame_anchor.sequence,
            shared_frame_digest: source.shared_frame_anchor.checkpoint_digest.into_array(),
            checkpoint_digest: checkpoint.digest().into_array(),
            checkpoint_sequence: checkpoint.sequence(),
            checkpoint_monotonic_micros: checkpoint.monotonic_micros(),
            operation_id: receipt.operation_id.to_string(),
            semantic_request_digest: receipt.semantic_request_digest.into_array(),
            operation_digest: receipt.operation_digest.into_array(),
            model_output_digest: receipt.model_output_digest.into_array(),
            bundle_digest: receipt.bundle_digest.into_array(),
            activation_q24: activation.to_vec(),
            input_digest: canonical_shared_encoder_input_digest_v1(activation).into_array(),
            authority: receipt.authority.flags().wire_mask(),
            semantic_digest: [0; 32],
        }
        .seal()
    }
}

impl CellCircuitAttemptV1 {
    /// Classification of validated evidence, not proof of backend quiescence.
    /// Neither an unknown dispatch nor a refusal to reuse that owner is a
    /// terminal numerical failure that may complete a Circuit decision.
    pub fn dispatch_is_unresolved(&self) -> bool {
        self.failure
            .as_ref()
            .is_some_and(|failure| matches!((failure.stage, failure.code), (2, 18) | (0, 3)))
    }

    pub fn capture(
        binding: &CellActionHeadBindingV1,
        attempt: &CellActionHeadAttemptV1,
    ) -> Result<Self, CellCircuitEvidenceErrorV1> {
        if attempt.binding_digest != binding.binding_digest
            || !(1..=16).contains(&binding.spec.candidate_ids.len())
            || attempt
                .features
                .as_ref()
                .is_some_and(|f| f.values_q24.len() > 4096)
            || attempt.outcome.as_ref().is_ok_and(|o| {
                o.action_logits_q24.len() > 16
                    || o.cell_id != binding.head_cell_id
                    || o.head_digest != binding.head_digest
            })
        {
            return Err(CellCircuitEvidenceErrorV1::Semantic);
        }
        let (success, failure) = match &attempt.outcome {
            Ok(output) => (
                Some(CellCircuitSuccessV1 {
                    action_logits_q24: output.action_logits_q24.to_vec(),
                    value_q24: output.value_q24,
                    uncertainty_q24: output.uncertainty_q24,
                    abstain: output.abstain,
                    action_digest: output.action_digest.into_array(),
                }),
                None,
            ),
            Err(error) => (None, Some(failure(error)?)),
        };
        Self {
            profile: CELL_CIRCUIT_ATTEMPT_PROFILE_V1.into(),
            head_binding_digest: binding.binding_digest.into_array(),
            head_artifact_digest: binding.spec.artifact_digest.into_array(),
            head_cell_id: binding.head_cell_id.to_string(),
            head_generation: binding.head_generation.get(),
            head_digest: binding.head_digest.into_array(),
            source_profile_digest: binding.spec.source_profile_digest.into_array(),
            source_input_width: binding.spec.source_input_width,
            feature_generation: binding.feature_generation.get(),
            feature_space_digest: binding.feature_space_digest.into_array(),
            feature_width: binding.feature_width,
            candidate_ids: binding
                .spec
                .candidate_ids
                .iter()
                .map(ToString::to_string)
                .collect(),
            request_digest: attempt.request_digest.map(Digest32::into_array),
            features: attempt.features.as_ref().map(|f| CellCircuitFeaturesV1 {
                feature_digest: f.feature_digest.into_array(),
                values_q24: f.values_q24.to_vec(),
            }),
            success,
            failure,
            cost: CellCircuitCostV1 {
                encoder_owner_attempts: attempt.cost.encoder_owner_attempts,
                head_attempts: attempt.cost.head_attempts,
                elapsed_nanos: attempt.cost.elapsed_nanos,
            },
            authority: attempt.authority.flags().wire_mask(),
            semantic_digest: [0; 32],
        }
        .seal()
    }
}

#[cfg(test)]
#[path = "cell_circuit_evidence_tests.rs"]
mod tests;
