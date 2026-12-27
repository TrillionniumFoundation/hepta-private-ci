//! One explicit, bounded feed-forward readout. Only the three named roles
//! contribute. The host must bind the corresponding encoder to the target.

use super::CellPopulationRunV1;
use crate::AnchorWitnessStore;
use crate::CellEncodingRequestV1;
use crate::CellExecutionError;
use crate::CellFamilyV1;
use crate::CellMixedCheckpointV1;
use crate::CellMixedKernelV1;
use crate::CellRoleKernelV1;
use crate::CellStepInputV1;
use crate::canonical_cell_step_request_digest_v1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Digest32;

const MAGIC: &[u8; 4] = b"DCR1";
const SIZE: usize = 4 + 32 + 3 * 8;
const CHANNELS: [(CellFamilyV1, CellRoleV1); 3] = [
    (CellFamilyV1::Perception, CellRoleV1::Representation),
    (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
    (CellFamilyV1::Prediction, CellRoleV1::Predictor),
];

impl CellMixedKernelV1 {
    /// Identity of the typed DCR1 observation. A distinct encoder remains
    /// host-selected. Changing this schema requires a new role definition.
    pub fn decision_channel_schema_digest() -> Digest32 {
        Digest32::of_bytes(
            b"hepta.cell.DCR1.source-digest32.representation0.memory0.prediction0.i64be.q24.v1",
        )
    }
}

impl<W: AnchorWitnessStore> CellPopulationRunV1<W, CellRoleKernelV1<CellMixedKernelV1>> {
    /// Build one sparse Decision input from the first committed activation
    /// (representation) and first temporal trace (memory, prediction).
    /// Supply the original upstream requests, in that order, as lookup keys.
    ///
    /// This reads the owner's current checkpoints under one journal anchor.
    /// A subsequent local mutation can invalidate this observation. Bind
    /// the resulting step before releasing exclusive ownership of the run.
    /// The envelope is data, not a credential or a grant to dispatch.
    pub fn bind_decision_sources(
        &self,
        mut decision: CellStepInputV1,
        sources: [&CellStepInputV1; 3],
    ) -> Result<CellStepInputV1, CellExecutionError> {
        if !decision.observation.is_empty() || decision.monotonic_micros >= decision.deadline_micros
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let target = &self.specs[self.partition_index(&decision.scope)?].definition;
        if self.role_for(&decision.scope)? != Some((CellFamilyV1::Control, CellRoleV1::Decision))
            || target.native.role().objective_digest != decision.objective_digest
            || target
                .native
                .role()
                .capability_profile
                .observation_schema_digest
                != CellMixedKernelV1::decision_channel_schema_digest()
            || !self.uses_sparse_checkpoint(&decision.scope)?
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        if target.max_input_bytes < SIZE {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut material = b"hepta.cell.committed-decision-input.v1\0".to_vec();
        for d in [
            decision.scope.digest(),
            target.semantic_digest()?,
            decision.objective_digest,
            decision.ndu_snapshot_digest,
            decision.source_frontier,
        ] {
            material.extend_from_slice(d.as_array());
        }
        let mut head = None;
        let mut values = [0_i64; 3];
        for (index, (input, expected)) in sources.into_iter().zip(CHANNELS).enumerate() {
            let definition = &self.specs[self.partition_index(&input.scope)?].definition;
            if self.role_for(&input.scope)? != Some(expected)
                || definition.native.role().objective_digest != decision.objective_digest
                || input.objective_digest != decision.objective_digest
                || input.ndu_snapshot_digest != decision.ndu_snapshot_digest
            {
                return Err(CellExecutionError::InvalidDefinition);
            }
            if input.source_frontier != decision.source_frontier {
                return Err(CellExecutionError::StaleSource);
            }
            if input.monotonic_micros > decision.monotonic_micros
                || input.deadline_micros < decision.deadline_micros
            {
                return Err(CellExecutionError::DeadlineExceeded);
            }
            let request = canonical_cell_step_request_digest_v1(definition, input)?;
            let observed = self.witnessed_checkpoint(&input.scope, &input.operation_id, request)?;
            let receipt = &observed.receipt;
            if receipt.deadline_exceeded {
                return Err(CellExecutionError::DeadlineExceeded);
            }
            if receipt.cost.truncated_input_bytes != 0 {
                return Err(CellExecutionError::EncodingMismatch);
            }
            let anchor = (observed.journal_header_digest, observed.shared_frame_anchor);
            if head.as_ref().is_some_and(|previous| previous != &anchor) {
                return Err(CellExecutionError::CommitUncertain);
            }
            head = Some(anchor);
            let snap = observed.partition_snapshot;
            let state = snap.checkpoint.ok_or(CellExecutionError::CommitConflict)?;
            let channel = match (expected.0, state) {
                (CellFamilyV1::Perception, CellMixedCheckpointV1::Sparse(p)) => {
                    p.activation_q24().first().copied()
                }
                (
                    CellFamilyV1::Memory | CellFamilyV1::Prediction,
                    CellMixedCheckpointV1::Temporal(p),
                ) => p.trace_q24().first().copied(),
                _ => return Err(CellExecutionError::IncompatibleBundle),
            };
            values[index] = channel.ok_or(CellExecutionError::InvalidDefinition)?;
            // The shared anchor is a freshness check, not a stable input:
            // appending the decision itself advances it on exact replay.
            for digest in [
                observed.journal_header_digest,
                input.scope.digest(),
                snap.definition_digest,
                request,
                receipt.operation_digest,
                receipt.model_output_digest,
                receipt.checkpoint_after,
            ] {
                material.extend_from_slice(digest.as_array());
            }
            material.extend_from_slice(&snap.writer_epoch.to_be_bytes());
            material.extend_from_slice(&snap.revision.to_be_bytes());
        }
        let mut frame = Vec::with_capacity(SIZE);
        frame.extend_from_slice(MAGIC);
        frame.extend_from_slice(Digest32::of_bytes(&material).as_array());
        for value in values {
            frame.extend_from_slice(&value.to_be_bytes());
        }
        decision.observation = frame;
        Ok(decision)
    }
}

impl CellEncodingRequestV1<'_, CellMixedKernelV1> {
    /// Decode DCR1 in representation, memory, prediction order. Only a
    /// trusted owner can establish freshness. Parsing does not do so.
    pub fn decision_channels_q24(&self) -> Result<[i64; 3], CellExecutionError> {
        let frame = self.observation;
        if frame.len() != SIZE || !frame.starts_with(MAGIC) || frame[4..36].iter().all(|b| *b == 0)
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let mut channels = [0_i64; 3];
        for (value, raw) in channels.iter_mut().zip(frame[36..].chunks_exact(8)) {
            *value = i64::from_be_bytes(
                raw.try_into()
                    .map_err(|_| CellExecutionError::EncodingMismatch)?,
            );
            if !(-(8_i64 << 24)..=(8_i64 << 24)).contains(value) {
                return Err(CellExecutionError::EncodingMismatch);
            }
        }
        Ok(channels)
    }
}
