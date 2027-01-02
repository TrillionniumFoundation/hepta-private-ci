//! The same pure transition checks guard durable append and cold replay.

use codex_hepta_types::Digest32;

use crate::CellCheckpointV1;
use crate::CellKernelV1;
use crate::SparseTick;
use crate::cell_journal::CellJournalPartitionV1;
use crate::cell_types::*;

/// Recompute bounded kernel state without executing a model. The live owner
/// must compare the returned checkpoint with the proposed state before append;
/// replay uses it directly because V1 records store the original tick.
pub(crate) fn validate_commit<K: CellKernelV1>(
    spec: &CellJournalPartitionV1<K>,
    snapshot: &CellOwnerSnapshotV1<K>,
    tick: &SparseTick,
    receipt: &CellDecisionReceiptV1,
    deadline_micros: u64,
    decided_at_micros: u64,
    committed_at_micros: u64,
) -> Result<K::Checkpoint, CellExecutionError> {
    let (checkpoint, signal) = spec
        .definition
        .native
        .step(tick, snapshot.checkpoint.as_ref())
        .map_err(|_| CellExecutionError::InvalidInput)?;
    if deadline_micros <= tick.monotonic_micros
        || decided_at_micros < tick.monotonic_micros
        || committed_at_micros < decided_at_micros
        || receipt.deadline_exceeded != (committed_at_micros >= deadline_micros)
        || tick.monotonic_micros == 0
        || tick.scope_digest != spec.scope.digest()
        || tick.body_digest != spec.definition.bundle_digest
        || tick.input_digest != receipt.operation_digest
        || receipt.scope != spec.scope
        || receipt.semantic_request_digest.is_zero()
        || receipt.bundle_digest != spec.definition.bundle_digest
        || receipt.source_frontier != snapshot.source_frontier
        || receipt.checkpoint_before
            != snapshot
                .checkpoint
                .as_ref()
                .map_or(Digest32::ZERO, CellCheckpointV1::digest)
        || receipt.checkpoint_after != checkpoint.digest()
        || receipt.model_output_digest.is_zero()
        || receipt.confidence_ppm > 1_000_000
        || receipt.ood_ppm > 1_000_000
        || receipt.cost.checkpoint_bytes != checkpoint.bounded_encoded_bytes() as u64
        || receipt
            .cost
            .consumed_input_bytes
            .checked_add(receipt.cost.truncated_input_bytes)
            .is_none_or(|total| total > spec.definition.max_input_bytes)
        || receipt.policy.len() != spec.definition.candidates.len()
        || receipt
            .policy
            .iter()
            .zip(&spec.definition.candidates)
            .any(|(p, c)| {
                p.candidate_id != c.candidate_id
                    || (c.kind == CellCandidateKindV1::Abstain && !p.allowed)
                    || (!p.allowed && p.probability_ppm != 0)
            })
        || receipt
            .policy
            .iter()
            .filter(|p| {
                p.probability_ppm == 1_000_000 && p.candidate_id == receipt.selected_candidate
            })
            .count()
            != 1
        || receipt
            .policy
            .iter()
            .map(|p| u64::from(p.probability_ppm))
            .sum::<u64>()
            != 1_000_000
    {
        return Err(CellExecutionError::InvalidInput);
    }
    let abstain_candidate = spec
        .definition
        .candidates
        .iter()
        .find(|c| c.kind == CellCandidateKindV1::Abstain)
        .ok_or(CellExecutionError::InvalidInput)?;
    if receipt.deadline_exceeded && receipt.selected_candidate != abstain_candidate.candidate_id {
        return Err(CellExecutionError::InvalidInput);
    }
    if let Some(seal) = spec.definition.native.auxiliary_seal() {
        seal.check_commit(&spec.definition, tick, &signal, receipt, deadline_micros)?;
    }
    Ok(checkpoint)
}
