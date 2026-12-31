//! Exact scalar moments of one original Temporal split journal's current cut.
//! This observation does not establish a common logical round, reconstruct a
//! parent receipt, or grant current-use, training or effect authority.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::CellWitnessedCheckpointV1;
use crate::JournalAnchor;
use crate::MAX_CELL_SPLIT_CHILDREN_V1;
use crate::TemporalTraceConfigV2;

/// Untrusted lookup keys, not a caller-supplied checkpoint or numerical fact.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalCohortMemberQueryV1 {
    pub scope: CellScopeV1,
    pub operation_id: StableId,
    pub semantic_request_digest: Digest32,
}

/// A bounded observation of every original child, in the admitted table order.
/// Members retain their own current epochs, frontiers, sequences and clocks.
/// They need not be one logical round or share an epoch after legitimate resets.
/// Private fields prevent constructing this result from arbitrary scalar stats;
/// copied observations still provide no continuing freshness or capability.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalCohortMomentsV1 {
    journal_header_digest: Digest32,
    genesis_digest: Digest32,
    shared_frame_anchor: JournalAnchor,
    members: Vec<CellWitnessedCheckpointV1<TemporalTraceConfigV2>>,
    dimension_count: usize,
    positive_count: usize,
    absolute_error_sum_q24: i64,
    mean_absolute_error_q24: i64,
    active_fraction_ppm: u32,
}

impl CellTemporalCohortMomentsV1 {
    pub fn journal_header_digest(&self) -> Digest32 {
        self.journal_header_digest
    }

    pub fn genesis_digest(&self) -> Digest32 {
        self.genesis_digest
    }

    pub fn shared_frame_anchor(&self) -> JournalAnchor {
        self.shared_frame_anchor
    }

    pub fn members(&self) -> &[CellWitnessedCheckpointV1<TemporalTraceConfigV2>] {
        &self.members
    }

    pub fn dimension_count(&self) -> usize {
        self.dimension_count
    }

    pub fn positive_count(&self) -> usize {
        self.positive_count
    }

    /// Sum of original absolute errors before any division; units are Q24 LSB.
    pub fn absolute_error_sum_q24(&self) -> i64 {
        self.absolute_error_sum_q24
    }

    pub fn mean_absolute_error_q24(&self) -> i64 {
        self.mean_absolute_error_q24
    }

    pub fn active_fraction_ppm(&self) -> u32 {
        self.active_fraction_ppm
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, TemporalTraceConfigV2> {
    /// Read the complete current cut without inference, recovery or any write.
    /// Query order is immaterial; exactly one key for each original child is
    /// required. Every receipt must match that child's CURRENT checkpoint.
    /// Pending, seed-only, reset-without-commit and superseded receipts fail.
    ///
    /// A legitimate reset followed by a new decision is allowed. Each member's
    /// actual frontier/epoch is retained; no cross-child clock or round identity
    /// is inferred. Fenced members remain readable, never active write authority.
    /// The final independent witness read is the observation point
    /// and may become stale immediately afterwards.
    pub fn witnessed_current_temporal_cohort_moments(
        &self,
        expected_genesis: Digest32,
        queries: &[CellTemporalCohortMemberQueryV1],
    ) -> Result<CellTemporalCohortMomentsV1, CellExecutionError> {
        let genesis = self.split_genesis_receipt()?;
        if expected_genesis.is_zero() || expected_genesis != genesis.genesis_digest {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if !(2..=MAX_CELL_SPLIT_CHILDREN_V1).contains(&queries.len()) {
            return Err(CellExecutionError::CapacityExceeded);
        }
        if queries.len() != self.specs.len() {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let head = self.head.ok_or(CellExecutionError::JournalCorrupt)?;
        let mut members = Vec::with_capacity(self.specs.len());
        let mut dimension_count = 0_usize;
        let mut positive_count = 0_usize;
        let mut absolute_error_sum_q24 = 0_i64;
        for spec in &self.specs {
            let mut matching = queries.iter().filter(|query| query.scope == spec.scope);
            let query = matching.next().ok_or(CellExecutionError::ScopeMismatch)?;
            if matching.next().is_some() {
                return Err(CellExecutionError::OperationConflict);
            }
            let observed = self.witnessed_checkpoint(
                &query.scope,
                &query.operation_id,
                query.semantic_request_digest,
            )?;
            let checkpoint = observed
                .partition_snapshot
                .checkpoint
                .as_ref()
                .ok_or(CellExecutionError::CommitConflict)?;
            let representation = &observed.receipt.representation;
            representation.validate()?;
            let width = spec.definition.native.width;
            if checkpoint.trace_q61().len() != width
                || representation.prediction_q24.len() != width
            {
                return Err(CellExecutionError::ModelBindingMismatch);
            }
            dimension_count = dimension_count
                .checked_add(width)
                .filter(|count| *count <= 256)
                .ok_or(CellExecutionError::CapacityExceeded)?;
            for (activation, prediction) in checkpoint
                .trace_q24()
                .zip(&representation.prediction_q24)
            {
                let error = activation
                    .checked_sub(*prediction)
                    .and_then(i64::checked_abs)
                    .ok_or(CellExecutionError::CapacityExceeded)?;
                absolute_error_sum_q24 = absolute_error_sum_q24
                    .checked_add(error)
                    .ok_or(CellExecutionError::CapacityExceeded)?;
                positive_count = positive_count
                    .checked_add(usize::from(activation > 0))
                    .ok_or(CellExecutionError::CapacityExceeded)?;
            }
            members.push(observed);
        }
        let dimensions =
            i64::try_from(dimension_count).map_err(|_| CellExecutionError::CapacityExceeded)?;
        let mean_absolute_error_q24 = absolute_error_sum_q24
            .checked_div(dimensions)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        let active_fraction_ppm = positive_count
            .checked_mul(1_000_000)
            .and_then(|scaled| scaled.checked_div(dimension_count))
            .and_then(|ppm| u32::try_from(ppm).ok())
            .ok_or(CellExecutionError::CapacityExceeded)?;
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != Some(head)
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(CellTemporalCohortMomentsV1 {
            journal_header_digest: Digest32::of_bytes(&self.header),
            genesis_digest: genesis.genesis_digest,
            shared_frame_anchor: head,
            members,
            dimension_count,
            positive_count,
            absolute_error_sum_q24,
            mean_absolute_error_q24,
            active_fraction_ppm,
        })
    }
}
