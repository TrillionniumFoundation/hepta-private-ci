//! Per-command observations attached to the existing authority writer.
//! Observers own no host, lease, pool or mutation capability.

use std::future::Future;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;
use std::time::Duration;
use std::time::Instant;

use serde::Serialize;

use super::AuthorityState;
use crate::AuthBusAuthorityError;
use crate::diagnostics::AuthBusBlockingReason;
use crate::diagnostics::AuthBusMutationDisposition;
use crate::diagnostics::OwnerDiagnostics;
use crate::diagnostics::failed_domain;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AuthBusMutationPhase {
    #[default]
    Available,
    WaitingCapacity,
    Accepted,
    Running,
    Finished,
}

/// Read-only process evidence for one actual queue command. A missing
/// disposition is pending unless phase is Finished; a successful
/// checkpoint-only command can finish without a domain mutation result.
#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize)]
pub struct AuthBusMutationSnapshot {
    pub phase: AuthBusMutationPhase,
    pub disposition: Option<AuthBusMutationDisposition>,
    pub returned_success: Option<bool>,
    pub checkpoint_pending: bool,
    pub owner_fenced: bool,
    pub waiter_cancelled: bool,
    pub blocking_reason: Option<AuthBusBlockingReason>,
}

#[derive(Default)]
struct Record {
    claimed: bool,
    partial_maintenance: bool,
    snapshot: AuthBusMutationSnapshot,
}

fn with_record<T>(record: &Mutex<Record>, f: impl FnOnce(&mut Record) -> T) -> T {
    let mut value = record
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    f(&mut value)
}

/// An owner-issued, single-use observation, not an admission receipt.
/// Clones share the same single use. The weak binding cannot keep authority
/// alive after its real owner and accepted commands have released it.
#[derive(Clone)]
pub struct AuthBusMutationObservation {
    owner: Weak<AuthorityState>,
    record: Arc<Mutex<Record>>,
}

tokio::task_local! {
    static REQUEST_OBSERVATION: AuthBusMutationObservation;
    static COMMAND_OBSERVATION: CommandContext;
}

impl AuthBusMutationObservation {
    pub(super) fn new(owner: &Arc<AuthorityState>) -> Self {
        Self {
            owner: Arc::downgrade(owner),
            record: Arc::new(Mutex::new(Record::default())),
        }
    }

    /// Observe the first same-owner admin/effect operation polled directly in
    /// this scope. The actual queue binds and consumes this observation once.
    /// Other-owner and subsequent operations retain their original behavior;
    /// they neither bind nor overwrite this observation. A future that never
    /// enters this owner's queue leaves it Available. Spawned tasks do not
    /// inherit this scope. Nested scopes shadow the outer observer only while
    /// polled; completion or cancellation restores the outer task-local value.
    /// Binding happens at queue entry before waiting for capacity, not at
    /// acceptance. It changes neither the queue permit nor cancellation rules.
    /// The returned value is always the original future's
    /// value; snapshot() is never inferred from that value.
    pub async fn scope<F: Future>(&self, operation: F) -> F::Output {
        REQUEST_OBSERVATION.scope(self.clone(), operation).await
    }

    #[must_use]
    pub fn snapshot(&self) -> AuthBusMutationSnapshot {
        with_record(&self.record, |record| record.snapshot.clone())
    }

    fn claim(&self, owner: &Arc<AuthorityState>) -> Option<Arc<Mutex<Record>>> {
        if !Weak::ptr_eq(&self.owner, &Arc::downgrade(owner)) {
            return None;
        }
        with_record(&self.record, |record| {
            if record.claimed {
                return None;
            }
            record.claimed = true;
            Some(Arc::clone(&self.record))
        })
    }
}

#[derive(Clone)]
pub(super) struct CommandContext {
    record: Arc<Mutex<Record>>,
    diagnostics: Arc<OwnerDiagnostics>,
}

impl CommandContext {
    pub(super) fn accepted(&self) {
        with_record(&self.record, |record| {
            // A different runtime thread may already have started the command.
            // Never move Running/Finished back to Accepted.
            if record.snapshot.phase == AuthBusMutationPhase::WaitingCapacity {
                record.snapshot.phase = AuthBusMutationPhase::Accepted;
            }
        });
    }
}

pub(super) async fn observe_command<F: Future>(context: CommandContext, operation: F) -> F::Output {
    COMMAND_OBSERVATION.scope(context, operation).await
}

pub(super) struct CommandObservation {
    context: CommandContext,
    started: Instant,
    acquired: bool,
    entered: bool,
    finished: bool,
}

impl CommandObservation {
    pub(super) fn begin(owner: &Arc<AuthorityState>) -> Self {
        let record = REQUEST_OBSERVATION
            .try_with(|request| request.claim(owner))
            .ok()
            .flatten()
            .unwrap_or_else(|| Arc::new(Mutex::new(Record::default())));
        with_record(&record, |record| {
            record.snapshot.phase = AuthBusMutationPhase::WaitingCapacity;
        });
        owner.diagnostics.with(|state| {
            state.attempts = state.attempts.saturating_add(/*rhs*/ 1);
            state.waiting = state.waiting.saturating_add(/*rhs*/ 1);
        });
        Self {
            context: CommandContext {
                record,
                diagnostics: Arc::clone(&owner.diagnostics),
            },
            started: Instant::now(),
            acquired: false,
            entered: false,
            finished: false,
        }
    }

    pub(super) fn waiter(&self) -> WaiterObservation {
        WaiterObservation {
            context: self.context.clone(),
            acknowledged: false,
        }
    }

    pub(super) fn context(&self) -> CommandContext {
        self.context.clone()
    }

    pub(super) fn running(&mut self) {
        self.acquired = true;
        with_record(&self.context.record, |record| {
            record.snapshot.phase = AuthBusMutationPhase::Running;
        });
        self.context.diagnostics.with(|state| {
            state.waiting = state.waiting.saturating_sub(/*rhs*/ 1);
            state.in_flight = state.in_flight.saturating_add(/*rhs*/ 1);
            state.gate_wait_latency.observe(self.started.elapsed());
        });
    }

    pub(super) fn entered(&mut self) {
        self.entered = true;
    }

    pub(super) fn finish<T>(&mut self, result: &Result<T, AuthBusAuthorityError>) {
        let snapshot = with_record(&self.context.record, |record| {
            let snapshot = &mut record.snapshot;
            if snapshot.disposition.is_none() {
                snapshot.disposition = if !self.entered {
                    Some(AuthBusMutationDisposition::NotStarted)
                } else {
                    result.as_ref().err().map(failed_domain)
                };
            }
            snapshot.phase = AuthBusMutationPhase::Finished;
            snapshot.returned_success = Some(result.is_ok());
            snapshot.blocking_reason = result
                .as_ref()
                .err()
                .map(AuthBusAuthorityError::blocking_reason);
            snapshot.owner_fenced = matches!(result, Err(AuthBusAuthorityError::WriterLeaseLost));
            snapshot.clone()
        });
        self.finished = true;
        self.count_terminal(&snapshot);
    }

    fn count_terminal(&self, snapshot: &AuthBusMutationSnapshot) {
        self.context.diagnostics.with(|state| {
            if self.acquired {
                state.in_flight = state.in_flight.saturating_sub(/*rhs*/ 1);
            } else {
                state.waiting = state.waiting.saturating_sub(/*rhs*/ 1);
            }
            state.operation_latency.observe(self.started.elapsed());
            let counter = match snapshot.disposition {
                Some(AuthBusMutationDisposition::NotStarted) => &mut state.not_started,
                Some(AuthBusMutationDisposition::Rejected) => &mut state.rejected,
                Some(AuthBusMutationDisposition::Committed) => &mut state.committed,
                Some(AuthBusMutationDisposition::ReconcileRequired) => {
                    &mut state.reconcile_required
                }
                None => &mut state.completed_without_domain_result,
            };
            *counter = counter.saturating_add(/*rhs*/ 1);
            state.last_blocking_reason = snapshot.blocking_reason;
            if snapshot.blocking_reason == Some(AuthBusBlockingReason::RevisionConflict) {
                state.revision_conflicts = state.revision_conflicts.saturating_add(/*rhs*/ 1);
            }
            if snapshot.blocking_reason == Some(AuthBusBlockingReason::StorageUnavailable) {
                state.storage_failures = state.storage_failures.saturating_add(/*rhs*/ 1);
            }
            if self.entered
                && snapshot.checkpoint_pending
                && snapshot.returned_success == Some(false)
            {
                state.checkpoint_pending_returns =
                    state.checkpoint_pending_returns.saturating_add(/*rhs*/ 1);
            }
        });
    }
}

impl Drop for CommandObservation {
    fn drop(&mut self) {
        if self.finished {
            return;
        }
        let snapshot = with_record(&self.context.record, |record| {
            let snapshot = &mut record.snapshot;
            if snapshot.disposition.is_none() {
                snapshot.disposition = Some(if self.entered {
                    AuthBusMutationDisposition::ReconcileRequired
                } else {
                    AuthBusMutationDisposition::NotStarted
                });
            }
            snapshot.phase = AuthBusMutationPhase::Finished;
            snapshot.returned_success = None;
            snapshot.blocking_reason = Some(AuthBusBlockingReason::Cancelled);
            snapshot.checkpoint_pending |= self.entered;
            snapshot.clone()
        });
        self.context.diagnostics.with(|state| {
            state.abandoned_commands = state.abandoned_commands.saturating_add(/*rhs*/ 1);
            state.checkpoint_pending |= snapshot.checkpoint_pending;
        });
        self.count_terminal(&snapshot);
    }
}

pub(super) struct WaiterObservation {
    context: CommandContext,
    acknowledged: bool,
}

impl WaiterObservation {
    pub(super) fn acknowledged(&mut self) {
        self.acknowledged = true;
    }
}

impl Drop for WaiterObservation {
    fn drop(&mut self) {
        if self.acknowledged {
            return;
        }
        with_record(&self.context.record, |record| {
            record.snapshot.waiter_cancelled = true;
        });
        self.context.diagnostics.with(|state| {
            state.cancelled = state.cancelled.saturating_add(/*rhs*/ 1);
        });
    }
}

pub(crate) fn record_domain_result<T>(result: &Result<T, AuthBusAuthorityError>) {
    let _ = COMMAND_OBSERVATION.try_with(|context| {
        with_record(&context.record, |record| {
            record.snapshot.disposition = Some(if record.partial_maintenance {
                AuthBusMutationDisposition::ReconcileRequired
            } else {
                match result {
                    Ok(_) => AuthBusMutationDisposition::Committed,
                    Err(error) => failed_domain(error),
                }
            });
        });
    });
}

pub(crate) fn record_partial_maintenance<T>(result: &Result<T, AuthBusAuthorityError>) {
    if result.is_err() {
        let _ = COMMAND_OBSERVATION.try_with(|context| {
            with_record(&context.record, |record| {
                record.partial_maintenance = true;
            });
        });
    }
}

pub(crate) fn record_checkpoint_result(
    elapsed: Duration,
    result: &Result<(), AuthBusAuthorityError>,
) {
    let _ = COMMAND_OBSERVATION.try_with(|context| {
        with_record(&context.record, |record| {
            record.snapshot.checkpoint_pending = result.is_err();
        });
        context.diagnostics.with(|state| {
            state.checkpoint_latency.observe(elapsed);
            state.checkpoint_pending = result.is_err();
            if let Err(error) = result {
                state.checkpoint_sync_failures =
                    state.checkpoint_sync_failures.saturating_add(/*rhs*/ 1);
                state.last_blocking_reason = Some(error.blocking_reason());
            }
        });
    });
}
