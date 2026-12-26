//! Bounded structural-canary state machine for independently admitted topology.
//!
//! This controller observes a canary run; it never applies topology. A safety,
//! lineage or rollback failure, or an exceeded regression budget, aborts and the
//! controller cannot return to an accepting state.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::DurableTopologyProposalRegistryV1;
use crate::TopologyCandidateKindV2;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StructuralCanaryStateV1 {
    Prepared,
    Running,
    Accepted,
    Aborted,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StructuralCanaryPlanV1 {
    topology_admission_digest: Digest32,
    /// Enrollment context prevents reusing observations across registry domains
    /// or a later writer generation with otherwise identical proposal bytes.
    durable_registry_scope_digest: Digest32,
    durable_registry_writer_fence: u64,
    /// Exact durable frame that admitted the governed proposal being canaried.
    durable_registry_sequence: u64,
    durable_registry_frame_digest: Digest32,
    /// Exact content-addressed structural candidate under observation.
    candidate_id: StableId,
    rollback_plan_digest: Digest32,
    writer_handoff_set_digest: Digest32,
    baseline_health_digest: Digest32,
    maximum_steps: u32,
    maximum_regressions: u32,
    minimum_successful_steps: u32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StructuralCanaryObservationV1 {
    pub sequence: u32,
    pub health_digest: Digest32,
    pub evidence_digest: Digest32,
    /// Cumulative number of distinct observed steps confirmed as regressions.
    /// Reports may arrive late and increase this count by several steps, but a
    /// later report cannot remove a regression from the committed history.
    pub regression_count: u32,
    pub safety_violation: bool,
    pub lineage_mismatch: bool,
    pub rollback_verified: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StructuralCanaryReceiptV1 {
    pub state: StructuralCanaryStateV1,
    pub plan_digest: Digest32,
    pub observed_steps: u32,
    /// Observed steps minus confirmed regressions while running. After a
    /// terminal fault, a conservative lower bound also excludes the current
    /// step; the observation does not identify overlaps with regression steps.
    pub successful_steps: u32,
    pub last_observation_digest: Digest32,
    pub observation_chain_digest: Digest32,
    pub receipt_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum StructuralCanaryErrorV1 {
    InvalidPlan,
    Binding,
    Terminal,
    Sequence,
    Observation,
    InsufficientEvidence,
}

impl fmt::Display for StructuralCanaryErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for StructuralCanaryErrorV1 {}

pub struct StructuralCanaryControllerV1 {
    plan: StructuralCanaryPlanV1,
    plan_digest: Digest32,
    state: StructuralCanaryStateV1,
    observed_steps: u32,
    successful_steps: u32,
    regression_count: u32,
    last_observation_digest: Digest32,
    observation_chain_digest: Digest32,
}

/// Build a canary plan only for one exact structural candidate that has already
/// crossed the governed durable topology-proposal boundary.
///
/// This does not apply the candidate. It prevents a caller from constructing a
/// canary receipt for an arbitrary non-zero admission digest or for a different
/// candidate than the one represented by the durable append receipt.
pub fn build_structural_canary_plan_v1(
    registry: &DurableTopologyProposalRegistryV1,
    proposal_id: &StableId,
    candidate_id: StableId,
    baseline_health_digest: Digest32,
    maximum_steps: u32,
    maximum_regressions: u32,
    minimum_successful_steps: u32,
) -> Result<StructuralCanaryPlanV1, StructuralCanaryErrorV1> {
    let (governed, durable) = registry
        .canary_binding(proposal_id)
        .map_err(|_| StructuralCanaryErrorV1::Binding)?
        .ok_or(StructuralCanaryErrorV1::Binding)?;
    if durable.authority.grants_any()
        || durable.sequence == 0
        || durable.frame_digest.is_zero()
        || durable.proposal_id != governed.proposal.proposal_id
        || durable.proposal_digest != governed.proposal.proposal_digest
        || durable.admission_digest != governed.admission_digest
    {
        return Err(StructuralCanaryErrorV1::Binding);
    }

    let candidate = governed
        .proposal
        .candidates
        .iter()
        .find(|candidate| candidate.candidate_id == candidate_id)
        .ok_or(StructuralCanaryErrorV1::Binding)?;
    if candidate.kind != TopologyCandidateKindV2::Update || candidate.changes.len() != 1 {
        return Err(StructuralCanaryErrorV1::Binding);
    }
    let change = &candidate.changes[0];
    let handoff = governed
        .handoffs
        .iter()
        .find(|handoff| {
            handoff.module_id == change.module_id
                && handoff.plan_digest == change.writer_handoff_digest
        })
        .ok_or(StructuralCanaryErrorV1::Binding)?;
    if handoff.plan_digest != change.writer_handoff_digest
        || handoff.rollback_digest != change.rollback_digest
    {
        return Err(StructuralCanaryErrorV1::Binding);
    }

    let plan = StructuralCanaryPlanV1 {
        topology_admission_digest: governed.admission_digest,
        durable_registry_scope_digest: registry.scope_digest(),
        durable_registry_writer_fence: registry.writer_fence(),
        durable_registry_sequence: durable.sequence,
        durable_registry_frame_digest: durable.frame_digest,
        candidate_id,
        rollback_plan_digest: change.rollback_digest,
        writer_handoff_set_digest: governed.handoff_set_digest,
        baseline_health_digest,
        maximum_steps,
        maximum_regressions,
        minimum_successful_steps,
    };
    validate_plan(&plan)?;
    Ok(plan)
}

fn validate_plan(plan: &StructuralCanaryPlanV1) -> Result<(), StructuralCanaryErrorV1> {
    if plan.topology_admission_digest.is_zero()
        || plan.durable_registry_scope_digest.is_zero()
        || plan.durable_registry_writer_fence == 0
        || plan.durable_registry_sequence == 0
        || plan.durable_registry_frame_digest.is_zero()
        || plan.rollback_plan_digest.is_zero()
        || plan.writer_handoff_set_digest.is_zero()
        || plan.baseline_health_digest.is_zero()
        || plan.maximum_steps == 0
        || plan.maximum_steps > 1_024
        || plan.minimum_successful_steps == 0
        || plan.minimum_successful_steps > plan.maximum_steps
        || plan.maximum_regressions > plan.maximum_steps
    {
        return Err(StructuralCanaryErrorV1::InvalidPlan);
    }
    Ok(())
}

impl StructuralCanaryControllerV1 {
    pub fn new(plan: StructuralCanaryPlanV1) -> Result<Self, StructuralCanaryErrorV1> {
        validate_plan(&plan)?;
        let plan_digest = digest_plan(&plan);
        Ok(Self {
            plan,
            plan_digest,
            state: StructuralCanaryStateV1::Prepared,
            observed_steps: 0,
            successful_steps: 0,
            regression_count: 0,
            last_observation_digest: Digest32::ZERO,
            observation_chain_digest: Digest32::ZERO,
        })
    }

    pub const fn state(&self) -> StructuralCanaryStateV1 {
        self.state
    }

    #[must_use]
    pub const fn plan_digest(&self) -> Digest32 {
        self.plan_digest
    }

    pub fn observe(
        &mut self,
        observation: StructuralCanaryObservationV1,
    ) -> Result<StructuralCanaryReceiptV1, StructuralCanaryErrorV1> {
        if matches!(
            self.state,
            StructuralCanaryStateV1::Accepted | StructuralCanaryStateV1::Aborted
        ) {
            return Err(StructuralCanaryErrorV1::Terminal);
        }
        let expected = self
            .observed_steps
            .checked_add(1)
            .ok_or(StructuralCanaryErrorV1::Sequence)?;
        if observation.sequence != expected
            || observation.sequence > self.plan.maximum_steps
            || observation.regression_count > observation.sequence
        {
            return Err(StructuralCanaryErrorV1::Sequence);
        }
        if observation.health_digest.is_zero()
            || observation.evidence_digest.is_zero()
            || observation.regression_count < self.regression_count
        {
            return Err(StructuralCanaryErrorV1::Observation);
        }

        let previous_chain_digest = self.observation_chain_digest;
        let mut bytes = b"hepta.plasticity.structural-canary-observation.v2\0".to_vec();
        bytes.extend_from_slice(self.plan_digest.as_array());
        bytes.extend_from_slice(previous_chain_digest.as_array());
        bytes.extend_from_slice(&observation.sequence.to_be_bytes());
        bytes.extend_from_slice(observation.health_digest.as_array());
        bytes.extend_from_slice(observation.evidence_digest.as_array());
        bytes.extend_from_slice(&observation.regression_count.to_be_bytes());
        bytes.push(u8::from(observation.safety_violation));
        bytes.push(u8::from(observation.lineage_mismatch));
        bytes.push(u8::from(observation.rollback_verified));
        self.last_observation_digest = Digest32::of_bytes(&bytes);

        let mut chain = b"hepta.plasticity.structural-canary-chain.v1\0".to_vec();
        chain.extend_from_slice(self.plan_digest.as_array());
        chain.extend_from_slice(previous_chain_digest.as_array());
        chain.extend_from_slice(self.last_observation_digest.as_array());
        self.observation_chain_digest = Digest32::of_bytes(&chain);
        self.observed_steps = observation.sequence;
        self.regression_count = observation.regression_count;

        let terminal_fault = observation.safety_violation
            || observation.lineage_mismatch
            || !observation.rollback_verified;
        // Reconcile delayed regressions before producing even an abort receipt.
        // A terminal fault earns no successful current step. Without individual
        // regression identities, subtract the full count from prior safe steps.
        self.successful_steps = if terminal_fault {
            (self.observed_steps - 1).saturating_sub(self.regression_count)
        } else {
            self.observed_steps - self.regression_count
        };
        if terminal_fault || observation.regression_count > self.plan.maximum_regressions {
            self.state = StructuralCanaryStateV1::Aborted;
            return Ok(self.receipt());
        }

        self.state = StructuralCanaryStateV1::Running;
        Ok(self.receipt())
    }

    pub fn finish(&mut self) -> Result<StructuralCanaryReceiptV1, StructuralCanaryErrorV1> {
        if matches!(
            self.state,
            StructuralCanaryStateV1::Aborted | StructuralCanaryStateV1::Accepted
        ) {
            return Ok(self.receipt());
        }
        if self.successful_steps < self.plan.minimum_successful_steps
            || self.last_observation_digest.is_zero()
            || self.observation_chain_digest.is_zero()
        {
            return Err(StructuralCanaryErrorV1::InsufficientEvidence);
        }
        self.state = StructuralCanaryStateV1::Accepted;
        Ok(self.receipt())
    }

    fn receipt(&self) -> StructuralCanaryReceiptV1 {
        let mut bytes = b"hepta.plasticity.structural-canary-receipt.v2\0".to_vec();
        bytes.extend_from_slice(self.plan_digest.as_array());
        bytes.push(match self.state {
            StructuralCanaryStateV1::Prepared => 0,
            StructuralCanaryStateV1::Running => 1,
            StructuralCanaryStateV1::Accepted => 2,
            StructuralCanaryStateV1::Aborted => 3,
        });
        bytes.extend_from_slice(&self.observed_steps.to_be_bytes());
        bytes.extend_from_slice(&self.successful_steps.to_be_bytes());
        bytes.extend_from_slice(self.last_observation_digest.as_array());
        bytes.extend_from_slice(self.observation_chain_digest.as_array());
        StructuralCanaryReceiptV1 {
            state: self.state,
            plan_digest: self.plan_digest,
            observed_steps: self.observed_steps,
            successful_steps: self.successful_steps,
            last_observation_digest: self.last_observation_digest,
            observation_chain_digest: self.observation_chain_digest,
            receipt_digest: Digest32::of_bytes(&bytes),
        }
    }
}

#[cfg(test)]
#[path = "topology_alternative_tests.rs"]
mod alternative_tests;

fn digest_plan(plan: &StructuralCanaryPlanV1) -> Digest32 {
    let mut bytes = b"hepta.plasticity.structural-canary-plan.v3\0".to_vec();
    bytes.extend_from_slice(plan.topology_admission_digest.as_array());
    bytes.extend_from_slice(plan.durable_registry_scope_digest.as_array());
    bytes.extend_from_slice(&plan.durable_registry_writer_fence.to_be_bytes());
    bytes.extend_from_slice(&plan.durable_registry_sequence.to_be_bytes());
    bytes.extend_from_slice(plan.durable_registry_frame_digest.as_array());
    let candidate = plan.candidate_id.as_str().as_bytes();
    bytes.extend_from_slice(&(candidate.len() as u64).to_be_bytes());
    bytes.extend_from_slice(candidate);
    bytes.extend_from_slice(plan.rollback_plan_digest.as_array());
    bytes.extend_from_slice(plan.writer_handoff_set_digest.as_array());
    bytes.extend_from_slice(plan.baseline_health_digest.as_array());
    bytes.extend_from_slice(&plan.maximum_steps.to_be_bytes());
    bytes.extend_from_slice(&plan.maximum_regressions.to_be_bytes());
    bytes.extend_from_slice(&plan.minimum_successful_steps.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "topology_canary_regression_tests.rs"]
mod regression_tests;

#[cfg(test)]
mod tests {
    use super::*;

    fn digest(value: &[u8]) -> Digest32 {
        Digest32::of_bytes(value)
    }
    fn id(value: &str) -> StableId {
        StableId::new(value).expect("valid id")
    }
    fn plan() -> StructuralCanaryPlanV1 {
        StructuralCanaryPlanV1 {
            topology_admission_digest: digest(b"admission"),
            durable_registry_scope_digest: digest(b"registry-scope"),
            durable_registry_writer_fence: 1,
            durable_registry_sequence: 1,
            durable_registry_frame_digest: digest(b"durable-frame"),
            candidate_id: id("topology:candidate:1"),
            rollback_plan_digest: digest(b"rollback"),
            writer_handoff_set_digest: digest(b"handoffs"),
            baseline_health_digest: digest(b"baseline"),
            maximum_steps: 4,
            maximum_regressions: 0,
            minimum_successful_steps: 2,
        }
    }

    #[test]
    fn canary_accepts_only_after_bounded_success_and_verified_rollback() {
        let mut controller = StructuralCanaryControllerV1::new(plan()).expect("controller");
        let first = controller
            .observe(StructuralCanaryObservationV1 {
                sequence: 1,
                health_digest: digest(b"h1"),
                evidence_digest: digest(b"e1"),
                regression_count: 0,
                safety_violation: false,
                lineage_mismatch: false,
                rollback_verified: true,
            })
            .expect("first");
        assert_eq!(first.state, StructuralCanaryStateV1::Running);
        let second = controller
            .observe(StructuralCanaryObservationV1 {
                sequence: 2,
                health_digest: digest(b"h2"),
                evidence_digest: digest(b"e2"),
                regression_count: 0,
                safety_violation: false,
                lineage_mismatch: false,
                rollback_verified: true,
            })
            .expect("second");
        assert_eq!(second.state, StructuralCanaryStateV1::Running);
        let accepted = controller.finish().expect("finish");
        assert_eq!(accepted.state, StructuralCanaryStateV1::Accepted);
        assert_eq!(accepted.observed_steps, 2);
        assert_eq!(accepted.successful_steps, 2);
        assert!(!accepted.plan_digest.is_zero());
        assert!(!accepted.observation_chain_digest.is_zero());
    }

    #[test]
    fn regression_budget_cannot_exceed_canary_horizon() {
        let mut invalid = plan();
        invalid.maximum_regressions = invalid.maximum_steps + 1;
        assert!(matches!(
            StructuralCanaryControllerV1::new(invalid),
            Err(StructuralCanaryErrorV1::InvalidPlan)
        ));
    }

    #[test]
    fn any_safety_violation_aborts_terminally() {
        let mut controller = StructuralCanaryControllerV1::new(plan()).expect("controller");
        let receipt = controller
            .observe(StructuralCanaryObservationV1 {
                sequence: 1,
                health_digest: digest(b"h1"),
                evidence_digest: digest(b"e1"),
                regression_count: 0,
                safety_violation: true,
                lineage_mismatch: false,
                rollback_verified: true,
            })
            .expect("observation");
        assert_eq!(receipt.state, StructuralCanaryStateV1::Aborted);
    }

    #[test]
    fn receipt_binds_the_full_plan_and_observation_history() {
        let mut left = StructuralCanaryControllerV1::new(plan()).expect("left");
        let mut changed_plan = plan();
        changed_plan.rollback_plan_digest = digest(b"other-rollback");
        let mut right = StructuralCanaryControllerV1::new(changed_plan).expect("right");

        let observation = StructuralCanaryObservationV1 {
            sequence: 1,
            health_digest: digest(b"h1"),
            evidence_digest: digest(b"e1"),
            regression_count: 0,
            safety_violation: false,
            lineage_mismatch: false,
            rollback_verified: true,
        };
        let left_receipt = left.observe(observation.clone()).expect("left observation");
        let right_receipt = right.observe(observation).expect("right observation");
        assert_ne!(left_receipt.plan_digest, right_receipt.plan_digest);
        assert_ne!(
            left_receipt.observation_chain_digest,
            right_receipt.observation_chain_digest
        );
        assert_ne!(left_receipt.receipt_digest, right_receipt.receipt_digest);

        let second = left
            .observe(StructuralCanaryObservationV1 {
                sequence: 2,
                health_digest: digest(b"h2"),
                evidence_digest: digest(b"e2"),
                regression_count: 0,
                safety_violation: false,
                lineage_mismatch: false,
                rollback_verified: true,
            })
            .expect("second observation");
        assert_ne!(
            left_receipt.observation_chain_digest,
            second.observation_chain_digest
        );
        assert_eq!(second.state, StructuralCanaryStateV1::Running);
    }
}
