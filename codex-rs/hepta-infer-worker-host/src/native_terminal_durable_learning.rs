//! Durable optional capture and read-only cold reconciliation.
//!
//! A journal request is synced before Observer submission; complete returned
//! signature bytes are synced before the original owner receives Commit.
//! Recovery never repeats the teacher, re-signs, or retries a learning append.

use std::time::Duration;

use codex_hepta_agentd::AgentdIntuitionDecisionReceiptV2;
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
    /// Resolve the original from the same product writer before fresh capture.
    pub async fn from_owner(
        runtime: SharedTerminalRuntimeHandleV1,
        policy_id: Sha256Digest,
        episode_id: codex_hepta_types::StableId,
        observer: UnixNativeTerminalObserverV1,
        timeout: Duration,
        cancellation: &CancellationToken,
    ) -> Result<Self> {
        let decision =
            super::learning::original_from_owner(&runtime, episode_id, timeout, cancellation)
                .await?;
        Self::new(runtime, policy_id, decision, observer, timeout)
    }

    /// Consume the exact acknowledged product Decision. The runtime keeps its
    /// existing history, active-Decision and source checks before every capture.
    pub fn from_policy_receipt(
        runtime: SharedTerminalRuntimeHandleV1,
        policy_id: Sha256Digest,
        receipt: &AgentdIntuitionDecisionReceiptV2,
        observer: UnixNativeTerminalObserverV1,
        timeout: Duration,
    ) -> Result<Self> {
        Self::new(runtime, policy_id, receipt.try_into()?, observer, timeout)
    }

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

    fn recovery(&self) -> NativeDurableTerminalRecoveryV1<'_> {
        NativeDurableTerminalRecoveryV1 {
            runtime: &self.runtime,
            observer: &self.observer,
            timeout: self.timeout,
        }
    }

    pub async fn reconcile_capture(
        &self,
        control: &mut DurableInferenceControl,
        request_id: &str,
        cancellation: &CancellationToken,
    ) -> NativeDurableCaptureV1 {
        self.recovery()
            .reconcile_capture(control, request_id, cancellation)
            .await
    }
}

/// Read-only recovery needs the journal's original Outcome, not a resident Decision.
/// It cannot submit a provider request, create a new Observer intent or append.
pub struct NativeDurableTerminalRecoveryV1<'a> {
    runtime: &'a SharedTerminalRuntimeHandleV1,
    observer: &'a UnixNativeTerminalObserverV1,
    timeout: Duration,
}

impl<'a> NativeDurableTerminalRecoveryV1<'a> {
    pub fn new(
        runtime: &'a SharedTerminalRuntimeHandleV1,
        observer: &'a UnixNativeTerminalObserverV1,
        timeout: Duration,
    ) -> Result<Self> {
        if timeout.is_zero() || timeout > Duration::from_secs(/*secs*/ 30) {
            return Err("durable recovery timeout must be positive and at most 30 seconds".into());
        }
        Ok(Self {
            runtime,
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
        validate_request(&record.request, self.observer)?;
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
        let signed = signed_response(&record, self.observer)?;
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

impl AppServerModelDriver {
    pub async fn run_intelligence_with_durable_learning(
        &self,
        control: &mut DurableInferenceControl,
        request: NativeIntelligenceLearningRunV1,
        learning: Option<&NativeDurableTerminalLearningV1>,
        cancellation: &CancellationToken,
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
                            deadline,
                            cancellation,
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
    deadline: Instant,
    cancellation: &CancellationToken,
) -> NativeDurableCaptureV1 {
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
            return pending(&record, "Observer response pending");
        }
        NativeObserverResponseStateV1::Refused { reason } => {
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
    let recovery = match reply {
        Ok(SharedTerminalRuntimeReplyV1::Append(receipt)) => {
            SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(*receipt)
        }
        Ok(_) => return stored(&record, "unexpected append reply"),
        Err(error) => match error.recovery() {
            Some(
                value @ (SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(_)
                | SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged(_)),
            ) => value,
            _ => return stored(&record, &error.to_string()),
        },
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
