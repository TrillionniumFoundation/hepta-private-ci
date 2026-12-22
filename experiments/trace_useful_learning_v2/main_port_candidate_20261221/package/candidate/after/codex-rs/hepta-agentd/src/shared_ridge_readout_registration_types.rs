//! Native-owned registered readout types. Serialized identities are observations.
use super::RidgeReadoutBindingV1;
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutReceiptV1;
use super::RidgeReadoutSlotV1;
use super::cold::LoadedSharedRidgeReadoutCandidateV3;
use super::fit::RidgeReadoutFitErrorV1;
use super::publication::RidgeReadoutPublicationErrorV3;
use crate::DescendantRidgeReplayHostV2;
use crate::LoadedSharedRidgeReadoutCandidateV4;
use crate::RidgeReadoutPublicationErrorV4;
use crate::SharedRidgeCellErrorV1;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::ArtifactSelectionError;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;

/// Host configuration / original trusted-bootstrap identity, never authority.
/// Cold opening recomputes it from native files and current durable owners.
/// A new process need not retain a previous process's Arc or pointer address.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutRegistrationIdentityV1 {
    pub namespace_digest: Digest32,
    pub file_pair_digest: Digest32,
    pub original_binding: RidgeReadoutBindingV1,
    pub ledger_identity_digest: Digest32,
    pub selector_trust_digest: Digest32,
    pub artifact_trust_digest: Digest32,
    pub artifact_storage_binding: Digest32,
}
/// Current model CAS. Inference tail growth does not change this observation;
/// genuine writer epoch changes and adoption do.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredRidgeReadoutVersionV1 {
    pub(super) namespace_digest: Digest32,
    pub(super) active_binding_digest: Digest32,
    pub(super) head_digest: Digest32,
    pub(super) epoch: u64,
}
impl RegisteredRidgeReadoutVersionV1 {
    pub fn namespace_digest(&self) -> Digest32 {
        self.namespace_digest
    }
    pub fn head_digest(&self) -> Digest32 {
        self.head_digest
    }
    pub fn epoch(&self) -> u64 {
        self.epoch
    }
}
/// Only actual host entry points construct this owner. Decoded records and
/// namespace strings cannot construct it. The Ledger borrow fixes the actual
/// process-local instance; fixed native files retain the durable identity.
pub struct RegisteredRidgeReadoutOwnerV1<'ledger> {
    pub(super) slot: RidgeReadoutSlotV1,
    pub(super) ledger: &'ledger LedgerWriter,
    pub(super) selector: ArtifactSelectionVerifierV1,
    pub(super) identity: RidgeReadoutRegistrationIdentityV1,
    pub(super) g3: Option<(
        DescendantRidgeReplayHostV2,
        LoadedSharedRidgeReadoutCandidateV3,
    )>,
    pub(super) g4: Option<(DescendantRidgeReplayHostV2, LoadedSharedRidgeReadoutCandidateV4)>,
}
#[derive(Debug, thiserror::Error)]
pub enum RegisteredRidgeReadoutErrorV1 {
    #[error("registered readout state: {0}")]
    Readout(#[from] RidgeReadoutErrorV1),
    #[error("registered readout source: {0}")]
    Source(#[from] SharedRidgeCellErrorV1),
    #[error("registered readout candidate: {0}")]
    Candidate(#[from] RidgeReadoutPublicationErrorV3),
    #[error("registered readout generation-four candidate: {0}")]
    CandidateV4(Box<RidgeReadoutPublicationErrorV4>),
    #[error("registered readout numerical candidate: {0}")]
    Fit(#[from] RidgeReadoutFitErrorV1),
    #[error("registered readout selection: {0}")]
    Selection(#[from] ArtifactSelectionError),
    #[error("registered readout artifact owner: {0}")]
    ArtifactOwner(#[from] LearningArtifactOwnerServiceError),
    #[error("registered readout native binding: {0}")]
    Binding(&'static str),
    #[error("registered readout requires original host registration")]
    RegistrationRequired,
    #[error("registered readout already registered")]
    AlreadyRegistered,
    #[error("registered readout g2 is retired")]
    RetiredG2,
    #[error("registered readout g3 is retired")]
    RetiredG3,
    #[error("registered readout committed but consumer unavailable: {source}")]
    CommittedUnavailable {
        receipt: Box<RidgeReadoutReceiptV1>,
        source: Box<RegisteredRidgeReadoutErrorV1>,
    },
    #[error("registered readout publication acknowledged but consumer unavailable: {source}")]
    PublishedUnavailable {
        receipt: Box<ArtifactPublicationReceiptV1>,
        source: Box<RegisteredRidgeReadoutErrorV1>,
    },
}

impl From<RidgeReadoutPublicationErrorV4> for RegisteredRidgeReadoutErrorV1 {
    fn from(source: RidgeReadoutPublicationErrorV4) -> Self {
        Self::CandidateV4(Box::new(source))
    }
}
