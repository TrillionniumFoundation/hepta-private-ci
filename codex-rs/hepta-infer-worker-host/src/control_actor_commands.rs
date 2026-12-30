//! Commands applied only by the unique durable writer.

use super::*;

// Timestamps supplied to command-port methods describe submission. They never
// substitute for the owner clock at the serialized application boundary.
#[derive(Default)]
pub(super) struct WriterClock {
    #[cfg(test)]
    pub(super) test_now: Option<Arc<std::sync::atomic::AtomicU64>>,
}

impl WriterClock {
    fn now_unix_ms(&self) -> Result<u64, codex_hepta_infer_core::durable_control::Error> {
        #[cfg(test)]
        if let Some(now) = &self.test_now {
            return Ok(now.load(std::sync::atomic::Ordering::SeqCst));
        }
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_err(|_| codex_hepta_infer_core::durable_control::Error::InvalidTime)?
            .as_millis()
            .try_into()
            .map_err(|_| codex_hepta_infer_core::durable_control::Error::ArithmeticOverflow)
    }
}

pub(super) enum Command {
    TerminalStateWinner {
        request_id: String,
        publication_digest: String,
        winner: NativeTerminalStateWinner,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    BindTerminalOwner {
        request_id: String,
        binding: NativeTerminalOwnerBinding,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    TerminalPublicationFailed {
        request_id: String,
        publication_digest: String,
        error_digest: String,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    TerminalPublicationAcknowledged {
        request_id: String,
        publication_digest: String,
        owner_revision: u64,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },

    BindOwner {
        request_id: String,
        binding: NativeOwnerBinding,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    StopWithOwner {
        request_id: String,
        binding: NativeOwnerBinding,
        reason: String,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    AcknowledgeOwnerAbort {
        request_id: String,
        binding: NativeOwnerBinding,
        reason: String,
        owner_revision: u64,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    // Fault injection pauses the real writer, never substitutes a second executor.
    #[cfg(test)]
    TestPause {
        entered: std::sync::mpsc::SyncSender<()>,
        release: std::sync::mpsc::Receiver<()>,
    },
    Reserve {
        request: NativeRequest,
        maximum_in_flight: usize,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    BindExecution {
        request_id: String,
        plan: Arc<VerifiedExecutionPlan>,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    PrepareDispatch {
        request_id: String,
        dispatch: NativeDispatch,
        reply: oneshot::Sender<ActorResult<(NativeRunRecord, NativePreEffectAbortToken)>>,
    },
    PrepareAuthorizedDispatch {
        request_id: String,
        dispatch: NativeDispatch,
        plan: Arc<VerifiedExecutionPlan>,
        reply: oneshot::Sender<ActorResult<(NativeRunRecord, NativePreEffectAbortToken)>>,
    },
    AbortBeforeEffect {
        token: NativePreEffectAbortToken,
        reason: String,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    Started {
        request_id: String,
        turn_id: String,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    Cancel {
        request_id: String,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    StopBeforeDispatch {
        request_id: String,
        reason: String,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    RejectBeforeStart {
        request_id: String,
        rejection: NativeDispatchRejection,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    SettleLegacy {
        request_id: String,
        output: NativeRunOutput,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    SettleAuthorized {
        request_id: String,
        plan: Arc<VerifiedExecutionPlan>,
        output: NativeRunOutput,
        protected_output: Option<ProtectedOutput>,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    ReconcileRecovery {
        request_id: String,
        plan: Arc<RecoveryExecutionPlan>,
        verified: Arc<VerifiedRecoveryReconciliationReceipt>,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    RetireRecovery {
        request_id: String,
        plan: Arc<RecoveryExecutionPlan>,
        verified: Arc<VerifiedRecoveryRetirement>,
        reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    },
    Record {
        request_id: String,
        reply: oneshot::Sender<Option<NativeRunRecord>>,
    },
    Metrics {
        now_unix_ms: u64,
        reply: oneshot::Sender<NativeControlMetrics>,
    },
    Compact {
        reply: oneshot::Sender<ActorResult<NativeMaintenanceReceipt>>,
    },
    Shutdown {
        reply: oneshot::Sender<()>,
    },
}

pub(super) struct AppliedCommand {
    pub(super) shutdown: bool,
    pub(super) successful_reply_lost: bool,
}

impl Command {
    pub(super) fn is_terminal_transition(&self) -> bool {
        match self {
            Self::BindTerminalOwner { binding, .. } => binding.effect_entered,
            Self::TerminalStateWinner { .. }
            | Self::TerminalPublicationFailed { .. }
            | Self::TerminalPublicationAcknowledged { .. } => true,
            #[cfg(test)]
            Self::TestPause { .. } => false,
            Self::StopWithOwner { .. }
            | Self::AcknowledgeOwnerAbort { .. }
            | Self::AbortBeforeEffect { .. }
            | Self::Started { .. }
            | Self::Cancel { .. }
            | Self::StopBeforeDispatch { .. }
            | Self::RejectBeforeStart { .. }
            | Self::SettleLegacy { .. }
            | Self::SettleAuthorized { .. }
            | Self::ReconcileRecovery { .. }
            | Self::RetireRecovery { .. } => true,
            Self::BindOwner { .. }
            | Self::Reserve { .. }
            | Self::BindExecution { .. }
            | Self::PrepareDispatch { .. }
            | Self::PrepareAuthorizedDispatch { .. }
            | Self::Record { .. }
            | Self::Metrics { .. }
            | Self::Compact { .. }
            | Self::Shutdown { .. } => false,
        }
    }

    pub(super) fn apply(
        self,
        control: &mut DurableInferenceControl,
        publisher: &watch::Sender<Option<Arc<NativePublishedMetrics>>>,
        record_observations: &NativeRecordObservationCache,
        clock: &WriterClock,
    ) -> AppliedCommand {
        let successful_reply_lost = match self {
            Self::TerminalStateWinner {
                request_id,
                publication_digest,
                winner,
                reply,
            } => send_record_result(
                reply,
                control.reconcile_native_terminal_state_winner(
                    &request_id,
                    &publication_digest,
                    winner,
                ),
                record_observations,
            ),
            Self::BindTerminalOwner {
                request_id,
                binding,
                reply,
            } => send_record_result(
                reply,
                control.bind_native_terminal_owner(&request_id, binding),
                record_observations,
            ),
            Self::TerminalPublicationFailed {
                request_id,
                publication_digest,
                error_digest,
                reply,
            } => send_record_result(
                reply,
                control.record_native_terminal_publication_failure(
                    &request_id,
                    &publication_digest,
                    &error_digest,
                ),
                record_observations,
            ),
            Self::TerminalPublicationAcknowledged {
                request_id,
                publication_digest,
                owner_revision,
                reply,
            } => send_record_result(
                reply,
                control.acknowledge_native_terminal_publication(
                    &request_id,
                    &publication_digest,
                    owner_revision,
                ),
                record_observations,
            ),

            Self::BindOwner {
                request_id,
                binding,
                reply,
            } => send_record_result(
                reply,
                control.bind_native_owner(&request_id, binding),
                record_observations,
            ),
            Self::StopWithOwner {
                request_id,
                binding,
                reason,
                reply,
            } => send_record_result(
                reply,
                control.stop_native_with_owner(&request_id, binding, reason),
                record_observations,
            ),
            Self::AcknowledgeOwnerAbort {
                request_id,
                binding,
                reason,
                owner_revision,
                reply,
            } => send_record_result(
                reply,
                control.acknowledge_native_owner_abort(
                    &request_id,
                    binding,
                    reason,
                    owner_revision,
                ),
                record_observations,
            ),
            #[cfg(test)]
            Self::TestPause { entered, release } => {
                let _ = entered.send(());
                let _ = release.recv();
                false
            }
            Self::Reserve {
                request,
                maximum_in_flight,
                reply,
            } => send_record_result(
                reply,
                control.reserve_native(request, maximum_in_flight),
                record_observations,
            ),
            Self::BindExecution {
                request_id,
                plan,
                reply,
            } => send_record_result(
                reply,
                clock
                    .now_unix_ms()
                    .and_then(|now| control.bind_native_execution(&request_id, &plan, now)),
                record_observations,
            ),
            Self::PrepareDispatch {
                request_id,
                dispatch,
                reply,
            } => {
                if !cfg!(test)
                    && control
                        .native_record(&request_id)
                        .and_then(|record| record.execution_binding.as_ref())
                        .is_none()
                {
                    let _ = reply.send(Err(NativeControlActorError::LegacyDisabled));
                    false
                } else {
                    send_prepared_result(
                        reply,
                        control.dispatch_native_with_pre_effect_abort(&request_id, dispatch),
                        record_observations,
                    )
                }
            }
            Self::PrepareAuthorizedDispatch {
                request_id,
                dispatch,
                plan,
                reply,
            } => send_prepared_result(
                reply,
                clock.now_unix_ms().and_then(|now| {
                    control.dispatch_native_authorized_with_pre_effect_abort(
                        &request_id,
                        dispatch,
                        &plan,
                        now,
                    )
                }),
                record_observations,
            ),
            Self::AbortBeforeEffect {
                token,
                reason,
                reply,
            } => send_record_result(
                reply,
                control.abort_native_before_effect(token, reason),
                record_observations,
            ),
            Self::Started {
                request_id,
                turn_id,
                reply,
            } => send_record_result(
                reply,
                control.native_started(&request_id, turn_id),
                record_observations,
            ),
            Self::Cancel { request_id, reply } => send_record_result(
                reply,
                control.cancel_native(&request_id),
                record_observations,
            ),
            Self::StopBeforeDispatch {
                request_id,
                reason,
                reply,
            } => send_record_result(
                reply,
                control.stop_native_before_dispatch(&request_id, reason),
                record_observations,
            ),
            Self::RejectBeforeStart {
                request_id,
                rejection,
                reply,
            } => send_record_result(
                reply,
                control.reject_native_before_start(&request_id, rejection),
                record_observations,
            ),
            Self::SettleLegacy {
                request_id,
                output,
                reply,
            } => send_record_result(
                reply,
                control.settle_native(&request_id, output),
                record_observations,
            ),
            Self::SettleAuthorized {
                request_id,
                plan,
                mut output,
                mut protected_output,
                reply,
            } => send_record_result(
                reply,
                clock.now_unix_ms().and_then(|now| {
                    if plan.output_policy().delete_after_unix_ms <= now {
                        // The queued effect already happened. Expiry removes
                        // data authority, not terminal/owner/cancel evidence.
                        output.output.clear();
                        protected_output = None;
                    }
                    control.settle_native_authorized(
                        &request_id,
                        &plan,
                        now,
                        output,
                        protected_output,
                    )
                }),
                record_observations,
            ),
            Self::ReconcileRecovery {
                request_id,
                plan,
                verified,
                reply,
            } => send_record_result(
                reply,
                clock.now_unix_ms().and_then(|now| {
                    control.reconcile_native_recovery(&request_id, &plan, now, &verified)
                }),
                record_observations,
            ),
            Self::RetireRecovery {
                request_id,
                plan,
                verified,
                reply,
            } => send_record_result(
                reply,
                clock.now_unix_ms().and_then(|now| {
                    control.retire_native_indeterminate_recovery(&request_id, &plan, now, &verified)
                }),
                record_observations,
            ),
            Self::Record { request_id, reply } => {
                let record = control.native_record(&request_id).cloned();
                if let Some(record) = record.as_ref() {
                    record_observations.publish(record.clone());
                }
                let _ = reply.send(record);
                false
            }
            Self::Metrics { now_unix_ms, reply } => {
                let metrics = control.native_metrics(now_unix_ms);
                // The observation is published only after the serialized read.
                // A missing subscriber does not undo the durable state.
                publisher.send_replace(Some(NativePublishedMetrics::new(
                    metrics.clone(),
                    now_unix_ms,
                )));
                let _ = reply.send(metrics);
                false
            }
            Self::Compact { reply } => send_plain_result(reply, control.compact_native_journal()),
            Self::Shutdown { reply } => {
                let _ = reply.send(());
                return AppliedCommand {
                    shutdown: true,
                    successful_reply_lost: false,
                };
            }
        };
        AppliedCommand {
            shutdown: false,
            successful_reply_lost,
        }
    }
}

fn send_record_result(
    reply: oneshot::Sender<ActorResult<NativeRunRecord>>,
    result: Result<NativeRunRecord, codex_hepta_infer_core::durable_control::Error>,
    observations: &NativeRecordObservationCache,
) -> bool {
    let succeeded = result.is_ok();
    if let Ok(record) = result.as_ref() {
        observations.publish(record.clone());
    }
    reply
        .send(result.map_err(|error| NativeControlActorError::Control(error.to_string())))
        .is_err()
        && succeeded
}

fn send_prepared_result(
    reply: oneshot::Sender<ActorResult<(NativeRunRecord, NativePreEffectAbortToken)>>,
    result: Result<
        (NativeRunRecord, NativePreEffectAbortToken),
        codex_hepta_infer_core::durable_control::Error,
    >,
    observations: &NativeRecordObservationCache,
) -> bool {
    let succeeded = result.is_ok();
    if let Ok((record, _)) = result.as_ref() {
        observations.publish(record.clone());
    }
    reply
        .send(result.map_err(|error| NativeControlActorError::Control(error.to_string())))
        .is_err()
        && succeeded
}

fn send_plain_result<T>(
    reply: oneshot::Sender<ActorResult<T>>,
    result: Result<T, codex_hepta_infer_core::durable_control::Error>,
) -> bool {
    let succeeded = result.is_ok();
    reply
        .send(result.map_err(|error| NativeControlActorError::Control(error.to_string())))
        .is_err()
        && succeeded
}
