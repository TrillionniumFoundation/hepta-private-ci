//! Final live admission for the same retained, bounded proposal owner.

use super::*;

pub(super) struct FinalPlasticityAdmissionV1<'a, 'b> {
    recheck: &'b RuntimeRecheckV1<'a>,
    prepared_at: u64,
    _guard: Option<crate::state::PlasticityFinalAdmissionGuardV1<'a>>,
    pub(super) failure: Option<PlasticityRuntimeCallErrorV1>,
}

impl<'a, 'b> FinalPlasticityAdmissionV1<'a, 'b> {
    pub(super) fn new(recheck: &'b RuntimeRecheckV1<'a>, prepared_at: u64) -> Self {
        Self {
            recheck,
            prepared_at,
            _guard: None,
            failure: None,
        }
    }

    pub(super) fn observe(&mut self) -> Result<u64, AgentdError> {
        // Clock callbacks can expose local drain/fence changes. Sample before
        // taking the runtime mutex, then retain that mutex through append and
        // the independent anchor acknowledgement. No await occurs under it.
        let now = self
            .recheck
            .clock
            .observe(self.recheck.last_observed_unix_seconds)?;
        if now < self.recheck.admitted_at.max(self.prepared_at) {
            return Err(AgentdError::Protocol(
                "plasticity final clock precedes request admission".to_string(),
            ));
        }
        if now >= self.recheck.deadline_unix_seconds || Instant::now() >= self.recheck.deadline {
            self.recheck
                .metrics
                .deadline_rejected
                .fetch_add(1, Ordering::Relaxed);
            self.failure = Some(PlasticityRuntimeCallErrorV1::DeadlineExceeded);
            return Err(AgentdError::Invalid(
                "plasticity final admission exceeded the original deadline".to_string(),
            ));
        }
        if (self.recheck.response_is_closed)() {
            self.recheck
                .metrics
                .cancelled_before_start
                .fetch_add(1, Ordering::Relaxed);
            self.failure = Some(PlasticityRuntimeCallErrorV1::Closed);
            return Err(AgentdError::GenerationFenced(
                "plasticity response closed before final admission".to_string(),
            ));
        }
        if self.recheck.cancellation.is_cancelled() {
            self.recheck
                .metrics
                .unavailable
                .fetch_add(1, Ordering::Relaxed);
            self.failure = Some(PlasticityRuntimeCallErrorV1::Unavailable);
            return Err(AgentdError::GenerationFenced(
                "plasticity owner cancelled before final admission".to_string(),
            ));
        }
        let state: &'a AgentdState = self.recheck.state;
        let generation = state
            .identity()
            .spawn_generation
            .checked_add(1)
            .ok_or_else(|| {
                self.failure = Some(PlasticityRuntimeCallErrorV1::Unavailable);
                AgentdError::GenerationFenced("plasticity owner generation overflow".to_string())
            })?;
        let guard = state
            .plasticity_final_admission_guard(generation)
            .map_err(|error| {
                self.recheck
                    .metrics
                    .unavailable
                    .fetch_add(1, Ordering::Relaxed);
                self.failure = Some(PlasticityRuntimeCallErrorV1::Unavailable);
                error
            })?;
        if self.recheck.cancellation.is_cancelled() {
            self.recheck
                .metrics
                .unavailable
                .fetch_add(1, Ordering::Relaxed);
            self.failure = Some(PlasticityRuntimeCallErrorV1::Unavailable);
            return Err(AgentdError::GenerationFenced(
                "plasticity owner cancelled during final admission".to_string(),
            ));
        }
        if (self.recheck.response_is_closed)() {
            self.recheck
                .metrics
                .cancelled_before_start
                .fetch_add(1, Ordering::Relaxed);
            self.failure = Some(PlasticityRuntimeCallErrorV1::Closed);
            return Err(AgentdError::GenerationFenced(
                "plasticity response closed during final admission".to_string(),
            ));
        }
        // Refreshing the retained fleet observation can perform real I/O.
        // The original absolute monotonic deadline still applies after it.
        if Instant::now() >= self.recheck.deadline {
            self.recheck
                .metrics
                .deadline_rejected
                .fetch_add(1, Ordering::Relaxed);
            self.failure = Some(PlasticityRuntimeCallErrorV1::DeadlineExceeded);
            return Err(AgentdError::Invalid(
                "plasticity final admission exceeded the original deadline".to_string(),
            ));
        }
        self._guard = Some(guard);
        Ok(now)
    }
}
