//! Declared recursive estimand types, limits, and sealed prepared bindings.
use codex_hepta_ndu::RecursiveUtilityError;
use codex_hepta_ndu::SubjectClass;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use std::error::Error as StdError;
use std::fmt;

pub const RECURSIVE_PATH_ROOT_SCHEMA_V1: &str = "hepta.wsp.complete-path-root.q32.v1";
pub const MAX_RECURSIVE_ROOTS_V1: usize = 512;
pub const MAX_RECURSIVE_PATH_PAIRS_V1: usize = 4096;
pub const MAX_RECURSIVE_TOTAL_EVENTS_V1: usize = 65_536;
pub const MAX_RECURSIVE_EVENTS_PER_PATH_V1: usize = 512;
/// Both the common within-root denominator and total root mass are bounded.
/// Products with arbitrary signed Q32 raw values then fit in i128, including
/// a paired difference that need not fit in i64.
pub const MAX_RECURSIVE_INTEGER_MASS_V1: u64 = 1 << 24;
pub const HIA_RECURSIVE_ENTRY_V1: &str = "wsp_recursive_value_q32_v1";
pub const HIA_RECURSIVE_STEP_ENTRY_V1: &str = "wsp_recursive_step_q32_v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RecursiveHiaKernelV1 {
    FullPathQ32V1,
    SingleStepQ32V1,
}
impl RecursiveHiaKernelV1 {
    pub const fn entrypoint(self) -> &'static str {
        match self {
            Self::FullPathQ32V1 => HIA_RECURSIVE_ENTRY_V1,
            Self::SingleStepQ32V1 => HIA_RECURSIVE_STEP_ENTRY_V1,
        }
    }
}
pub const HIA_RECURSIVE_INPUT_MAGIC_V1: [u8; 8] = *b"NDUREC01";
pub const HIA_RECURSIVE_OUTPUT_MAGIC_V1: [u8; 8] = *b"NDURSO01";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RecursivePathMeasureKindV1 {
    /// Arithmetic on the supplied finite measure; environmental completeness
    /// is an owner premise, not established by this enum.
    DeclaredFiniteMeasure,
    /// A frozen sample measure. No confidence or population bound is inferred.
    FrozenEmpiricalMeasure,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RecursiveRootWeightingV1 {
    Uniform,
    PositiveIntegerMasses,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RecursiveExecutionPolicyV1 {
    ReferenceOnly,
    RequireHiaOwnerPortAgreement,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RecursiveCostArmV1 {
    Baseline,
    Candidate,
    Shared,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RecursiveCostStageV1 {
    Diagnosis,
    ProposalSearch,
    WeightCopy,
    Training,
    Validation,
    Rollback,
    Inference,
    Dispatch,
    Migration,
    PayloadIo,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RecursiveCostTreatmentV1 {
    IncludedInEvents,
    IncludedInTerminal,
    PendingExternalPrice,
    /// Common paid work at the declared decision point, retained in total cost.
    SharedSunkAtDecision,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveCostAccountV1 {
    pub accounting_id: StableId,
    pub owner_id: StableId,
    pub utility_axis: StableId,
    pub physical_unit: StableId,
    pub arm: RecursiveCostArmV1,
    pub stage: RecursiveCostStageV1,
    pub treatment: RecursiveCostTreatmentV1,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveCostLedgerBindingV1 {
    pub ledger_digest: Digest32,
    pub decision_point_digest: Digest32,
    /// Digest of the existing pricing_bytes encoding, when registered.
    pub pricing_digest: Option<Digest32>,
    /// Sorted disjoint accounts. The external ledger binds physical units,
    /// all failed candidates/epochs, timers, allocation, and accounting basis.
    pub accounts: Vec<RecursiveCostAccountV1>,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveSubjectProfileV1 {
    pub subject_class: SubjectClass,
    pub subject_id: StableId,
    pub objective_digest: Digest32,
    pub profile_digest: Digest32,
    pub aggregation_policy_digest: Digest32,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveHiaTargetV1 {
    pub owner_id: StableId,
    pub kernel: RecursiveHiaKernelV1,
    pub source_digest: Digest32,
    pub artifact_digest: Digest32,
    pub runtime_digest: Digest32,
    pub qualification_digest: Digest32,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveContextBindingV1 {
    pub owner_id: StableId,
    pub subject_class: SubjectClass,
    pub subject_id: StableId,
    pub generation: Generation,
    pub parent_revision: Revision,
    pub registered_profile_digest: Digest32,
    pub objective_digest: Digest32,
    pub coefficient_digest: Digest32,
    pub preference_profile_digest: Digest32,
    pub units_digest: Digest32,
    pub source_unit: StableId,
    pub outcome_observer_digest: Digest32,
    pub law_digest: Digest32,
    /// Common exogenous coupling definition. IDs alone do not prove marginals.
    pub coupling_profile_digest: Digest32,
    pub baseline_artifact_digest: Digest32,
    pub candidate_artifact_digest: Digest32,
    pub lower: FixedQ32,
    pub upper: FixedQ32,
    /// System, Domain, Agent, Episode: subject profiles, not four owner claims.
    pub hierarchy: [RecursiveSubjectProfileV1; 4],
    pub hierarchy_composition_digest: Digest32,
    pub hia_target: Option<RecursiveHiaTargetV1>,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursivePathPairSpecV1 {
    pub path_pair_id: StableId,
    pub mass: u64,
    pub baseline_input_digest: Digest32,
    pub candidate_input_digest: Digest32,
    pub baseline_event_count: u16,
    pub candidate_event_count: u16,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveRootSpecV1 {
    pub root_id: StableId,
    pub mass: u64,
    pub path_pairs: Vec<RecursivePathPairSpecV1>,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveMeasureSpecV1 {
    pub context: RecursiveContextBindingV1,
    pub path_measure_kind: RecursivePathMeasureKindV1,
    pub root_weighting: RecursiveRootWeightingV1,
    pub execution_policy: RecursiveExecutionPolicyV1,
    pub common_path_mass: u64,
    pub costs: RecursiveCostLedgerBindingV1,
    /// Positive masses; strict lexical order of roots and within-root pairs.
    pub roots: Vec<RecursiveRootSpecV1>,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PreparedRecursiveMeasureV1 {
    pub(super) spec: RecursiveMeasureSpecV1,
    pub(super) binding_digest: Digest32,
    pub(super) total_root_mass: u64,
    pub(super) path_pair_count: usize,
    pub(super) total_event_count: usize,
}
impl PreparedRecursiveMeasureV1 {
    pub fn spec(&self) -> &RecursiveMeasureSpecV1 {
        &self.spec
    }
    pub const fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
    pub const fn path_pair_count(&self) -> usize {
        self.path_pair_count
    }
    pub const fn total_event_count(&self) -> usize {
        self.total_event_count
    }
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RecursiveMeasureErrorV1 {
    InvalidBinding(&'static str),
    LimitExceeded(&'static str),
    Arithmetic,
    UnknownRoot,
    UnknownPathPair,
    DuplicatePathPair,
    MissingPathPair,
    BindingMismatch,
    UnknownOwner,
    UnknownPricing,
    UnknownHiaOwner,
    HiaStatus(u32),
    InvalidHiaBytes,
    HiaOutputMismatch,
    MissingHiaEvidence,
    ScalarPath(RecursiveUtilityError),
}
impl fmt::Display for RecursiveMeasureErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl StdError for RecursiveMeasureErrorV1 {}
