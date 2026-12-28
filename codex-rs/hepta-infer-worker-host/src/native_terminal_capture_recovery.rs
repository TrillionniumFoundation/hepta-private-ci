//! Cold reconciliation using the original capture journal and owning ports.
//!
//! Recovering an existing attempt requires no live Decision or source policy:
//! those inputs were already bound into the immutable journal request. This
//! adapter queries the existing Observer and exact ledger history only. It
//! never submits a new attempt, reruns inference, or commits a learning append.
//! A returned signature may be stored in the existing local capture journal
//! before querying history; the original attempt and request remain unchanged.

use std::time::Duration;

use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRecordV1;
use codex_hepta_types::Digest32;
use tokio::time::Instant;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::NativeDurableCaptureV1;
use super::NativeObserverResponseStateV1;
use super::Result;
use super::UnixNativeTerminalObserverV1;
use super::journal_unavailable;
use super::no_attempt;
use super::pending;
use super::signed_response;
use super::stored;
use super::validate_request;

/// Host composition for an already journaled native capture.
/// The original ledger owner and Observer identity remain mandatory. No
/// current training policy, signed Decision, or physical driver is required.
pub struct NativeDurableCaptureRecoveryV1 {
    pub(super) runtime: SharedTerminalRuntimeHandleV1,
    pub(super) observer: UnixNativeTerminalObserverV1,
    pub(super) timeout: Duration,
}

impl NativeDurableCaptureRecoveryV1 {
    pub fn new(
        runtime: SharedTerminalRuntimeHandleV1,
        observer: UnixNativeTerminalObserverV1,
        timeout: Duration,
    ) -> Result<Self> {
        if timeout.is_zero() || timeout > Duration::from_secs(/*secs*/ 30) {
            return Err("durable capture timeout must be positive and at most 30 seconds".into());
        }
        Ok(Self {
            runtime,
            observer,
            timeout,
        })
    }

    /// Reconcile with the same borrowed ports used by existing cold callers.
    pub async fn reconcile_capture(
        &self,
        control: &mut DurableInferenceControl,
        request_id: &str,
        cancellation: &CancellationToken,
    ) -> NativeDurableCaptureV1 {
        NativeDurableTerminalRecoveryV1 {
            runtime: &self.runtime,
            observer: &self.observer,
            timeout: self.timeout,
        }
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
            Err(error) => return journal_unavailable(/*attempt_id*/ None, error.to_string()),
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
