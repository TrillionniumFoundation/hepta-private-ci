//! Read-only conversion and descriptive evaluation of an original completion.
//! Declared evaluation provenance is data, not independent-source authentication.

use std::collections::BTreeSet;

use codex_hepta_head_candidate_research::decode_head_v1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::TemporalCreditJournalV1;
use crate::TemporalCreditOwnerBindingV1;
use crate::TemporalCreditStatusV1;

/// Sum of squared action-logit and value errors; uncertainty is never a target.
pub const SCALAR_CREDIT_EVALUATION_PROFILE_V1: &str =
    "hepta.scalar-credit.paired-action-value-sse-q48.v1";

/// Caller pins; the baseline must be the original material's source head.
/// These declarations do not establish permission, fresh data or independence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScalarCreditHandoffBindingV1 {
    pub attempt_id: StableId,
    pub material_canonical_digest: Digest32,
    pub candidate_payload_digest: Digest32,
    pub baseline_head_digest: Digest32,
    pub declared_evaluator_id: StableId,
    pub evaluation_digest: Digest32,
    pub metric_digest: Digest32,
}

/// Two real encoder-owner batches at their respective head generations.
/// Targets are action logits followed by value, in signed Q24.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScalarCreditEvaluationSampleV1 {
    pub row_id: Digest32,
    pub source_receipt_digest: Digest32,
    pub baseline_features: SharedFeatureBatchV1,
    pub candidate_features: SharedFeatureBatchV1,
    pub targets_q24: Vec<i64>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScalarCreditPairedEvaluationV1 {
    pub binding: ScalarCreditHandoffBindingV1,
    pub rows: usize,
    pub target_values: usize,
    pub baseline_squared_error_q48: u128,
    pub candidate_squared_error_q48: u128,
    pub baseline_maximum_absolute_error_q24: u64,
    pub candidate_maximum_absolute_error_q24: u64,
    pub authority: AuthorityPosture,
}

/// Data only: no fit receipt, live permit, publication, selection or adoption.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScalarCreditHeadHandoffV1 {
    pub owners: TemporalCreditOwnerBindingV1,
    pub training_use_digest: Digest32,
    /// Digests of canonical re-encodings, not of the journal's framing bytes.
    pub material_canonical_digest: Digest32,
    pub completion_canonical_digest: Digest32,
    pub source_payload_digest: Digest32,
    pub source_head_digest: Digest32,
    pub candidate_payload_digest: Digest32,
    pub native_payload_digest: Digest32,
    /// The HEPTACH1 and native JSON encodings reconstruct this same head.
    pub semantic_head_digest: Digest32,
    pub native_payload: Vec<u8>,
    pub evaluation: ScalarCreditPairedEvaluationV1,
}

/// Pin the ordered, bounded evaluation inputs, labels and metric. This verifies
/// structural consistency only; it cannot establish statistical independence.
pub fn scalar_credit_evaluation_digest_v1(
    samples: &[ScalarCreditEvaluationSampleV1],
) -> Result<Digest32, E> {
    if !(1..=64).contains(&samples.len()) {
        return Err(E::CapacityExceeded);
    }
    let mut bytes = SCALAR_CREDIT_EVALUATION_PROFILE_V1.as_bytes().to_vec();
    bytes.extend_from_slice(&(samples.len() as u64).to_be_bytes());
    let mut ids = BTreeSet::new();
    for sample in samples {
        let baseline = &sample.baseline_features;
        let candidate = &sample.candidate_features;
        if sample.row_id.is_zero()
            || sample.source_receipt_digest.is_zero()
            || !ids.insert(sample.row_id)
            || !(1..=64).contains(&baseline.feature_vector_q24().len())
            || !(2..=17).contains(&sample.targets_q24.len())
            || baseline.input_digest() != candidate.input_digest()
            || baseline.encoder_digest() != candidate.encoder_digest()
            || baseline.feature_vector_q24() != candidate.feature_vector_q24()
            || sample
                .targets_q24
                .iter()
                .any(|value| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(value))
        {
            return Err(E::InvalidInput);
        }
        bytes.extend_from_slice(sample.row_id.as_array());
        bytes.extend_from_slice(sample.source_receipt_digest.as_array());
        for batch in [baseline, candidate] {
            let request_id = batch.request_id().as_str().as_bytes();
            bytes.extend_from_slice(&(request_id.len() as u64).to_be_bytes());
            bytes.extend_from_slice(request_id);
            bytes.extend_from_slice(&batch.generation().get().to_be_bytes());
            bytes.extend_from_slice(batch.encoder_digest().as_array());
            bytes.extend_from_slice(batch.input_digest().as_array());
            bytes.extend_from_slice(batch.feature_digest().as_array());
            bytes.extend_from_slice(&(batch.feature_vector_q24().len() as u64).to_be_bytes());
            for value in batch.feature_vector_q24() {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
        bytes.extend_from_slice(&(sample.targets_q24.len() as u64).to_be_bytes());
        for value in &sample.targets_q24 {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
    Ok(Digest32::of_bytes(&bytes))
}

impl<W: AnchorWitnessStore> TemporalCreditJournalV1<W> {
    /// Read the original durable Completed, decode both real heads, then evaluate
    /// supplied batches. No learner, credit, authority owner or mutating store API
    /// is entered. Known training-source overlap is rejected; absence of such
    /// overlap does not authenticate a holdout split or justify a quality gate.
    pub fn read_candidate_handoff(
        &mut self,
        binding: &ScalarCreditHandoffBindingV1,
        samples: &[ScalarCreditEvaluationSampleV1],
    ) -> Result<ScalarCreditHeadHandoffV1, E> {
        let TemporalCreditStatusV1::Completed {
            admission,
            completion,
        } = self.readback()?
        else {
            return Err(E::ContextMismatch);
        };
        let material = &admission.material;
        completion.validate(material)?;
        let Ok(CellUpdateOutcomeV1::Candidate(candidate)) = &completion.attempt.result else {
            return Err(E::ContextMismatch);
        };
        let material_canonical_digest = Digest32::of_bytes(&material.to_bytes()?);
        if binding.attempt_id != self.owners.attempt_id
            || binding.material_canonical_digest != material_canonical_digest
            || binding.candidate_payload_digest != candidate.candidate_artifact_digest
            || binding.baseline_head_digest != material.source.source_head_digest
            || binding.evaluation_digest != scalar_credit_evaluation_digest_v1(samples)?
            || binding.metric_digest
                != Digest32::of_bytes(SCALAR_CREDIT_EVALUATION_PROFILE_V1.as_bytes())
        {
            return Err(E::ContextMismatch);
        }
        let payload = completion
            .candidate_payload
            .as_ref()
            .ok_or(E::ContextMismatch)?;
        let head = decode_head_v1(payload, candidate.candidate_artifact_digest)
            .map_err(|_| E::InvalidInput)?;
        let baseline = decode_head_v1(&material.payload, material.source.source_payload_digest)
            .map_err(|_| E::InvalidInput)?;
        let native_payload = CellHeadArtifactV1::from_head(head.clone())
            .to_bytes()
            .map_err(|_| E::InvalidInput)?;
        // Exercise the consumer's strict native decoder, not a relabeled head.
        let native =
            CellHeadArtifactV1::from_bytes(&native_payload).map_err(|_| E::InvalidInput)?;
        if native.head() != &head {
            return Err(E::ContextMismatch);
        }
        let mut evaluation = ScalarCreditPairedEvaluationV1 {
            binding: binding.clone(),
            rows: samples.len(),
            target_values: samples.len() * (head.action_width() + 1),
            baseline_squared_error_q48: 0,
            candidate_squared_error_q48: 0,
            baseline_maximum_absolute_error_q24: 0,
            candidate_maximum_absolute_error_q24: 0,
            authority: AuthorityPosture::DENY_ALL,
        };
        for sample in samples {
            if sample.targets_q24.len() != head.action_width() + 1
                || material
                    .rows
                    .iter()
                    .any(|row| row.source_receipt_digest == sample.source_receipt_digest)
            {
                return Err(E::ContextMismatch);
            }
            let before = baseline
                .evaluate(&sample.baseline_features)
                .map_err(|_| E::ContextMismatch)?;
            let after = native
                .head()
                .evaluate(&sample.candidate_features)
                .map_err(|_| E::ContextMismatch)?;
            for ((old, new), target) in before
                .action_logits_q24
                .iter()
                .chain(std::iter::once(&before.value_q24))
                .zip(
                    after
                        .action_logits_q24
                        .iter()
                        .chain(std::iter::once(&after.value_q24)),
                )
                .zip(&sample.targets_q24)
            {
                let old_error = (i128::from(*old) - i128::from(*target)).unsigned_abs();
                let new_error = (i128::from(*new) - i128::from(*target)).unsigned_abs();
                // At most 64 * 17 values, each error <= 16 * 2^24.
                evaluation.baseline_squared_error_q48 += old_error * old_error;
                evaluation.candidate_squared_error_q48 += new_error * new_error;
                evaluation.baseline_maximum_absolute_error_q24 = evaluation
                    .baseline_maximum_absolute_error_q24
                    .max(old_error as u64);
                evaluation.candidate_maximum_absolute_error_q24 = evaluation
                    .candidate_maximum_absolute_error_q24
                    .max(new_error as u64);
            }
        }
        Ok(ScalarCreditHeadHandoffV1 {
            owners: self.owners.clone(),
            training_use_digest: admission.use_digest,
            material_canonical_digest,
            completion_canonical_digest: Digest32::of_bytes(&completion.to_bytes(material)?),
            source_payload_digest: material.source.source_payload_digest,
            source_head_digest: baseline.head_digest(),
            candidate_payload_digest: candidate.candidate_artifact_digest,
            native_payload_digest: Digest32::of_bytes(&native_payload),
            semantic_head_digest: native.head().head_digest(),
            native_payload,
            evaluation,
        })
    }
}
