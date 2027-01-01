//! Concrete original services for every HIA reconciliation action.
//!
//! This internal caller owns request and derived material. It accepts no
//! callback, substitute policy, externally constructed EventInsert or second
//! business writer. The original owner must retain its real writer/fence guards
//! and retire its SQLx writer pool before lending this one durable session.
//! No production factory or writer route is changed by this module.

use super::super::EventInsert;
use super::super::EventRow;
use super::super::GENESIS_EVENT_SHA256;
use super::super::LocalLeaseOutbox;
use super::super::LocalLeaseOutboxError;
use super::super::LocalLeaseState;
use super::super::LocalOutcomeReceipt;
use super::super::LocalOutcomeState;
use super::super::LocalReconcileOutcome;
use super::super::OutboxRow;
use super::super::Sha256Digest;
use super::super::checked_event_row;
use super::super::checked_lease_rows;
use super::super::checked_occurrence_outcome;
use super::super::checked_outbox_row;
use super::super::corrupt;
use super::super::event_digest;
use super::super::journal_row_id;
use super::super::now_unix_seconds;
use super::super::reconcile_continuation::Frame;
use super::super::reconcile_continuation::protocol;
use super::super::validate_text;
use super::super::verify_occurrence_pair_incremental;
use super::Action;
use super::DurableEffectContinuation;
use super::QueryValue;
use crate::local_sqlite_error_capture::UnlockNotify;
use crate::local_sqlite_fixed_fetch::FetchTrace;
use crate::local_sqlite_fixed_rows::Column;
use crate::local_sqlite_fixed_rows::{self};
use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::Call;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::Row;
use codex_utils_hia_native::sqlite_error_capture::durable::CommitEffect;
use codex_utils_hia_native::sqlite_error_capture::durable::DurableSession;
use std::num::NonZeroU64;

/// Cleanup is separate from the original business result. Known active
/// failures receive one explicit rollback; UNKNOWN/live calls are retained.
/// This synchronous observation is not SQLx worker queued-Drop equivalence.
pub(in crate::local_lease_outbox) enum CleanupRecord {
    NotNeeded,
    SnapshotUnavailable(BoundaryError),
    Deferred {
        reason: &'static str,
        state: ResultSnapshot,
    },
    Rollback {
        before: ResultSnapshot,
        effect: Result<Effect, BoundaryError>,
    },
}

#[must_use = "business error and physical resource cleanup are independent"]
pub(in crate::local_lease_outbox) struct AttemptResult {
    pub business: Result<LocalOutcomeReceipt, LocalLeaseOutboxError>,
    pub actions: Vec<Action>,
    pub begin: Option<Effect>,
    pub queries: Vec<FetchTrace>,
    pub commit: Option<CommitEffect>,
    pub cleanup: CleanupRecord,
    pub final_resource: Result<ResultSnapshot, BoundaryError>,
}

struct Material {
    occurrence: String,
    payload: String,
    kind: &'static str,
    resulting_state: LocalOutcomeState,
    payload_sha256: Option<Sha256Digest>,
    admission: Option<EventRow>,
    outbox: Option<OutboxRow>,
    latest: Option<EventRow>,
    existing: Option<EventRow>,
    current: LocalOutcomeState,
    predecessor: Option<String>,
    previous: Option<Sha256Digest>,
    new_event_id: Option<String>,
    event_sha256: Option<Sha256Digest>,
}

struct Driver<'owner> {
    owner: &'owner LocalLeaseOutbox,
    effects: DurableEffectContinuation<'owner>,
    material: Material,
    actions: Vec<Action>,
    begin: Option<Effect>,
    queries: Vec<FetchTrace>,
    commit: Option<CommitEffect>,
}

/// A single consumed attempt, on the already opened original-owner session.
/// No attach retry, fresh authority object, fallback or automatic reopen.
#[allow(clippy::too_many_arguments)]
pub(in crate::local_lease_outbox) fn run_reconcile_attempt(
    owner: &LocalLeaseOutbox,
    session: &mut DurableSession,
    occurrence: String,
    outcome: LocalReconcileOutcome,
    payload: String,
    owner_scope: NonZeroU64,
    unlock: UnlockNotify,
) -> Result<AttemptResult, LocalLeaseOutboxError> {
    let effects = DurableEffectContinuation::attach(
        owner,
        session,
        occurrence.clone(),
        outcome,
        owner_scope,
    )?;
    let (kind, resulting_state) = match outcome {
        LocalReconcileOutcome::Committed => ("reconcile_committed", LocalOutcomeState::Committed),
        LocalReconcileOutcome::Rejected => ("reconcile_rejected", LocalOutcomeState::Rejected),
        LocalReconcileOutcome::StillIndeterminate => (
            "reconcile_still_indeterminate",
            LocalOutcomeState::Indeterminate,
        ),
    };
    let material = Material {
        occurrence,
        payload,
        kind,
        resulting_state,
        payload_sha256: None,
        admission: None,
        outbox: None,
        latest: None,
        existing: None,
        current: LocalOutcomeState::Queued,
        predecessor: None,
        previous: None,
        new_event_id: None,
        event_sha256: None,
    };
    let mut driver = Driver {
        owner,
        effects,
        material,
        actions: Vec::new(),
        begin: None,
        queries: Vec::new(),
        commit: None,
    };
    let business = driver.run(unlock);
    let cleanup = driver.cleanup(business.is_err());
    let final_resource = driver.effects.session.snapshot();
    Ok(AttemptResult {
        business,
        cleanup,
        final_resource,
        actions: driver.actions,
        begin: driver.begin,
        queries: driver.queries,
        commit: driver.commit,
    })
}

impl Driver<'_> {
    fn run(&mut self, unlock: UnlockNotify) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        loop {
            if self.effects.halted() {
                return Err(self
                    .effects
                    .take_boundary_error()
                    .ok_or_else(|| protocol("halt without retained boundary error"))?);
            }
            // Frame.next validates the original acyclic edge and exact SQL id.
            let decision = self.effects.next()?;
            self.actions.push(decision);
            match decision.action {
                0 | 21 => {
                    return Err(self.effects.terminal_error(
                        self.material.current,
                        self.material.predecessor.as_deref(),
                    )?);
                }
                20 => return self.material.receipt(self.owner, decision.receipt_mode),
                1 | 2 | 3 | 6 | 9 | 16 => {
                    let material = &mut self.material;
                    let owner = self.owner;
                    self.effects.complete_original_service(|frame| {
                        material.service(owner, decision.action, decision.sequence, frame)
                    })?;
                }
                4 => self.begin = Some(self.effects.begin(unlock)?),
                5 | 7 | 8 | 10 | 11 | 13 | 14 | 15 => {
                    self.effects.read(unlock)?;
                    self.complete_query(decision.action)?;
                }
                12 => {
                    let latest = self
                        .material
                        .latest
                        .as_ref()
                        .ok_or_else(|| protocol("predecessor without latest"))?;
                    if self
                        .effects
                        .predecessor(latest.generation, &latest.fencing_token, unlock)?
                    {
                        self.complete_query(decision.action)?;
                    }
                }
                17 => {
                    let event = self.material.insert(self.owner, decision.sequence)?;
                    if self.effects.insert(event, unlock)? {
                        self.complete_query(decision.action)?;
                    }
                }
                18 | 19 => self.commit = Some(self.effects.commit(unlock)?),
                _ => return Err(protocol("undefined effect action")),
            }
        }
    }

    fn complete_query(&mut self, action: u64) -> Result<(), LocalLeaseOutboxError> {
        let material = &mut self.material;
        let owner = self.owner;
        let trace = self.effects.complete_query(|frame, value, rows| {
            material.query(owner, action, frame, value, rows)
        })?;
        self.queries.push(trace);
        Ok(())
    }

    fn cleanup(&mut self, failed: bool) -> CleanupRecord {
        if !failed {
            return CleanupRecord::NotNeeded;
        }
        let state = match self.effects.session.snapshot() {
            Ok(value) => value,
            Err(error) => return CleanupRecord::SnapshotUnavailable(error),
        };
        if self.effects.session.commit_unresolved() || state.state[5] == 4 || state.state[7] == 5 {
            return CleanupRecord::Deferred {
                reason: "UNKNOWN requires original-authority recovery",
                state,
            };
        }
        if state.physical_slots_known != 1
            || state.state[14] != 0
            || state.state[10] != 0
            || state.statement_slot_live != 0
        {
            return CleanupRecord::Deferred {
                reason: "live, pending or unobserved resource cannot be released",
                state,
            };
        }
        if state.state[7] == 0 {
            return CleanupRecord::NotNeeded;
        }
        if state.state[5] != 2 || state.state[7] != 2 || state.connection_slot_live != 1 {
            return CleanupRecord::Deferred {
                reason: "resource is not a known active transaction",
                state,
            };
        }
        let expected = self.effects.session.expected(&state);
        let effect = self.effects.session.call(Call::Rollback, &expected);
        CleanupRecord::Rollback {
            before: state,
            effect,
        }
    }
}

impl Material {
    fn service(
        &mut self,
        owner: &LocalLeaseOutbox,
        action: u64,
        sequence: u64,
        frame: &mut Frame,
    ) -> Result<(), LocalLeaseOutboxError> {
        match action {
            1 => validate_text(&self.occurrence, "occurrence key", /*max_bytes*/ 512)?,
            2 => validate_text(
                &self.payload,
                "reconciliation payload",
                /*max_bytes*/ 65_536,
            )?,
            3 => {
                let digest = Sha256Digest::for_bytes(self.payload.as_bytes());
                frame.span(/*index*/ 7, digest.as_str().as_bytes());
                self.payload_sha256 = Some(digest);
            }
            6 => frame.words[21] = u64::from_le_bytes(now_unix_seconds()?.to_le_bytes()),
            9 => verify_occurrence_pair_incremental(
                &owner.lease_id,
                &owner.owner_agent_id,
                self.admission
                    .as_ref()
                    .ok_or_else(|| protocol("pair without admission"))?,
                self.outbox
                    .as_ref()
                    .ok_or_else(|| protocol("pair without outbox"))?,
            )?,
            16 => {
                let event_id = journal_row_id("event", &owner.lease_id, sequence);
                self.event_sha256 = Some(event_digest(
                    &owner.lease_id,
                    sequence,
                    &event_id,
                    &self.occurrence,
                    &owner.owner_agent_id,
                    owner.generation,
                    &owner.fencing_token,
                    self.kind,
                    self.payload_sha256
                        .as_ref()
                        .ok_or_else(|| protocol("missing payload SHA"))?,
                    self.previous
                        .as_ref()
                        .ok_or_else(|| protocol("missing event head"))?,
                ));
                self.new_event_id = Some(event_id);
            }
            _ => return Err(protocol("undefined original service action")),
        }
        Ok(())
    }

    fn insert<'a>(
        &'a self,
        owner: &'a LocalLeaseOutbox,
        sequence: u64,
    ) -> Result<EventInsert<'a>, LocalLeaseOutboxError> {
        Ok(EventInsert {
            lease_id: &owner.lease_id,
            sequence,
            event_id: self
                .new_event_id
                .as_deref()
                .ok_or_else(|| protocol("missing event id"))?,
            occurrence_key: &self.occurrence,
            owner: &owner.owner_agent_id,
            generation: owner.generation,
            fencing_token: &owner.fencing_token,
            kind: self.kind,
            payload_json: &self.payload,
            payload_sha256: self
                .payload_sha256
                .as_ref()
                .ok_or_else(|| protocol("missing payload SHA"))?,
            previous_sha256: self
                .previous
                .as_ref()
                .ok_or_else(|| protocol("missing previous SHA"))?,
            event_sha256: self
                .event_sha256
                .as_ref()
                .ok_or_else(|| protocol("missing event SHA"))?,
        })
    }

    fn receipt(
        &mut self,
        owner: &LocalLeaseOutbox,
        mode: u64,
    ) -> Result<LocalOutcomeReceipt, LocalLeaseOutboxError> {
        let event_id = match mode {
            1 => self
                .new_event_id
                .take()
                .ok_or_else(|| protocol("missing inserted event id"))?,
            2 => self
                .existing
                .as_ref()
                .ok_or_else(|| protocol("missing replay event"))?
                .event_id
                .clone(),
            _ => return Err(protocol("receipt without new/replay disposition")),
        };
        Ok(LocalOutcomeReceipt {
            lease_id: owner.lease_id.clone(),
            occurrence_key: self.occurrence.clone(),
            state: self.resulting_state,
            event_id,
            external_effect: false,
        })
    }
}

impl Material {
    fn query(
        &mut self,
        owner: &LocalLeaseOutbox,
        action: u64,
        frame: &mut Frame,
        value: &QueryValue,
        rows: &[Row],
    ) -> Result<(), LocalLeaseOutboxError> {
        if matches!(action, 5 | 7 | 8 | 10 | 11 | 12 | 13) && !matches!(value, QueryValue::Rows) {
            return Err(protocol("fixed row service received another result kind"));
        }
        match action {
            5 => {
                // The original shared function retains capacity, contiguous
                // sequence, owner, generation, state, binding and digest order.
                // The collector has already completed the entire fetch_all.
                let (lease, _) = checked_lease_rows(rows, &owner.lease_id, &owner.owner_agent_id)?;
                frame.words[6] = u64::from(lease.is_some());
                if let Some(lease) = lease {
                    frame.words[7] = match lease.state {
                        LocalLeaseState::Active => 0,
                        LocalLeaseState::Released => 1,
                        LocalLeaseState::RolledBack => 2,
                    };
                    frame.words[8] = lease.generation;
                    frame.span(/*index*/ 1, lease.owner_agent_id.as_str().as_bytes());
                    frame.span(/*index*/ 3, lease.fencing_token.as_bytes());
                    frame.optional(/*presence*/ 9, lease.authority_epoch);
                    frame.optional(/*presence*/ 11, lease.owner_epoch);
                    frame.optional(/*presence*/ 13, lease.lease_expires_at_unix_seconds);
                }
            }
            7 => {
                self.admission =
                    event_row(owner, rows, "admission row belongs to a foreign owner")?;
                frame.words[22] = u64::from(self.admission.is_some());
                if let Some(row) = &self.admission {
                    frame.words[23] = row.generation;
                    frame.span(/*index*/ 4, row.fencing_token.as_bytes());
                }
            }
            8 => {
                self.outbox = rows
                    .first()
                    .map(|row| {
                        let outbox = checked_outbox_row(&owner.lease_id, row)?;
                        if outbox.owner_agent_id != owner.owner_agent_id {
                            return Err(corrupt("outbox row belongs to a foreign owner"));
                        }
                        Ok(outbox)
                    })
                    .transpose()?;
                frame.words[24] = u64::from(self.outbox.is_some());
                if let Some(row) = &self.outbox {
                    frame.words[25] = row.generation;
                    frame.span(/*index*/ 5, row.fencing_token.as_bytes());
                }
            }
            10 => {
                // Reuse original advance_outcome_state, including the current
                // HIA-before-duplicate-error route; no copied outcome policy.
                self.current = checked_occurrence_outcome(
                    rows,
                    &owner.lease_id,
                    &self.occurrence,
                    &owner.owner_agent_id,
                )?;
                frame.words[26] = match self.current {
                    LocalOutcomeState::Queued => 0,
                    LocalOutcomeState::Indeterminate => 1,
                    LocalOutcomeState::Committed => 2,
                    LocalOutcomeState::Rejected => 3,
                    LocalOutcomeState::RolledBack => 4,
                };
            }
            11 => {
                self.latest =
                    event_row(owner, rows, "occurrence event belongs to a foreign owner")?;
                frame.words[27] = u64::from(self.latest.is_some());
                if let Some(row) = &self.latest {
                    frame.words[28] = row.generation;
                    frame.span(/*index*/ 6, row.fencing_token.as_bytes());
                }
            }
            12 => {
                // Original query_scalar reads ordinal zero. A present NULL is
                // String's original empty value; it is not a missing row.
                self.predecessor = rows
                    .first()
                    .map(|row| {
                        local_sqlite_fixed_rows::string(row, Column::Ordinal(0))
                            .map_err(super::super::checked_rows::native_column_error)
                    })
                    .transpose()?;
                frame.words[29] = u64::from(self.predecessor.is_some());
                frame.span(
                    /*index*/ 9,
                    self.predecessor.as_deref().unwrap_or("").as_bytes(),
                );
            }
            13 => {
                self.existing =
                    event_row(owner, rows, "transition row belongs to a foreign owner")?;
                frame.words[30] = u64::from(self.existing.is_some());
                if let Some(row) = &self.existing {
                    frame.span(/*index*/ 8, row.payload_sha256.as_str().as_bytes());
                }
            }
            14 => {
                if !matches!(value, QueryValue::Sequence(_)) {
                    return Err(protocol("SQL8 needs its original optional signed scalar"));
                }
                // Parent effect layer wrote the actual Option<i64> bits.
                // The original HIA entry alone decides capacity/+1.
            }
            15 => {
                let QueryValue::Head(head) = value else {
                    return Err(protocol("SQL9 needs its original optional string scalar"));
                };
                self.previous = Some(match head {
                    Some(value) => Sha256Digest::parse(value.clone()).map_err(corrupt)?,
                    None => Sha256Digest::for_bytes(GENESIS_EVENT_SHA256),
                });
            }
            17 => {
                if !matches!(value, QueryValue::Insert) {
                    return Err(protocol(
                        "SQL10 needs its completed original execute result",
                    ));
                }
                // The original insert ignores nonnegative affected rows.
                // Observation/negative original panic is handled separately.
            }
            _ => return Err(protocol("undefined original checked query service")),
        }
        Ok(())
    }
}

fn event_row(
    owner: &LocalLeaseOutbox,
    rows: &[Row],
    foreign_owner_error: &'static str,
) -> Result<Option<EventRow>, LocalLeaseOutboxError> {
    rows.first()
        .map(|row| {
            let event = checked_event_row(&owner.lease_id, row)?;
            if event.owner_agent_id != owner.owner_agent_id {
                return Err(corrupt(foreign_owner_error));
            }
            Ok(event)
        })
        .transpose()
}

#[cfg(test)]
#[path = "local_reconcile_durable_driver_tests.rs"]
mod tests;
