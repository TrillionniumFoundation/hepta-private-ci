//! Bounded, non-authorizing parameter materialization contracts.
//!
//! Structural proposal and manifest checks do not authenticate admission,
//! CURRENT, evidence producers, or independent selection. Host code must pin
//! the adapter and obtain those authorities before any later publication.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterCandidateV2;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_plasticity::verify_parameter_proposal_v2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

// Bound work before the existing verifier clones its public input vectors.
const MAX_PAYLOAD_BYTES: usize = 64 * 1024;
const MAX_CANDIDATES: usize = 32;
const MAX_DELTAS: usize = 4096;
const MAX_LAYERS: usize = 256;

/// Borrowed input whose private fields retain the exact verified proposal and
/// candidate. The supplied digest is a caller pin, not an admission credential.
#[derive(Debug)]
pub struct ParameterMaterializationInputV1<'a> {
    proposal: &'a ParameterProposalV2,
    candidate: &'a ParameterCandidateV2,
    baseline_manifest: &'a ArtifactManifest,
    baseline_manifest_v2: &'a ValidatedArtifactManifestV2,
    baseline_bytes: &'a [u8],
}

impl<'a> ParameterMaterializationInputV1<'a> {
    pub fn new(
        proposal: &'a ParameterProposalV2,
        expected_proposal_digest: Digest32,
        candidate_id: &StableId,
        baseline_manifest: &'a ArtifactManifest,
        baseline_manifest_v2: &'a ValidatedArtifactManifestV2,
        baseline_bytes: &'a [u8],
        now: u64,
    ) -> Result<Self, ParameterMaterializationErrorV1> {
        use ParameterMaterializationErrorV1 as Error;

        let manifest = &baseline_manifest_v2.manifest;
        if baseline_bytes.is_empty()
            || baseline_bytes.len() > MAX_PAYLOAD_BYTES
            || proposal.candidates.len() > MAX_CANDIDATES
            || proposal.norm_profile.layers.len() > MAX_LAYERS
            || proposal
                .candidates
                .iter()
                .any(|candidate| candidate.norm_metrics.layers.len() > MAX_LAYERS)
            || manifest.source_dataset_digests.len() > 64
            || manifest.lineage_digests.len() > 1024
            || manifest.predecessor_ids.len() > 64
        {
            return Err(Error::InputLimit);
        }
        let total_deltas = proposal
            .candidates
            .iter()
            .try_fold(/*init*/ 0_usize, |total, candidate| {
                total.checked_add(candidate.parameter_deltas.len())
            })
            .ok_or(Error::InputLimit)?;
        if total_deltas > MAX_DELTAS {
            return Err(Error::InputLimit);
        }
        if expected_proposal_digest.is_zero()
            || expected_proposal_digest != proposal.proposal_digest
        {
            return Err(Error::ProposalPin);
        }
        verify_parameter_proposal_v2(proposal).map_err(|_| Error::InvalidProposal)?;
        let candidate = proposal
            .candidates
            .iter()
            .find(|candidate| &candidate.candidate_id == candidate_id)
            .ok_or(Error::UnknownCandidate)?;
        // The validated wrapper has public fields; revalidate it before use.
        let validated = validate_artifact_manifest_v2(manifest.clone(), now)
            .map_err(|_| Error::InvalidManifest)?;
        if &validated != baseline_manifest_v2 {
            return Err(Error::ManifestMismatch);
        }
        let predecessor_id = match manifest.predecessor_ids.as_slice() {
            [predecessor] => Some(predecessor.clone()),
            _ => None,
        };
        let expected_manifest = ArtifactManifest {
            artifact_id: manifest.artifact_id.clone(),
            kind: manifest.kind,
            generation: manifest.generation,
            predecessor_id,
            content_digest: manifest.bytes_digest,
            objective_digest: manifest.objective_class_digest,
            support_digest: validated.manifest_digest,
            producer_id: manifest.producer_id.clone(),
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
        };
        if &expected_manifest != baseline_manifest {
            return Err(Error::ManifestMismatch);
        }
        if !matches!(
            manifest.kind,
            ArtifactKind::Model | ArtifactKind::Parameters
        ) {
            return Err(Error::UnsupportedArtifactKind);
        }
        if manifest.generation != proposal.baseline_generation
            || manifest.bytes_digest != proposal.selected_artifact_digest
            || manifest.bytes_digest != Digest32::of_bytes(baseline_bytes)
            || manifest.encoded_size_bytes != baseline_bytes.len() as u64
        {
            return Err(Error::BaselineMismatch);
        }
        Ok(Self {
            proposal,
            candidate,
            baseline_manifest,
            baseline_manifest_v2,
            baseline_bytes,
        })
    }

    pub fn proposal(&self) -> &ParameterProposalV2 {
        self.proposal
    }

    pub fn candidate(&self) -> &ParameterCandidateV2 {
        self.candidate
    }

    pub fn baseline_bytes(&self) -> &[u8] {
        self.baseline_bytes
    }

    pub fn is_no_change(&self) -> bool {
        self.candidate.kind == ParameterCandidateKindV2::NoChange
    }
}

/// A host-selected numeric adapter. Implementations must validate their exact
/// coordinate profile and recompute norm denominators from baseline bytes.
/// Returning bytes grants no publication, selection, or execution authority.
pub trait ParameterMaterializerV1: Send + Sync {
    fn profile_digest(&self) -> Digest32;
    fn maximum_payload_bytes(&self) -> usize;
    fn materialize_bytes(
        &self,
        input: &ParameterMaterializationInputV1<'_>,
    ) -> Result<Vec<u8>, ParameterMaterializationErrorV1>;
}

/// Immutable output of the common wrapper around a trusted host adapter.
/// This is a numeric record, not a transferable authorization token.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterMaterializationOutcomeV1 {
    payload: Vec<u8>,
    receipt: ParameterMaterializationReceiptV1,
}

impl ParameterMaterializationOutcomeV1 {
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }

    pub fn receipt(&self) -> &ParameterMaterializationReceiptV1 {
        &self.receipt
    }
}

/// Binds the original proposal digest and candidate ID; there is no separate
/// candidate digest in ParameterProposalV2. All fields are immutable.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterMaterializationReceiptV1 {
    profile_digest: Digest32,
    proposal_digest: Digest32,
    candidate_id: StableId,
    candidate_kind: ParameterCandidateKindV2,
    norm_profile_digest: Digest32,
    baseline_artifact_id: StableId,
    baseline_manifest_digest: Digest32,
    baseline_content_digest: Digest32,
    baseline_generation: Generation,
    output_digest: Digest32,
    output_generation: Generation,
    encoded_size_bytes: u64,
}

impl ParameterMaterializationReceiptV1 {
    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }

    pub fn proposal_digest(&self) -> Digest32 {
        self.proposal_digest
    }

    pub fn candidate_id(&self) -> &StableId {
        &self.candidate_id
    }

    pub fn candidate_kind(&self) -> ParameterCandidateKindV2 {
        self.candidate_kind
    }

    pub fn norm_profile_digest(&self) -> Digest32 {
        self.norm_profile_digest
    }

    pub fn baseline_artifact_id(&self) -> &StableId {
        &self.baseline_artifact_id
    }

    pub fn baseline_manifest_digest(&self) -> Digest32 {
        self.baseline_manifest_digest
    }

    pub fn baseline_content_digest(&self) -> Digest32 {
        self.baseline_content_digest
    }

    pub fn baseline_generation(&self) -> Generation {
        self.baseline_generation
    }

    pub fn output_digest(&self) -> Digest32 {
        self.output_digest
    }

    pub fn output_generation(&self) -> Generation {
        self.output_generation
    }

    pub fn encoded_size_bytes(&self) -> u64 {
        self.encoded_size_bytes
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// Validate the adapter's envelope and bind its returned bytes to the input.
/// Adapter identity is host configuration, not a caller-selected authority.
pub fn materialize_parameter_candidate_v1(
    materializer: &dyn ParameterMaterializerV1,
    input: ParameterMaterializationInputV1<'_>,
) -> Result<ParameterMaterializationOutcomeV1, ParameterMaterializationErrorV1> {
    use ParameterMaterializationErrorV1 as Error;

    let maximum = materializer.maximum_payload_bytes();
    let profile_digest = materializer.profile_digest();
    if maximum == 0 || maximum > MAX_PAYLOAD_BYTES || input.baseline_bytes.len() > maximum {
        return Err(Error::InputLimit);
    }
    if profile_digest.is_zero() {
        return Err(Error::UnsupportedProfile);
    }
    let payload = materializer.materialize_bytes(&input)?;
    if payload.is_empty() || payload.len() > maximum {
        return Err(Error::OutputMismatch);
    }
    let output_digest = Digest32::of_bytes(&payload);
    if output_digest.is_zero() {
        return Err(Error::OutputMismatch);
    }
    let output_generation = if input.is_no_change() {
        if payload.as_slice() != input.baseline_bytes {
            return Err(Error::OutputMismatch);
        }
        input.proposal.baseline_generation
    } else {
        if output_digest == input.proposal.selected_artifact_digest {
            return Err(Error::OutputMismatch);
        }
        input.proposal.candidate_generation
    };
    let receipt = ParameterMaterializationReceiptV1 {
        profile_digest,
        proposal_digest: input.proposal.proposal_digest,
        candidate_id: input.candidate.candidate_id.clone(),
        candidate_kind: input.candidate.kind,
        norm_profile_digest: input.proposal.norm_profile.profile_digest,
        baseline_artifact_id: input.baseline_manifest.artifact_id.clone(),
        baseline_manifest_digest: input.baseline_manifest_v2.manifest_digest,
        baseline_content_digest: input.proposal.selected_artifact_digest,
        baseline_generation: input.proposal.baseline_generation,
        output_digest,
        output_generation,
        encoded_size_bytes: payload.len() as u64,
    };
    Ok(ParameterMaterializationOutcomeV1 { payload, receipt })
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ParameterMaterializationErrorV1 {
    InputLimit,
    ProposalPin,
    InvalidProposal,
    UnknownCandidate,
    InvalidManifest,
    ManifestMismatch,
    UnsupportedArtifactKind,
    BaselineMismatch,
    UnsupportedProfile,
    InvalidPayload,
    CellMismatch,
    NormMismatch,
    UnsupportedCoordinate,
    ZeroDelta,
    InexactDelta,
    ParameterBound,
    Arithmetic,
    OutputMismatch,
}

impl fmt::Display for ParameterMaterializationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for ParameterMaterializationErrorV1 {}
