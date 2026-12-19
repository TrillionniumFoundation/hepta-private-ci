//! A single live duration capture followed by the existing durable Observer path.
//! Unknown timing never starts a fresh learning attempt. Existing attempts retain
//! their original reconciliation, including query/response-journal recovery.

use codex_hepta_agentd::NativeCurrentTerminalObservationV1;
use codex_hepta_agentd::NativeCurrentTerminalRequestV1;
use codex_hepta_agentd::NativeTerminalAppendIntentV1;
use codex_hepta_agentd::NativeTerminalCaptureAttemptV1;
use codex_hepta_agentd::NativeTerminalCaptureBindingV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRecordV1;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_types::AuthorityPosture;
use tokio::time::Instant;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::super::NativeDurationObservationV1;
use super::super::NativeIntelligenceRunBinding;
use super::super::NativeObservedDurationV1;
use super::AppServerModelDriver;
use super::NativeDurableCaptureV1;
use super::NativeDurableTerminalLearningV1;
use super::NativeIntelligenceLearningRunV1;
use super::NativeObserverPayloadV1;
use super::NativeRunOutput;
use super::Result;
use super::bounded;
use super::capture_prepared;
use super::journal_unavailable;
use super::no_attempt;
use super::signed_response;

/// Preserve the physical result, missing/observed clock and original capture
/// receipt independently. A failed current read never erases an ACK or intent.
pub struct NativeDurationDurableLearningRunOutputV1 {
    pub output: NativeRunOutput,
    pub duration: NativeDurationObservationV1,
    pub capture: NativeDurableCaptureV1,
    pub terminal: NativeTimedTerminalReadV1,
}

pub enum NativeTimedTerminalReadV1 {
    Observed(NativeTimedTerminalObservationV1),
    Unavailable { reason: String },
}

/// Exact live-driver clock joined to an as-of owner-attested terminal label.
/// This is not a durable Segment, billing clock or permission to train/use.
/// Host duration ends at physical correlation; Outcome observation/finalization
/// keep their own times. The join supplies no utility-maturity alignment or B/D.
/// No public constructor or deserializer can replace either original source.
#[derive(Clone, Debug)]
pub struct NativeTimedTerminalObservationV1 {
    duration: NativeObservedDurationV1,
    terminal: NativeCurrentTerminalObservationV1,
}

impl NativeTimedTerminalObservationV1 {
    pub fn duration(&self) -> &NativeObservedDurationV1 {
        &self.duration
    }
    pub fn terminal(&self) -> &NativeCurrentTerminalObservationV1 {
        &self.terminal
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl AppServerModelDriver {
    pub async fn run_intelligence_with_duration_and_durable_learning(
        &self,
        control: &mut DurableInferenceControl,
        request: NativeIntelligenceLearningRunV1,
        learning: Option<&NativeDurableTerminalLearningV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeDurationDurableLearningRunOutputV1> {
        let request_id = request.admission.request_id.clone();
        let intelligence = request.intelligence;
        // Exactly one original run. There is no fallback run to fill timing.
        let measured = self
            .run_intelligence_with_duration(
                control,
                request.admission,
                request.prompt,
                request.context_query,
                intelligence.clone(),
                cancellation,
            )
            .await?;
        let (output, duration) = measured.into_parts();
        let capture = self
            .capture_after_native_output(
                control,
                &request_id,
                &intelligence,
                &output,
                learning,
                cancellation,
                matches!(&duration, NativeDurationObservationV1::Observed(_)),
            )
            .await;
        let terminal = match (&duration, learning) {
            (NativeDurationObservationV1::Observed(measured), Some(learning)) => {
                match self
                    .read_timed_terminal(
                        control,
                        &request_id,
                        &intelligence,
                        &output,
                        measured,
                        learning,
                        cancellation,
                    )
                    .await
                {
                    Ok(value) => NativeTimedTerminalReadV1::Observed(value),
                    Err(error) => unavailable(error.to_string()),
                }
            }
            (NativeDurationObservationV1::Unknown(_), _) => {
                unavailable("duration is unknown for this invocation")
            }
            (_, None) => unavailable("no durable learning configuration"),
        };
        Ok(NativeDurationDurableLearningRunOutputV1 {
            output,
            duration,
            capture,
            terminal,
        })
    }

    /// The legacy entry point passes true and retains its previous behavior.
    /// New timing consumers permit a fresh attempt only for a live observation.
    pub(super) async fn capture_after_native_output(
        &self,
        control: &mut DurableInferenceControl,
        request_id: &str,
        intelligence: &NativeIntelligenceRunBinding,
        output: &NativeRunOutput,
        learning: Option<&NativeDurableTerminalLearningV1>,
        cancellation: &CancellationToken,
        allow_new_attempt: bool,
    ) -> NativeDurableCaptureV1 {
        let Some(learning) = learning else {
            return NativeDurableCaptureV1::ConfigurationMissing;
        };
        // An existing attempt uses only its original reconciliation. The
        // missing-attempt timing gate is separate and does not change recovery.
        match control.native_capture_record(request_id) {
            Ok(Some(_)) => {
                let capture = learning
                    .reconcile_capture(control, request_id, cancellation)
                    .await;
                return capture;
            }
            Ok(None) => {}
            Err(error) => {
                return journal_unavailable(/*attempt_id*/ None, error.to_string());
            }
        }
        if !allow_new_attempt {
            return no_attempt("no prospective duration captured for this invocation");
        }
        let capture = match self.capture_observation(control, request_id, intelligence, output) {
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
                            request_id,
                            output,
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
        capture
    }

    async fn read_timed_terminal(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        intelligence: &NativeIntelligenceRunBinding,
        output: &NativeRunOutput,
        measured: &NativeObservedDurationV1,
        learning: &NativeDurableTerminalLearningV1,
        cancellation: &CancellationToken,
    ) -> Result<NativeTimedTerminalObservationV1> {
        let record = control
            .native_capture_record(request_id)?
            .ok_or("no retained durable capture attempt")?
            .clone();
        let signed = signed_response(&record, &learning.observer)?;
        let payload: NativeObserverPayloadV1 = serde_json::from_str(&record.request.request_json)?;
        if &payload.output != output {
            return Err("timed capture original physical output differs".into());
        }
        let binding = payload.binding()?;
        self.require_timed_physical(
            control,
            request_id,
            intelligence,
            output,
            measured,
            &record,
            &binding,
        )?;
        let expected_ledger_binding = record.request.ledger_binding_digest.parse()?;
        let request = NativeCurrentTerminalRequestV1 {
            policy_id: learning.policy_id.clone(),
            decision: learning.decision.clone(),
            expected_ledger_binding,
            attempt: NativeTerminalCaptureAttemptV1 {
                binding: binding.clone(),
                intent: NativeTerminalAppendIntentV1 {
                    predecessor: record.request.expected_predecessor.parse()?,
                    outcome: signed.outcome,
                    evidence: signed.outcome_evidence,
                },
                relation_evidence: signed.relation_evidence,
            },
        };
        let deadline = Instant::now() + learning.timeout;
        let call = learning
            .runtime
            .call(SharedTerminalRuntimeRequestV1::ObserveCurrentNativeTerminal(Box::new(request)));
        let reply = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err("current terminal observation cancelled".into()),
            value = timeout_at(deadline, call) => value.map_err(|_| "current terminal observation timed out")??,
        };
        let SharedTerminalRuntimeReplyV1::CurrentNativeTerminal(terminal) = reply else {
            return Err("unexpected current terminal observation reply".into());
        };
        if cancellation.is_cancelled() {
            return Err("current terminal observation cancelled after reply".into());
        }
        self.require_timed_physical(
            control,
            request_id,
            intelligence,
            output,
            measured,
            &record,
            &binding,
        )?;
        if terminal.binding() != &binding
            || terminal.ledger_binding_digest() != expected_ledger_binding
        {
            return Err("current terminal owner returned different capture identity".into());
        }
        Ok(NativeTimedTerminalObservationV1 {
            duration: measured.clone(),
            terminal: *terminal,
        })
    }

    fn require_timed_physical(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        intelligence: &NativeIntelligenceRunBinding,
        output: &NativeRunOutput,
        measured: &NativeObservedDurationV1,
        record: &NativeCaptureRecordV1,
        binding: &NativeTerminalCaptureBindingV1,
    ) -> Result<()> {
        if control.native_capture_record(request_id)? != Some(record) {
            return Err("timed capture journal changed or unavailable".into());
        }
        let native = control
            .native_record(request_id)
            .ok_or("missing physical record")?;
        if native_capture_record_digest_v1(native)?.to_string()
            != record.request.native_record_digest
        {
            return Err("timed capture physical journal snapshot changed".into());
        }
        let observed = self.capture_observation(control, request_id, intelligence, output)?;
        if observed != binding.observation
            || measured.request_id() != observed.operation_id.as_str()
            || measured.request_digest() != observed.codex_request_digest
            || measured.correlation_digest() != observed.correlation_digest
        {
            return Err("live duration does not match original physical capture".into());
        }
        // The original exact Codex request digest includes its app-server
        // connection/session binding. No caller epoch or deadline-derived time.
        Ok(())
    }
}

fn unavailable(reason: impl Into<String>) -> NativeTimedTerminalReadV1 {
    NativeTimedTerminalReadV1::Unavailable {
        reason: bounded(reason.into()),
    }
}
