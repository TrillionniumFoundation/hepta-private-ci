//! Explicit actor boundary for the unique durable inference-control writer.
//!
//! The journal actor is the only component which owns
//! `DurableInferenceControl`. Effect executors receive one-shot capabilities and
//! never borrow the writer across provider awaits. Recovery actors may submit
//! only evidence which was independently verified by `recovery_contracts`.

use std::error::Error as StdError;
use std::fmt;
use std::path::PathBuf;
use std::sync::Arc;
use std::thread;
use std::time::Duration;
use tokio::sync::watch;

pub use crate::actor_observation::NativePublishedMetrics;
pub use crate::actor_policy::NativeWriterLimits;
pub use crate::actor_record_observation::NativePublishedRecord;
pub use crate::actor_record_observation::NativePublishedRecordCacheMetrics;
use crate::actor_record_observation::NativeRecordObservationCache;
#[path = "control_actor_commands.rs"]
mod commands;
#[path = "control_actor_owner.rs"]
mod owner;
use commands::Command;
use commands::WriterClock;

use codex_hepta_infer_core::control_contracts::ProtectedOutput;
use codex_hepta_infer_core::control_contracts::VerifiedExecutionPlan;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeControlMetrics;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeDispatchRejection;
use codex_hepta_infer_core::durable_control::native::NativeMaintenanceReceipt;
use codex_hepta_infer_core::durable_control::native::NativeOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativePreEffectAbortToken;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeRunOutput;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::NativeTerminalOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativeTerminalStateWinner;
use codex_hepta_infer_core::recovery_contracts::RecoveryExecutionPlan;
use codex_hepta_infer_core::recovery_contracts::VerifiedRecoveryReconciliationReceipt;
use codex_hepta_infer_core::recovery_contracts::VerifiedRecoveryRetirement;
use tokio::sync::oneshot;

use crate::actor_mailbox;
pub use crate::actor_mailbox::NativeWriterQueueMetrics;
use crate::control_port::NativeControlPort;
use crate::control_port::NativeControlPortError;
use crate::control_port::NativeControlPortFuture;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum NativeControlActorError {
    Closed,
    Overloaded,
    /// Admission succeeded. The owner may have committed; never blindly replay.
    AcceptedReplyLost,
    /// Only response waiting expired. The accepted owner command is not cancelled.
    AcceptedDeadlineExceeded,
    LegacyDisabled,
    ShutdownDeadlineExceeded,
    Startup(String),
    Control(String),
    Join(String),
}

impl fmt::Display for NativeControlActorError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for NativeControlActorError {}

type ActorResult<T> = Result<T, NativeControlActorError>;

/// Owner object for the unique journal-writer thread.
pub struct NativeJournalWriterActor {
    handle: NativeJournalWriterHandle,
    join: Option<thread::JoinHandle<()>>,
    shutdown_timeout: Duration,
}

/// Cloneable command port. Cloning this port does not clone or reopen the
/// journal owner.
#[derive(Clone)]
pub struct NativeJournalWriterHandle {
    sender: actor_mailbox::Sender<Command>,
    reply_timeout: Duration,
    published: watch::Receiver<Option<Arc<NativePublishedMetrics>>>,
    record_observations: Arc<NativeRecordObservationCache>,
}

impl NativeJournalWriterActor {
    pub fn spawn(journal: PathBuf, capacity: usize) -> ActorResult<Self> {
        Self::spawn_with_queue_capacity(journal, capacity, actor_mailbox::DEFAULT_QUEUE_CAPACITY)
    }

    pub fn spawn_with_queue_capacity(
        journal: PathBuf,
        capacity: usize,
        queue_capacity: usize,
    ) -> ActorResult<Self> {
        Self::spawn_with_limits(
            journal,
            capacity,
            NativeWriterLimits {
                ordinary_queue_capacity: queue_capacity,
                ..Default::default()
            },
        )
    }

    pub fn spawn_with_limits(
        journal: PathBuf,
        capacity: usize,
        limits: NativeWriterLimits,
    ) -> ActorResult<Self> {
        Self::spawn_with_clock(journal, capacity, limits, WriterClock::default())
    }

    // No production caller can supply a clock. Tests advance only their own
    // actor's clock while the real writer is held at its existing pause gate.
    fn spawn_with_clock(
        journal: PathBuf,
        capacity: usize,
        limits: NativeWriterLimits,
        clock: WriterClock,
    ) -> ActorResult<Self> {
        if !limits.validate() {
            return Err(NativeControlActorError::Startup(
                "invalid writer limits".to_string(),
            ));
        }
        let (sender, mut receiver) = actor_mailbox::channel_with_terminal_capacity::<Command>(
            limits.ordinary_queue_capacity,
            limits.terminal_queue_capacity,
        )
        .ok_or_else(|| NativeControlActorError::Startup("invalid mailbox capacity".to_string()))?;
        let record_observations = Arc::new(
            NativeRecordObservationCache::new(limits.record_observation_capacity).ok_or_else(
                || {
                    NativeControlActorError::Startup(
                        "invalid record observation capacity".to_string(),
                    )
                },
            )?,
        );
        let (publisher, published) = watch::channel(None);
        let (startup_sender, startup_receiver) = std::sync::mpsc::sync_channel(1);
        let writer_record_observations = Arc::clone(&record_observations);
        let join = thread::Builder::new()
            .name("hepta-inference-journal-writer".to_string())
            .spawn(move || {
                let mut control = match DurableInferenceControl::open(journal, capacity) {
                    Ok(control) => {
                        let _ = startup_sender.send(Ok(()));
                        control
                    }
                    Err(error) => {
                        let _ = startup_sender.send(Err(error.to_string()));
                        return;
                    }
                };
                while let Some(command) = receiver.blocking_recv() {
                    let outcome = command.apply(
                        &mut control,
                        &publisher,
                        &writer_record_observations,
                        &clock,
                    );
                    receiver.finish_command(outcome.successful_reply_lost);
                    if outcome.shutdown {
                        break;
                    }
                }
            })
            .map_err(|error| NativeControlActorError::Startup(error.to_string()))?;
        match startup_receiver.recv() {
            Ok(Ok(())) => Ok(Self {
                handle: NativeJournalWriterHandle {
                    sender,
                    reply_timeout: limits.reply_timeout,
                    published,
                    record_observations,
                },
                join: Some(join),
                shutdown_timeout: limits.shutdown_timeout,
            }),
            Ok(Err(error)) => {
                let _ = join.join();
                Err(NativeControlActorError::Startup(error))
            }
            Err(error) => {
                let _ = join.join();
                Err(NativeControlActorError::Startup(error.to_string()))
            }
        }
    }

    pub fn handle(&self) -> NativeJournalWriterHandle {
        self.handle.clone()
    }

    pub async fn shutdown(mut self) -> ActorResult<()> {
        let deadline = tokio::time::Instant::now() + self.shutdown_timeout;
        let (reply, response) = oneshot::channel();
        self.handle
            .sender
            .seal_and_send(Command::Shutdown { reply })
            .map_err(|_| NativeControlActorError::Closed)?;
        tokio::time::timeout_at(deadline, response)
            .await
            .map_err(|_| NativeControlActorError::ShutdownDeadlineExceeded)?
            .map_err(|_| NativeControlActorError::Closed)?;
        if let Some(join) = self.join.take() {
            tokio::time::timeout_at(deadline, tokio::task::spawn_blocking(move || join.join()))
                .await
                .map_err(|_| NativeControlActorError::ShutdownDeadlineExceeded)?
                .map_err(|error| NativeControlActorError::Join(error.to_string()))?
                .map_err(|_| {
                    NativeControlActorError::Join("journal writer panicked".to_string())
                })?;
        }
        Ok(())
    }
}

impl Drop for NativeJournalWriterActor {
    fn drop(&mut self) {
        // Never leave a writable detached owner behind on an early return.
        // A blocked filesystem call is not forcibly interrupted or reported as
        // stopped: the lock stays held until the actual writer thread exits.
        let (reply, _response) = oneshot::channel();
        let _ = self
            .handle
            .sender
            .seal_and_send(Command::Shutdown { reply });
    }
}

impl NativeJournalWriterHandle {
    pub fn queue_metrics(&self) -> ActorResult<NativeWriterQueueMetrics> {
        self.sender
            .metrics()
            .map_err(|_| NativeControlActorError::Closed)
    }

    pub async fn reserve(
        &self,
        request: NativeRequest,
        maximum_in_flight: usize,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::Reserve {
            request,
            maximum_in_flight,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn bind_execution(
        &self,
        request_id: String,
        plan: Arc<VerifiedExecutionPlan>,
        _submitted_at_unix_ms: u64,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::BindExecution {
            request_id,
            plan,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn prepare_dispatch_raw(
        &self,
        request_id: String,
        dispatch: NativeDispatch,
    ) -> ActorResult<(NativeRunRecord, NativePreEffectAbortToken)> {
        if !cfg!(test) {
            return Err(NativeControlActorError::LegacyDisabled);
        }
        let (reply, response) = oneshot::channel();
        self.send(Command::PrepareDispatch {
            request_id,
            dispatch,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn prepare_authorized_dispatch_raw(
        &self,
        request_id: String,
        dispatch: NativeDispatch,
        plan: Arc<VerifiedExecutionPlan>,
        _submitted_at_unix_ms: u64,
    ) -> ActorResult<(NativeRunRecord, NativePreEffectAbortToken)> {
        let (reply, response) = oneshot::channel();
        self.send(Command::PrepareAuthorizedDispatch {
            request_id,
            dispatch,
            plan,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn prepare_dispatch(
        &self,
        request_id: String,
        dispatch: NativeDispatch,
    ) -> ActorResult<PreparedNativeEffect> {
        if !cfg!(test) {
            return Err(NativeControlActorError::LegacyDisabled);
        }
        let (reply, response) = oneshot::channel();
        self.send(Command::PrepareDispatch {
            request_id: request_id.clone(),
            dispatch,
            reply,
        })?;
        let (record, abort_token) = self.receive(response).await?;
        Ok(PreparedNativeEffect {
            writer: self.clone(),
            request_id,
            record,
            abort_token: Some(abort_token),
        })
    }

    pub async fn prepare_authorized_dispatch(
        &self,
        request_id: String,
        dispatch: NativeDispatch,
        plan: Arc<VerifiedExecutionPlan>,
        _submitted_at_unix_ms: u64,
    ) -> ActorResult<PreparedNativeEffect> {
        let (reply, response) = oneshot::channel();
        self.send(Command::PrepareAuthorizedDispatch {
            request_id: request_id.clone(),
            dispatch,
            plan,
            reply,
        })?;
        let (record, abort_token) = self.receive(response).await?;
        Ok(PreparedNativeEffect {
            writer: self.clone(),
            request_id,
            record,
            abort_token: Some(abort_token),
        })
    }

    pub async fn abort_raw(
        &self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::AbortBeforeEffect {
            token,
            reason,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn started(
        &self,
        request_id: String,
        turn_id: String,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::Started {
            request_id,
            turn_id,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn reject_before_start(
        &self,
        request_id: String,
        rejection: NativeDispatchRejection,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::RejectBeforeStart {
            request_id,
            rejection,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn cancel(&self, request_id: String) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::Cancel { request_id, reply })?;
        self.receive(response).await
    }

    pub async fn stop_before_dispatch(
        &self,
        request_id: String,
        reason: String,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::StopBeforeDispatch {
            request_id,
            reason,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn settle_legacy(
        &self,
        request_id: String,
        output: NativeRunOutput,
    ) -> ActorResult<NativeRunRecord> {
        if !cfg!(test) {
            return Err(NativeControlActorError::LegacyDisabled);
        }
        let (reply, response) = oneshot::channel();
        self.send(Command::SettleLegacy {
            request_id,
            output,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn settle_authorized(
        &self,
        request_id: String,
        plan: Arc<VerifiedExecutionPlan>,
        _submitted_at_unix_ms: u64,
        output: NativeRunOutput,
        protected_output: Option<ProtectedOutput>,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::SettleAuthorized {
            request_id,
            plan,
            output,
            protected_output,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn record(&self, request_id: String) -> ActorResult<Option<NativeRunRecord>> {
        let (reply, response) = oneshot::channel();
        self.send(Command::Record { request_id, reply })?;
        self.receive_value(response).await
    }

    pub async fn metrics(&self, now_unix_ms: u64) -> ActorResult<NativeControlMetrics> {
        let (reply, response) = oneshot::channel();
        self.send(Command::Metrics { now_unix_ms, reply })?;
        self.receive_value(response).await
    }

    pub async fn compact(&self) -> ActorResult<NativeMaintenanceReceipt> {
        let (reply, response) = oneshot::channel();
        self.send(Command::Compact { reply })?;
        self.receive(response).await
    }

    /// A potentially stale observation; no writer command or journal read.
    /// Use `metrics` to explicitly refresh; use `record` for serialized state.
    pub fn published_metrics(&self) -> Option<Arc<NativePublishedMetrics>> {
        self.published.borrow().clone()
    }

    /// A bounded, potentially stale post-commit observation. This path never
    /// enqueues a writer command and never grants authority to retry or execute.
    /// Use `record` when a serialized owner observation is required.
    pub fn published_record(&self, request_id: &str) -> Option<Arc<NativePublishedRecord>> {
        self.record_observations.get(request_id)
    }

    pub fn published_record_cache_metrics(&self) -> Option<NativePublishedRecordCacheMetrics> {
        self.record_observations.metrics()
    }

    async fn receive_value<T>(&self, response: oneshot::Receiver<T>) -> ActorResult<T> {
        receive_value(response, self.reply_timeout).await
    }

    async fn receive<T>(&self, response: oneshot::Receiver<ActorResult<T>>) -> ActorResult<T> {
        self.receive_value(response).await?
    }

    fn send(&self, command: Command) -> ActorResult<()> {
        let result = if command.is_terminal_transition() {
            self.sender.send_terminal(command)
        } else {
            self.sender.send(command)
        };
        result.map_err(|error| match error {
            actor_mailbox::SendError::Full => NativeControlActorError::Overloaded,
            actor_mailbox::SendError::Closed => NativeControlActorError::Closed,
        })
    }
}

impl NativeControlPort for NativeJournalWriterHandle {
    fn reconcile_native_terminal_state_winner<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        winner: NativeTerminalStateWinner,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.reconcile_terminal_state_winner(
                request_id.to_string(),
                publication_digest.to_string(),
                winner,
            )
            .await
            .map_err(NativeControlPortError::Actor)
        })
    }

    fn bind_native_terminal_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeTerminalOwnerBinding,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.bind_terminal_owner(request_id.to_string(), binding)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn record_native_terminal_publication_failure<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        error_digest: &'a str,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.record_terminal_publication_failure(
                request_id.to_string(),
                publication_digest.to_string(),
                error_digest.to_string(),
            )
            .await
            .map_err(NativeControlPortError::Actor)
        })
    }

    fn acknowledge_native_terminal_publication<'a>(
        &'a mut self,
        request_id: &'a str,
        publication_digest: &'a str,
        owner_revision: u64,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.acknowledge_terminal_publication(
                request_id.to_string(),
                publication_digest.to_string(),
                owner_revision,
            )
            .await
            .map_err(NativeControlPortError::Actor)
        })
    }

    fn bind_native_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeOwnerBinding,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.bind_owner(request_id.to_string(), binding)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn stop_native_with_owner<'a>(
        &'a mut self,
        request_id: &'a str,
        binding: NativeOwnerBinding,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.stop_with_owner(request_id.to_string(), binding, reason)
                .await
                .map_err(NativeControlPortError::Actor)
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
            self.acknowledge_owner_abort(request_id.to_string(), binding, reason, owner_revision)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn reserve_native<'a>(
        &'a mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.reserve(request, maximum_in_flight)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn bind_native_execution<'a>(
        &'a mut self,
        request_id: &'a str,
        plan: &'a VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.bind_execution(request_id.to_string(), Arc::new(plan.clone()), now_unix_ms)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn dispatch_native_with_pre_effect_abort<'a>(
        &'a mut self,
        request_id: &'a str,
        dispatch: NativeDispatch,
    ) -> NativeControlPortFuture<'a, (NativeRunRecord, NativePreEffectAbortToken)> {
        Box::pin(async move {
            // The App Server compatibility spelling is bound-only in production.
            // The actor validates its durable plan binding and real wall clock at
            // application time; an unbound caller cannot use this as a raw port.
            let (reply, response) = oneshot::channel();
            self.send(Command::PrepareDispatch {
                request_id: request_id.to_string(),
                dispatch,
                reply,
            })
            .map_err(NativeControlPortError::Actor)?;
            self.receive(response)
                .await
                .map_err(NativeControlPortError::Actor)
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
            self.prepare_authorized_dispatch_raw(
                request_id.to_string(),
                dispatch,
                Arc::new(plan.clone()),
                now_unix_ms,
            )
            .await
            .map_err(NativeControlPortError::Actor)
        })
    }

    fn abort_native_before_effect<'a>(
        &'a mut self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.abort_raw(token, reason)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn native_started<'a>(
        &'a mut self,
        request_id: &'a str,
        turn_id: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.started(request_id.to_string(), turn_id)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn reject_native_before_start<'a>(
        &'a mut self,
        request_id: &'a str,
        rejection: NativeDispatchRejection,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.reject_before_start(request_id.to_string(), rejection)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn cancel_native<'a>(
        &'a mut self,
        request_id: &'a str,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.cancel(request_id.to_string())
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn stop_native_before_dispatch<'a>(
        &'a mut self,
        request_id: &'a str,
        reason: String,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.stop_before_dispatch(request_id.to_string(), reason)
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }

    fn settle_native<'a>(
        &'a mut self,
        request_id: &'a str,
        output: NativeRunOutput,
    ) -> NativeControlPortFuture<'a, NativeRunRecord> {
        Box::pin(async move {
            self.settle_legacy(request_id.to_string(), output)
                .await
                .map_err(NativeControlPortError::Actor)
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
            self.settle_authorized(
                request_id.to_string(),
                Arc::new(plan.clone()),
                now_unix_ms,
                output,
                protected_output,
            )
            .await
            .map_err(NativeControlPortError::Actor)
        })
    }

    fn native_record<'a>(
        &'a self,
        request_id: &'a str,
    ) -> NativeControlPortFuture<'a, Option<NativeRunRecord>> {
        Box::pin(async move {
            self.record(request_id.to_string())
                .await
                .map_err(NativeControlPortError::Actor)
        })
    }
}

/// Capability returned after the write-ahead dispatch is durable but before the
/// provider effect is sent. It can either be aborted with proof or consumed by
/// crossing the effect boundary; it cannot be cloned.
pub struct PreparedNativeEffect {
    writer: NativeJournalWriterHandle,
    request_id: String,
    record: NativeRunRecord,
    abort_token: Option<NativePreEffectAbortToken>,
}

impl PreparedNativeEffect {
    pub fn record(&self) -> &NativeRunRecord {
        &self.record
    }

    pub async fn abort_before_effect(mut self, reason: String) -> ActorResult<NativeRunRecord> {
        let token = self
            .abort_token
            .take()
            .ok_or(NativeControlActorError::Closed)?;
        let (reply, response) = oneshot::channel();
        self.writer.send(Command::AbortBeforeEffect {
            token,
            reason,
            reply,
        })?;
        self.writer.receive(response).await
    }

    /// Consume the local no-effect proof immediately before sending the
    /// provider request. Any subsequent uncertainty must reconcile; it may not
    /// be converted back into a safe abort.
    pub fn cross_effect_boundary(mut self) -> DispatchedNativeEffect {
        let _ = self.abort_token.take();
        DispatchedNativeEffect {
            writer: self.writer,
            request_id: self.request_id,
        }
    }
}

/// Effect executor capability after the external-effect boundary was crossed.
#[derive(Clone)]
pub struct DispatchedNativeEffect {
    writer: NativeJournalWriterHandle,
    request_id: String,
}

impl DispatchedNativeEffect {
    pub fn request_id(&self) -> &str {
        &self.request_id
    }

    pub async fn started(&self, turn_id: String) -> ActorResult<NativeRunRecord> {
        self.writer.started(self.request_id.clone(), turn_id).await
    }

    pub async fn cancel(&self) -> ActorResult<NativeRunRecord> {
        self.writer.cancel(self.request_id.clone()).await
    }

    pub async fn settle_authorized(
        &self,
        plan: Arc<VerifiedExecutionPlan>,
        now_unix_ms: u64,
        output: NativeRunOutput,
        protected_output: Option<ProtectedOutput>,
    ) -> ActorResult<NativeRunRecord> {
        self.writer
            .settle_authorized(
                self.request_id.clone(),
                plan,
                now_unix_ms,
                output,
                protected_output,
            )
            .await
    }
}

/// Separate recovery actor. It has no effect-execution API and can submit only
/// already verified recovery capabilities to the unique writer.
#[derive(Clone)]
pub struct NativeReconcilerActor {
    writer: NativeJournalWriterHandle,
}

impl NativeReconcilerActor {
    pub fn new(writer: NativeJournalWriterHandle) -> Self {
        Self { writer }
    }

    pub async fn reconcile(
        &self,
        request_id: String,
        plan: Arc<RecoveryExecutionPlan>,
        verified: Arc<VerifiedRecoveryReconciliationReceipt>,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.writer.send(Command::ReconcileRecovery {
            request_id,
            plan,
            verified,
            reply,
        })?;
        self.writer.receive(response).await
    }

    pub async fn retire(
        &self,
        request_id: String,
        plan: Arc<RecoveryExecutionPlan>,
        verified: Arc<VerifiedRecoveryRetirement>,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.writer.send(Command::RetireRecovery {
            request_id,
            plan,
            verified,
            reply,
        })?;
        self.writer.receive(response).await
    }
}

async fn receive_value<T>(response: oneshot::Receiver<T>, timeout: Duration) -> ActorResult<T> {
    tokio::time::timeout(timeout, response)
        .await
        .map_err(|_| NativeControlActorError::AcceptedDeadlineExceeded)?
        .map_err(|_| NativeControlActorError::AcceptedReplyLost)
}

#[cfg(test)]
#[path = "control_actor_compat_tests.rs"]
mod compatibility_tests;

#[cfg(test)]
#[path = "control_actor_boundary_tests.rs"]
mod boundary_tests;
