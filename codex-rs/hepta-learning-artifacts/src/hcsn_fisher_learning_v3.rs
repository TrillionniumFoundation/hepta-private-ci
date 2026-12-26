//! Persistent Call/Put candidates from bounded observed-Fisher iterations.
//!
//! The family, separate-RN arithmetic and adaptive completion have their own
//! wire domains. Retained evidence establishes consistency, not convergence of
//! the saved best point, compiler refinement or authority to activate a model.
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactKind;
use crate::ArtifactPublicationReceiptV1;
use crate::HcsnCoupledContractV3;
use crate::LearningArtifactManifestV2;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::LearningArtifactPublishRequestV1;
use crate::ProvenanceModeV1;
use crate::hcsn_coupled_parameters_v3::HcsnCoupledBlockV3;

const HANDOFF_MAGIC: &[u8] = b"hepta.hcsn.coupled-fisher-handoff.v3\0";

/// Host-admitted BoundedObservedFisher request. Limits are upper bounds,
/// unlike V2's exact requested update count. Parity identifies actual evidence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnFisherBindingV3 {
    pub operation_id: StableId,
    pub request_digest: Digest32,
    pub training_code_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub graph_digest: Digest32,
    pub time_profile_digest: Digest32,
    pub base_checkpoint_digest: Digest32,
    pub dataset_digest: Digest32,
    pub objective_class_digest: Digest32,
    pub parameter_contract: HcsnCoupledContractV3,
    pub native_parity_digest: Digest32,
    pub target_generation: Generation,
    pub max_updates: u64,
    pub max_full_filter_calls: u64,
}

impl HcsnFisherBindingV3 {
    fn validate(&self) -> Result<(), HcsnFisherCandidateErrorV3> {
        if !(1..=4096).contains(&self.max_updates)
            || !(1..=1_000_000).contains(&self.max_full_filter_calls)
            || self.parameter_contract.validate().is_err()
            || [
                self.request_digest,
                self.training_code_digest,
                self.runtime_tuple_digest,
                self.graph_digest,
                self.time_profile_digest,
                self.base_checkpoint_digest,
                self.dataset_digest,
                self.objective_class_digest,
                self.native_parity_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err(HcsnFisherCandidateErrorV3::InvalidBinding);
        }
        Ok(())
    }

    #[must_use]
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.hcsn.bounded-observed-fisher-binding.v3\0".to_vec();
        for digest in [
            Digest32::of_bytes(self.operation_id.as_str().as_bytes()),
            self.request_digest,
            self.training_code_digest,
            self.runtime_tuple_digest,
            self.graph_digest,
            self.time_profile_digest,
            self.base_checkpoint_digest,
            self.dataset_digest,
            self.objective_class_digest,
            self.parameter_contract.digest(),
            self.native_parity_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [
            self.target_generation.get(),
            self.max_updates,
            self.max_full_filter_calls,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

/// This version accepts the recorded `stationarity_at_iterate` stop only.
/// Selected-best parameters retain their own separately bound evaluation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnFisherOutcomeV3 {
    pub binding_digest: Digest32,
    pub candidate_digest: Digest32,
    pub solver_trace_digest: Digest32,
    pub evaluation_digest: Digest32,
    pub cost_receipt_digest: Digest32,
    pub native_parity_digest: Digest32,
    pub completed_updates: u64,
    pub full_filter_attempts: u64,
}

pub struct HcsnFisherEvidenceV3<'a> {
    pub solver_trace: &'a [u8],
    pub evaluation: &'a [u8],
    pub cost_receipt: &'a [u8],
    pub native_parity: &'a [u8],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnFisherCandidateErrorV3 {
    InvalidHandoff,
    InvalidBinding,
    RequestMismatch,
    InvalidCompletion,
    EvidenceMismatch,
    PayloadMismatch,
    ManifestMismatch,
    MissingLineage,
}

#[derive(Clone, Debug)]
pub struct PreparedHcsnFisherPublicationV3 {
    request: LearningArtifactPublishRequestV1,
}

impl PreparedHcsnFisherPublicationV3 {
    pub fn publish(
        self,
        owner: &mut LearningArtifactOwnerService,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        owner.publish(self.request)
    }
}

#[must_use]
pub fn encode_hcsn_fisher_handoff_v3(outcome: &HcsnFisherOutcomeV3) -> Vec<u8> {
    let mut bytes = HANDOFF_MAGIC.to_vec();
    // Explicit method 0 = BoundedObservedFisher; stop 0 = stationarity_at_iterate.
    bytes.extend_from_slice(&[0, 0]);
    for digest in [
        outcome.binding_digest,
        outcome.candidate_digest,
        outcome.solver_trace_digest,
        outcome.evaluation_digest,
        outcome.cost_receipt_digest,
        outcome.native_parity_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&outcome.completed_updates.to_be_bytes());
    bytes.extend_from_slice(&outcome.full_filter_attempts.to_be_bytes());
    bytes
}

pub fn decode_hcsn_fisher_handoff_v3(
    bytes: &[u8],
) -> Result<HcsnFisherOutcomeV3, HcsnFisherCandidateErrorV3> {
    let start = HANDOFF_MAGIC.len() + 2;
    if bytes.len() != start + 6 * 32 + 16
        || !bytes.starts_with(HANDOFF_MAGIC)
        || bytes[HANDOFF_MAGIC.len()..start] != [0, 0]
    {
        return Err(HcsnFisherCandidateErrorV3::InvalidHandoff);
    }
    let mut digests = [Digest32::ZERO; 6];
    for (destination, chunk) in digests
        .iter_mut()
        .zip(bytes[start..start + 192].chunks_exact(32))
    {
        *destination = Digest32::from_array(
            chunk
                .try_into()
                .map_err(|_| HcsnFisherCandidateErrorV3::InvalidHandoff)?,
        );
    }
    let completed_updates = u64::from_be_bytes(
        bytes[start + 192..start + 200]
            .try_into()
            .map_err(|_| HcsnFisherCandidateErrorV3::InvalidHandoff)?,
    );
    let full_filter_attempts = u64::from_be_bytes(
        bytes[start + 200..]
            .try_into()
            .map_err(|_| HcsnFisherCandidateErrorV3::InvalidHandoff)?,
    );
    Ok(HcsnFisherOutcomeV3 {
        binding_digest: digests[0],
        candidate_digest: digests[1],
        solver_trace_digest: digests[2],
        evaluation_digest: digests[3],
        cost_receipt_digest: digests[4],
        native_parity_digest: digests[5],
        completed_updates,
        full_filter_attempts,
    })
}

pub fn prepare_hcsn_fisher_publication_v3(
    expected: &HcsnFisherBindingV3,
    handoff: &[u8],
    evidence: HcsnFisherEvidenceV3<'_>,
    request: LearningArtifactPublishRequestV1,
) -> Result<PreparedHcsnFisherPublicationV3, HcsnFisherCandidateErrorV3> {
    expected.validate()?;
    let outcome = decode_hcsn_fisher_handoff_v3(handoff)?;
    if outcome.binding_digest != expected.digest() || request.operation_id != expected.operation_id
    {
        return Err(HcsnFisherCandidateErrorV3::RequestMismatch);
    }
    if outcome.completed_updates > expected.max_updates
        || outcome.full_filter_attempts > expected.max_full_filter_calls
        || outcome.full_filter_attempts
            < outcome
                .completed_updates
                .saturating_mul(2)
                .saturating_add(1)
    {
        return Err(HcsnFisherCandidateErrorV3::InvalidCompletion);
    }
    if outcome.native_parity_digest != expected.native_parity_digest {
        return Err(HcsnFisherCandidateErrorV3::EvidenceMismatch);
    }
    for (bytes, digest) in [
        (evidence.solver_trace, outcome.solver_trace_digest),
        (evidence.evaluation, outcome.evaluation_digest),
        (evidence.cost_receipt, outcome.cost_receipt_digest),
        (evidence.native_parity, outcome.native_parity_digest),
    ] {
        if bytes.is_empty() || bytes.len() > 1024 * 1024 || Digest32::of_bytes(bytes) != digest {
            return Err(HcsnFisherCandidateErrorV3::EvidenceMismatch);
        }
    }
    let manifest = &request.admission.validated_manifest.manifest;
    if Digest32::of_bytes(&request.payload) != outcome.candidate_digest
        || manifest.bytes_digest != outcome.candidate_digest
        || manifest.encoded_size_bytes != request.payload.len() as u64
        || HcsnCoupledBlockV3::decode(&request.payload, expected.parameter_contract).is_err()
    {
        return Err(HcsnFisherCandidateErrorV3::PayloadMismatch);
    }
    validate_hcsn_fisher_manifest_v3(expected, manifest)?;
    for digest in [
        outcome.solver_trace_digest,
        outcome.evaluation_digest,
        outcome.cost_receipt_digest,
        outcome.native_parity_digest,
        Digest32::of_bytes(handoff),
    ] {
        if !manifest.lineage_digests.contains(&digest) {
            return Err(HcsnFisherCandidateErrorV3::MissingLineage);
        }
    }
    Ok(PreparedHcsnFisherPublicationV3 { request })
}

pub(crate) fn validate_hcsn_fisher_manifest_v3(
    expected: &HcsnFisherBindingV3,
    manifest: &LearningArtifactManifestV2,
) -> Result<(), HcsnFisherCandidateErrorV3> {
    expected.validate()?;
    if manifest.kind != ArtifactKind::Parameters
        || manifest.provenance_mode != ProvenanceModeV1::DatasetDerived
        || manifest.generation != expected.target_generation
        || manifest.training_code_digest != expected.training_code_digest
        || manifest.runtime_tuple_digest != expected.runtime_tuple_digest
        || manifest.objective_class_digest != expected.objective_class_digest
        || manifest.source_dataset_digests != [expected.dataset_digest]
        || manifest.schema_profile_digest != HcsnCoupledContractV3::schema_digest()
        || manifest.compatibility_digest != expected.parameter_contract.digest()
        || manifest.normalization_digest != expected.parameter_contract.normalization_digest
        || manifest.predecessor_ids.len() > 1
    {
        return Err(HcsnFisherCandidateErrorV3::ManifestMismatch);
    }
    for digest in [
        expected.request_digest,
        expected.graph_digest,
        expected.time_profile_digest,
        expected.base_checkpoint_digest,
        expected.parameter_contract.feature_digest,
        expected.parameter_contract.dynamics_digest,
        expected.native_parity_digest,
        expected.digest(),
    ] {
        if !manifest.lineage_digests.contains(&digest) {
            return Err(HcsnFisherCandidateErrorV3::MissingLineage);
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "hcsn_fisher_v3_tests.rs"]
mod tests;
