//! Exact continuation intents. These bindings grant no dispatch or source authority.

use std::fmt;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellCapsuleCheckpointV1;
use crate::CellExecutionError;
use crate::CellScopeV1;

/// This is an expected owner snapshot, not evidence that its source is current.
/// A host must compare it with its independently opened source and state owners.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCapsuleRequestBindingV1 {
    pub scope: CellScopeV1,
    pub definition_digest: Digest32,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
    pub revision: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellCapsuleOperationV1 {
    Read,
    Advance,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCapsuleRequestSpecV1 {
    pub binding: CellCapsuleRequestBindingV1,
    pub operation_id: StableId,
    pub operation: CellCapsuleOperationV1,
    pub target_time_ns: u64,
    pub admitted_at_micros: u64,
    pub deadline_micros: u64,
}

/// The complete starting state and input bytes remain available to the backend.
/// A digest is an additional replay fence, never a replacement for either value.
#[derive(Clone, Eq, PartialEq)]
pub struct CellCapsuleRequestV1 {
    spec: CellCapsuleRequestSpecV1,
    checkpoint: Arc<CellCapsuleCheckpointV1>,
    input: Arc<[u8]>,
    target_ticks: Vec<u64>,
    expected_steps: u64,
    semantic_digest: Digest32,
    request_digest: Digest32,
}

impl fmt::Debug for CellCapsuleRequestV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("CellCapsuleRequestV1")
            .field("spec", &self.spec)
            .field("checkpoint", &self.checkpoint.digest())
            .field("input_bytes", &self.input.len())
            .field("request_digest", &self.request_digest)
            .finish()
    }
}

impl CellCapsuleRequestV1 {
    /// Validate clock arithmetic and seal immutable, bounded request semantics.
    /// Neither this constructor nor its caller-supplied binding grants CURRENT.
    pub fn new(
        spec: CellCapsuleRequestSpecV1,
        checkpoint: Arc<CellCapsuleCheckpointV1>,
        input: Vec<u8>,
    ) -> Result<Self, CellExecutionError> {
        if spec.binding.scope.principal_digest.is_zero()
            || spec.binding.definition_digest.is_zero()
            || spec.binding.source_frontier.is_zero()
            || spec.binding.writer_epoch == 0
            || spec.admitted_at_micros == 0
            || spec.admitted_at_micros >= spec.deadline_micros
            || input.len() > 1024 * 1024
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let target_ticks = checkpoint
            .checked_target_ticks(spec.target_time_ns)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        match spec.operation {
            CellCapsuleOperationV1::Read => {
                if spec.target_time_ns != checkpoint.physical_time_ns() || !input.is_empty() {
                    return Err(CellExecutionError::InvalidInput);
                }
            }
            CellCapsuleOperationV1::Advance => {
                if spec.target_time_ns <= checkpoint.physical_time_ns() || input.is_empty() {
                    return Err(CellExecutionError::InvalidInput);
                }
                let contract: serde_json::Value =
                    serde_json::from_slice(&checkpoint.files().contract)
                        .map_err(|_| CellExecutionError::InvalidInput)?;
                let expected = contract
                    .get("events_test_fixture_sha256")
                    .and_then(serde_json::Value::as_str)
                    .and_then(|value| value.parse::<Digest32>().ok())
                    .ok_or(CellExecutionError::InvalidInput)?;
                if expected != Digest32::of_bytes(&input) {
                    return Err(CellExecutionError::ModelBindingMismatch);
                }
            }
        }
        let expected_steps = target_ticks
            .iter()
            .zip(checkpoint.clocks())
            .try_fold(0_u64, |total, (target, clock)| {
                total.checked_add(target - clock.tick)
            })
            .ok_or(CellExecutionError::CapacityExceeded)?;
        let mut semantic = b"hepta.cell.capsule-request.semantic.v1".to_vec();
        for digest in [
            spec.binding.scope.digest(),
            spec.binding.definition_digest,
            spec.binding.source_frontier,
            Digest32::of_bytes(&input),
        ] {
            semantic.extend_from_slice(digest.as_array());
        }
        let id = spec.operation_id.as_str().as_bytes();
        semantic.extend_from_slice(&(id.len() as u64).to_be_bytes());
        semantic.extend_from_slice(id);
        semantic.push(match spec.operation {
            CellCapsuleOperationV1::Read => 0,
            CellCapsuleOperationV1::Advance => 1,
        });
        for value in [
            spec.binding.writer_epoch,
            spec.target_time_ns,
            spec.deadline_micros,
        ] {
            semantic.extend_from_slice(&value.to_be_bytes());
        }
        let semantic_digest = Digest32::of_bytes(&semantic);
        let mut exact = b"hepta.cell.capsule-request.exact.v1".to_vec();
        exact.extend_from_slice(semantic_digest.as_array());
        exact.extend_from_slice(checkpoint.digest().as_array());
        exact.extend_from_slice(&spec.binding.revision.to_be_bytes());
        exact.extend_from_slice(&spec.admitted_at_micros.to_be_bytes());
        let request_digest = Digest32::of_bytes(&exact);
        Ok(Self {
            spec,
            checkpoint,
            input: input.into(),
            target_ticks,
            expected_steps,
            semantic_digest,
            request_digest,
        })
    }

    pub fn spec(&self) -> &CellCapsuleRequestSpecV1 {
        &self.spec
    }
    pub fn checkpoint(&self) -> &CellCapsuleCheckpointV1 {
        &self.checkpoint
    }
    pub fn input(&self) -> &[u8] {
        &self.input
    }
    pub fn target_ticks(&self) -> &[u64] {
        &self.target_ticks
    }
    pub fn expected_steps(&self) -> u64 {
        self.expected_steps
    }
    pub fn semantic_digest(&self) -> Digest32 {
        self.semantic_digest
    }
    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }

    /// Pure mechanism validation; source currency must still be rechecked at use.
    pub fn validate_successor(
        &self,
        next: &CellCapsuleCheckpointV1,
    ) -> Result<(), CellExecutionError> {
        if next.physical_time_ns() != self.spec.target_time_ns
            || next.clocks().len() != self.target_ticks.len()
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        for ((prior, next), tick) in self
            .checkpoint
            .clocks()
            .iter()
            .zip(next.clocks())
            .zip(&self.target_ticks)
        {
            if prior.model_id != next.model_id
                || prior.period_ns != next.period_ns
                || prior.input_factor != next.input_factor
                || next.tick != *tick
            {
                return Err(CellExecutionError::StateTransitionRejected);
            }
        }
        for (component, digest) in self.checkpoint.components() {
            if component != "clock"
                && component != "state"
                && next.components().get(component) != Some(digest)
            {
                return Err(CellExecutionError::ModelBindingMismatch);
            }
        }
        if self.checkpoint.arrays().arrays().len() != next.arrays().arrays().len() {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        for (before, after) in self
            .checkpoint
            .arrays()
            .arrays()
            .zip(next.arrays().arrays())
        {
            let (_, name) = before
                .name
                .rsplit_once("__")
                .ok_or(CellExecutionError::ModelBindingMismatch)?;
            let temporal = ["fast.", "eligibility.", "slow."]
                .iter()
                .any(|prefix| name.starts_with(prefix));
            if before.name != after.name
                || before.dtype != after.dtype
                || before.shape != after.shape
                || (!temporal && before.bytes != after.bytes)
            {
                return Err(CellExecutionError::ModelBindingMismatch);
            }
        }
        if self.spec.operation == CellCapsuleOperationV1::Read
            && (self.checkpoint.components() != next.components()
                || !self.checkpoint.arrays().arrays().eq(next.arrays().arrays()))
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }
}
