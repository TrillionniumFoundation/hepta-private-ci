//! Governed DecisionCell split planning from measured telemetry.
//!
//! This module is deliberately an authority-free planning boundary.  It turns
//! a typed observation into a replayable [`CellSplitProposalSignalV1`] and
//! turns that signal plus an explicitly admitted policy/context into a complete
//! [`CellSplitV1`] plan.  It does not write a registry, dispatch a route, or
//! claim that a source simulation is production evidence.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::CellBundleBindingV1;
use codex_hepta_types::CellBundleInheritanceV1;
use codex_hepta_types::CellBundleModeV1;
use codex_hepta_types::CellCachePolicyV1;
use codex_hepta_types::CellChildPortBindingV1;
use codex_hepta_types::CellChildV1;
use codex_hepta_types::CellInFlightPolicyV1;
use codex_hepta_types::CellParentDispositionV1;
use codex_hepta_types::CellParentRetirementPlanV1;
use codex_hepta_types::CellPortCompatibilityV1;
use codex_hepta_types::CellResourceDeltaV1;
use codex_hepta_types::CellRouteModeV1;
use codex_hepta_types::CellSplitContractErrorV1;
use codex_hepta_types::CellSplitEvaluationBindingV1;
use codex_hepta_types::CellSplitV1;
use codex_hepta_types::CellStateSplitPlanV1;
use codex_hepta_types::CellStateTransformKindV1;
use codex_hepta_types::CellStateTransformV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellSplitAutomationErrorV1;
use crate::CellSplitProposalSignalV1;
use crate::CellSplitProposalTriggerV1;

const MAX_CHILD_COUNT_V1: u8 = 64;
const MIN_CHILD_COUNT_V1: u8 = 2;
const MAX_ID_PREFIX_BYTES_V1: usize = 96;
const MAX_COVERAGE_PPM_V1: u32 = 1_000_000;

/// A single parent observation from a telemetry owner.
///
/// Values are integer, unit-bearing counters so the trigger decision is
/// deterministic across hosts. `utility_*_q24` are signed Q24 scores,
/// coverage is parts-per-million, and resource values use the units named by
/// their fields. The evidence digest must be issued by the telemetry owner;
/// this module never treats local wall-clock data as production evidence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitTelemetryObservationV1 {
    pub parent_cell_id: StableId,
    pub parent_generation: Generation,
    pub parent_bundle_digest: Digest32,
    pub baseline_utility_q24: i64,
    pub observed_utility_q24: i64,
    pub observed_task_coverage_ppm: u32,
    pub target_task_coverage_ppm: u32,
    pub p95_latency_micros: u64,
    pub resident_bytes: u64,
    pub communication_bytes: u64,
    pub training_steps: u64,
    pub migration_bytes: u64,
    pub evidence_digest: Digest32,
    pub observation_sequence: u64,
    pub observed_at_micros: u64,
}

impl CellSplitTelemetryObservationV1 {
    pub fn validate(&self) -> Result<(), CellSplitPlannerErrorV1> {
        if self.parent_cell_id.as_str().is_empty()
            || self.parent_bundle_digest.is_zero()
            || self.evidence_digest.is_zero()
            || self.observation_sequence == 0
            || self.observed_at_micros == 0
            || self.observed_task_coverage_ppm > MAX_COVERAGE_PPM_V1
            || self.target_task_coverage_ppm > MAX_COVERAGE_PPM_V1
        {
            return Err(CellSplitPlannerErrorV1::InvalidTelemetry);
        }
        if self.target_task_coverage_ppm < self.observed_task_coverage_ppm {
            return Err(CellSplitPlannerErrorV1::InvalidTelemetry);
        }
        // The digest is an issuer-provided witness. It is intentionally not
        // recomputed here because production telemetry may be signed/enveloped
        // by a separate owner; the source adapter below still binds it into the
        // emitted signal digest.
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.telemetry.v1".to_vec();
        push_id(&mut bytes, &self.parent_cell_id);
        bytes.extend_from_slice(&self.parent_generation.get().to_be_bytes());
        for digest in [self.parent_bundle_digest, self.evidence_digest] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [
            self.baseline_utility_q24 as u64,
            self.observed_utility_q24 as u64,
            u64::from(self.observed_task_coverage_ppm),
            u64::from(self.target_task_coverage_ppm),
            self.p95_latency_micros,
            self.resident_bytes,
            self.communication_bytes,
            self.training_steps,
            self.migration_bytes,
            self.observation_sequence,
            self.observed_at_micros,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

/// Governed thresholds and shape controls. This is an immutable policy
/// artifact in production; its digest is copied into every proposal signal.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitProposalPolicyV1 {
    pub policy_id: StableId,
    pub proposer_id: StableId,
    pub evaluator_id: StableId,
    pub organ_id: StableId,
    pub utility_regression_threshold_q24: i64,
    pub task_coverage_gap_ppm: u32,
    pub latency_pressure_micros: u64,
    pub resident_pressure_bytes: u64,
    pub child_count: u8,
    pub child_id_prefix: StableId,
    pub parent_disposition: CellParentDispositionV1,
    pub base_mode: CellBundleModeV1,
    pub organ_adapter_mode: CellBundleModeV1,
    pub cell_adapter_mode: CellBundleModeV1,
    pub head_mode: CellBundleModeV1,
    pub recurrent_transform: CellStateTransformKindV1,
    pub eligibility_transform: CellStateTransformKindV1,
    pub optimizer_transform: CellStateTransformKindV1,
    pub cache_policy: CellCachePolicyV1,
    pub in_flight_policy: CellInFlightPolicyV1,
    pub training_steps_per_child: u64,
    pub evaluation_steps_per_child: u64,
    pub resident_bytes_per_child: u64,
    pub checkpoint_bytes_per_child: u64,
    pub communication_bytes_per_child: u64,
    pub migration_bytes_per_child: u64,
    policy_digest: Digest32,
}

/// Named policy inputs validated before the policy digest is computed.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitProposalPolicyInputV1 {
    pub policy_id: StableId,
    pub proposer_id: StableId,
    pub evaluator_id: StableId,
    pub organ_id: StableId,
    pub utility_regression_threshold_q24: i64,
    pub task_coverage_gap_ppm: u32,
    pub latency_pressure_micros: u64,
    pub resident_pressure_bytes: u64,
    pub child_count: u8,
    pub child_id_prefix: StableId,
    pub parent_disposition: CellParentDispositionV1,
    pub base_mode: CellBundleModeV1,
    pub organ_adapter_mode: CellBundleModeV1,
    pub cell_adapter_mode: CellBundleModeV1,
    pub head_mode: CellBundleModeV1,
    pub recurrent_transform: CellStateTransformKindV1,
    pub eligibility_transform: CellStateTransformKindV1,
    pub optimizer_transform: CellStateTransformKindV1,
    pub cache_policy: CellCachePolicyV1,
    pub in_flight_policy: CellInFlightPolicyV1,
    pub training_steps_per_child: u64,
    pub evaluation_steps_per_child: u64,
    pub resident_bytes_per_child: u64,
    pub checkpoint_bytes_per_child: u64,
    pub communication_bytes_per_child: u64,
    pub migration_bytes_per_child: u64,
}

impl CellSplitProposalPolicyV1 {
    pub fn new(input: CellSplitProposalPolicyInputV1) -> Result<Self, CellSplitPlannerErrorV1> {
        let CellSplitProposalPolicyInputV1 {
            policy_id,
            proposer_id,
            evaluator_id,
            organ_id,
            utility_regression_threshold_q24,
            task_coverage_gap_ppm,
            latency_pressure_micros,
            resident_pressure_bytes,
            child_count,
            child_id_prefix,
            parent_disposition,
            base_mode,
            organ_adapter_mode,
            cell_adapter_mode,
            head_mode,
            recurrent_transform,
            eligibility_transform,
            optimizer_transform,
            cache_policy,
            in_flight_policy,
            training_steps_per_child,
            evaluation_steps_per_child,
            resident_bytes_per_child,
            checkpoint_bytes_per_child,
            communication_bytes_per_child,
            migration_bytes_per_child,
        } = input;
        let policy = Self {
            policy_id,
            proposer_id,
            evaluator_id,
            organ_id,
            utility_regression_threshold_q24,
            task_coverage_gap_ppm,
            latency_pressure_micros,
            resident_pressure_bytes,
            child_count,
            child_id_prefix,
            parent_disposition,
            base_mode,
            organ_adapter_mode,
            cell_adapter_mode,
            head_mode,
            recurrent_transform,
            eligibility_transform,
            optimizer_transform,
            cache_policy,
            in_flight_policy,
            training_steps_per_child,
            evaluation_steps_per_child,
            resident_bytes_per_child,
            checkpoint_bytes_per_child,
            communication_bytes_per_child,
            migration_bytes_per_child,
            policy_digest: Digest32::ZERO,
        };
        policy.validate()?;
        let mut policy = policy;
        policy.policy_digest = policy.compute_digest();
        Ok(policy)
    }

    pub fn validate(&self) -> Result<(), CellSplitPlannerErrorV1> {
        for id in [
            &self.policy_id,
            &self.proposer_id,
            &self.evaluator_id,
            &self.organ_id,
            &self.child_id_prefix,
        ] {
            if id.as_str().is_empty() {
                return Err(CellSplitPlannerErrorV1::InvalidPolicy);
            }
        }
        if self.proposer_id == self.evaluator_id
            || !(MIN_CHILD_COUNT_V1..=MAX_CHILD_COUNT_V1).contains(&self.child_count)
            || self.utility_regression_threshold_q24 <= 0
            || self.task_coverage_gap_ppm == 0
            || self.task_coverage_gap_ppm > MAX_COVERAGE_PPM_V1
            || self.latency_pressure_micros == 0
            || self.resident_pressure_bytes == 0
            || self.child_id_prefix.as_str().len() > MAX_ID_PREFIX_BYTES_V1
            || (self.parent_disposition == CellParentDispositionV1::Retire
                && self.in_flight_policy == CellInFlightPolicyV1::Cancel)
        {
            return Err(CellSplitPlannerErrorV1::InvalidPolicy);
        }
        if self.policy_digest != Digest32::ZERO && self.policy_digest != self.compute_digest() {
            return Err(CellSplitPlannerErrorV1::PolicyDigest);
        }
        Ok(())
    }

    #[must_use]
    pub fn policy_digest(&self) -> Digest32 {
        self.policy_digest
    }

    fn compute_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.proposal-policy.v1".to_vec();
        for id in [
            &self.policy_id,
            &self.proposer_id,
            &self.evaluator_id,
            &self.organ_id,
            &self.child_id_prefix,
        ] {
            push_id(&mut bytes, id);
        }
        bytes.extend_from_slice(&self.utility_regression_threshold_q24.to_be_bytes());
        bytes.extend_from_slice(&self.task_coverage_gap_ppm.to_be_bytes());
        bytes.extend_from_slice(&self.latency_pressure_micros.to_be_bytes());
        bytes.extend_from_slice(&self.resident_pressure_bytes.to_be_bytes());
        bytes.push(self.child_count);
        bytes.push(parent_disposition_tag(self.parent_disposition));
        for mode in [
            self.base_mode,
            self.organ_adapter_mode,
            self.cell_adapter_mode,
            self.head_mode,
        ] {
            bytes.push(bundle_mode_tag(mode));
        }
        for transform in [
            self.recurrent_transform,
            self.eligibility_transform,
            self.optimizer_transform,
        ] {
            bytes.push(transform_tag(transform));
        }
        bytes.push(cache_policy_tag(self.cache_policy));
        bytes.push(in_flight_policy_tag(self.in_flight_policy));
        for value in [
            self.training_steps_per_child,
            self.evaluation_steps_per_child,
            self.resident_bytes_per_child,
            self.checkpoint_bytes_per_child,
            self.communication_bytes_per_child,
            self.migration_bytes_per_child,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let value = id.as_str().as_bytes();
    bytes.extend_from_slice(&(value.len() as u32).to_be_bytes());
    bytes.extend_from_slice(value);
}

fn bundle_mode_tag(mode: CellBundleModeV1) -> u8 {
    match mode {
        CellBundleModeV1::SharedImmutable => 0,
        CellBundleModeV1::CloneMutable => 1,
        CellBundleModeV1::Reset => 2,
        CellBundleModeV1::Distill => 3,
    }
}

fn transform_tag(kind: CellStateTransformKindV1) -> u8 {
    match kind {
        CellStateTransformKindV1::Copy => 0,
        CellStateTransformKindV1::Partition => 1,
        CellStateTransformKindV1::Reset => 2,
        CellStateTransformKindV1::Custom => 3,
    }
}

fn cache_policy_tag(policy: CellCachePolicyV1) -> u8 {
    match policy {
        CellCachePolicyV1::Drop => 0,
        CellCachePolicyV1::Partition => 1,
        CellCachePolicyV1::Revalidate => 2,
    }
}

fn in_flight_policy_tag(policy: CellInFlightPolicyV1) -> u8 {
    match policy {
        CellInFlightPolicyV1::Drain => 0,
        CellInFlightPolicyV1::Reassign => 1,
        CellInFlightPolicyV1::Cancel => 2,
    }
}

fn parent_disposition_tag(disposition: CellParentDispositionV1) -> u8 {
    match disposition {
        CellParentDispositionV1::Retire => 0,
        CellParentDispositionV1::Quarantine => 1,
        CellParentDispositionV1::KeepShadow => 2,
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellSplitPlannerErrorV1 {
    InvalidTelemetry,
    InvalidPolicy,
    InvalidContext,
    PolicyDigest,
    NoTrigger,
    Binding(&'static str),
    TelemetrySource(String),
    Signal(CellSplitAutomationErrorV1),
    Contract(CellSplitContractErrorV1),
    GenerationOverflow,
    ResourceOverflow,
}

impl fmt::Display for CellSplitPlannerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for CellSplitPlannerErrorV1 {}

#[path = "cell_split_planner_build.rs"]
mod build;
#[path = "cell_split_planner_plan.rs"]
mod plan;

pub use plan::CellSplitGovernedPlannerV1;
pub use plan::CellSplitPlannerContextV1;
pub use plan::CellSplitTelemetrySourceV1;
pub use plan::cell_split_signal_from_telemetry_v1;
pub use plan::collect_cell_split_signal_v1;

#[cfg(test)]
#[path = "cell_split_planner_tests.rs"]
mod tests;
