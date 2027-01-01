//! Independent successor child module of sqlite_error_capture.
//! Actual v5/v4 calls only. Original HIA Frame.next and the original writer
//! keep business decisions and authority. No raw SQLite handle is exposed.
//! Matching FFI/layout/import additions require a new qualification gate;
//! the previous 20-import v3-r2 consumer admission does not cover this module.
//! Safe sessions remain thread-local; no concurrent Rust worker is claimed.
use super::Bind;
use super::BoundaryError;
use super::Call;
use super::Effect;
use super::Expected;
use super::Library;
use super::ResultSnapshot;
use super::Session;
use super::Statement;
use super::ffi;
use std::path::Path;
use std::ptr::NonNull;
use std::rc::Rc;

#[path = "sqlite_durable_open_failure.rs"]
mod failure;
pub use failure::InitializerFailure;
pub use failure::InitializerStage;
pub use ffi::DurableOpenFacts;
pub use ffi::InsertObservationFacts;

pub struct DurableOpenEffect {
    pub effect: Effect,
    pub profile: DurableOpenFacts,
}
pub struct ObservedEffect {
    pub effect: Effect,
    pub observation: InsertObservationFacts,
}

/// Classifies this actual COMMIT call, not a separate business readback.
/// NotEntered does not prove that any earlier attempt failed to commit.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CommitDisposition {
    NotEntered,
    Committed,
    FailedStillActive,
    Unknown,
}
pub struct CommitEffect {
    pub before_commit: ResultSnapshot,
    pub last_insert_observation: Option<InsertObservationFacts>,
    pub effect: Effect,
    pub disposition: CommitDisposition,
}

/// The only Session owned by this adapter. Not Clone, Send or Sync.
/// The inner Session and native pointers cannot escape through this API.
pub struct DurableSession {
    inner: Session,
    last_insert_observation: Option<InsertObservationFacts>,
    commit_unresolved: bool,
}

impl Library {
    /// The existing original owner must hold its actual writer guard, path
    /// authority and quiescence boundary. Scope numbers grant none of these.
    /// This is existing-file-only, unlike the original ordinary durable pool.
    pub fn create_durable_reconcile(
        &self,
        owner: u64,
        database: u64,
        filename: &Path,
    ) -> Result<DurableSession, BoundaryError> {
        let filename = filename
            .to_str()
            .filter(|_| filename.is_absolute())
            .ok_or_else(|| {
                BoundaryError::Rejected("database path must be absolute UTF-8".into())
            })?;
        let mut raw = std::ptr::null_mut();
        let returned = unsafe {
            (self.0.api.create_durable)(
                owner,
                database,
                filename.as_ptr(),
                filename.len(),
                &mut raw,
            )
        };
        if returned != 0 {
            return Err(BoundaryError::Status {
                returned,
                result: None,
            });
        }
        let raw = NonNull::new(raw).ok_or_else(|| {
            BoundaryError::Rejected("successful durable create returned no session".into())
        })?;
        Ok(DurableSession {
            inner: Session {
                raw: Some(raw),
                loaded: Rc::clone(&self.0),
            },
            last_insert_observation: None,
            commit_unresolved: false,
        })
    }
}

impl DurableSession {
    pub fn snapshot(&self) -> Result<ResultSnapshot, BoundaryError> {
        self.inner.snapshot()
    }
    pub fn expected(&self, snapshot: &ResultSnapshot) -> Expected {
        self.inner.expected(snapshot)
    }
    pub fn commit_unresolved(&self) -> bool {
        self.commit_unresolved
    }
    /// Raw observation from this session's latest admitted SQL10 STEP, if any.
    /// A new successful BEGIN clears it. This is not durable recovery proof.
    pub fn insert_observation(&self) -> Option<InsertObservationFacts> {
        self.last_insert_observation
    }

    /// Every reopen uses the same profile. An uncertain COMMIT closes this
    /// route even after successful physical disposal. There is no public
    /// latch setter, fresh-token adoption or automatic retry to clear it.
    pub fn open(&mut self, expected: &Expected) -> Result<DurableOpenEffect, BoundaryError> {
        if self.commit_unresolved {
            return Err(BoundaryError::Rejected(
                "unknown commit requires original-authority readback before reopen".into(),
            ));
        }
        let mut profile = DurableOpenFacts::default();
        let effect = self
            .inner
            .capture(|api, session, result, frame, _| unsafe {
                (api.open_durable)(session, expected, result, &mut profile, frame)
            })?;
        Ok(DurableOpenEffect { effect, profile })
    }

    /// Dedicated methods capture OPEN and COMMIT. Other original operations
    /// retain their actual resource decisions, including refusal and UNKNOWN.
    pub fn call(&mut self, call: Call, expected: &Expected) -> Result<Effect, BoundaryError> {
        if matches!(call, Call::Open | Call::Commit) {
            return Err(BoundaryError::Rejected(
                "use durable open or observed commit for this action".into(),
            ));
        }
        let effect = self.inner.call(call, expected)?;
        if matches!(call, Call::Begin)
            && effect.returned == 0
            && effect.result.as_ref().is_some_and(|r| {
                r.bridge_status == 0
                    && r.semantic_code == 0
                    && r.request_event == 4
                    && r.acknowledgement_event == 5
                    && r.sqlite_rc == 0
            })
        {
            self.last_insert_observation = None;
        }
        Ok(effect)
    }

    pub fn prepare(
        &mut self,
        statement: Statement,
        bindings: &[Bind<'_>],
        expected: &Expected,
    ) -> Result<Effect, BoundaryError> {
        self.inner.prepare(statement, bindings, expected)
    }

    /// Retains raw signed changes/status. Zero, one, many or negative changes
    /// do not introduce a new original INSERT acceptance rule. Full fetch_all
    /// still completes before business decode; optional/one-row consumers
    /// retain their original first-ROW cut rather than draining new errors.
    pub fn step(&mut self, expected: &Expected) -> Result<ObservedEffect, BoundaryError> {
        let mut observation = InsertObservationFacts::default();
        let effect = self
            .inner
            .capture(|api, session, result, frame, row| unsafe {
                (api.step_observed)(session, expected, result, row, &mut observation, frame)
            })?;
        if observation.statement_id == 10 {
            self.last_insert_observation = Some(observation);
        }
        Ok(ObservedEffect {
            effect,
            observation,
        })
    }

    /// One actual COMMIT, no retry or affected-row predicate. The returned
    /// before/after/observation tuple is only in-memory observation; it is
    /// neither durable capsule retention nor independent authentication.
    pub fn commit(&mut self, expected: &Expected) -> Result<CommitEffect, BoundaryError> {
        if self.commit_unresolved {
            return Err(BoundaryError::Rejected(
                "unresolved commit cannot be executed again".into(),
            ));
        }
        let before_commit = self.inner.snapshot()?;
        // Latch before entry: a post-entry transport error must not silently
        // restore the reopen/replay route.
        self.commit_unresolved = true;
        let effect = self.inner.call(Call::Commit, expected)?;
        let disposition = classify_commit(&before_commit, &effect);
        self.commit_unresolved = disposition == CommitDisposition::Unknown;
        Ok(CommitEffect {
            before_commit,
            last_insert_observation: self.last_insert_observation,
            effect,
            disposition,
        })
    }

    /// This wrapper is thread-local; it adds no worker cancellation behavior.
    pub fn cancel(&mut self, expected: &Expected) -> Result<(i32, ResultSnapshot), BoundaryError> {
        self.inner.cancel(expected)
    }

    /// Physical disposal never clears the commit latch or mints resource
    /// event 27/28. The original owner must separately authenticate a full
    /// read-only cut while retaining its actual writer/fence guards.
    pub fn dispose_quarantine(&mut self, expected: &Expected) -> Result<Effect, BoundaryError> {
        self.inner.dispose_quarantine(expected)
    }

    /// Parent destroy refuses live handles/TX_UNKNOWN and performs no SQLite
    /// cleanup. Parent Drop retains the namespace on a refused destroy.
    pub fn destroy(&mut self) -> Result<(), BoundaryError> {
        self.inner.destroy()
    }
}

fn matching_transaction(before: &ResultSnapshot, after: &ResultSnapshot) -> bool {
    before.state[0] == 1
        && [0, 1, 2, 4, 6, 9]
            .into_iter()
            .all(|i| before.state[i] == after.state[i])
        && before.state[5] == 2
        && before.state[7] == 2
        && before.state[10] == 0
        && before.state[13] == 0
        && before.state[14] == 0
        && before.physical_slots_known == 1
        && before.connection_slot_live == 1
        && before.statement_slot_live == 0
        && after.state[3] > before.state[3]
        && after.physical_slots_known == 1
        && after.connection_slot_live == 1
        && after.statement_slot_live == 0
        && after.state[5] == 2
        && after.state[10] == 0
        && after.state[14] == 0
}

fn classify_commit(before: &ResultSnapshot, effect: &Effect) -> CommitDisposition {
    let Some(result) = effect.result.as_ref() else {
        // In the fixed parent's capture path this means detached error-frame
        // allocation failed before the original effect function was invoked.
        return CommitDisposition::NotEntered;
    };
    if effect.returned != 0
        && result.bridge_status == effect.returned
        && result.request_event == 17
        && result.acknowledgement_event == 0
        && result.sqlite_rc == -1
        && (1..=10).contains(&result.semantic_code)
        && result.physical_slots_known == 1
        && result.state[0] == 1
    {
        return CommitDisposition::NotEntered;
    }
    if effect.returned != 0
        || effect.errors.is_err()
        || result.bridge_status != 0
        || result.semantic_code != 0
        || result.request_event != 17
        || !matching_transaction(before, result)
    {
        return CommitDisposition::Unknown;
    }
    if result.acknowledgement_event == 18 && result.sqlite_rc == 0 && result.state[7] == 0 {
        CommitDisposition::Committed
    } else if result.acknowledgement_event == 19
        && result.sqlite_rc > 0
        && !matches!(result.sqlite_rc, 100 | 101)
        && result.state[7] == 2
    {
        CommitDisposition::FailedStillActive
    } else {
        CommitDisposition::Unknown
    }
}

#[cfg(test)]
#[path = "sqlite_durable_session_tests.rs"]
mod tests;
