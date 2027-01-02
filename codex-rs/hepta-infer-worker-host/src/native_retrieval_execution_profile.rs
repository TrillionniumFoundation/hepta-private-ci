//! One borrowed route through the existing physical driver; no owner is copied.
use std::future::Future;
use std::time::Duration;

use codex_hepta_agentd::CognitiveContextSnapshot;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use tokio::time::Instant;
use tokio::time::timeout;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::super::NativeRetrievalObservationV1;
use super::super::NativeRetrievalReplyV1;
use super::super::NativeRunControl;
use super::super::Result;
use super::types::ExecutionFacts;

pub(in super::super) enum RunProfile<'a> {
    Legacy,
    Retrieval {
        observation: &'a NativeRetrievalObservationV1,
        deadline: Instant,
        cancellation: &'a CancellationToken,
        facts: &'a mut ExecutionFacts,
    },
}

pub(in super::super) enum SendResult<T, E> {
    Ready(std::result::Result<T, E>),
    TimedOut,
    Cancelled,
}

pub(in super::super) fn custody_error(
    error: super::super::NativeRetrievalFailureV1,
) -> super::types::Failure {
    format!("original retrieval custody: {error:?}").into()
}

impl RunProfile<'_> {
    pub(in super::super) fn require_window(&self) -> Result<()> {
        if let Self::Retrieval {
            deadline,
            cancellation,
            ..
        } = self
        {
            if cancellation.is_cancelled() {
                return Err("original retrieval continuation was cancelled".into());
            }
            if Instant::now() >= *deadline {
                return Err("original retrieval continuation deadline elapsed".into());
            }
        }
        Ok(())
    }

    /// Preparatory awaits retain the original absolute window. No owner/journal
    /// enters a spawned worker and no cancellation branch recreates admission.
    /// Known mutating ACKs must be recorded immediately by the caller; this
    /// helper intentionally performs no post-success check that could erase one.
    pub(in super::super) async fn before_effect<T>(
        &self,
        future: impl Future<Output = Result<T>>,
    ) -> Result<T> {
        self.require_window()?;
        match self {
            Self::Legacy => future.await,
            Self::Retrieval {
                deadline,
                cancellation,
                ..
            } => {
                tokio::select! {
                    biased;
                    _ = cancellation.cancelled() => Err("original retrieval continuation was cancelled".into()),
                    result = timeout_at(*deadline, future) => {
                        result.map_err(|_| "original retrieval continuation deadline elapsed")?
                    }
                }
            }
        }
    }

    pub(in super::super) fn original_context(
        &self,
        control: &NativeRunControl<'_>,
    ) -> Result<Option<CognitiveContextSnapshot>> {
        match self {
            Self::Legacy => Ok(None),
            Self::Retrieval { observation, .. } => {
                let control = direct_control(control)?;
                observation
                    .revalidate_fresh_context_custody_v1(control)
                    .map_err(custody_error)?;
                let NativeRetrievalReplyV1::Initial(reply) = observation.reply() else {
                    return Err("historical retrieval ACK cannot deliver Context".into());
                };
                let context = reply
                    .context
                    .as_ref()
                    .ok_or("original retrieval reply has no Context")?;
                Ok(Some(context.clone()))
            }
        }
    }

    /// Local cancellation/deadline observations are durable restrictions, not
    /// provider finish times. Preserve them on an unknown start so later exact
    /// terminal recovery cannot upgrade a known expired/cancelled boundary.
    pub(in super::super) fn restrict_unknown_start(
        &self,
        output: &mut super::super::NativeRunOutput,
    ) {
        if let Self::Retrieval {
            deadline,
            cancellation,
            ..
        } = self
        {
            if cancellation.is_cancelled() {
                output.boundary_status = super::super::NativeBoundaryStatus::Cancelled;
            } else if Instant::now() >= *deadline {
                output.boundary_status = super::super::NativeBoundaryStatus::TimedOut;
            }
        }
    }

    pub(in super::super) fn is_retrieval(&self) -> bool {
        matches!(self, Self::Retrieval { .. })
    }

    pub(in super::super) fn execution_deadline(&self, configured: Duration) -> Result<Instant> {
        self.require_window()?;
        match self {
            Self::Legacy => Instant::now()
                .checked_add(configured)
                .ok_or_else(|| "native execution deadline overflow".into()),
            Self::Retrieval { deadline, .. } => Ok(*deadline),
        }
    }

    /// The wall-clock claim cannot grant more than the remaining original
    /// monotonic window or the configured execution limit. Milliseconds round
    /// down; a sub-millisecond remainder cannot become a new positive window.
    pub(in super::super) fn execution_timeout_ms(
        &self,
        configured: Duration,
        deadline: Instant,
    ) -> Result<u64> {
        self.require_window()?;
        let remaining = match self {
            Self::Legacy => configured,
            Self::Retrieval { .. } => deadline
                .saturating_duration_since(Instant::now())
                .min(configured),
        };
        let millis = u64::try_from(remaining.as_millis())
            .map_err(|_| "native execution timeout does not fit u64 milliseconds")?;
        if self.is_retrieval() && millis == 0 {
            return Err(
                "original retrieval continuation has no whole millisecond remaining".into(),
            );
        }
        Ok(millis)
    }

    /// After a local handoff has been consumed, cancellation and timeout mean
    /// reconcile-only. They never yield another local proof or a fresh send.
    pub(in super::super) async fn await_send<T, E>(
        &self,
        budget: Duration,
        future: impl Future<Output = std::result::Result<T, E>>,
    ) -> SendResult<T, E> {
        match self {
            Self::Legacy => match timeout(budget, future).await {
                Ok(value) => SendResult::Ready(value),
                Err(_) => SendResult::TimedOut,
            },
            Self::Retrieval {
                deadline,
                cancellation,
                ..
            } => {
                let budget = budget.min(deadline.saturating_duration_since(Instant::now()));
                tokio::select! {
                    biased;
                    _ = cancellation.cancelled() => SendResult::Cancelled,
                    result = timeout(budget, future) => match result {
                        Ok(value) => SendResult::Ready(value),
                        Err(_) => SendResult::TimedOut,
                    }
                }
            }
        }
    }
}

// Typed retrieval remains the original exclusive direct-owner API. This
// adapter never creates an actor grant or treats an actor as another owner.
pub(super) fn direct_control<'a>(
    control: &'a NativeRunControl<'_>,
) -> Result<&'a DurableInferenceControl> {
    match control {
        NativeRunControl::Direct(control) => Ok(control),
        NativeRunControl::Authorized { .. } => {
            Err("typed retrieval requires its original exclusive journal owner".into())
        }
    }
}

pub(super) fn direct_control_mut<'a>(
    control: &'a mut NativeRunControl<'_>,
) -> Result<&'a mut DurableInferenceControl> {
    match control {
        NativeRunControl::Direct(control) => Ok(control),
        NativeRunControl::Authorized { .. } => {
            Err("typed retrieval requires its original exclusive journal owner".into())
        }
    }
}
