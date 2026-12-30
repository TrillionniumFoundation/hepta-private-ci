//! Sealed asynchronous state-transition port for the production journal actor.
//!
//! The provider/effect path never owns `DurableInferenceControl` directly. All
//! durable transitions cross this port, which lets production use the unique
//! writer actor while focused compatibility tests can still use an in-process
//! durable owner.

use std::error::Error as StdError;
use std::fmt;
use std::future::Future;
use std::pin::Pin;

use codex_hepta_infer_core::control_contracts::ProtectedOutput;
use codex_hepta_infer_core::control_contracts::VerifiedExecutionPlan;
#[cfg(test)]
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeDispatchRejection;
use codex_hepta_infer_core::durable_control::native::NativeOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativePreEffectAbortToken;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeRunOutput;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::NativeTerminalOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativeTerminalStateWinner;

#[derive(Debug)]
pub enum NativeControlPortError {
    Actor(crate::control_actor::NativeControlActorError),
    Durable(Error),
    Backend(String),
}

impl fmt::Display for NativeControlPortError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Actor(error) => write!(formatter, "{error}"),
            Self::Durable(error) => write!(formatter, "{error}"),
            Self::Backend(error) => write!(formatter, "native control backend failed: {error}"),
        }
    }
}

impl StdError for NativeControlPortError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Actor(error) => Some(error),
            Self::Durable(error) => Some(error),
            Self::Backend(_) => None,
        }
    }
}

impl From<Error> for NativeControlPortError {
    fn from(error: Error) -> Self {
        Self::Durable(error)
    }
}

pub type NativeControlPortResult<T> = Result<T, NativeControlPortError>;

/// Object-safe command future with the port borrow and Send guarantee explicit.
pub type NativeControlPortFuture<'a, T> =
    Pin<Box<dyn Future<Output = NativeControlPortResult<T>> + Send + 'a>>;

mod sealed {
    pub trait Sealed {}
    impl Sealed for crate::control_actor::NativeJournalWriterHandle {}
    #[cfg(test)]
    impl Sealed for codex_hepta_infer_core::durable_control::DurableInferenceControl {}
}

/// Durable transition port. Each method completes one bounded journal command.
/// Provider and network awaits occur outside the unique writer actor.
pub trait NativeControlPort: Send + Sync + sealed::Sealed {
    fn reconcile_native_terminal_state_winner<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        winner: NativeTerminalStateWinner,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn bind_native_terminal_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeTerminalOwnerBinding,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn record_native_terminal_publication_failure<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        error_digest: &'a str,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn acknowledge_native_terminal_publication<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        owner_revision: u64,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn bind_native_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeOwnerBinding,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn stop_native_with_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeOwnerBinding,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn acknowledge_native_owner_abort<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeOwnerBinding,
        reason: String,
        owner_revision: u64,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn reserve_native<'a>(
        &'a mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn bind_native_execution<'a>(
        &'a mut self,
        request_id: &'a str,
        plan: &'a VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn dispatch_native_with_pre_effect_abort<'a>(
        &'a mut self,
        request_id: &'a str,
        dispatch: NativeDispatch,
    ) -> NativeControlPortFuture<'a, (NativeRunRecord, NativePreEffectAbortToken)>;

    fn dispatch_native_authorized_with_pre_effect_abort<'a>(
        &'a mut self,
        request_id: &'a str,
        dispatch: NativeDispatch,
        plan: &'a VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> NativeControlPortFuture<'a, (NativeRunRecord, NativePreEffectAbortToken)>;

    fn abort_native_before_effect<'a>(
        &'a mut self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn native_started<'a>(
        &'a mut self,
        request_id: &'a str,
        turn_id: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn reject_native_before_start<'a>(
        &'a mut self,
        request_id: &'a str,
        rejection: NativeDispatchRejection,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn cancel_native<'a>(
        &'a mut self,
        request_id: &'a str,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn stop_native_before_dispatch<'a>(
        &'a mut self,
        request_id: &'a str,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn settle_native<'a>(
        &'a mut self,
        request_id: &'a str,
        output: NativeRunOutput,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    fn settle_native_authorized<'a>(
        &'a mut self,
        request_id: &'a str,
        plan: &'a VerifiedExecutionPlan,
        now_unix_ms: u64,
        output: NativeRunOutput,
        protected_output: Option<ProtectedOutput>,
    ) -> NativeControlPortFuture<'a, NativeRunRecord>;

    /// Returns an owned snapshot so callers never borrow writer state across an
    /// await or provider boundary.
    fn native_record<'a>(
        &'a self,
        request_id: &'a str,
    ) -> NativeControlPortFuture<'a, Option<NativeRunRecord>>;
}

#[cfg(test)]
impl NativeControlPort for DurableInferenceControl {
    fn reconcile_native_terminal_state_winner<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        winner: NativeTerminalStateWinner,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::reconcile_native_terminal_state_winner(
                self,
                request_id,
                publication_digest,
                winner,
            )
            .map_err(Into::into)
        })
    }

    fn bind_native_terminal_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeTerminalOwnerBinding,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::bind_native_terminal_owner(self, request_id, binding)
                .map_err(Into::into)
        })
    }

    fn record_native_terminal_publication_failure<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        error_digest: &'a str,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::record_native_terminal_publication_failure(
                self,
                request_id,
                publication_digest,
                error_digest,
            )
            .map_err(Into::into)
        })
    }

    fn acknowledge_native_terminal_publication<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        owner_revision: u64,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::acknowledge_native_terminal_publication(
                self,
                request_id,
                publication_digest,
                owner_revision,
            )
            .map_err(Into::into)
        })
    }

    fn bind_native_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeOwnerBinding,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::bind_native_owner(self, request_id, binding)
                .map_err(Into::into)
        })
    }

    fn stop_native_with_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeOwnerBinding,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::stop_native_with_owner(self, request_id, binding, reason)
                .map_err(Into::into)
        })
    }

    fn acknowledge_native_owner_abort<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeOwnerBinding,
        reason: String,
        owner_revision: u64,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::acknowledge_native_owner_abort(
                self,
                request_id,
                binding,
                reason,
                owner_revision,
            )
            .map_err(Into::into)
        })
    }

    fn reserve_native<'a>(
        &'a mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::reserve_native(self, request, maximum_in_flight)
                .map_err(Into::into)
        })
    }

    fn bind_native_execution<'a>(
        &'a mut self,
        request_id: &'a str,
        plan: &'a VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::bind_native_execution(self, request_id, plan, now_unix_ms)
                .map_err(Into::into)
        })
    }

    fn dispatch_native_with_pre_effect_abort<'a>(
        &'a mut self,
        request_id: &'a str,
        dispatch: NativeDispatch,
    ) -> NativeControlPortFuture<'a, (NativeRunRecord, NativePreEffectAbortToken)> {
        Box::pin(async move {
            DurableInferenceControl::dispatch_native_with_pre_effect_abort(
                self, request_id, dispatch,
            )
            .map_err(Into::into)
        })
    }

    fn dispatch_native_authorized_with_pre_effect_abort<'a>(
        &'a mut self,
        request_id: &'a str,
        dispatch: NativeDispatch,
        plan: &'a VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> NativeControlPortFuture<'a, (NativeRunRecord, NativePreEffectAbortToken)> {
        Box::pin(async move {
            DurableInferenceControl::dispatch_native_authorized_with_pre_effect_abort(
                self,
                request_id,
                dispatch,
                plan,
                now_unix_ms,
            )
            .map_err(Into::into)
        })
    }

    fn abort_native_before_effect<'a>(
        &'a mut self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::abort_native_before_effect(self, token, reason)
                .map_err(Into::into)
        })
    }

    fn native_started<'a>(
        &'a mut self,
        request_id: &'a str,
        turn_id: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::native_started(self, request_id, turn_id).map_err(Into::into)
        })
    }

    fn reject_native_before_start<'a>(
        &'a mut self,
        request_id: &'a str,
        rejection: NativeDispatchRejection,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::reject_native_before_start(self, request_id, rejection)
                .map_err(Into::into)
        })
    }

    fn cancel_native<'a>(
        &'a mut self,
        request_id: &'a str,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::cancel_native(self, request_id).map_err(Into::into)
        })
    }

    fn stop_native_before_dispatch<'a>(
        &'a mut self,
        request_id: &'a str,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::stop_native_before_dispatch(self, request_id, reason)
                .map_err(Into::into)
        })
    }

    fn settle_native<'a>(
        &'a mut self,
        request_id: &'a str,
        output: NativeRunOutput,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::settle_native(self, request_id, output).map_err(Into::into)
        })
    }

    fn settle_native_authorized<'a>(
        &'a mut self,
        request_id: &'a str,
        plan: &'a VerifiedExecutionPlan,
        now_unix_ms: u64,
        output: NativeRunOutput,
        protected_output: Option<ProtectedOutput>,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            DurableInferenceControl::settle_native_authorized(
                self,
                request_id,
                plan,
                now_unix_ms,
                output,
                protected_output,
            )
            .map_err(Into::into)
        })
    }

    fn native_record<'a>(
        &'a self,
        request_id: &'a str,
    ) -> NativeControlPortFuture<'a, Option<NativeRunRecord>> {
        Box::pin(
            async move { Ok(DurableInferenceControl::native_record(self, request_id).cloned()) },
        )
    }
}
