//! Historical Sparse eligibility read through the original typed Cell owner.
//! Cell frame anchors and numerical checkpoint digests remain separate.
//! These observations authenticate neither external copies nor future use.

use codex_hepta_types::Digest32;

use super::CellHistoricalCheckpointQueryV1;
use super::CellHistoricalCheckpointV1;
use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::EligibilityTraceSampleV1;
use crate::JournalAnchor;
use crate::SparseConfig;

/// One original action and its exact Sparse eligibility. Fields are private so
/// caller-authored public checkpoint observations cannot enter this constructor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHistoricalEligibilityV1<K: CellKernelV1 = SparseConfig> {
    source: CellHistoricalCheckpointV1<K>,
    eligibility: EligibilityTraceSampleV1,
    checkpoint_monotonic_micros: u64,
}

impl<K: CellKernelV1> CellHistoricalEligibilityV1<K> {
    pub fn source(&self) -> &CellHistoricalCheckpointV1<K> {
        &self.source
    }

    pub fn eligibility(&self) -> &EligibilityTraceSampleV1 {
        &self.eligibility
    }

    /// Original Cell tick time in the host-retained clock epoch. This is not
    /// effect dispatch/commit time, wall time, feedback availability or permission.
    pub fn checkpoint_monotonic_micros(&self) -> u64 {
        self.checkpoint_monotonic_micros
    }
}

/// Query-ordered action observations at one independently witnessed shared head.
/// A cloned result is historical data, not a signature or a current owner lease.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellWitnessedEligibilityHistoryV1<K: CellKernelV1 = SparseConfig> {
    journal_header_digest: Digest32,
    observed_current_head: JournalAnchor,
    entries: Vec<CellHistoricalEligibilityV1<K>>,
}

impl<K: CellKernelV1> CellWitnessedEligibilityHistoryV1<K> {
    pub fn journal_header_digest(&self) -> Digest32 {
        self.journal_header_digest
    }

    /// Shared Cell frame-chain head, never a Sparse numerical checkpoint anchor.
    pub fn observed_current_head(&self) -> JournalAnchor {
        self.observed_current_head
    }

    pub fn entries(&self) -> &[CellHistoricalEligibilityV1<K>] {
        &self.entries
    }
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K> {
    /// Read exact action-time eligibility from this live original owner.
    ///
    /// The existing bounded history scan verifies all frames through the current
    /// independent witness. Each action retains its commit anchor, typed source,
    /// scope, definition, frontier, epoch, receipt and numerical checkpoint.
    /// Later commits or pending work do not replace the action's eligibility.
    ///
    /// Only original Sparse checkpoints, including role-bound and mixed Sparse,
    /// can be unwrapped. Temporal and ProgramCell state are not eligibility and
    /// fail with IncompatibleBundle. This does not convert trace/state values,
    /// dispatch inference, write, repair, advance a witness or authorize learning.
    pub fn witnessed_sparse_eligibility_history(
        &mut self,
        queries: &[CellHistoricalCheckpointQueryV1],
    ) -> Result<CellWitnessedEligibilityHistoryV1<K>, CellExecutionError> {
        let history = self.witnessed_history(queries)?;
        let mut entries = Vec::with_capacity(history.checkpoints.len());
        for source in history.checkpoints {
            let checkpoint = source
                .partition_snapshot
                .checkpoint
                .clone()
                .ok_or(CellExecutionError::CommitConflict)?
                .into_sparse_checkpoint()?;
            let eligibility = EligibilityTraceSampleV1::from_checkpoint(&checkpoint);
            if eligibility.checkpoint_digest() != source.receipt.checkpoint_after {
                return Err(CellExecutionError::CommitConflict);
            }
            entries.push(CellHistoricalEligibilityV1 {
                source,
                eligibility,
                checkpoint_monotonic_micros: checkpoint.monotonic_micros(),
            });
        }
        Ok(CellWitnessedEligibilityHistoryV1 {
            journal_header_digest: history.journal_header_digest,
            observed_current_head: history.observed_current_head,
            entries,
        })
    }
}
