//! Original canonical context and conservative MEM consumption deadline.

use super::AgentdMemClockSampleV1;
use super::failure;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemActionV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::time::Duration;
use std::time::Instant;

/// Host-retained description of the original operation. This is ordinary data,
/// not dispatch authority. Cold use must preserve the original clock epoch and
/// deadline, and the operation ID must be formed before the original admission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdMemOperationV1 {
    pub scope: CellScopeV1,
    pub definition_digest: Digest32,
    pub source_frontier: Digest32,
    pub clock_epoch: Digest32,
    pub deadline_micros: u64,
    pub macro_sequence: u64,
    pub action: CellMemActionV1,
}

/// Bind new MEM operations to their original canonical input and policy template.
/// Decreasing budgets and clock samples are excluded. The complete numerical
/// predecessor remains bound by the original MEM request and owner admission.
/// This does not change the existing Sparse V1 operation identity.
pub fn canonical_agentd_mem_operation_id_v1(
    input: &CanonicalPortInputV1,
    template: &CalibratedDecisionRequestV1,
    operation: &AgentdMemOperationV1,
) -> Result<StableId, CellExecutionError> {
    let template_digest = canonical_calibrated_request_digest_v1(template)
        .map_err(|_| CellExecutionError::InvalidInput)?;
    let digests = [
        input.snapshot_digest,
        input.objective_digest,
        input.candidate_set_digest,
        input.predecessor_digest,
        operation.scope.digest(),
        operation.definition_digest,
        operation.source_frontier,
        operation.clock_epoch,
        template_digest,
    ];
    let (tag, value) = match operation.action {
        CellMemActionV1::Hold => (0_u8, 0_i32),
        CellMemActionV1::Write(value) => (1, value),
        CellMemActionV1::Reset => (2, 0),
    };
    if input.stage != CanonicalStageV1::NeuralSignalCollected
        || input.run_id != operation.scope.run_id
        || template.objective_digest != input.objective_digest
        || operation.scope.principal_digest.is_zero()
        || digests.into_iter().any(Digest32::is_zero)
        || operation.deadline_micros == 0
        || !(1..=i64::MAX as u64).contains(&operation.macro_sequence)
        || !(-(8 << 24)..=(8 << 24)).contains(&value)
    {
        return Err(CellExecutionError::InvalidInput);
    }
    let mut bytes = b"hepta.agentd.mem-operation.v1\0".to_vec();
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&operation.deadline_micros.to_be_bytes());
    bytes.extend_from_slice(&operation.macro_sequence.to_be_bytes());
    bytes.push(tag);
    bytes.extend_from_slice(&value.to_be_bytes());
    StableId::new(format!("agentd-mem.{}", Digest32::of_bytes(&bytes)))
        .map_err(|_| CellExecutionError::InvalidInput)
}

pub(super) struct OriginalWindow {
    epoch: Digest32,
    deadline_micros: u64,
    last_micros: u64,
    pub(super) expires_at: Instant,
}

impl OriginalWindow {
    pub(super) fn start(
        input: &CanonicalPortInputV1,
        operation: &AgentdMemOperationV1,
        clock: &mut impl FnMut() -> AgentdMemClockSampleV1,
    ) -> Result<Self, CanonicalPortFailureV1> {
        // Capture before sampling: the local mapping cannot extend the original
        // remaining interval by the time spent obtaining the clock sample.
        let sampled_at = Instant::now();
        let sample = clock();
        if sample.epoch != operation.clock_epoch {
            return Err(failure(
                "MEM clock epoch",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        let remaining = operation
            .deadline_micros
            .checked_sub(sample.micros)
            .filter(|remaining| *remaining > 0)
            .ok_or_else(|| failure("expired MEM result", CanonicalPortFailureClassV1::TimedOut))?;
        if remaining > input.budget_micros {
            return Err(failure(
                "MEM original deadline budget",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        let expires_at = sampled_at
            .checked_add(Duration::from_micros(remaining))
            .ok_or_else(|| failure("MEM local deadline", CanonicalPortFailureClassV1::TimedOut))?;
        let mut window = Self {
            epoch: operation.clock_epoch,
            deadline_micros: operation.deadline_micros,
            last_micros: sample.micros,
            expires_at,
        };
        window.observe(sample)?;
        Ok(window)
    }

    pub(super) fn observe(
        &mut self,
        sample: AgentdMemClockSampleV1,
    ) -> Result<(), CanonicalPortFailureV1> {
        if sample.epoch != self.epoch || sample.micros < self.last_micros {
            return Err(failure(
                "MEM clock changed",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        if sample.micros >= self.deadline_micros || Instant::now() >= self.expires_at {
            return Err(failure(
                "late MEM result",
                CanonicalPortFailureClassV1::TimedOut,
            ));
        }
        self.last_micros = sample.micros;
        Ok(())
    }
}
