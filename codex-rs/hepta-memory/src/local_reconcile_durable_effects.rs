//! Opt-in, source-only effect component for the existing HIA continuation.
//!
//! It borrows the existing LocalLeaseOutbox and one already opened durable
//! session. It does not create a database, writer, pool, fallback or retry.
//! The original owner must retain its real writer/fence/quiescence guards.
//! Scope numbers and this Rust borrow cannot establish that authority.
//!
//! Private service hooks are filled by the concrete driver child, which owns
//! request/derived material and reuses the original shared row validators.
//! Actual qualification, worker Send/cancel, durable capsule retention and
//! independent UNKNOWN recovery remain separate requirements.
use std::num::NonZeroU64;

use codex_utils_hia_native::sqlite_error_capture::Bind;
use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::Call;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::Expected;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::Row;
use codex_utils_hia_native::sqlite_error_capture::Statement;
use codex_utils_hia_native::sqlite_error_capture::durable::CommitDisposition;
use codex_utils_hia_native::sqlite_error_capture::durable::CommitEffect;
use codex_utils_hia_native::sqlite_error_capture::durable::DurableSession;
use codex_utils_hia_native::sqlite_error_capture::durable::InsertObservationFacts;

use super::EventInsert;
use super::LocalLeaseOutbox;
use super::LocalLeaseOutboxError;
use super::LocalOutcomeState;
use super::LocalReconcileOutcome;
use super::MAX_LEASE_ROWS;
use super::now_unix_seconds;
use super::reconcile_continuation::Decision;
use super::reconcile_continuation::Frame;
use super::reconcile_continuation::protocol;
use super::reconcile_continuation::semantic_error;
use super::reconcile_transaction::NativeContinuationPolicy;
use super::to_i64;
use crate::local_sqlite_error_bridge::captured_failure;
use crate::local_sqlite_error_capture::FailurePoint;
use crate::local_sqlite_error_capture::UnlockNotify;
use crate::local_sqlite_fixed_fetch::CapturedFetch;
use crate::local_sqlite_fixed_fetch::FetchFailure;
use crate::local_sqlite_fixed_fetch::FetchTrace;
use crate::local_sqlite_fixed_fetch::QueryTransport;
use crate::local_sqlite_fixed_fetch::reconcile as fixed;
use crate::local_sqlite_fixed_fetch::{self};

impl QueryTransport for DurableSession {
    fn snapshot(&self) -> Result<ResultSnapshot, BoundaryError> {
        DurableSession::snapshot(self)
    }
    fn expected(&self, value: &ResultSnapshot) -> Expected {
        DurableSession::expected(self, value)
    }
    fn prepare(
        &mut self,
        statement: Statement,
        binds: &[Bind<'_>],
        expected: &Expected,
    ) -> Result<Effect, BoundaryError> {
        DurableSession::prepare(self, statement, binds, expected)
    }
    fn step(&mut self, expected: &Expected) -> Result<Effect, BoundaryError> {
        // DurableSession keeps its raw signed INSERT observation separately.
        DurableSession::step(self, expected).map(|observed| observed.effect)
    }
    fn finalize(&mut self, expected: &Expected) -> Result<Effect, BoundaryError> {
        DurableSession::call(self, Call::Finalize, expected)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct Action {
    pub action: u64,
    pub sql_id: u64,
    pub error: u64,
    pub sequence: u64,
    pub receipt_mode: u64,
}
impl From<&Decision> for Action {
    fn from(value: &Decision) -> Self {
        Self {
            action: value.action,
            sql_id: value.sql_id,
            error: value.error,
            sequence: value.sequence,
            receipt_mode: value.receipt_mode,
        }
    }
}

pub(super) enum QueryValue {
    Rows,
    Sequence(Option<i64>),
    Head(Option<String>),
    Insert,
}

#[must_use = "query success is not cleanup, COMMIT or business validation success"]
pub(super) struct PendingQuery {
    pub value: Result<QueryValue, FetchFailure>,
    pub trace: FetchTrace,
    pub insert_observation: Option<InsertObservationFacts>,
    action: u64,
}

/// No ownership is transferred from the original owner, and the session never
/// escapes this borrow. The constructor is not installed in ProductionDurableWriter.
pub(super) struct DurableEffectContinuation<'owner> {
    owner: &'owner LocalLeaseOutbox,
    session: &'owner mut DurableSession,
    occurrence: String,
    kind: &'static str,
    frame: Frame,
    policy: NativeContinuationPolicy,
    pending: Option<Decision>,
    issued: bool,
    query: Option<PendingQuery>,
    original_error: Option<LocalLeaseOutboxError>,
    halted: bool,
}

impl<'owner> DurableEffectContinuation<'owner> {
    pub fn attach(
        owner: &'owner LocalLeaseOutbox,
        session: &'owner mut DurableSession,
        occurrence: String,
        outcome: LocalReconcileOutcome,
        owner_scope: NonZeroU64,
    ) -> Result<Self, LocalLeaseOutboxError> {
        let observed = session.snapshot().map_err(native_error)?;
        if session.commit_unresolved()
            || observed.state[0] != 1
            || observed.state[1] != owner_scope.get()
            || observed.state[2] == 0
            || observed.state[5] != 2
            || observed.state[7] != 0
            || observed.state[10] != 0
            || observed.state[13] != 0
            || observed.state[14] != 0
            || observed.physical_slots_known != 1
            || observed.connection_slot_live != 1
            || observed.statement_slot_live != 0
        {
            return Err(protocol(
                "durable attempt needs its already opened idle profile session",
            ));
        }
        let kind = match outcome {
            LocalReconcileOutcome::Committed => "reconcile_committed",
            LocalReconcileOutcome::Rejected => "reconcile_rejected",
            LocalReconcileOutcome::StillIndeterminate => "reconcile_still_indeterminate",
        };
        let mut frame = Frame::new(outcome, owner_scope.get());
        frame.words[5] = owner.generation;
        frame.span(/*index*/ 0, owner.owner_agent_id.as_str().as_bytes());
        frame.span(/*index*/ 2, owner.fencing_token.as_bytes());
        frame.optional(/*presence*/ 15, owner.authority_epoch);
        frame.optional(/*presence*/ 17, owner.owner_epoch);
        frame.optional(/*presence*/ 19, owner.lease_expires_at_unix_seconds);
        Ok(Self {
            owner,
            session,
            occurrence,
            kind,
            frame,
            policy: NativeContinuationPolicy,
            pending: None,
            issued: false,
            query: None,
            original_error: None,
            halted: false,
        })
    }

    /// Exactly the original admitted native HIA entry. There is no injectable
    /// Rust policy or fallback path in this effect component.
    pub fn next(&mut self) -> Result<Action, LocalLeaseOutboxError> {
        if self.halted || self.pending.is_some() || self.query.is_some() {
            return Err(protocol(
                "unfinished or halted durable action cannot advance",
            ));
        }
        let decision = self.frame.next(&mut self.policy)?;
        self.frame.words[33] = decision.sequence;
        let action = Action::from(&decision);
        self.pending = Some(decision);
        self.issued = false;
        Ok(action)
    }

    fn claim(&mut self, actions: &[u64]) -> Result<u64, LocalLeaseOutboxError> {
        let pending = self
            .pending
            .as_ref()
            .ok_or_else(|| protocol("no pending HIA action"))?;
        if self.halted || self.issued || !actions.contains(&pending.action) {
            return Err(protocol("effect is not the one unconsumed HIA action"));
        }
        self.issued = true;
        Ok(pending.action)
    }

    fn complete(&mut self, action: u64, result: Result<(), LocalLeaseOutboxError>) {
        self.frame.complete(action, result.is_err());
        self.original_error = result.err();
        self.pending = None;
        self.issued = false;
    }

    fn halt(&mut self, message: String) {
        self.halted = true;
        self.original_error = Some(protocol(&message));
    }

    /// Original input validation/hash/clock/pair/derived-event services only.
    /// Success queues a response for HIA; it is not a transaction receipt.
    fn complete_original_service(
        &mut self,
        service: impl FnOnce(&mut Frame) -> Result<(), LocalLeaseOutboxError>,
    ) -> Result<(), LocalLeaseOutboxError> {
        let action = self.claim(&[1, 2, 3, 6, 9, 16])?;
        let before = self.frame.words;
        let result = service(&mut self.frame);
        if !same_control_words(&before, &self.frame.words) {
            self.halt("original service changed continuation control/owner words".into());
        } else {
            self.complete(action, result);
        }
        Ok(())
    }

    pub fn begin(&mut self, unlock: UnlockNotify) -> Result<Effect, LocalLeaseOutboxError> {
        let action = self.claim(&[4])?;
        let expected = self
            .session
            .expected(&self.session.snapshot().map_err(native_error)?);
        let effect = self
            .session
            .call(Call::Begin, &expected)
            .map_err(native_error)?;
        if accepted_call(&effect, /*request*/ 4, /*ack*/ 5, /*rc*/ 0) {
            self.complete(action, Ok(()));
        } else {
            match captured_failure(&effect, FailurePoint::Begin, unlock) {
                Ok(error) => self.complete(
                    action,
                    Err(crate::cognitive_store::unavailable(error.error).into()),
                ),
                Err(error) => self.halt(format!("BEGIN boundary unresolved: {error:?}")),
            }
        }
        Ok(effect)
    }

    pub fn pending_query(&self) -> Option<&PendingQuery> {
        self.query.as_ref()
    }
    pub fn halted(&self) -> bool {
        self.halted
    }
    pub fn take_boundary_error(&mut self) -> Option<LocalLeaseOutboxError> {
        if self.halted {
            self.original_error.take()
        } else {
            None
        }
    }

    /// Terminal policy error uses the same original error object or formatter.
    /// The caller still owns any live/UNKNOWN native resource after return.
    pub fn terminal_error(
        &mut self,
        current: LocalOutcomeState,
        predecessor: Option<&str>,
    ) -> Result<LocalLeaseOutboxError, LocalLeaseOutboxError> {
        let pending = self
            .pending
            .as_ref()
            .ok_or_else(|| protocol("no terminal action"))?;
        if self.halted || !matches!(pending.action, 0 | 21) {
            return Err(protocol("action is not an original error exit"));
        }
        let error = if matches!(pending.error, 1 | 17) {
            self.original_error
                .take()
                .ok_or_else(|| protocol("missing original error object"))?
        } else {
            semantic_error(pending.error, &self.occurrence, current, predecessor)
        };
        self.halted = true;
        Ok(error)
    }
}

fn same_control_words(before: &[u64; 64], after: &[u64; 64]) -> bool {
    [0, 1, 2, 3, 4, 5, 15, 16, 17, 18, 19, 20, 33, 34]
        .into_iter()
        .all(|index| before[index] == after[index])
}
fn native_error(error: BoundaryError) -> LocalLeaseOutboxError {
    LocalLeaseOutboxError::Store(crate::CognitiveStoreError::NativeBoundary(
        error.to_string(),
    ))
}
fn accepted_call(effect: &Effect, request: u64, ack: u64, rc: i32) -> bool {
    effect.returned == 0
        && effect.errors.is_ok()
        && effect.row.is_none()
        && effect.result.as_ref().is_some_and(|result| {
            result.bridge_status == 0
                && result.semantic_code == 0
                && result.request_event == request
                && result.acknowledgement_event == ack
                && result.sqlite_rc == rc
                && result.physical_slots_known == 1
        })
}

#[cfg(test)]
#[path = "local_reconcile_durable_effects_tests.rs"]
mod tests;

fn pending_query<T>(
    action: u64,
    fetched: CapturedFetch<T>,
    value: impl FnOnce(T) -> QueryValue,
) -> PendingQuery {
    PendingQuery {
        value: fetched.value.map(value),
        trace: fetched.trace,
        insert_observation: None,
        action,
    }
}

impl DurableEffectContinuation<'_> {
    /// Consume the stored query once, then run the original checked-row service.
    /// Fetch/decode/business errors retain priority over fresh-finalize facts.
    /// Success can advance only after the actual statement has been released.
    /// Fresh finalize is not claimed equivalent to SQLx cached reset/Drop.
    fn complete_query(
        &mut self,
        service: impl FnOnce(&mut Frame, &QueryValue, &[Row]) -> Result<(), LocalLeaseOutboxError>,
    ) -> Result<FetchTrace, LocalLeaseOutboxError> {
        let decision = self
            .pending
            .as_ref()
            .ok_or_else(|| protocol("no pending query action"))?;
        if self.halted
            || !self.issued
            || self
                .query
                .as_ref()
                .is_none_or(|query| query.action != decision.action)
        {
            return Err(protocol(
                "query is not the stored result of the current HIA action",
            ));
        }
        let query = self
            .query
            .take()
            .ok_or_else(|| protocol("missing captured query"))?;
        let action = query.action;
        match query.value {
            Err(FetchFailure::Sqlx(error)) => {
                self.complete(
                    action,
                    Err(crate::cognitive_store::unavailable(error).into()),
                );
            }
            Err(error) => self.halt(format!(
                "query transport/capture remains unresolved: {error:?}"
            )),
            Ok(value) => {
                // Exact original first check after fetch_all: capacity before
                // any row decode, owner, digest or chain validation. All STEP
                // errors and the complete 4097-row sentinel were read first.
                let original = if action == 5 && query.trace.rows.len() > MAX_LEASE_ROWS {
                    Err(super::corrupt(format!(
                        "lease journal exceeds {MAX_LEASE_ROWS} rows"
                    )))
                } else if matches!(&value, QueryValue::Insert)
                    && !insert_observation_complete(query.insert_observation.as_ref())
                {
                    // Locked SQLx panics on negative changes. That exact worker
                    // unwind remains unimplemented; never turn it into HIA
                    // success, an ordinary Store error, or non-commit proof.
                    self.halt("SQL10 observation missing or original negative-changes panic remains unimplemented".into());
                    return Ok(query.trace);
                } else {
                    if let QueryValue::Sequence(value) = &value {
                        self.frame.words[31] = u64::from(value.is_some());
                        self.frame.words[32] = u64::from_le_bytes(value.unwrap_or(0).to_le_bytes());
                    }
                    let before = self.frame.words;
                    let result = service(&mut self.frame, &value, &query.trace.rows);
                    if !same_control_words(&before, &self.frame.words) {
                        self.halt(
                            "checked row service changed continuation control/owner words".into(),
                        );
                        return Ok(query.trace);
                    }
                    result
                };
                if original.is_err() {
                    self.complete(action, original);
                } else if cleanup_ready(&query.trace) {
                    self.complete(action, Ok(()));
                } else {
                    self.halt(
                        "successful query lacks completed fresh-finalize resource evidence".into(),
                    );
                }
            }
        }
        Ok(query.trace)
    }
}

fn cleanup_ready(trace: &FetchTrace) -> bool {
    trace.cleanup.as_ref().is_some_and(|cleanup| {
        cleanup.as_ref().is_ok_and(|effect| {
            accepted_call(effect, /*request*/ 14, /*ack*/ 15, /*rc*/ 0)
                && effect.result.as_ref().is_some_and(|result| {
                    result.connection_slot_live == 1
                        && result.statement_slot_live == 0
                        && result.state[5] == 2
                        && result.state[7] == 2
                        && result.state[10] == 0
                        && result.state[14] == 0
                })
        })
    })
}
fn insert_observation_complete(value: Option<&InsertObservationFacts>) -> bool {
    value.is_some_and(|value| {
        value.version == 1
            && value.status == 1
            && value.statement_id == 10
            && value.changes >= 0
            && value.accepted_pending_state[0] == 1
            && value.accepted_pending_state[10] == 3
            && value.accepted_pending_state[14] != 0
    })
}

impl DurableEffectContinuation<'_> {
    /// One actual COMMIT for the selected new/replay branch. UNKNOWN queues
    /// HIA's recovery action (response=3) and retains the session's latch even
    /// if later physical disposal succeeds. There is no reopen/replay API here.
    pub fn commit(&mut self, unlock: UnlockNotify) -> Result<CommitEffect, LocalLeaseOutboxError> {
        let action = self.claim(&[18, 19])?;
        let expected = self
            .session
            .expected(&self.session.snapshot().map_err(native_error)?);
        let committed = self.session.commit(&expected).map_err(native_error)?;
        match committed.disposition {
            CommitDisposition::Committed => self.complete(action, Ok(())),
            CommitDisposition::FailedStillActive => {
                match captured_failure(&committed.effect, FailurePoint::Commit, unlock) {
                    Ok(error) => self.complete(
                        action,
                        Err(crate::cognitive_store::unavailable(error.error).into()),
                    ),
                    Err(error) => self.halt(format!(
                        "COMMIT error capture remains unresolved: {error:?}"
                    )),
                }
            }
            CommitDisposition::NotEntered => {
                self.halt("selected COMMIT was not entered; automatic retry is forbidden".into())
            }
            CommitDisposition::Unknown => {
                self.original_error = Some(
                    match captured_failure(&committed.effect, FailurePoint::Commit, unlock) {
                        Ok(error) => crate::cognitive_store::unavailable(error.error).into(),
                        Err(_) => protocol(
                            "actual COMMIT outcome unknown; original-authority recovery required",
                        ),
                    },
                );
                self.frame.words[1] = action;
                self.frame.words[2] = 3;
                self.frame.words[34] = 1;
                self.pending = None;
                self.issued = false;
            }
        }
        Ok(committed)
    }
}

impl DurableEffectContinuation<'_> {
    /// SQL1/4 finish all rows before decoding. SQL4 has no added LIMIT.
    /// SQL8/9 retain the parent's first-row scalar cut, without another STEP.
    pub fn read(&mut self, unlock: UnlockNotify) -> Result<(), LocalLeaseOutboxError> {
        let action = self.claim(&[5, 7, 8, 10, 11, 13, 14, 15])?;
        let lease = self.owner.lease_id.as_str();
        let occurrence = self.occurrence.as_str();
        let fetched = match action {
            5 => pending_query(
                action,
                local_sqlite_fixed_fetch::lease_chain(self.session, lease, unlock),
                |_| QueryValue::Rows,
            ),
            7 => pending_query(
                action,
                fixed::optional_row(
                    self.session,
                    Statement::FindAdmission,
                    &[Bind::Text(lease), Bind::Text(occurrence)],
                    unlock,
                ),
                |_| QueryValue::Rows,
            ),
            8 => pending_query(
                action,
                fixed::optional_row(
                    self.session,
                    Statement::FindOutbox,
                    &[Bind::Text(lease), Bind::Text(occurrence)],
                    unlock,
                ),
                |_| QueryValue::Rows,
            ),
            10 => pending_query(
                action,
                local_sqlite_fixed_fetch::current_outcome(self.session, lease, occurrence, unlock),
                |_| QueryValue::Rows,
            ),
            11 => pending_query(
                action,
                fixed::optional_row(
                    self.session,
                    Statement::LatestOccurrenceEvent,
                    &[Bind::Text(lease), Bind::Text(occurrence)],
                    unlock,
                ),
                |_| QueryValue::Rows,
            ),
            13 => pending_query(
                action,
                fixed::optional_row(
                    self.session,
                    Statement::FindTransition,
                    &[
                        Bind::Text(lease),
                        Bind::Text(occurrence),
                        Bind::Text(self.kind),
                    ],
                    unlock,
                ),
                |_| QueryValue::Rows,
            ),
            14 => pending_query(
                action,
                local_sqlite_fixed_fetch::next_event_sequence_value(self.session, lease, unlock),
                QueryValue::Sequence,
            ),
            15 => pending_query(
                action,
                local_sqlite_fixed_fetch::event_head_value(self.session, lease, unlock),
                QueryValue::Head,
            ),
            _ => return Err(protocol("unreachable registered read action")),
        };
        self.query = Some(fetched);
        Ok(())
    }

    /// Original checked latest-row facts; signed conversion precedes SQL6.
    fn predecessor(
        &mut self,
        generation: u64,
        fencing_token: &str,
        unlock: UnlockNotify,
    ) -> Result<bool, LocalLeaseOutboxError> {
        let action = self.claim(&[12])?;
        let generation = match to_i64(generation, "lease generation") {
            Ok(value) => value,
            Err(error) => {
                self.complete(action, Err(error));
                return Ok(false);
            }
        };
        self.query = Some(pending_query(
            action,
            fixed::optional_row(
                self.session,
                Statement::LeaseFenceIsTerminal,
                &[
                    Bind::Text(&self.owner.lease_id),
                    Bind::Integer(generation),
                    Bind::Text(fencing_token),
                ],
                unlock,
            ),
            |_| QueryValue::Rows,
        ));
        Ok(true)
    }

    /// Preserve now() -> sequence i64 -> generation i64 -> execute. No new
    /// affected-row predicate or automatic retry is introduced.
    fn insert(
        &mut self,
        event: EventInsert<'_>,
        unlock: UnlockNotify,
    ) -> Result<bool, LocalLeaseOutboxError> {
        let action = self.claim(&[17])?;
        let recorded_at = match now_unix_seconds() {
            Ok(value) => value,
            Err(error) => {
                self.complete(action, Err(error));
                return Ok(false);
            }
        };
        let sequence = match to_i64(event.sequence, "event sequence") {
            Ok(value) => value,
            Err(error) => {
                self.complete(action, Err(error));
                return Ok(false);
            }
        };
        let generation = match to_i64(event.generation, "event generation") {
            Ok(value) => value,
            Err(error) => {
                self.complete(action, Err(error));
                return Ok(false);
            }
        };
        let bindings = [
            Bind::Text(event.lease_id),
            Bind::Integer(sequence),
            Bind::Text(event.event_id),
            Bind::Text(event.occurrence_key),
            Bind::Text(event.owner.as_str()),
            Bind::Integer(generation),
            Bind::Text(event.fencing_token),
            Bind::Text(event.kind),
            Bind::Text(event.payload_json),
            Bind::Text(event.payload_sha256.as_str()),
            Bind::Text(event.previous_sha256.as_str()),
            Bind::Text(event.event_sha256.as_str()),
            Bind::Integer(recorded_at),
        ];
        let mut query = pending_query(
            action,
            fixed::insert_event(self.session, &bindings, unlock),
            |_| QueryValue::Insert,
        );
        query.insert_observation = self.session.insert_observation();
        self.query = Some(query);
        Ok(true)
    }
}

#[path = "local_reconcile_durable_driver.rs"]
mod driver;
pub(super) use driver::AttemptResult;
pub(super) use driver::CleanupRecord;
pub(super) use driver::run_reconcile_attempt;
