//! Direct observations of two actual executions; no OPE or qualification conversion.
//!
//! Plans and evidence identify host-owned work. They do not grant source access,
//! establish real-world independence, or turn a physical terminal into usefulness.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ProductArtifactIdentityV1;

pub const DIRECT_PAIR_MAX_TASKS_V1: usize = 256;
pub const DIRECT_PAIR_MAX_SOURCES_V1: usize = 256;
pub const DIRECT_PAIR_MAX_COST_AXES_V1: usize = 8;
pub const DIRECT_PAIR_MAX_ORIGINAL_BYTES_V1: usize = 32 * 1024 * 1024;

/// Fixed profile for observed binary task acceptance and a pre-comparison cost cut.
pub fn direct_pair_profile_digest_v1() -> Digest32 {
    Digest32::of_bytes(
        b"hepta.direct-pair.v1:binary:256-tasks:256-sources:8-costs:32MiB:precomparison:deny-all",
    )
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DirectPairRoleV1 {
    Parent,
    Candidate,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DirectPairFailureRuleV1 {
    /// Failed/timed-out executions remain nonnumeric without an applicable rule.
    NoNumericFailure,
    /// Only an independently observed known Failed/TimedOut result may score zero.
    ObservedDeadlineFailureIsZero,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairTaskV1 {
    pub task_id: StableId,
    pub parent_call_id: StableId,
    pub candidate_call_id: StableId,
    pub component_id: Digest32,
    pub input_digest: Digest32,
    pub environment_digest: Digest32,
    /// Canonical complete declared alias closure. Truth remains the source owner's duty.
    pub source_tokens: Vec<Digest32>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairCostAxisV1 {
    pub axis_id: StableId,
    pub unit_id: StableId,
    pub measurement_scope_digest: Digest32,
    /// Maximum sum for this whole batch, separately for each arm.
    pub maximum_batch_amount: u128,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairPlanRequestV1 {
    pub plan_id: StableId,
    pub trial_id: StableId,
    pub parent_batch_call_id: StableId,
    pub candidate_batch_call_id: StableId,
    /// Original rational-statistic contract excluding its separately reserved alpha.
    pub contract_digest: Digest32,
    /// Exact original RiskLedger plan/ordinal/trial/alpha reservation bytes.
    pub risk_reservation_digest: Digest32,
    pub source_use_receipt_digest: Digest32,
    pub rubric_digest: Digest32,
    pub generator_id: StableId,
    pub evaluator_id: StableId,
    pub observer_id: StableId,
    pub failure_rule: DirectPairFailureRuleV1,
    pub arm_order: [DirectPairRoleV1; 2],
    /// Same frozen wall budget for both arms, in nanoseconds; enforced by the host.
    pub arm_wall_budget_ns: u64,
    pub maximum_output_bytes: u32,
    pub tasks: Vec<DirectPairTaskV1>,
    pub cost_axes: Vec<DirectPairCostAxisV1>,
}

/// The constructor binds actual borrowed artifact bytes; no public digest-only seal.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairPlanV1 {
    pub(crate) request: DirectPairPlanRequestV1,
    pub(crate) parent: ProductArtifactIdentityV1,
    pub(crate) candidate: ProductArtifactIdentityV1,
    pub(crate) digest: Digest32,
}

impl DirectPairPlanV1 {
    pub fn request(&self) -> &DirectPairPlanRequestV1 {
        &self.request
    }

    pub const fn digest(&self) -> Digest32 {
        self.digest
    }

    pub const fn parent(&self) -> ProductArtifactIdentityV1 {
        self.parent
    }

    pub const fn candidate(&self) -> ProductArtifactIdentityV1 {
        self.candidate
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DirectPairPhysicalStateV1 {
    NotStarted,
    Completed,
    Failed,
    TimedOut,
    Cancelled,
    Indeterminate,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum DirectPairQualityV1 {
    Observed { accepted: bool },
    Pending,
    Censored { reason: StableId },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairMeasuredCostV1 {
    pub axis_id: StableId,
    /// None is unknown, not zero. Some incomplete value is an observed partial.
    pub amount: Option<u128>,
    pub scope_complete: bool,
    pub original_receipt_digest: Option<Digest32>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairArmV1 {
    /// Task correlation identity; it is not a per-task process-cost sample.
    pub call_id: StableId,
    pub input_digest: Digest32,
    pub environment_digest: Digest32,
    pub artifact: ProductArtifactIdentityV1,
    pub physical: DirectPairPhysicalStateV1,
    pub original_run_digest: Option<Digest32>,
    pub original_output_digest: Option<Digest32>,
    pub quality: DirectPairQualityV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairTaskResultV1 {
    pub task_id: StableId,
    pub parent: DirectPairArmV1,
    pub candidate: DirectPairArmV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairOriginalV1 {
    pub plan_digest: Digest32,
    pub execution_claim_digest: Digest32,
    pub observer_request_digest: Digest32,
    /// Retained execution input/output/collector inventory, before Observer release.
    /// It excludes this result and the later Observer response to avoid self-reference.
    pub execution_manifest_digest: Digest32,
    pub observed_at: u64,
    pub parent_batch_call_id: StableId,
    pub candidate_batch_call_id: StableId,
    pub parent_batch_receipt_digest: Option<Digest32>,
    pub candidate_batch_receipt_digest: Option<Digest32>,
    pub tasks: Vec<DirectPairTaskResultV1>,
    /// Actual whole-arm batch measurements, never divided among task rows.
    pub parent_costs: Vec<DirectPairMeasuredCostV1>,
    pub candidate_costs: Vec<DirectPairMeasuredCostV1>,
    /// Common Observer/collection measurements; never allocated to task units.
    pub common_costs: Vec<DirectPairMeasuredCostV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairAttestationsV1 {
    pub generator_plan: SignedLearningEvidenceV1,
    pub evaluator_plan: SignedLearningEvidenceV1,
    /// Signs outcomes/output identities, not the unfinished cost of returning itself.
    pub observer_outcomes: SignedLearningEvidenceV1,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct DirectPairPhysicalCountsV1 {
    pub not_started: u32,
    pub completed: u32,
    pub failed: u32,
    pub timed_out: u32,
    pub cancelled: u32,
    pub indeterminate: u32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairComponentCountsV1 {
    pub component_id: Digest32,
    pub tasks: u32,
    pub parent_accepted: u32,
    pub candidate_accepted: u32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DirectPairUsabilityV1 {
    CompleteScopedObservations,
    MissingQuality,
    IncompleteCost,
    MissingQualityAndCost,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairReadbackV1 {
    pub plan_digest: Digest32,
    pub original_digest: Digest32,
    pub trust_distribution_digest: Digest32,
    pub authentication_digest: Digest32,
    pub usability: DirectPairUsabilityV1,
    pub planned_tasks: u32,
    pub parent_physical: DirectPairPhysicalCountsV1,
    pub candidate_physical: DirectPairPhysicalCountsV1,
    pub observed_pairs: u32,
    pub missing_pairs: u32,
    /// Populated only when every pair and the required cost scope are complete.
    /// Python retains exact rational equal-component averaging from these integers.
    pub components: Vec<DirectPairComponentCountsV1>,
    pub parent_cost_totals: Vec<(StableId, u128)>,
    pub candidate_cost_totals: Vec<(StableId, u128)>,
    pub authority: AuthorityPosture,
    /// Postlude has not happened at the input measurement cut.
    pub end_to_end_cost_complete: bool,
    pub full_lifecycle_net_utility_established: bool,
    pub production_reward_authorized: bool,
}

#[derive(Debug)]
pub enum DirectPairErrorV1 {
    Binding(&'static str),
    Bounds(&'static str),
    Arithmetic,
    Evidence(SignedEvidenceError),
}

impl fmt::Display for DirectPairErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for DirectPairErrorV1 {}

impl From<SignedEvidenceError> for DirectPairErrorV1 {
    fn from(error: SignedEvidenceError) -> Self {
        Self::Evidence(error)
    }
}
