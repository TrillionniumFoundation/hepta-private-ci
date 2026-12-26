//! Native resources never leave their owner, including failure and unwind.

use std::sync::Arc;
use std::thread::ThreadId;

use codex_utils_hia_native::sqlite_error_capture::Bind;
use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::Call;
use codex_utils_hia_native::sqlite_error_capture::Library;
use codex_utils_hia_native::sqlite_error_capture::LinkObservation;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::durable::DurableSession;

use super::ExitObserver;
use super::OwnerFences;
use super::RetiredDatabase;
use super::Settings;
use super::protocol::Action;
use super::protocol::LostBoundary;
use super::protocol::OwnedBind;
use super::protocol::OwnedEffect;
use super::protocol::Reply;
use super::retirement::RetirementObserver;

/// These count bridge requests, not assumed SQLite effects or durable commits.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(super) struct Counts {
    pub commands: u64,
    pub begin_requests: u64,
    pub commit_requests: u64,
    pub rollback_requests: u64,
    pub finalize_requests: u64,
    pub close_requests: u64,
    pub suppressed_drop_rollbacks: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum RetainedReason {
    UnresolvedTransaction,
    PhysicalStateUnknown,
    CleanupFailed,
    SnapshotFailed,
    ArtifactVerificationFailed,
    Unwind,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum ExitDisposition {
    Released,
    Retained(RetainedReason),
}

/// Original outcomes and cleanup occupy separate bounded fields.
#[derive(Debug)]
pub(super) struct OwnerExit {
    pub owner_thread: ThreadId,
    pub disposition: ExitDisposition,
    pub final_state: Option<ResultSnapshot>,
    pub commit_unresolved: bool,
    pub cleanup: [Option<Arc<Reply>>; 3],
    pub lost: Option<Arc<LostBoundary>>,
    pub last_drop_cleanup: [Option<Arc<Reply>>; 2],
    pub counts: Counts,
    pub link: Option<LinkObservation>,
    pub artifact_error: Option<BoundaryError>,
    pub exit_boundary_error: Option<BoundaryError>,
    pub retirement: RetirementObserver,
}

pub(super) struct Resources {
    session: Option<DurableSession>,
    library: Option<Library>,
    guard: Option<OwnerFences>,
    observer: ExitObserver,
    retirement: RetirementObserver,
    last_state: Option<ResultSnapshot>,
    cleanup_blocked: bool,
    exit_boundary_error: Option<BoundaryError>,
    finished: bool,
    pub counts: Counts,
}

impl Resources {
    pub(super) fn open(
        settings: &Settings,
        retired: RetiredDatabase,
        observer: ExitObserver,
    ) -> (Self, Reply) {
        // Install the real guard in an unwind-safe owner before loading code.
        let mut resources = Self {
            session: None,
            library: None,
            guard: Some(retired.guard.into_owner()),
            observer,
            retirement: retired.retirement,
            last_state: None,
            cleanup_blocked: false,
            exit_boundary_error: None,
            finished: false,
            counts: Counts::default(),
        };
        let opened = (|| {
            resources.library = Some(Library::load(&settings.artifacts)?);
            let library = resources
                .library
                .as_ref()
                .unwrap_or_else(|| std::panic::panic_any("installed library".to_owned()));
            resources.session = Some(library.create_durable_reconcile(
                settings.owner.get(),
                settings.database.get(),
                &retired.path,
            )?);
            let session = resources
                .session
                .as_mut()
                .unwrap_or_else(|| std::panic::panic_any("installed session".to_owned()));
            let before = session.snapshot()?;
            resources.last_state = Some(before);
            let opened = session.open(&session.expected(&before))?;
            Ok::<_, BoundaryError>(Reply::Open {
                effect: OwnedEffect::copy_from(opened.effect),
                profile: opened.profile,
            })
        })()
        .unwrap_or_else(Reply::Boundary);
        resources.remember(&opened);
        (resources, opened)
    }

    pub(super) fn blocked(&self) -> bool {
        self.cleanup_blocked
    }

    pub(super) fn execute(&mut self, action: &Action) -> Reply {
        let reply = self.execute_inner(action).unwrap_or_else(Reply::Boundary);
        self.remember(&reply);
        reply
    }

    fn execute_inner(&mut self, action: &Action) -> Result<Reply, BoundaryError> {
        let session = self
            .session
            .as_mut()
            .ok_or_else(|| BoundaryError::Rejected("owner has no native session".to_owned()))?;
        let before = session.snapshot()?;
        self.last_state = Some(before);
        let expected = session.expected(&before);
        match action {
            Action::Begin | Action::Rollback | Action::Finalize => {
                let call = match action {
                    Action::Begin => {
                        self.counts.begin_requests =
                            self.counts.begin_requests.saturating_add(/*rhs*/ 1);
                        Call::Begin
                    }
                    Action::Rollback => {
                        self.counts.rollback_requests =
                            self.counts.rollback_requests.saturating_add(/*rhs*/ 1);
                        Call::Rollback
                    }
                    Action::Finalize => {
                        self.counts.finalize_requests =
                            self.counts.finalize_requests.saturating_add(/*rhs*/ 1);
                        Call::Finalize
                    }
                    _ => unreachable!("exhaustive outer resource-call arm"),
                };
                session
                    .call(call, &expected)
                    .map(OwnedEffect::copy_from)
                    .map(Reply::Effect)
            }
            Action::Commit => {
                self.counts.commit_requests =
                    self.counts.commit_requests.saturating_add(/*rhs*/ 1);
                let committed = session.commit(&expected)?;
                Ok(Reply::Commit {
                    effect: OwnedEffect::copy_from(committed.effect),
                    before: committed.before_commit,
                    observation: committed.last_insert_observation,
                    disposition: committed.disposition,
                })
            }
            Action::Prepare {
                statement,
                bindings,
            } => {
                let bindings = bindings
                    .iter()
                    .map(|binding| match binding {
                        OwnedBind::Text(text) => Bind::Text(text),
                        OwnedBind::Integer(integer) => Bind::Integer(*integer),
                    })
                    .collect::<Vec<_>>();
                session
                    .prepare(*statement, &bindings, &expected)
                    .map(OwnedEffect::copy_from)
                    .map(Reply::Effect)
            }
            Action::Step => {
                let observed = session.step(&expected)?;
                Ok(Reply::Step {
                    effect: OwnedEffect::copy_from(observed.effect),
                    observation: observed.observation,
                })
            }
            Action::Cancel => {
                let (returned, result) = session.cancel(&expected)?;
                Ok(Reply::Cancel { returned, result })
            }
            Action::Snapshot => Ok(Reply::Snapshot(before)),
            Action::Dispose => session
                .dispose_quarantine(&expected)
                .map(OwnedEffect::copy_from)
                .map(Reply::Effect),
            Action::TakeLost | Action::DropRollback => Err(BoundaryError::Rejected(
                "delivery bookkeeping is not a native operation".to_owned(),
            )),
            #[cfg(test)]
            Action::PanicAfterOpen { payload } => std::panic::panic_any(*payload),
        }
    }

    fn remember(&mut self, reply: &Reply) {
        let result = match reply {
            Reply::Snapshot(result) | Reply::Cancel { result, .. } => Some(result),
            _ => reply.effect().and_then(|effect| effect.result.as_ref()),
        };
        if let Some(result) = result {
            self.last_state = Some(*result);
        }
    }

    fn state(&mut self) -> Result<ResultSnapshot, RetainedReason> {
        let Some(session) = self.session.as_ref() else {
            return Err(RetainedReason::PhysicalStateUnknown);
        };
        let result = match session.snapshot() {
            Ok(result) => result,
            Err(error) => {
                self.exit_boundary_error = Some(error);
                return Err(RetainedReason::SnapshotFailed);
            }
        };
        self.last_state = Some(result);
        if session.commit_unresolved() || result.state[7] == 5 {
            return Err(RetainedReason::UnresolvedTransaction);
        }
        if result.physical_slots_known != 1
            || result.state[0] != 1
            || result.state[14] != 0
            || result.state[5] == 4
        {
            return Err(RetainedReason::PhysicalStateUnknown);
        }
        Ok(result)
    }

    /// Finalize once after the previous call returned. SQLite's finalize error
    /// may describe that previous STEP; ACK15 proves the handle was released.
    pub(super) fn finalize_known(&mut self) -> Result<Option<Arc<Reply>>, RetainedReason> {
        if self.cleanup_blocked {
            return Err(RetainedReason::CleanupFailed);
        }
        let state = self.state()?;
        if state.state[10] == 0 && state.statement_slot_live == 0 {
            return Ok(None);
        }
        if state.state[5] != 2
            || state.state[7] != 2
            || !matches!(state.state[10], 2 | 4 | 5 | 7)
            || state.connection_slot_live != 1
            || state.statement_slot_live != 1
        {
            return Err(RetainedReason::PhysicalStateUnknown);
        }
        let reply = Arc::new(self.execute(&Action::Finalize));
        if !reply.effect().is_some_and(|effect| {
            effect.acknowledged(/*request*/ 14, /*acknowledgement*/ 15)
        }) {
            self.cleanup_blocked = true;
        }
        Ok(Some(reply))
    }

    pub(super) fn rollback_known(&mut self) -> Result<Option<Arc<Reply>>, RetainedReason> {
        if self.cleanup_blocked {
            return Err(RetainedReason::CleanupFailed);
        }
        let state = self.state()?;
        if state.state[7] == 0 && state.state[10] == 0 && state.statement_slot_live == 0 {
            return Ok(None);
        }
        if state.state[5] != 2
            || state.state[7] != 2
            || state.state[10] != 0
            || state.connection_slot_live != 1
            || state.statement_slot_live != 0
        {
            return Err(RetainedReason::PhysicalStateUnknown);
        }
        let reply = Arc::new(self.execute(&Action::Rollback));
        if !reply.rolled_back() {
            self.cleanup_blocked = true;
        }
        Ok(Some(reply))
    }

    pub(super) fn finish(
        mut self,
        lost: Option<Arc<LostBoundary>>,
        last_drop_cleanup: [Option<Arc<Reply>>; 2],
    ) -> OwnerExit {
        let mut cleanup = [None, None, None];
        let mut artifact_error = None;
        let result = (|| {
            if self.session.is_some() {
                cleanup[0] = self.finalize_known()?;
                cleanup[1] = self.rollback_known()?;
                let state = self.state()?;
                if state.state[5] == 2
                    && state.state[7] == 0
                    && state.state[10] == 0
                    && state.connection_slot_live == 1
                    && state.statement_slot_live == 0
                {
                    let session = self
                        .session
                        .as_mut()
                        .unwrap_or_else(|| std::panic::panic_any("existing session".to_owned()));
                    self.counts.close_requests =
                        self.counts.close_requests.saturating_add(/*rhs*/ 1);
                    let reply = session
                        .call(Call::Close, &session.expected(&state))
                        .map(OwnedEffect::copy_from)
                        .map(Reply::Effect)
                        .unwrap_or_else(Reply::Boundary);
                    self.remember(&reply);
                    let closed = reply.effect().is_some_and(|effect| {
                        effect.successful(/*request*/ 23, /*acknowledgement*/ 24)
                    });
                    cleanup[2] = Some(Arc::new(reply));
                    if !closed {
                        return Err(RetainedReason::CleanupFailed);
                    }
                }
                let state = self.state()?;
                if state.state[5] != 0
                    || state.state[7] != 0
                    || state.state[10] != 0
                    || state.connection_slot_live != 0
                    || state.statement_slot_live != 0
                {
                    return Err(RetainedReason::PhysicalStateUnknown);
                }
                if let Err(error) = self
                    .session
                    .as_mut()
                    .unwrap_or_else(|| std::panic::panic_any("existing session".to_owned()))
                    .destroy()
                {
                    self.exit_boundary_error = Some(error);
                    return Err(RetainedReason::CleanupFailed);
                }
            }
            if let Some(library) = &self.library
                && let Err(error) = library.verify_artifacts()
            {
                artifact_error = Some(error);
                return Err(RetainedReason::ArtifactVerificationFailed);
            }
            Ok(())
        })();
        let disposition = match result {
            Ok(()) => ExitDisposition::Released,
            Err(reason) => ExitDisposition::Retained(reason),
        };
        let mut report = OwnerExit {
            owner_thread: std::thread::current().id(),
            disposition,
            final_state: self.last_state,
            commit_unresolved: self
                .session
                .as_ref()
                .is_some_and(DurableSession::commit_unresolved),
            cleanup,
            lost,
            last_drop_cleanup,
            counts: self.counts,
            link: self
                .library
                .as_ref()
                .map(|library| library.observation().clone()),
            artifact_error,
            exit_boundary_error: self.exit_boundary_error.take(),
            retirement: self.retirement.clone(),
        };
        if matches!(disposition, ExitDisposition::Retained(_)) {
            self.retain();
        } else {
            // Preserve the report above, then destroy all descriptor-owning
            // native objects before releasing the provider admission fences.
            drop(self.session.take());
            drop(self.library.take());
            if let Some(admission) = self.guard.as_mut().and_then(|guard| guard.provider.take())
                && admission.acknowledge_closed().is_err()
            {
                report.disposition =
                    ExitDisposition::Retained(RetainedReason::PhysicalStateUnknown);
                self.retain();
            }
        }
        self.finished = true;
        report
    }

    fn retain(&mut self) {
        // In-process quarantine is intentionally not durable recovery. Both
        // writer and recovery fences survive with the namespace until process
        // exit; an unresolved native handle cannot admit a recovered generation.
        if let Some(session) = self.session.take() {
            std::mem::forget(session);
        }
        if let Some(library) = self.library.take() {
            std::mem::forget(library);
        }
        if let Some(guard) = self.guard.take() {
            std::mem::forget(guard);
        }
    }
}

impl Drop for Resources {
    fn drop(&mut self) {
        if self.finished {
            return;
        }
        // Unwinding must not execute SQLite cleanup or release the real guard.
        self.observer.record_owner(OwnerExit {
            owner_thread: std::thread::current().id(),
            disposition: ExitDisposition::Retained(RetainedReason::Unwind),
            final_state: self.last_state,
            commit_unresolved: self
                .session
                .as_ref()
                .is_some_and(DurableSession::commit_unresolved),
            cleanup: [None, None, None],
            lost: None,
            last_drop_cleanup: [None, None],
            counts: self.counts,
            link: self
                .library
                .as_ref()
                .map(|library| library.observation().clone()),
            artifact_error: None,
            exit_boundary_error: self.exit_boundary_error.take(),
            retirement: self.retirement.clone(),
        });
        self.retain();
    }
}
