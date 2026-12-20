//! Retained C2 prepare/apply expressions, compiled only for comparison.
//!
//! LogicalRecords projects Vec::len/get/last onto a declared count and one row.
//! This admits large count boundaries without allocating a million records. It
//! does not claim to execute the complete ledger, validation, indexes or I/O.
//! The selected decision blocks below are copied from the fixed original source.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use super::PreparedAppend;
use crate::AppendDisposition;
use crate::AppendReceipt;
use crate::CandidateSetCompleteness;
use crate::EpisodeDecision;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::LedgerRecord;

const MAX_RECORDS: usize = 1_000_000;

struct LogicalRecords {
    count: usize,
    row: LedgerRecord,
}

impl LogicalRecords {
    fn len(&self) -> usize {
        self.count
    }

    fn get(&self, position: usize) -> Option<&LedgerRecord> {
        (position < self.count).then_some(&self.row)
    }

    fn last(&self) -> Option<&LedgerRecord> {
        (self.count != 0).then_some(&self.row)
    }

    fn push(&mut self, row: LedgerRecord) {
        self.row = row;
        self.count += 1;
    }
}

struct Original {
    records: LogicalRecords,
    record_digests: BTreeMap<StableId, (Digest32, usize)>,
    index_writes: usize,
}

impl Original {
    fn index_record(&mut self, _record: &LedgerRecord) {
        self.index_writes += 1;
    }

    fn prepare_original(
        &self,
        record_id: StableId,
        event_digest: Digest32,
    ) -> Result<PreparedAppend, LedgerError> {
        if let Some((existing_digest, position)) = self.record_digests.get(&record_id) {
            if *existing_digest != event_digest {
                return Err(LedgerError::IdentityConflict(record_id.to_string()));
            }
            let record = self
                .records
                .get(*position)
                .ok_or(LedgerError::InternalInvariant)?;
            return Ok(PreparedAppend {
                record: record.clone(),
                disposition: AppendDisposition::IdempotentReplay,
            });
        }

        if self.records.len() >= MAX_RECORDS {
            return Err(LedgerError::RecordLimitExceeded);
        }
        // Projection of reaching validate_event: no event validation is claimed.
        Ok(PreparedAppend {
            record: self.records.row.clone(),
            disposition: AppendDisposition::Appended,
        })
    }

    fn apply_original(&mut self, prepared: PreparedAppend) -> Result<AppendReceipt, LedgerError> {
        let PreparedAppend {
            record,
            disposition,
        } = prepared;
        let result = receipt(&record, disposition);
        if disposition == AppendDisposition::Appended {
            let head = self
                .records
                .last()
                .map_or(Digest32::ZERO, |row| row.chain_digest);
            if record.predecessor_chain_digest != head
                || record.sequence.get() != self.records.len() as u64 + 1
            {
                return Err(LedgerError::InternalInvariant);
            }
            self.index_record(&record);
            self.records.push(record);
        }
        Ok(result)
    }
}

fn fixture_record(head: Digest32) -> Result<LedgerRecord, LedgerError> {
    let stable = |text: &str| StableId::new(text).map_err(|_| LedgerError::InternalInvariant);
    Ok(LedgerRecord {
        sequence: LogicalSequence::new(1).map_err(|_| LedgerError::InternalInvariant)?,
        predecessor_chain_digest: Digest32::ZERO,
        event_digest: Digest32::ZERO,
        chain_digest: head,
        event: LedgerEvent::Decision(EpisodeDecision {
            record_id: stable("append-oracle")?,
            episode_id: stable("append-oracle-episode")?,
            objective_digest: Digest32::from_array([1; 32]),
            policy_id: stable("append-oracle-policy")?,
            candidate_ids: vec![stable("abstain")?, stable("choice")?],
            selected_candidate_id: stable("choice")?,
            selected_propensity: ProbabilityQ32::ONE,
            completeness: CandidateSetCompleteness::Complete,
            support_digest: Digest32::from_array([2; 32]),
        }),
    })
}

pub(super) fn prepare(
    count: usize,
    record_id: &StableId,
    event_digest: Digest32,
    existing: Option<&(Digest32, usize)>,
) -> Result<bool, LedgerError> {
    let mut original = Original {
        records: LogicalRecords {
            count,
            row: fixture_record(Digest32::ZERO)?,
        },
        record_digests: BTreeMap::new(),
        index_writes: 0,
    };
    if let Some(value) = existing {
        original.record_digests.insert(record_id.clone(), *value);
    }
    original
        .prepare_original(record_id.clone(), event_digest)
        .map(|prepared| prepared.disposition == AppendDisposition::Appended)
}

pub(super) fn apply(
    count: usize,
    disposition: AppendDisposition,
    sequence: u64,
    head: Digest32,
    predecessor: Digest32,
) -> Result<bool, LedgerError> {
    let mut original = Original {
        records: LogicalRecords {
            count,
            row: fixture_record(head)?,
        },
        record_digests: BTreeMap::new(),
        index_writes: 0,
    };
    let mut record = fixture_record(Digest32::ZERO)?;
    record.sequence = LogicalSequence::new(sequence).map_err(|_| LedgerError::SequenceOverflow)?;
    record.predecessor_chain_digest = predecessor;
    original
        .apply_original(PreparedAppend {
            record,
            disposition,
        })
        .map(|result| result.disposition == AppendDisposition::Appended)
}

fn receipt(record: &LedgerRecord, disposition: AppendDisposition) -> AppendReceipt {
    AppendReceipt {
        disposition,
        sequence: record.sequence,
        event_digest: record.event_digest,
        chain_digest: record.chain_digest,
    }
}
