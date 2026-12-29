//! Durable optional capture and read-only cold reconciliation.
//!
//! A journal request is synced before Observer submission; complete returned
//! signature bytes are synced before the original owner receives Commit.
//! Recovery never repeats the teacher, re-signs, or retries a learning append.

use std::time::Duration;

use codex_hepta_agentd::NativeTerminalDecisionV1;
use codex_hepta_agentd::PreparedNativeTerminalCaptureV1;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1;
use codex_hepta_agentd::SignedNativeTerminalOutcomeV1;
use codex_hepta_agentd::native_terminal_capture_payload_v1;
use codex_hepta_agentd::native_terminal_outcome_relation_payload_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRecordV1;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRequestV1;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_core::durable_control::capture::native_capture_request_v1;
use codex_hepta_types::Digest32;
use tokio::time::Instant;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeIntelligenceLearningRunV1;
use super::NativeRunOutput;
use super::Result;
use super::observer_transport::UnixNativeTerminalObserverV1;
use super::observer_wire::NATIVE_OBSERVER_SCHEMA_V1;
use super::observer_wire::NativeObserverPayloadV1;
use super::observer_wire::NativeObserverResponseStateV1;
use super::observer_wire::NativeObserverResponseV1;

/// Existing trusted runtime/source/Decision plus a concrete protected Observer
/// endpoint. No configuration field supplies a private key or new trust root.
pub struct NativeDurableTerminalLearningV1 {
    runtime: SharedTerminalRuntimeHandleV1,
    policy_id: Sha256Digest,
    decision: NativeTerminalDecisionV1,
    observer: UnixNativeTerminalObserverV1,
    timeout: Duration,
}

impl NativeDurableTerminalLearningV1 {
    pub fn new(
        runtime: SharedTerminalRuntimeHandleV1,
        policy_id: Sha256Digest,
        decision: NativeTerminalDecisionV1,
        observer: UnixNativeTerminalObserverV1,
        timeout: Duration,
    ) -> Result<Self> {
        if timeout.is_zero() || timeout > Duration::from_secs(30) {
            return Err("durable capture timeout must be positive and at most 30 seconds".into());
        }
        Ok(Self {
            runtime,
            policy_id,
            decision,
            observer,
            timeout,
        })
    }

    /// Cold-safe entry point requiring neither a driver nor a preparation token.
    /// It queries only the journaled attempt and exact historical signed append.
    /// NoReceiptObserved is not proof that an in-flight append will not commit.
    pub async fn reconcile_capture(
        &self,
        control: &mut DurableInferenceControl,
        request_id: &str,
        cancellation: &CancellationToken,
    ) -> NativeDurableCaptureV1 {
        let record = match control.native_capture_record(request_id) {
            Ok(Some(record)) => record.clone(),
            Ok(None) => return no_attempt("no durable capture attempt exists"),
            Err(error) => return journal_unavailable(None, error.to_string()),
        };
        let attempt_id = record.request.attempt_id.clone();
        match self
            .reconcile(control, record, Instant::now() + self.timeout, cancellation)
            .await
        {
            Ok(value) => value,
            Err(error) => match control.native_capture_record(request_id) {
                Ok(Some(record)) if record.response.is_some() => stored(record, &error.to_string()),
                Ok(Some(record)) => pending(record, &error.to_string()),
                Ok(None) => journal_unavailable(Some(attempt_id), error.to_string()),
                Err(journal) => {
                    journal_unavailable(Some(attempt_id), format!("{error}; journal: {journal}"))
                }
            },
        }
    }

    async fn reconcile(
        &self,
        control: &mut DurableInferenceControl,
        mut record: NativeCaptureRecordV1,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<NativeDurableCaptureV1> {
        validate_request(&record.request, &self.observer)?;
        if record.response.is_none() {
            let response = self
                .observer
                .query(&record.request, deadline, cancellation)
                .await?;
            match response.decoded.result {
                NativeObserverResponseStateV1::Pending => {
                    return Ok(pending(&record, "Observer has no final signed response"));
                }
                NativeObserverResponseStateV1::Refused { reason } => {
                    return Ok(pending(&record, &format!("Observer refused: {reason}")));
                }
                NativeObserverResponseStateV1::Signed { .. } => {
                    record = match control.record_native_capture_response(
                        &record.request.native_request_id,
                        &record.request.attempt_id,
                        &record.request.request_digest,
                        response.exact_json,
                    ) {
                        Ok(record) => record,
                        Err(error) => {
                            return Ok(journal_unavailable(
                                Some(record.request.attempt_id.clone()),
                                error.to_string(),
                            ));
                        }
                    };
                }
            }
        }
        let signed = signed_response(&record, &self.observer)?;
        let history = self
            .runtime
            .call(SharedTerminalRuntimeRequestV1::HistoricalOutcome {
                predecessor: record.request.expected_predecessor.parse()?,
                outcome: Box::new(signed.outcome),
                evidence: Box::new(signed.outcome_evidence),
            });
        let reply = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Ok(stored(&record, "historical receipt query cancelled")),
            result = timeout_at(deadline, history) => result.map_err(|_| "historical receipt query timed out")?,
        };
        let expected_ledger: Digest32 = record.request.ledger_binding_digest.parse()?;
        match reply {
            Ok(SharedTerminalRuntimeReplyV1::HistoricalAppend(Some(receipt))) => {
                if receipt.ledger_binding_digest != expected_ledger {
                    return Err("historical receipt came from another ledger owner".into());
                }
                Ok(NativeDurableCaptureV1::HistoricalOutcomeReceipt {
                    attempt_id: record.request.attempt_id,
                    recovery: Box::new(SharedTerminalRuntimeRecoveryV1::HistoricalAppend(*receipt)),
                })
            }
            Ok(SharedTerminalRuntimeReplyV1::HistoricalAppend(None)) => {
                Ok(NativeDurableCaptureV1::NoReceiptObserved {
                    attempt_id: record.request.attempt_id,
                })
            }
            Ok(_) => Err("unexpected historical receipt reply".into()),
            Err(error) => {
                if let Some(SharedTerminalRuntimeRecoveryV1::HistoricalAppend(receipt)) =
                    error.recovery()
                {
                    if receipt.ledger_binding_digest != expected_ledger {
                        return Err(
                            "recovered historical receipt came from another ledger owner".into(),
                        );
                    }
                    Ok(NativeDurableCaptureV1::HistoricalOutcomeReceipt {
                        attempt_id: record.request.attempt_id,
                        recovery: Box::new(SharedTerminalRuntimeRecoveryV1::HistoricalAppend(
                            receipt,
                        )),
                    })
                } else {
                    Ok(stored(&record, &error.to_string()))
                }
            }
        }
    }
}

pub struct NativeDurableLearningRunOutputV1 {
    pub output: NativeRunOutput,
    pub capture: NativeDurableCaptureV1,
}

/// These statuses never upgrade the physical model result or grant current use.
pub enum NativeDurableCaptureV1 {
    NoAttempt {
        reason: String,
    },
    ConfigurationMissing,
    /// Journal persistence or availability is uncertain. Explicit reopen is
    /// required; this status never asserts that an attempt was absent.
    JournalUnavailable {
        attempt_id: Option<String>,
        reason: String,
    },
    Pending {
        attempt_id: String,
        reason: String,
    },
    SignedIntentStored {
        attempt_id: String,
        reason: String,
    },
    KnownCommit {
        attempt_id: String,
        recovery: Box<SharedTerminalRuntimeRecoveryV1>,
    },
    /// Exact historical Outcome and witness only. The Outcome signature binds
    /// its full capture support, but the ledger did not store or authenticate
    /// this response's separate relation evidence or the capture admission.
    HistoricalOutcomeReceipt {
        attempt_id: String,
        recovery: Box<SharedTerminalRuntimeRecoveryV1>,
    },
    /// Read-only query found no exact receipt at that instant. No retry follows.
    NoReceiptObserved {
        attempt_id: String,
    },
}

/// This process's *live* observation. Neither an attestation nor a retry permit.
/// Historical lookup, lost replies and local failures cannot upgrade this state.
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub enum NativeAppendStageV1 {
    NoFreshAppendReply,
    LiveObserverPending,
    LiveObserverRefused,
    AcknowledgedAfterChecks,
    AcknowledgedPostcheckFailed,
    CommittedWitnessUnconfirmed,
    OtherRecoveredAcknowledgement,
}

/// An in-process join key, available only after an ordinary Append reply.
/// Never serialize this as a proof. A Terminal watermark can describe a
/// negative result and does not establish task correctness or current use.
pub struct NativeObserverAttributionV1 {
    pub attempt_id: String,
    pub run_id: codex_hepta_types::StableId,
    pub decision_record_id: codex_hepta_types::StableId,
    pub decision_event_digest: Digest32,
    pub output_digest: Digest32,
    pub ledger_binding_digest: Digest32,
    pub outcome_record_id: codex_hepta_types::StableId,
    pub outcome_id: codex_hepta_types::StableId,
    pub correction_predecessor: Option<codex_hepta_types::StableId>,
    pub outcome_support_digest: Digest32,
    pub outcome_payload_digest: Digest32,
    pub relation_payload_digest: Digest32,
    pub observer_principal: codex_hepta_types::StableId,
    pub unit_profile_digest: Digest32,
    pub terminality: codex_hepta_agentd::NativeObserverTerminalityV1,
}

pub struct NativeAppendTraceV1 {
    disposition: Option<codex_hepta_agentd::NativeAppendDispositionV1>,
    stage: NativeAppendStageV1,
    observation: Option<Box<NativeObserverAttributionV1>>,
}

impl NativeAppendTraceV1 {
    pub(super) fn unavailable() -> Self {
        Self { stage: NativeAppendStageV1::NoFreshAppendReply, disposition: None, observation: None }
    }

    pub fn stage(&self) -> NativeAppendStageV1 {
        self.stage
    }

    /// A live reply may acknowledge an idempotent replay. None means
    /// unknown for this execution, including cold historical reconciliation.
    pub fn disposition(&self) -> Option<codex_hepta_agentd::NativeAppendDispositionV1> {
        self.disposition
    }

    /// Only a newly appended record with completed postchecks. A correction
    /// can be a new record for an existing episode. Never count it twice.
    pub fn observation(&self) -> Option<&NativeObserverAttributionV1> {
        self.observation.as_deref()
    }
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
enum CommitPath {
    Normal,
    PostcheckFailed,
    Recovered,
}

fn append_stage(path: CommitPath, witnessed: bool) -> NativeAppendStageV1 {
    use NativeAppendStageV1 as Stage;
    if !witnessed {
        return Stage::CommittedWitnessUnconfirmed;
    }
    match path {
        CommitPath::Normal => Stage::AcknowledgedAfterChecks,
        CommitPath::PostcheckFailed => Stage::AcknowledgedPostcheckFailed,
        CommitPath::Recovered => Stage::OtherRecoveredAcknowledgement,
    }
}

fn fresh_observation<T>(
    stage: NativeAppendStageV1,
    disposition: codex_hepta_agentd::NativeAppendDispositionV1,
    evidence: T,
) -> Option<T> {
    use codex_hepta_agentd::NativeAppendDispositionV1;
    match disposition {
        NativeAppendDispositionV1::Appended => after_checks(stage, evidence),
        NativeAppendDispositionV1::IdempotentReplay => None,
    }
}

fn after_checks<T>(stage: NativeAppendStageV1, evidence: T) -> Option<T> {
    (stage == NativeAppendStageV1::AcknowledgedAfterChecks).then_some(evidence)
}

impl AppServerModelDriver {
    pub async fn run_intelligence_with_durable_learning(
        &self,
        control: &mut DurableInferenceControl,
        request: NativeIntelligenceLearningRunV1,
        learning: Option<&NativeDurableTerminalLearningV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeDurableLearningRunOutputV1> {
        self.run_intelligence_with_durable_learning_detailed(
            control, request, learning, cancellation,
        ).await.map(|(out, _)| out)
    }

    /// Single execution. The trace is live metadata, never a proof or approval.
    pub async fn run_intelligence_with_durable_learning_detailed(
        &self,
        control: &mut DurableInferenceControl,
        request: NativeIntelligenceLearningRunV1,
        learning: Option<&NativeDurableTerminalLearningV1>,
        cancellation: &CancellationToken,
    ) -> Result<(NativeDurableLearningRunOutputV1, NativeAppendTraceV1)> {
        let mut trace = NativeAppendTraceV1::unavailable();
        let out = self.run_durable_traced(
            control, request, learning, cancellation, &mut trace,
        ).await?;
        Ok((out, trace))
    }

    async fn run_durable_traced(
        &self,
        control: &mut DurableInferenceControl,
        request: NativeIntelligenceLearningRunV1,
        learning: Option<&NativeDurableTerminalLearningV1>,
        cancellation: &CancellationToken,
        trace: &mut NativeAppendTraceV1,
    ) -> Result<NativeDurableLearningRunOutputV1> {
        let request_id = request.admission.request_id.clone();
        let intelligence = request.intelligence;
        let output = self
            .run_intelligence(
                control,
                request.admission,
                request.prompt,
                request.context_query,
                intelligence.clone(),
                cancellation,
            )
            .await?;
        let Some(learning) = learning else {
            return Ok(NativeDurableLearningRunOutputV1 {
                output,
                capture: NativeDurableCaptureV1::ConfigurationMissing,
            });
        };
        // A resumed terminal uses the existing attempt. It never re-prepares,
        // resubmits to the Observer, or retries the ledger append.
        match control.native_capture_record(&request_id) {
            Ok(Some(_)) => {
                let capture = learning
                    .reconcile_capture(control, &request_id, cancellation)
                    .await;
                return Ok(NativeDurableLearningRunOutputV1 { output, capture });
            }
            Ok(None) => {}
            Err(error) => {
                return Ok(NativeDurableLearningRunOutputV1 {
                    output,
                    capture: journal_unavailable(None, error.to_string()),
                });
            }
        }
        let capture = match self.capture_observation(control, &request_id, &intelligence, &output) {
            Err(error) => no_attempt(error.to_string()),
            Ok(observation) => {
                let deadline = Instant::now() + learning.timeout;
                let call =
                    learning
                        .runtime
                        .call(SharedTerminalRuntimeRequestV1::PrepareNativeTerminal {
                            policy_id: learning.policy_id.clone(),
                            observation: Box::new(observation),
                            decision: Box::new(learning.decision.clone()),
                        });
                let prepared = tokio::select! {
                    biased;
                    _ = cancellation.cancelled() => Err("capture cancelled before request journal".into()),
                    result = timeout_at(deadline, call) => match result {
                        Ok(Ok(SharedTerminalRuntimeReplyV1::NativeTerminalPrepared(value))) => Ok(value),
                        Ok(Ok(_)) => Err("unexpected capture preparation reply".into()),
                        Ok(Err(error)) => Err(error.to_string()),
                        Err(_) => Err("capture preparation timed out".into()),
                    },
                };
                match prepared {
                    Err(reason) => no_attempt(reason),
                    Ok(prepared) => {
                        capture_prepared(
                            control,
                            &request_id,
                            &output,
                            learning,
                            prepared,
                            (deadline, cancellation),
                            trace,
                        )
                        .await
                    }
                }
            }
        };
        Ok(NativeDurableLearningRunOutputV1 { output, capture })
    }
}

async fn capture_prepared(
    control: &mut DurableInferenceControl,
    request_id: &str,
    output: &NativeRunOutput,
    learning: &NativeDurableTerminalLearningV1,
    prepared: Box<PreparedNativeTerminalCaptureV1>,
    limit: (Instant, &CancellationToken),
    trace: &mut NativeAppendTraceV1,
) -> NativeDurableCaptureV1 {
    let (deadline, cancellation) = limit;
    let prepare_record = || -> Result<NativeCaptureRequestV1> {
        if cancellation.is_cancelled() || Instant::now() >= deadline {
            return Err("capture cancelled before request journal".into());
        }
        let native = control
            .native_record(request_id)
            .ok_or("missing physical record")?;
        let payload = NativeObserverPayloadV1 {
            schema_version: NATIVE_OBSERVER_SCHEMA_V1,
            binding_bytes: native_terminal_capture_payload_v1(prepared.binding())?,
            expected_predecessor: prepared.expected_predecessor().to_string(),
            ledger_binding_digest: prepared.ledger_binding_digest().to_string(),
            native_record_digest: native_capture_record_digest_v1(native)?.to_string(),
            observer_endpoint_digest: learning.observer.endpoint_digest().to_string(),
            output: output.clone(),
        };
        payload.binding()?;
        Ok(native_capture_request_v1(
            native,
            prepared.ledger_binding_digest(),
            learning.observer.endpoint_digest(),
            prepared.expected_predecessor(),
            serde_json::to_string(&payload)?,
        )?)
    };
    let request = match prepare_record() {
        Ok(request) => request,
        Err(error) => return no_attempt(error.to_string()),
    };
    let attempt_id = request.attempt_id.clone();
    let mut record = match control.begin_native_capture(request) {
        Ok(record) => record,
        Err(error) => return journal_unavailable(Some(attempt_id), error.to_string()),
    };
    let response = match learning
        .observer
        .submit(&record.request, deadline, cancellation)
        .await
    {
        Ok(response) => response,
        Err(error) => return pending(&record, &error.to_string()),
    };
    match response.decoded.result {
        NativeObserverResponseStateV1::Pending => {
            trace.stage = NativeAppendStageV1::LiveObserverPending;
            return pending(&record, "Observer response pending");
        }
        NativeObserverResponseStateV1::Refused { reason } => {
            trace.stage = NativeAppendStageV1::LiveObserverRefused;
            return pending(&record, &format!("Observer refused: {reason}"));
        }
        NativeObserverResponseStateV1::Signed { .. } => {}
    }
    record = match control.record_native_capture_response(
        &record.request.native_request_id,
        &record.request.attempt_id,
        &record.request.request_digest,
        response.exact_json,
    ) {
        Ok(record) => record,
        Err(error) => {
            return journal_unavailable(
                Some(record.request.attempt_id.clone()),
                format!("response persistence uncertain: {error}"),
            );
        }
    };
    let signed = match signed_response(&record, &learning.observer) {
        Ok(signed) => signed,
        Err(error) => return stored(&record, &error.to_string()),
    };
    if cancellation.is_cancelled() || Instant::now() >= deadline {
        return stored(&record, "capture cancelled after storing signed intent");
    }
    // The wire response alone is untrusted. Keep these identifiers local until
    // the original owner has verified both signatures and returned a fresh ack.
    let binding = prepared.binding();
    let candidate = Box::new(NativeObserverAttributionV1 {
        attempt_id: record.request.attempt_id.clone(),
        run_id: binding.observation.run_id.clone(),
        decision_record_id: binding.decision_record_id.clone(),
        decision_event_digest: binding.decision_event_digest,
        output_digest: binding.observation.output_digest,
        ledger_binding_digest: prepared.ledger_binding_digest(),
        outcome_record_id: signed.outcome.record_id.clone(),
        outcome_id: signed.outcome.outcome_id.clone(),
        correction_predecessor: signed.outcome.watermark.correction_predecessor.clone(),
        outcome_support_digest: signed.outcome.support_digest,
        outcome_payload_digest: signed.outcome_evidence.payload_digest,
        relation_payload_digest: signed.relation_evidence.payload_digest,
        observer_principal: signed.outcome.observer.principal_id.clone(),
        unit_profile_digest: signed.outcome.unit_profile_digest,
        terminality: signed.outcome.watermark.terminality,
    });
    let commit = learning
        .runtime
        .call(SharedTerminalRuntimeRequestV1::CommitNativeTerminal {
            prepared,
            signed: Box::new(signed),
        });
    let reply = tokio::select! {
        biased;
        _ = cancellation.cancelled() => return stored(&record, "append reply cancelled; query exact history"),
        result = timeout_at(deadline, commit) => match result {
            Ok(reply) => reply,
            Err(_) => return stored(&record, "append reply timed out; query exact history"),
        },
    };
    let (path, recovery) = match reply {
        Ok(SharedTerminalRuntimeReplyV1::Append(receipt)) => (
            CommitPath::Normal,
            SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(*receipt),
        ),
        Ok(_) => return stored(&record, "unexpected append reply"),
        Err(error) => {
            let path = match &error {
                codex_hepta_agentd::SharedTerminalRuntimeErrorV1::AdmissionChanged { .. } => {
                    CommitPath::PostcheckFailed
                }
                _ => CommitPath::Recovered,
            };
            match error.recovery() {
                Some(value @ (SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(_)
                    | SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged(_))) => {
                    (path, value)
                }
                _ => return stored(&record, &error.to_string()),
            }
        }
    };
    let (witnessed, disposition) = match &recovery {
        SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(receipt) => (true, receipt.disposition),
        SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged(receipt) => (false, receipt.disposition),
        _ => return stored(&record, "unexpected append recovery"),
    };
    let stage = append_stage(path, witnessed);
    *trace = NativeAppendTraceV1 {
        stage,
        disposition: Some(disposition),
        observation: fresh_observation(stage, disposition, candidate),
    };
    NativeDurableCaptureV1::KnownCommit {
        attempt_id: record.request.attempt_id,
        recovery: Box::new(recovery),
    }
}

fn validate_request(
    request: &NativeCaptureRequestV1,
    observer: &UnixNativeTerminalObserverV1,
) -> Result<()> {
    let payload: NativeObserverPayloadV1 = serde_json::from_str(&request.request_json)?;
    let binding = payload.binding()?;
    if payload.expected_predecessor != request.expected_predecessor
        || payload.ledger_binding_digest != request.ledger_binding_digest
        || payload.native_record_digest != request.native_record_digest
        || payload.observer_endpoint_digest != request.observer_endpoint_digest
        || observer.endpoint_digest().to_string() != request.observer_endpoint_digest
        || binding.observation.operation_id.as_str() != request.native_request_id
    {
        return Err("durable Observer request bindings differ".into());
    }
    Ok(())
}

fn signed_response(
    record: &NativeCaptureRecordV1,
    observer: &UnixNativeTerminalObserverV1,
) -> Result<SignedNativeTerminalOutcomeV1> {
    validate_request(&record.request, observer)?;
    let stored = record
        .response
        .as_ref()
        .ok_or("missing stored signed response")?;
    let response: NativeObserverResponseV1 = serde_json::from_str(&stored.response_json)?;
    if response.schema_version != NATIVE_OBSERVER_SCHEMA_V1
        || response.attempt_id != record.request.attempt_id
        || response.request_digest != record.request.request_digest
    {
        return Err("stored Observer response identity mismatch".into());
    }
    let NativeObserverResponseStateV1::Signed { signed } = response.result else {
        return Err("stored response is not a signed intent".into());
    };
    let signed = (*signed).into_signed()?;
    let payload: NativeObserverPayloadV1 = serde_json::from_str(&record.request.request_json)?;
    let relation =
        native_terminal_outcome_relation_payload_v1(&payload.binding()?, &signed.outcome)?;
    if signed.outcome.observer.principal_id != *observer.principal_id()
        || signed.outcome_evidence.principal_id != *observer.principal_id()
        || signed.relation_evidence.principal_id != *observer.principal_id()
        || signed.relation_evidence.payload_digest != Digest32::of_bytes(&relation)
    {
        return Err("Observer signed intent binding mismatch".into());
    }
    Ok(signed)
}

fn journal_unavailable(attempt_id: Option<String>, reason: String) -> NativeDurableCaptureV1 {
    NativeDurableCaptureV1::JournalUnavailable {
        attempt_id,
        reason: bounded(reason),
    }
}

fn no_attempt(reason: impl Into<String>) -> NativeDurableCaptureV1 {
    NativeDurableCaptureV1::NoAttempt {
        reason: bounded(reason.into()),
    }
}

fn pending(record: &NativeCaptureRecordV1, reason: &str) -> NativeDurableCaptureV1 {
    NativeDurableCaptureV1::Pending {
        attempt_id: record.request.attempt_id.clone(),
        reason: bounded(reason.to_string()),
    }
}

fn stored(record: &NativeCaptureRecordV1, reason: &str) -> NativeDurableCaptureV1 {
    NativeDurableCaptureV1::SignedIntentStored {
        attempt_id: record.request.attempt_id.clone(),
        reason: bounded(reason.to_string()),
    }
}

fn bounded(reason: String) -> String {
    reason.chars().take(1024).collect()
}

#[cfg(test)]
mod int02_commit_091 {
    use super::CommitPath;
    use super::NativeAppendStageV1 as Stage;
    use super::NativeAppendTraceV1;
    use super::after_checks;
    use super::append_stage;
    use codex_hepta_agentd::NativeObserverTerminalityV1 as Watermark;

    #[test]
    fn no_reply_has_no_observation() {
        let trace = NativeAppendTraceV1::unavailable();
        assert_eq!(trace.stage(), Stage::NoFreshAppendReply);
        assert!(trace.observation().is_none());
    }

    #[test]
    fn postcheck_cannot_collapse_into_clean_ack() {
        let normal = append_stage(CommitPath::Normal, true);
        let changed = append_stage(CommitPath::PostcheckFailed, true);
        assert_eq!(normal, Stage::AcknowledgedAfterChecks);
        assert_eq!(changed, Stage::AcknowledgedPostcheckFailed);
        assert_ne!(normal, changed);
        assert!(after_checks(changed, 1u8).is_none());
    }

    #[test]
    fn unknown_ack_does_not_gain_attribution() {
        let stage = append_stage(CommitPath::Recovered, true);
        assert_eq!(stage, Stage::OtherRecoveredAcknowledgement);
        assert!(after_checks(stage, 1u8).is_none());
    }

    #[test]
    fn unconfirmed_witness_blocks_all_paths() {
        for path in [CommitPath::Normal, CommitPath::Recovered, CommitPath::PostcheckFailed] {
            let stage = append_stage(path, false);
            assert_eq!(stage, Stage::CommittedWitnessUnconfirmed);
            assert!(after_checks(stage, 1u8).is_none());
        }
    }

    #[test]
    fn transport_state_is_distinct_from_signed_watermark() {
        assert_ne!(Stage::LiveObserverPending, Stage::LiveObserverRefused);
        for stage in [Stage::LiveObserverPending, Stage::LiveObserverRefused, Stage::NoFreshAppendReply] {
            assert!(after_checks(stage, Watermark::Terminal).is_none());
        }
    }

    #[test]
    fn transport_ack_does_not_finalize_pending_or_censored() {
        for mark in [Watermark::Pending, Watermark::Censored, Watermark::Terminal] {
            let stage = append_stage(CommitPath::Normal, true);
            assert_eq!(after_checks(stage, mark), Some(mark));
        }
    }

    #[test]
    fn idempotent_replay_never_introduces_a_new_observation() {
        use codex_hepta_agentd::NativeAppendDispositionV1::{Appended, IdempotentReplay};
        for path in [CommitPath::Normal, CommitPath::Recovered, CommitPath::PostcheckFailed] {
            for witnessed in [false, true] {
                let stage = append_stage(path, witnessed);
                for mark in [Watermark::Pending, Watermark::Censored, Watermark::Terminal] {
                    assert_eq!(super::fresh_observation(stage, IdempotentReplay, mark), None);
                    let out = super::fresh_observation(stage, Appended, mark);
                    assert_eq!(out.is_some(), witnessed && path == CommitPath::Normal);
                    if let Some(projected) = out {
                        assert_eq!(projected, mark);
                    }
                }
            }
        }
    }

    #[test]
    fn no_reply_preserves_unknown_write_disposition() {
        let trace = NativeAppendTraceV1::unavailable();
        assert_eq!(trace.disposition(), None);
    }
}
