use crate::FrozenScalarCreditMaterialV1;
use crate::ScalarCreditCompletionV1;
use crate::TemporalCreditTrainingErrorV1;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Original host route and independent source/model owners, not permissions.
/// Model frontier in this profile is the admitted semantic head digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalCreditOwnerBindingV1 {
    pub training_owner_id: StableId,
    pub attempt_id: StableId,
    pub source_owner_id: StableId,
    pub source_authorization_id: StableId,
    pub update_owner_id: StableId,
    pub update_authorization_id: StableId,
    pub scope_digest: Digest32,
    pub budget: CellUpdateBudgetV1,
}

/// Full inputs borrowed from the original journal, not caller-issued authority.
pub struct TemporalCreditUseV1<'a> {
    pub(crate) owners: &'a TemporalCreditOwnerBindingV1,
    pub(crate) material: &'a FrozenScalarCreditMaterialV1,
    pub(crate) digest: Digest32,
}
impl TemporalCreditUseV1<'_> {
    pub fn owners(&self) -> &TemporalCreditOwnerBindingV1 {
        self.owners
    }
    pub fn material(&self) -> &FrozenScalarCreditMaterialV1 {
        self.material
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}
#[derive(Debug, Eq, PartialEq)]
pub struct TemporalCreditPreviewV1 {
    pub(crate) owners: TemporalCreditOwnerBindingV1,
    pub(crate) material: FrozenScalarCreditMaterialV1,
    pub(crate) digest: Digest32,
}
impl TemporalCreditPreviewV1 {
    pub fn owners(&self) -> &TemporalCreditOwnerBindingV1 {
        &self.owners
    }
    pub fn material(&self) -> &FrozenScalarCreditMaterialV1 {
        &self.material
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

/// Trusted host adapters must inspect complete rows, purpose, model and budget
/// against their authenticated original owners. Stored receipts never authorize.
/// Source reads and model updates are different permissions. Prior processing
/// reads already need host permission; these methods cannot authorize the past.
/// The model owner rechecks its current policy and invokes consume at most once,
/// inside that owner's actual authority boundary. No readback-only default exists.
/// Sequential owners and the later journal append are not a distributed transaction.
pub trait TemporalCreditAuthorizationOwnerV1 {
    fn read_source_use(
        &mut self,
        usage: &TemporalCreditUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, CellHeadTrainingErrorV1>;
    fn read_model_update(
        &mut self,
        usage: &TemporalCreditUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, CellHeadTrainingErrorV1>;
    fn with_model_update<T>(
        &mut self,
        usage: &TemporalCreditUseV1<'_>,
        consume: impl FnOnce(
            CellHeadTrainingAuthorizationReadbackV1,
        ) -> Result<T, TemporalCreditTrainingErrorV1>,
    ) -> Result<T, TemporalCreditTrainingErrorV1>;
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalCreditAdmissionV1 {
    pub material: FrozenScalarCreditMaterialV1,
    pub use_digest: Digest32,
    pub source_use: CellHeadTrainingAuthorizationReadbackV1,
    pub model_update: CellHeadTrainingAuthorizationReadbackV1,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum TemporalCreditStatusV1 {
    Empty,
    /// Unknown history is never interpreted as zero credit calls.
    AdmittedUnknown(Box<TemporalCreditAdmissionV1>),
    Completed {
        admission: Box<TemporalCreditAdmissionV1>,
        completion: Box<ScalarCreditCompletionV1>,
    },
}
/// A failed current run may still have produced original measured facts. These
/// facts are data and must not be used to repeat the consumed live permit.
#[derive(Debug)]
pub struct TemporalCreditRunFailureV1 {
    pub error: TemporalCreditTrainingErrorV1,
    pub observed_completion: Option<Box<ScalarCreditCompletionV1>>,
    /// Entry counts observed only during this run, never inferred from cold history.
    pub model_consumer_entries: u32,
    pub source_consumer_entries: u32,
    pub proposal_entries: u32,
}
impl std::fmt::Display for TemporalCreditRunFailureV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for TemporalCreditRunFailureV1 {}
