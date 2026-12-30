//! Observations at the durable training owner boundary, never use capabilities.

use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellActionHeadBindingV1;
use crate::CellActionHeadTrainingSpecV1;
use crate::CellExecutionError;
use crate::CellHeadArtifactV1;
use crate::CellHeadUpdateAttemptReceiptV1;
use crate::CellUpdateRequestV1;

/// The host pins the original attempt and two independent authorization owners.
/// Possession of these names or their matching hashes grants no permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadTrainingOwnerBindingV1 {
    pub training_owner_id: StableId,
    pub attempt_id: StableId,
    pub source_owner_id: StableId,
    pub source_authorization_id: StableId,
    pub update_owner_id: StableId,
    pub update_authorization_id: StableId,
}

/// Actual learner inputs retained as data. Observation bytes contain row values
/// and targets, not serialized SharedFeatureBatch capabilities. There is no API
/// that reconstructs a learner or a private batch from this record.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadTrainingInputsV1 {
    pub request: CellUpdateRequestV1,
    pub parent: CellHeadArtifactV1,
    pub binding: CellActionHeadBindingV1,
    pub supervision: CellActionHeadTrainingSpecV1,
    pub dataset_observations: Vec<u8>,
}

/// Complete, validated intent for an external owner to review before issuing an
/// exact lease. This contains observations only: no authority read, admission,
/// numerical attempt or live permit occurs when it is constructed. It cannot be
/// submitted in place of the authorization owner required by `admit`.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadTrainingPreviewV1 {
    pub(crate) owners: CellHeadTrainingOwnerBindingV1,
    pub(crate) inputs: CellHeadTrainingInputsV1,
    pub(crate) use_digest: Digest32,
}

impl CellHeadTrainingPreviewV1 {
    pub fn owners(&self) -> &CellHeadTrainingOwnerBindingV1 {
        &self.owners
    }

    pub fn inputs(&self) -> &CellHeadTrainingInputsV1 {
        &self.inputs
    }

    /// Validated numerical intent only; no permission is implied by this name.
    pub fn fit_profile(&self) -> &'static str {
        if super::dual_material::is_dual(&self.inputs) {
            crate::CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1
        } else {
            crate::CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1
        }
    }

    pub fn use_digest(&self) -> Digest32 {
        self.use_digest
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// A direct observation returned by the authenticated original owner's adapter.
/// Public copies are not signed evidence and cannot be submitted as permissions.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadTrainingAuthorizationReadbackV1 {
    pub owner_id: StableId,
    pub authorization_id: StableId,
    pub revision: u64,
    /// This conservative profile requires source-use current_frontier to equal
    /// the request's frozen source_frontier, and all observations to stay exactly
    /// equal until run. A harmless append or policy revision that changes this
    /// observation also refuses the original permit. Frozen cuts and evolving
    /// current policy are not made interchangeable; a more permissive profile
    /// needs an explicit authenticated proof of continued use at the frozen cut.
    pub current_frontier: Digest32,
    pub authorization_digest: Digest32,
    pub use_digest: Digest32,
}

/// Borrowed complete input, constructed only by the durable attempt owner.
/// Implementations must inspect the actual rows and their admitted target law;
/// equality with a caller-claimed digest alone does not authorize their use.
pub struct CellHeadTrainingUseV1<'a> {
    pub(crate) owners: &'a CellHeadTrainingOwnerBindingV1,
    pub(crate) inputs: &'a CellHeadTrainingInputsV1,
    pub(crate) digest: Digest32,
}

impl CellHeadTrainingUseV1<'_> {
    pub fn owners(&self) -> &CellHeadTrainingOwnerBindingV1 {
        self.owners
    }
    pub fn inputs(&self) -> &CellHeadTrainingInputsV1 {
        self.inputs
    }
    /// Validated numerical intent only; no permission is implied by this name.
    pub fn fit_profile(&self) -> &'static str {
        if super::dual_material::is_dual(self.inputs) {
            crate::CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1
        } else {
            crate::CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1
        }
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

/// Host-owned live adapters, not a verifier for caller-supplied receipts.
///
/// Source Replay permission and permission to update this exact model are
/// distinct. Each method must read its authenticated original owner's current
/// scope, revision, revocation and expiry state and refuse unavailable/withdrawn
/// authority. The complete rows, source interpretation, parent, target law and
/// budget must be allowed. A source-only Memory grant cannot authorize an update.
///
/// No production adapter is supplied here. Hosts must not replace either method
/// with a raw caller boolean, unsigned stored receipt or fixture policy. A
/// successful observation authorizes only this start; later artifact use still
/// needs current withdrawal/adoption checks owned by the host.
/// Sequential reads across owners are not an atomic revocation transaction: a
/// grant may change after the read. A fit that started still has an original
/// attempt fact to retain, even when subsequent artifact use is withdrawn.
pub trait CellHeadTrainingAuthorizationOwnerV1 {
    fn read_source_use(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, CellHeadTrainingErrorV1>;

    fn read_model_update(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, CellHeadTrainingErrorV1>;
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadTrainingAdmissionV1 {
    pub inputs: CellHeadTrainingInputsV1,
    pub use_digest: Digest32,
    pub source_use: CellHeadTrainingAuthorizationReadbackV1,
    pub model_update: CellHeadTrainingAuthorizationReadbackV1,
}

/// Exact original attempt and canonical artifact readback, including errors and
/// NoUpdate. It grants no activation, publication, reward or fresh use authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadTrainingCompletionV1 {
    pub attempt: CellHeadUpdateAttemptReceiptV1,
    pub artifact: Option<CellHeadArtifactV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadTrainingStatusV1 {
    Empty,
    /// The owner cannot infer whether numerical work started or finished. Cold
    /// readback never mints the original live permit or automatically refits.
    AdmittedUnknown(Box<CellHeadTrainingAdmissionV1>),
    Completed {
        admission: Box<CellHeadTrainingAdmissionV1>,
        completion: Box<CellHeadTrainingCompletionV1>,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadTrainingErrorV1 {
    InvalidInput,
    ContextMismatch,
    CapacityExceeded,
    AttemptAlreadyAdmitted,
    SourceUseDenied,
    ModelUpdateDenied,
    AuthorizationUnavailable,
    AuthorizationChanged,
    OwnerUnavailable,
    CommitUncertain,
    JournalCorrupt,
    AcknowledgedHistoryMissing,
    Learner(CellExecutionError),
}

impl fmt::Display for CellHeadTrainingErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CellHeadTrainingErrorV1 {}

impl From<CellExecutionError> for CellHeadTrainingErrorV1 {
    fn from(error: CellExecutionError) -> Self {
        Self::Learner(error)
    }
}
