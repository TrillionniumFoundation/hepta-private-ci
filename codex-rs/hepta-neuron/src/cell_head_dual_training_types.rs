//! Historical records and original-owner borrow boundaries; none are grants.
use super::super::CellHeadTrainingAuthorizationReadbackV1 as Observation;
use super::super::CellHeadTrainingErrorV1 as E;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualFeatureBindingV1;
use crate::CellHeadDualUpdateAttemptReceiptV1;
use crate::CellHeadDualUpdateRequestV1;
use crate::CellHeadSourceGrantBindingV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub const CELL_HEAD_STRICT_DUAL_SOURCE_TRAINING_PROFILE_V1: &str =
    "cell-head-budgeted-strict-dual-source-training-v1";

/// Complete rows <=1MiB independently of solver shape; frame <=64MiB.
/// Decode/clone temporaries and original store I/O remain bounded host costs.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellHeadDualTrainingBudgetV1 {
    pub maximum_material_bytes: u64,
    pub maximum_frame_payload_bytes: u64,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualTrainingOwnerBindingV1 {
    pub budget: CellHeadDualTrainingBudgetV1,
    pub training_owner_id: StableId,
    pub attempt_id: StableId,
    pub sources: Vec<CellHeadSourceGrantBindingV1>,
    pub update_owner_id: StableId,
    pub update_authorization_id: StableId,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualTrainingInputsV1 {
    pub owner_budget: CellHeadDualTrainingBudgetV1,
    pub request: CellHeadDualUpdateRequestV1,
    pub parent: CellHeadArtifactV1,
    pub binding: CellHeadDualFeatureBindingV1,
    pub source_grants: Vec<CellHeadSourceGrantBindingV1>,
    pub material_observations: Vec<u8>,
}
pub struct CellHeadDualTrainingUseV1<'a> {
    pub(super) owners: &'a CellHeadDualTrainingOwnerBindingV1,
    pub(super) inputs: &'a CellHeadDualTrainingInputsV1,
    pub(super) digest: Digest32,
}
impl CellHeadDualTrainingUseV1<'_> {
    pub fn owners(&self) -> &CellHeadDualTrainingOwnerBindingV1 {
        self.owners
    }
    pub fn inputs(&self) -> &CellHeadDualTrainingInputsV1 {
        self.inputs
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}
#[derive(Debug, Eq, PartialEq)]
pub struct CellHeadDualTrainingPreviewV1 {
    pub(super) owners: CellHeadDualTrainingOwnerBindingV1,
    pub(super) inputs: CellHeadDualTrainingInputsV1,
    pub(super) digest: Digest32,
}
impl CellHeadDualTrainingPreviewV1 {
    pub fn owners(&self) -> &CellHeadDualTrainingOwnerBindingV1 {
        &self.owners
    }
    pub fn inputs(&self) -> &CellHeadDualTrainingInputsV1 {
        &self.inputs
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

/// Every original source and model result is retained independently. The data
/// may describe a refusal; a caller-provided successful vector grants nothing.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualTrainingCurrentObservationsV1 {
    pub sources: Vec<Result<Observation, E>>,
    pub model_update: Result<Observation, E>,
}

/// Host-supplied original current checks. Implementations must inspect actual
/// full rows/grants, original current policy, expiry and exact registry state;
/// call every declared source even when another fails. Public copies or bools
/// cannot substitute. The production adapter holds real owner entries.
pub trait CellHeadDualTrainingCurrentGuardV1 {
    fn observe_all(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
    ) -> CellHeadDualTrainingCurrentObservationsV1;
}
/// Consume the original ModelUpdate token around the entire supplied fit,
/// durable-record and completion-consumer closure. The entry observation comes
/// from that same token, not a second racy lease read. A live current guard must
/// remain available inside the closure for all independent postchecks.
pub trait CellHeadDualTrainingAuthorizationOwnerV1: CellHeadDualTrainingCurrentGuardV1 {
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
        consume: impl FnOnce(Observation, &mut dyn CellHeadDualTrainingCurrentGuardV1) -> T,
    ) -> Result<T, E>;
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualTrainingAdmissionV1 {
    pub inputs: CellHeadDualTrainingInputsV1,
    pub use_digest: Digest32,
    pub source_uses: Vec<Observation>,
    pub model_update: Observation,
}
/// Historical second frame. It is never a Completed authority state.
/// A numeric attempt remains visible after permission loss. No decoder creates
/// private batches, a live permit, or a completion consumer entry.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualTrainingRecordedOutcomeV1 {
    pub model_entry: Result<Observation, E>,
    pub before_fit: CellHeadDualTrainingCurrentObservationsV1,
    pub attempt: Option<CellHeadDualUpdateAttemptReceiptV1>,
    pub artifact: Option<CellHeadArtifactV1>,
    pub before_record: CellHeadDualTrainingCurrentObservationsV1,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadDualTrainingStatusV1 {
    Empty,
    /// An interrupted attempt may have executed; missing cost is unknown, not 0.
    AdmittedUnknown(Box<CellHeadDualTrainingAdmissionV1>),
    OutcomeRecorded {
        admission: Box<CellHeadDualTrainingAdmissionV1>,
        outcome: Box<CellHeadDualTrainingRecordedOutcomeV1>,
    },
}

/// Exists only inside an original-owner guarded callback after real durability
/// and fresh postchecks. This is neither publication nor later model-use right.
pub struct CellHeadDualCompletedEntryV1<'a> {
    pub(super) usage: &'a CellHeadDualTrainingUseV1<'a>,
    pub(super) outcome: &'a CellHeadDualTrainingRecordedOutcomeV1,
}
impl CellHeadDualCompletedEntryV1<'_> {
    pub fn usage(&self) -> &CellHeadDualTrainingUseV1<'_> {
        self.usage
    }
    pub fn outcome(&self) -> &CellHeadDualTrainingRecordedOutcomeV1 {
        self.outcome
    }
}

/// Returned historical/cost facts and all actual postchecks. A callback's value
/// is retained even if a later postcheck fails; it is not a detached capability.
pub struct CellHeadDualTrainingRunOutcomeV1<T> {
    pub recorded_outcome: CellHeadDualTrainingRecordedOutcomeV1,
    pub storage: Result<(), E>,
    pub after_record: Option<CellHeadDualTrainingCurrentObservationsV1>,
    pub consumer: Option<T>,
    pub after_consumer: Option<CellHeadDualTrainingCurrentObservationsV1>,
    /// Original token wrapper may reject after its callback has executed. The
    /// already-executed attempt and consumer value still remain visible.
    pub model_scope_exit: Result<(), E>,
    pub qualification: Result<(), E>,
}

/// Fresh original-owner inspection of a previously recorded outcome, without a
/// numerical call. It cannot turn an unknown admission into a completed fit.
pub struct CellHeadDualTrainingRecordedUseOutcomeV1<T> {
    pub model_entry: Result<Observation, E>,
    pub before_consumer: CellHeadDualTrainingCurrentObservationsV1,
    pub consumer: Option<T>,
    pub after_consumer: Option<CellHeadDualTrainingCurrentObservationsV1>,
    pub model_scope_exit: Result<(), E>,
    pub qualification: Result<(), E>,
}
