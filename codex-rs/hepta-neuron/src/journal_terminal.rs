//! Non-mutating journal inspection for complete terminal-result recovery.
//! The private phase retains the locked journal until every result is checked.
//! This opt-in one-root profile refuses incomplete tails; default recovery
//! policies and sealed multi-segment behavior are unchanged.

use super::*;

pub(crate) struct TerminalJournalInspection {
    journal: SparseJournal,
    complete_length: u64,
}

impl TerminalJournalInspection {
    pub(crate) fn open(
        file: File,
        config: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        independently_retained_anchor: JournalAnchor,
    ) -> Result<Self, JournalError> {
        let journal = SparseJournal::open_with_policy(
            file,
            config,
            scope,
            max_records,
            RecoveryPolicy::InspectAnchored(independently_retained_anchor),
        )?;
        let complete_length = (journal.data_offset
            + journal.entries.len() * (304 + 16 * journal.config.width))
            as u64;
        if journal.file.metadata()?.len() != complete_length {
            return Err(JournalError::Indeterminate);
        }
        Ok(Self {
            journal,
            complete_length,
        })
    }

    pub(crate) fn journal(&self) -> &SparseJournal {
        &self.journal
    }

    pub(crate) fn verify_tick(
        &self,
        tick: &SparseTick,
        receipt: &SparseSignalReceipt,
    ) -> Result<(), JournalError> {
        let index = tick
            .sequence
            .checked_sub(/*rhs*/ 1)
            .and_then(|sequence| usize::try_from(sequence).ok())
            .ok_or(JournalError::InvalidAnchor)?;
        let actual = self
            .journal
            .entries
            .get(index)
            .ok_or(JournalError::AcknowledgedHistoryMissing)?;
        if actual.0 != Digest32::of_bytes(&encode_tick(tick)) || &actual.1 != receipt {
            return Err(JournalError::AnchorMismatch);
        }
        Ok(())
    }

    /// Called after full terminal/profile/history validation. This phase never
    /// repairs a tail or recreates journal frames from a terminal record.
    pub(crate) fn finish(self) -> Result<SparseJournal, JournalError> {
        if self.journal.file.metadata()?.len() != self.complete_length {
            return Err(JournalError::Indeterminate);
        }
        self.journal
            .file
            .sync_data()
            .map_err(|_| JournalError::Indeterminate)?;
        if self.journal.file.metadata()?.len() != self.complete_length {
            return Err(JournalError::Indeterminate);
        }
        Ok(self.journal)
    }
}
