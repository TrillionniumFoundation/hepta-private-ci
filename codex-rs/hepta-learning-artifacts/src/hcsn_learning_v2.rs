//! Non-BP origins for versioned HCSN parameter candidates.
//!
//! Admission binds the actual parameter bytes, method-specific solver trace,
//! evaluation and cost receipt to a host-admitted request. It establishes
//! consistency, not solver correctness, independent evaluation, source-use
//! permission, a performance gain or activation authority. No gradient or
//! issuer identity is synthesized. v1 remains exclusively task-loss BP.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactKind;
use crate::ArtifactPublicationReceiptV1;
use crate::HcsnParameterContractV2;
use crate::HcsnParameterFamilyV2;
use crate::LearningArtifactManifestV2;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::LearningArtifactPublishRequestV1;
use crate::ProvenanceModeV1;
use crate::hcsn_parameters_v2::HcsnParameterBlockV2;

const HANDOFF_MAGIC: &[u8] = b"hepta.hcsn.parameter-learning-handoff.v2\0";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnLearningRuleV2 {
    StoppedPathExpectationMaximization,
    ProtectedMinimaxEdit,
}

impl HcsnLearningRuleV2 {
    const fn tag(self) -> u8 {
        match self {
            Self::StoppedPathExpectationMaximization => 0,
            Self::ProtectedMinimaxEdit => 1,
        }
    }

    const fn family(self) -> HcsnParameterFamilyV2 {
        match self {
            Self::StoppedPathExpectationMaximization => {
                HcsnParameterFamilyV2::FixedFirstPassageDrift
            }
            Self::ProtectedMinimaxEdit => HcsnParameterFamilyV2::ProtectedLinearReadout,
        }
    }
}

/// Frozen by the admitted host job. Workers cannot redefine this binding.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLearningBindingV2 {
    pub operation_id: StableId,
    /// Includes source-use grants, owner/writer epochs, inputs and resource cap.
    pub request_digest: Digest32,
    pub training_code_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub graph_digest: Digest32,
    pub time_profile_digest: Digest32,
    pub base_checkpoint_digest: Digest32,
    pub dataset_digest: Digest32,
    pub objective_class_digest: Digest32,
    pub parameter_contract: HcsnParameterContractV2,
    pub rule: HcsnLearningRuleV2,
    pub target_generation: Generation,
    pub requested_updates: u64,
}

impl HcsnLearningBindingV2 {
    #[must_use]
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.hcsn.parameter-learning-binding.v2\0".to_vec();
        bytes.push(self.rule.tag());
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
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.target_generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.requested_updates.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLearningOutcomeV2 {
    pub rule: HcsnLearningRuleV2,
    pub binding_digest: Digest32,
    pub candidate_digest: Digest32,
    pub solver_trace_digest: Digest32,
    pub evaluation_digest: Digest32,
    pub receipt_digest: Digest32,
    pub completed_updates: u64,
}

/// Actual retained bytes, not claimed digests supplied without their records.
pub struct HcsnLearningEvidenceV2<'a> {
    pub solver_trace: &'a [u8],
    pub evaluation: &'a [u8],
    pub cost_receipt: &'a [u8],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnCandidateErrorV2 {
    InvalidHandoff,
    InvalidBinding,
    RequestMismatch,
    LearningRuleMismatch,
    IncompleteLearning,
    EvidenceMismatch,
    PayloadMismatch,
    ManifestMismatch,
    MissingLineage,
}

#[derive(Clone, Debug)]
pub struct PreparedHcsnPublicationV2 {
    request: LearningArtifactPublishRequestV1,
}

impl PreparedHcsnPublicationV2 {
    pub fn publish(
        self,
        owner: &mut LearningArtifactOwnerService,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        owner.publish(self.request)
    }
}

#[must_use]
pub fn encode_hcsn_handoff_v2(outcome: &HcsnLearningOutcomeV2) -> Vec<u8> {
    let mut bytes = HANDOFF_MAGIC.to_vec();
    bytes.push(outcome.rule.tag());
    for digest in [
        outcome.binding_digest,
        outcome.candidate_digest,
        outcome.solver_trace_digest,
        outcome.evaluation_digest,
        outcome.receipt_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&outcome.completed_updates.to_be_bytes());
    bytes
}

pub fn decode_hcsn_handoff_v2(bytes: &[u8]) -> Result<HcsnLearningOutcomeV2, HcsnCandidateErrorV2> {
    if bytes.len() != HANDOFF_MAGIC.len() + 1 + 5 * 32 + 8 || !bytes.starts_with(HANDOFF_MAGIC) {
        return Err(HcsnCandidateErrorV2::InvalidHandoff);
    }
    let rule = match bytes[HANDOFF_MAGIC.len()] {
        0 => HcsnLearningRuleV2::StoppedPathExpectationMaximization,
        1 => HcsnLearningRuleV2::ProtectedMinimaxEdit,
        _ => return Err(HcsnCandidateErrorV2::InvalidHandoff),
    };
    let start = HANDOFF_MAGIC.len() + 1;
    let mut digests = [Digest32::ZERO; 5];
    for (destination, chunk) in digests
        .iter_mut()
        .zip(bytes[start..start + 160].chunks_exact(32))
    {
        *destination = Digest32::from_array(
            chunk
                .try_into()
                .map_err(|_| HcsnCandidateErrorV2::InvalidHandoff)?,
        );
    }
    let completed_updates = u64::from_be_bytes(
        bytes[start + 160..]
            .try_into()
            .map_err(|_| HcsnCandidateErrorV2::InvalidHandoff)?,
    );
    Ok(HcsnLearningOutcomeV2 {
        rule,
        binding_digest: digests[0],
        candidate_digest: digests[1],
        solver_trace_digest: digests[2],
        evaluation_digest: digests[3],
        receipt_digest: digests[4],
        completed_updates,
    })
}

pub fn prepare_hcsn_publication_v2(
    expected: &HcsnLearningBindingV2,
    handoff: &[u8],
    evidence: HcsnLearningEvidenceV2<'_>,
    request: LearningArtifactPublishRequestV1,
) -> Result<PreparedHcsnPublicationV2, HcsnCandidateErrorV2> {
    if expected.requested_updates == 0
        || expected.parameter_contract.parameter_count().is_err()
        || [
            expected.request_digest,
            expected.training_code_digest,
            expected.runtime_tuple_digest,
            expected.graph_digest,
            expected.time_profile_digest,
            expected.base_checkpoint_digest,
            expected.dataset_digest,
            expected.objective_class_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
    {
        return Err(HcsnCandidateErrorV2::InvalidBinding);
    }
    let outcome = decode_hcsn_handoff_v2(handoff)?;
    if expected.rule.family() != expected.parameter_contract.family || outcome.rule != expected.rule
    {
        return Err(HcsnCandidateErrorV2::LearningRuleMismatch);
    }
    if outcome.binding_digest != expected.digest() || request.operation_id != expected.operation_id
    {
        return Err(HcsnCandidateErrorV2::RequestMismatch);
    }
    if outcome.completed_updates != expected.requested_updates {
        return Err(HcsnCandidateErrorV2::IncompleteLearning);
    }
    for (bytes, digest) in [
        (evidence.solver_trace, outcome.solver_trace_digest),
        (evidence.evaluation, outcome.evaluation_digest),
        (evidence.cost_receipt, outcome.receipt_digest),
    ] {
        if bytes.is_empty() || bytes.len() > 1024 * 1024 || Digest32::of_bytes(bytes) != digest {
            return Err(HcsnCandidateErrorV2::EvidenceMismatch);
        }
    }
    let manifest = &request.admission.validated_manifest.manifest;
    if Digest32::of_bytes(&request.payload) != outcome.candidate_digest
        || manifest.bytes_digest != outcome.candidate_digest
        || manifest.encoded_size_bytes != request.payload.len() as u64
        || HcsnParameterBlockV2::decode(&request.payload, expected.parameter_contract).is_err()
    {
        return Err(HcsnCandidateErrorV2::PayloadMismatch);
    }
    validate_hcsn_parameter_manifest_v2(expected, manifest)?;
    for digest in [
        outcome.solver_trace_digest,
        outcome.evaluation_digest,
        outcome.receipt_digest,
        Digest32::of_bytes(handoff),
    ] {
        if !manifest.lineage_digests.contains(&digest) {
            return Err(HcsnCandidateErrorV2::MissingLineage);
        }
    }
    Ok(PreparedHcsnPublicationV2 { request })
}

pub(crate) fn validate_hcsn_parameter_manifest_v2(
    expected: &HcsnLearningBindingV2,
    manifest: &LearningArtifactManifestV2,
) -> Result<(), HcsnCandidateErrorV2> {
    if expected.rule.family() != expected.parameter_contract.family
        || expected.requested_updates == 0
        || expected.parameter_contract.parameter_count().is_err()
        || manifest.kind != ArtifactKind::Parameters
        || manifest.provenance_mode != ProvenanceModeV1::DatasetDerived
        || manifest.generation != expected.target_generation
        || manifest.training_code_digest != expected.training_code_digest
        || manifest.runtime_tuple_digest != expected.runtime_tuple_digest
        || manifest.objective_class_digest != expected.objective_class_digest
        || manifest.source_dataset_digests != [expected.dataset_digest]
        || manifest.schema_profile_digest != HcsnParameterContractV2::schema_digest()
        || manifest.compatibility_digest != expected.parameter_contract.digest()
        || manifest.normalization_digest != expected.parameter_contract.normalization_digest
        || manifest.predecessor_ids.len() > 1
    {
        return Err(HcsnCandidateErrorV2::ManifestMismatch);
    }
    for digest in [
        expected.request_digest,
        expected.graph_digest,
        expected.time_profile_digest,
        expected.base_checkpoint_digest,
        expected.parameter_contract.feature_digest,
        expected.parameter_contract.dynamics_digest,
        expected.digest(),
    ] {
        if !manifest.lineage_digests.contains(&digest) {
            return Err(HcsnCandidateErrorV2::MissingLineage);
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "hcsn_learning_v2_tests.rs"]
mod tests;
