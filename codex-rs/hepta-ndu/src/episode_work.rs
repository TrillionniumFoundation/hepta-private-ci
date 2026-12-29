//! One private, monotone structural-work budget for one opt-in episode.
//! This is resource admission, not authority, payment, or a physical clock.
//! Reports are observations only. No public counter/snapshot can seed this state.

use std::error::Error;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::MutexGuard;

use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;

/// Fixed at episode creation; clones keep this same private account policy.
/// Reports cannot select a cheaper policy or reset work already admitted.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum EpisodePredictionAccountingV2 {
    /// Original bounded maximum-sized prediction-copy precharge.
    MaximumCloneV1,
    /// Original per-item rates using a live immutable-model shape before copying.
    TrustedShapeOwnedV2,
}

/// The first recorded failure fences later admissions. Work already admitted
/// before that point can finish; its owner must retain its actual outcome.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum EpisodeWorkFailureV1 {
    Control(WorkControlError),
    Arithmetic,
    CounterBinding,
    Poisoned,
    Consumer(&'static str),
}

impl fmt::Display for EpisodeWorkFailureV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for EpisodeWorkFailureV1 {}

/// A detached report. Mutating a copy cannot alter any admission decision.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct EpisodeWorkSnapshotV1 {
    pub spent_units: u64,
    pub issued_counters: u64,
    pub maximum_units: u64,
    pub first_failure: Option<EpisodeWorkFailureV1>,
    pub first_rejected_units: Option<u64>,
}

#[derive(Debug, Default)]
struct State {
    spent: u64,
    issued: u64,
    first_failure: Option<EpisodeWorkFailureV1>,
    first_rejected_units: Option<u64>,
}

#[derive(Debug)]
struct Inner {
    control: WorkControlV1,
    prediction_accounting: EpisodePredictionAccountingV2,
    state: Mutex<State>,
}

/// Clones share the SAME account, absolute deadline, and cancellation flag.
/// A new independent account is a different episode, not a budget continuation.
/// Strong graph/table/ledger handles below bind this identity by Arc identity.
#[derive(Clone, Debug)]
pub struct EpisodeWorkAccountV1 {
    inner: Arc<Inner>,
}

impl EpisodeWorkAccountV1 {
    pub fn new(control: WorkControlV1) -> Self {
        Self::with_prediction_accounting(control, EpisodePredictionAccountingV2::MaximumCloneV1)
    }

    /// Opt-in actual-shape copy accounting; the original deadline/cancel survive.
    /// This is structural work pricing, not payment, authority, or a cache.
    pub fn new_with_trusted_joint_shape_v2(control: WorkControlV1) -> Self {
        Self::with_prediction_accounting(
            control,
            EpisodePredictionAccountingV2::TrustedShapeOwnedV2,
        )
    }

    fn with_prediction_accounting(
        control: WorkControlV1,
        prediction_accounting: EpisodePredictionAccountingV2,
    ) -> Self {
        Self {
            inner: Arc::new(Inner {
                control,
                prediction_accounting,
                state: Mutex::new(State::default()),
            }),
        }
    }

    #[must_use]
    pub fn prediction_accounting(&self) -> EpisodePredictionAccountingV2 {
        self.inner.prediction_accounting
    }

    /// Inspection never clears a failure or replaces the private work state.
    pub fn snapshot(&self) -> EpisodeWorkSnapshotV1 {
        let state = self.lock();
        EpisodeWorkSnapshotV1 {
            spent_units: state.spent,
            issued_counters: state.issued,
            maximum_units: self.inner.control.max_operations(),
            first_failure: state.first_failure,
            first_rejected_units: state.first_rejected_units,
        }
    }

    fn lock(&self) -> MutexGuard<'_, State> {
        match self.inner.state.lock() {
            Ok(state) => state,
            Err(poisoned) => {
                let mut state = poisoned.into_inner();
                state
                    .first_failure
                    .get_or_insert(EpisodeWorkFailureV1::Poisoned);
                state
            }
        }
    }

    fn fail(
        state: &mut State,
        failure: EpisodeWorkFailureV1,
        rejected: Option<u64>,
    ) -> EpisodeWorkFailureV1 {
        if state.first_failure.is_none() {
            state.first_failure = Some(failure);
            state.first_rejected_units = rejected;
        }
        state.first_failure.unwrap_or(failure)
    }

    fn healthy(&self, state: &mut State) -> Result<(), EpisodeWorkFailureV1> {
        if let Some(error) = state.first_failure {
            return Err(error);
        }
        if let Err(error) = self.inner.control.checkpoint(state.spent) {
            return Err(Self::fail(
                state,
                EpisodeWorkFailureV1::Control(error),
                None,
            ));
        }
        Ok(())
    }

    pub(crate) fn checkpoint(&self) -> Result<(), EpisodeWorkFailureV1> {
        let mut state = self.lock();
        self.healthy(&mut state)
    }

    /// One bounded counter setup costs one structural unit. Counters are private
    /// and non-Clone: no independently restarted accumulator can share one scope.
    pub(crate) fn counter(&self) -> Result<EpisodeCounter, EpisodeWorkFailureV1> {
        let mut state = self.lock();
        self.healthy(&mut state)?;
        let Some(issued) = state.issued.checked_add(1) else {
            return Err(Self::fail(
                &mut state,
                EpisodeWorkFailureV1::Arithmetic,
                Some(1),
            ));
        };
        let Some(spent) = state.spent.checked_add(1) else {
            return Err(Self::fail(
                &mut state,
                EpisodeWorkFailureV1::Arithmetic,
                Some(1),
            ));
        };
        if let Err(error) = self.inner.control.checkpoint(spent) {
            return Err(Self::fail(
                &mut state,
                EpisodeWorkFailureV1::Control(error),
                Some(1),
            ));
        }
        state.issued = issued;
        state.spent = spent;
        Ok(EpisodeCounter {
            account: self.clone(),
            identity: issued,
            spent: 1,
        })
    }

    pub(crate) fn reject(&self, failure: EpisodeWorkFailureV1) -> EpisodeWorkFailureV1 {
        let mut state = self.lock();
        Self::fail(&mut state, failure, None)
    }

    pub(crate) fn same(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.inner, &other.inner)
    }

    pub(crate) fn control(&self) -> &WorkControlV1 {
        &self.inner.control
    }
}

/// Not public, not Clone, and never reconstructed from a report. Each charge
/// adds its explicit increment exactly once, including two independent 10-unit
/// consumers. Repeated checkpoints add no work but cannot refund any charge.
#[derive(Debug)]
pub(crate) struct EpisodeCounter {
    account: EpisodeWorkAccountV1,
    identity: u64,
    spent: u64,
}

impl EpisodeCounter {
    // Trusted handoffs pair this identity with the private account Arc.
    pub(crate) fn identity(&self) -> u64 {
        self.identity
    }

    pub(crate) fn spent(&self) -> u64 {
        self.spent
    }

    pub(crate) fn account(&self) -> &EpisodeWorkAccountV1 {
        &self.account
    }

    pub(crate) fn checkpoint(&self) -> Result<(), EpisodeWorkFailureV1> {
        self.account.checkpoint()
    }

    pub(crate) fn charge(&mut self, units: u64) -> Result<(), EpisodeWorkFailureV1> {
        let account = self.account.clone();
        let mut state = account.lock();
        account.healthy(&mut state)?;
        if self.identity == 0 || self.identity > state.issued {
            return Err(EpisodeWorkAccountV1::fail(
                &mut state,
                EpisodeWorkFailureV1::CounterBinding,
                Some(units),
            ));
        }
        let (Some(local), Some(total)) = (
            self.spent.checked_add(units),
            state.spent.checked_add(units),
        ) else {
            return Err(EpisodeWorkAccountV1::fail(
                &mut state,
                EpisodeWorkFailureV1::Arithmetic,
                Some(units),
            ));
        };
        if let Err(error) = account.control().checkpoint(total) {
            return Err(EpisodeWorkAccountV1::fail(
                &mut state,
                EpisodeWorkFailureV1::Control(error),
                Some(units),
            ));
        }
        // One critical section commits both totals. A rejected increment changes
        // neither one and records the first failure before releasing the lock.
        self.spent = local;
        state.spent = total;
        Ok(())
    }

    pub(crate) fn reject(&self, failure: EpisodeWorkFailureV1) -> EpisodeWorkFailureV1 {
        self.account.reject(failure)
    }
}

#[cfg(test)]
#[path = "episode_work_tests.rs"]
mod tests;
