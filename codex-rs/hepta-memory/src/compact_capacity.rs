//! Capacity accounting for verified local compact journals.
//!
//! This preserves a completion path through one initial unknown observation.
//! Existing reserve debt may make non-increasing progress, but is not erased.

use crate::CompactPersistenceEventKind;
use crate::CompactPersistenceJournal;
use crate::CompactPersistenceState;
use crate::LocalCompactExecutorError;
use crate::local_compact_executor::MAX_JOURNAL_EVENTS;

pub(crate) struct CompactAppendBudget {
    maximum_obligation_rows: usize,
}

impl CompactAppendBudget {
    /// Capture only after the original full journal loader has succeeded.
    pub(crate) fn capture(
        journal: &CompactPersistenceJournal,
    ) -> Result<Self, LocalCompactExecutorError> {
        Ok(Self {
            maximum_obligation_rows: Self::obligation_rows(journal)?.max(MAX_JOURNAL_EVENTS),
        })
    }

    /// Check the original mutation's post-state before either SQL writer appends.
    pub(crate) fn validate_after(
        &self,
        journal: &CompactPersistenceJournal,
    ) -> Result<(), LocalCompactExecutorError> {
        let required_rows = Self::obligation_rows(journal)?;
        if journal.entries().len() > MAX_JOURNAL_EVENTS {
            return Err(LocalCompactExecutorError::Invalid(format!(
                "compact journal capacity exhausted: journal exceeds {MAX_JOURNAL_EVENTS} event append limit; \
                 {required_rows} rows including completion reserve"
            )));
        }
        if required_rows > self.maximum_obligation_rows {
            return Err(LocalCompactExecutorError::Invalid(format!(
                "compact journal capacity exhausted: {MAX_JOURNAL_EVENTS} event rows; \
                 {required_rows} rows including completion reserve"
            )));
        }
        Ok(())
    }

    fn obligation_rows(
        journal: &CompactPersistenceJournal,
    ) -> Result<usize, LocalCompactExecutorError> {
        let mut required_rows = journal.entries().len();
        for entry in journal.entries() {
            if !matches!(&entry.kind, CompactPersistenceEventKind::Intent { .. }) {
                continue;
            }
            let reserved_rows = match journal.state(&entry.operation_id) {
                Some(CompactPersistenceState::Pending) => 3,
                Some(CompactPersistenceState::Indeterminate) => 2,
                Some(CompactPersistenceState::Committed)
                    if journal.rehydration(&entry.operation_id).is_none() =>
                {
                    1
                }
                Some(CompactPersistenceState::Committed)
                | Some(CompactPersistenceState::Rejected) => 0,
                None => {
                    return Err(LocalCompactExecutorError::Corrupt(
                        "compact intent has no state during capacity accounting".to_string(),
                    ));
                }
            };
            required_rows = required_rows.checked_add(reserved_rows).ok_or_else(|| {
                LocalCompactExecutorError::Invalid(
                    "compact completion reserve exceeds the supported row count".to_string(),
                )
            })?;
        }
        Ok(required_rows)
    }
}

#[cfg(test)]
#[path = "compact_capacity_tests.rs"]
mod tests;
