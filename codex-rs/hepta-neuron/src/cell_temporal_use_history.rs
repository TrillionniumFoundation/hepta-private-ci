//! Reconstruct which register fed a committed clocked CJ06 inference.
//! A validated source and request prove neither an external effect nor utility.

use super::*;
use crate::CellCheckpointV1;
use crate::TemporalTraceConfigV1;
use crate::cell::CellPreparationModeV1;
use crate::cell::prepare_from_snapshot;
use crate::cell_inference::admission_for_step;

/// Read-only historical evidence. The admission is the original intent, before
/// queue measurement. Only the committed receipt describes the final decision.
/// Authenticate the owner at query time. These public fields grant no authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalMemUseV1 {
    pub source: CellTemporalMemObservationV1,
    pub slot: CellTemporalMemSlotV1,
    pub admission_anchor: JournalAnchor,
    pub admission: CellInferenceAdmissionV1<TemporalTraceConfigV1>,
    pub receipt: CellDecisionReceiptV1,
    pub observed_at: JournalAnchor,
}

// A CJ06 admission sets pending without advancing either numerical state or
// receipt list. Both scopes were idle at the preceding boundary. Check that the
// latest receipts actually describe these states, including after any reset.
fn source_at_admission(
    header_digest: Digest32,
    predecessor: JournalAnchor,
    trace: &CellJournalPartitionV1<TemporalTraceConfigV1>,
    memory: &CellMemJournalPartitionV1,
    owner: &CellPartitionOwnerV1<TemporalTraceConfigV1>,
    mem_owner: &CellMemStoreV1,
) -> Result<CellTemporalMemObservationV1, CellExecutionError> {
    let snapshot = owner.snapshot(&trace.scope)?;
    let receipt = owner.last_committed(&trace.scope)?;
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .ok_or(CellExecutionError::CommitConflict)?;
    let mem_snapshot = mem_owner.snapshot(&memory.scope)?;
    let mem_receipt = mem_owner.last_committed(&memory.scope)?;
    mem_snapshot.checkpoint.validate(&memory.definition)?;
    if snapshot.definition_digest != trace.definition.semantic_digest()?
        || receipt.scope != snapshot.scope
        || receipt.source_frontier != snapshot.source_frontier
        || receipt.bundle_digest != trace.definition.bundle_digest
        || receipt.checkpoint_after != checkpoint.digest()
        || mem_snapshot.definition_digest != memory.definition.semantic_digest()?
        || mem_receipt.after != mem_snapshot
    {
        return Err(CellExecutionError::CommitConflict);
    }
    Ok(CellTemporalMemObservationV1 {
        trace: CellWitnessedCheckpointV1 {
            journal_header_digest: header_digest,
            shared_frame_anchor: predecessor,
            partition_snapshot: snapshot,
            receipt: receipt.clone(),
        },
        memory: CellMemWitnessedCheckpointV1 {
            journal_header_digest: header_digest,
            shared_frame_anchor: predecessor,
            partition_snapshot: mem_snapshot,
            receipt: mem_receipt.clone(),
        },
    })
}

#[path = "cell_temporal_write_history.rs"]
mod writes;
pub use writes::CellTemporalMemLineageV1;

#[derive(Default)]
struct Capture {
    start: Option<Result<Start, CellExecutionError>>,
    commit: Option<JournalAnchor>,
}

struct Start {
    admission_anchor: JournalAnchor,
    source: CellTemporalMemObservationV1,
    admission: CellInferenceAdmissionV1<TemporalTraceConfigV1>,
    writer: Result<writes::Origin, CellExecutionError>,
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, TemporalTraceConfigV1> {
    /// Reconstruct one original use with the same checks as the batch reader.
    pub fn witnessed_temporal_mem_use(
        &mut self,
        input: &CellStepInputV1,
        slot: CellTemporalMemSlotV1,
    ) -> Result<CellTemporalMemUseV1, CellExecutionError> {
        self.witnessed_temporal_mem_uses(&[(input, slot)])?
            .pop()
            .map(|lineage| lineage.evidence)
            .ok_or(CellExecutionError::OperationConflict)
    }

    /// Replay the full journal once under the owner's lock. Return all distinct
    /// committed uses in query order at a single witnessed head, or no results.
    /// At most 64 requests may be joined in one batch to bound retained copies.
    /// No model call, file repair, witness advance or credit write is performed.
    pub fn witnessed_temporal_mem_uses(
        &mut self,
        queries: &[(&CellStepInputV1, CellTemporalMemSlotV1)],
    ) -> Result<Vec<CellTemporalMemLineageV1>, CellExecutionError> {
        self.require_healthy()?;
        let ([trace], [memory]) = (self.specs.as_slice(), self.mem_specs.as_slice()) else {
            return Err(CellExecutionError::IncompatibleBundle);
        };
        if !self.header.starts_with(temporal_memory::MAGIC)
            || trace.definition.runtime.encoder_digest != CellTemporalMemEncoderV1::identity()
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if queries.is_empty() {
            return Err(CellExecutionError::InvalidInput);
        }
        if queries.len() > 64 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut requested = std::collections::BTreeMap::new();
        for (index, (input, _)) in queries.iter().enumerate() {
            if input.scope != trace.scope {
                return Err(CellExecutionError::ScopeMismatch);
            }
            if input.candidates.len() != trace.definition.candidates.len()
                || input.observation.len() > trace.definition.max_input_bytes
            {
                return Err(CellExecutionError::InvalidInput);
            }
            if requested
                .insert(input.operation_id.as_str(), index)
                .is_some()
            {
                return Err(CellExecutionError::OperationConflict);
            }
        }
        let head = self.head.ok_or(CellExecutionError::OperationConflict)?;
        let header_digest = Digest32::of_bytes(&self.header);
        let mut idle = None;
        let mut captures: Vec<_> = queries.iter().map(|_| Capture::default()).collect();
        let mut writers = writes::Writers::default();
        let mut consistent = Ok(());
        let mut trace_pending = false;
        self.healthy = false;
        let replayed = replay_observed(
            &mut self.file,
            &self.header,
            (&self.specs, &self.mem_specs),
            self.max_records,
            Some(head),
            &self.replay,
            |anchor, owner, mem_owner| {
                if consistent.is_ok() {
                    consistent = writers.observe(anchor, mem_owner, memory);
                }
                let pending = owner.pending_record_reservations() != 0;
                if let Some(predecessor) = idle
                    && pending
                    && let Ok(Some(intent)) = owner.pending_inference(&trace.scope)
                    && let Some(&index) = requested.get(intent.operation_id.as_str())
                {
                    let source = source_at_admission(
                        header_digest,
                        predecessor,
                        trace,
                        memory,
                        owner,
                        mem_owner,
                    );
                    captures[index].start = Some(source.map(|source| Start {
                        admission_anchor: anchor,
                        writer: writers.origin(queries[index].1, &source.memory.partition_snapshot),
                        source,
                        admission: intent,
                    }));
                }
                if trace_pending
                    && !pending
                    && let Ok(receipt) = owner.last_committed(&trace.scope)
                    && let Some(&index) = requested.get(receipt.operation_id.as_str())
                {
                    captures[index].commit = Some(anchor);
                }
                trace_pending = pending;
                idle = (!pending && mem_owner.reservations() == 0).then_some(anchor);
            },
        )?;
        if !replayed.complete
            || replayed.head != Some(head)
            || replayed.length != self.length
            || self
                .witness
                .current()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                != Some(head)
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        consistent?;
        self.healthy = true;
        queries
            .iter()
            .zip(captures)
            .map(|(&(input, slot), capture)| {
                let Start {
                    admission_anchor,
                    source,
                    admission,
                    writer,
                } = capture
                    .start
                    .ok_or(CellExecutionError::OperationConflict)??;
                if admission.semantic_request_digest
                    != crate::cell_binding::semantic_request_digest(
                        trace.definition.semantic_digest()?,
                        input,
                    )
                    || input.observation
                        != Self::encode_temporal_mem_source(&trace.definition, &source, slot)?
                {
                    return Err(CellExecutionError::OperationConflict);
                }
                let prepared = prepare_from_snapshot(
                    &trace.definition,
                    source.trace.partition_snapshot.clone(),
                    &CellTemporalMemEncoderV1,
                    input.clone(),
                    admission.admitted_at_micros,
                    CellPreparationModeV1::Fresh,
                )?;
                let mut expected = admission_for_step(&prepared, admission.admitted_at_micros)?;
                expected.host_queue_age_micros = None;
                if expected != admission {
                    return Err(CellExecutionError::OperationConflict);
                }
                let receipt = replayed
                    .owner
                    .lookup(
                        &input.scope,
                        &input.operation_id,
                        admission.semantic_request_digest,
                    )?
                    .ok_or(CellExecutionError::InferencePending)?;
                if receipt.checkpoint_before != source.trace.receipt.checkpoint_after
                    || receipt.operation_digest != admission.model_request.input_digest
                {
                    return Err(CellExecutionError::CommitConflict);
                }
                let writes::Origin {
                    admitted: write_admission_anchor,
                    committed: write_anchor,
                    receipt: write,
                } = writer?;
                let commit_anchor = capture.commit.ok_or(CellExecutionError::CommitConflict)?;
                if write_admission_anchor.sequence >= write_anchor.sequence
                    || write_anchor.sequence > source.memory.shared_frame_anchor.sequence
                    || source.memory.shared_frame_anchor.sequence >= admission_anchor.sequence
                    || admission_anchor.sequence >= commit_anchor.sequence
                    || commit_anchor.sequence > head.sequence
                {
                    return Err(CellExecutionError::CommitConflict);
                }
                Ok(CellTemporalMemLineageV1 {
                    evidence: CellTemporalMemUseV1 {
                        source,
                        slot,
                        admission_anchor,
                        admission,
                        receipt,
                        observed_at: head,
                    },
                    write,
                    write_admission_anchor,
                    write_anchor,
                    commit_anchor,
                })
            })
            .collect()
    }
}
