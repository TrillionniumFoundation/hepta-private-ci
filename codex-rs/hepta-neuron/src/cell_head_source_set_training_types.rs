//! Explicit strict SourceSet durable inputs and independent original grants.

use super::super::CellHeadTrainingAuthorizationReadbackV1;
use super::super::CellHeadTrainingCompletionV1;
use super::super::CellHeadTrainingErrorV1;
use crate::CellActionHeadBindingV1;
use crate::CellHeadArtifactV1;
use crate::CellUpdateRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub const CELL_HEAD_STRICT_SOURCE_SET_TRAINING_PROFILE_V1: &str =
    "cell-head-budgeted-strict-source-set-training-v1";

/// Separate retained material and canonical frame limits, never proposal/RSS.
/// Material may include 17 full i128 Gram/RHS sets (1,414,400 matrix bytes at
/// p=65,a=15,s=16) plus canonical rows/contexts/groups. The limits are explicitly
/// configurable up to 16 MiB and 64 MiB; decoder/clone/recovery temporaries,
/// accumulation/validation CPU, I/O and total process memory are host costs.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellHeadSourceSetTrainingBudgetV1 {
    pub maximum_material_bytes: u64,
    pub maximum_frame_payload_bytes: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub enum CellHeadSourceGrantRowKindV1 {
    Training,
    Retention,
}

/// An asserted assignment to a declared context, not an authenticated user.
#[derive(Clone, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub struct CellHeadSourceGrantRowV1 {
    pub kind: CellHeadSourceGrantRowKindV1,
    pub row_id: Digest32,
    pub context_digest: Digest32,
}

/// Host declaration identifying one original grant and all its assigned rows.
/// Multiple grants may cover one context or the same row; every declared grant
/// is independently checked. One grant may cover multiple contexts. The host
/// adapter must verify the actual ownership, complete required grant set, frozen
/// slice, scope, expiry and revocation. These public names grant no permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceGrantBindingV1 {
    pub owner_id: StableId,
    pub authorization_id: StableId,
    pub frozen_frontier: Digest32,
    pub rows: Vec<CellHeadSourceGrantRowV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceSetTrainingOwnerBindingV1 {
    pub budget: CellHeadSourceSetTrainingBudgetV1,
    pub training_owner_id: StableId,
    pub attempt_id: StableId,
    /// Independently bounded to 16 grants; this is not inferred from contexts.
    pub sources: Vec<CellHeadSourceGrantBindingV1>,
    pub update_owner_id: StableId,
    pub update_authorization_id: StableId,
}

/// Exact data-only observation, never a trusted Statistics/SourceSet or permit.
/// Full JSON contains all normalized contexts, scalar rows, i128 moments and
/// strict groups. Authenticated source adapters must inspect these contents and
/// their complete grant coverage, not merely trust an asserted union digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceSetTrainingInputsV1 {
    pub owner_budget: CellHeadSourceSetTrainingBudgetV1,
    pub request: CellUpdateRequestV1,
    pub parent: CellHeadArtifactV1,
    pub binding: CellActionHeadBindingV1,
    pub source_grants: Vec<CellHeadSourceGrantBindingV1>,
    pub material_observations: Vec<u8>,
}

pub struct CellHeadSourceSetTrainingUseV1<'a> {
    pub(super) owners: &'a CellHeadSourceSetTrainingOwnerBindingV1,
    pub(super) inputs: &'a CellHeadSourceSetTrainingInputsV1,
    pub(super) digest: Digest32,
}
impl CellHeadSourceSetTrainingUseV1<'_> {
    pub fn owners(&self) -> &CellHeadSourceSetTrainingOwnerBindingV1 {
        self.owners
    }
    pub fn inputs(&self) -> &CellHeadSourceSetTrainingInputsV1 {
        self.inputs
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

#[derive(Debug, Eq, PartialEq)]
pub struct CellHeadSourceSetTrainingPreviewV1 {
    pub(super) owners: CellHeadSourceSetTrainingOwnerBindingV1,
    pub(super) inputs: CellHeadSourceSetTrainingInputsV1,
    pub(super) digest: Digest32,
}
impl CellHeadSourceSetTrainingPreviewV1 {
    pub fn owners(&self) -> &CellHeadSourceSetTrainingOwnerBindingV1 {
        &self.owners
    }
    pub fn inputs(&self) -> &CellHeadSourceSetTrainingInputsV1 {
        &self.inputs
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

/// Authenticated original owners, not caller-supplied receipt validation.
/// `read_source_use` is invoked for every canonical original grant, both at
/// admission and again before fit. It must verify actual row/context ownership,
/// the complete required permissions and current policy, including holdout use.
/// A context/grant name or matching aggregate hash is insufficient.
///
/// The new model operation must authorize this strict moments-backed fit and
/// persist its outcome inside the mandatory consumer closure at most once.
/// Existing raw ModelUpdate adapters do not automatically authorize this API.
/// Preprocessing/preview already needs host source permission and independent
/// resource accounting. Sequential owner reads are not atomic revocation.
pub trait CellHeadSourceSetTrainingAuthorizationOwnerV1 {
    fn read_source_use(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        grant: &CellHeadSourceGrantBindingV1,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, CellHeadTrainingErrorV1>;
    fn read_model_update(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, CellHeadTrainingErrorV1>;
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        consume: impl FnOnce(
            CellHeadTrainingAuthorizationReadbackV1,
        ) -> Result<T, CellHeadTrainingErrorV1>,
    ) -> Result<T, CellHeadTrainingErrorV1>;
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceSetTrainingAdmissionV1 {
    pub inputs: CellHeadSourceSetTrainingInputsV1,
    pub use_digest: Digest32,
    pub source_uses: Vec<CellHeadTrainingAuthorizationReadbackV1>,
    pub model_update: CellHeadTrainingAuthorizationReadbackV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadSourceSetTrainingStatusV1 {
    Empty,
    AdmittedUnknown(Box<CellHeadSourceSetTrainingAdmissionV1>),
    Completed {
        admission: Box<CellHeadSourceSetTrainingAdmissionV1>,
        completion: Box<CellHeadTrainingCompletionV1>,
    },
}
