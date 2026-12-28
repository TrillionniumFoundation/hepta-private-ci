//! Optional learning capture after the existing durable intelligence driver.
//!
//! This layer preserves NativeRunOutput and the old wire. It neither creates an
//! Observer nor infers usefulness from physical completion. The trusted host
//! supplies a current source policy, original signed Decision and Observer port.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agentd::AgentdIntuitionDecisionReceiptV2;
use codex_hepta_agentd::NativeTerminalAppendIntentV1;
use codex_hepta_agentd::NativeTerminalBoundaryV1;
use codex_hepta_agentd::NativeTerminalCaptureAcknowledgementV1;
use codex_hepta_agentd::NativeTerminalCaptureAttemptV1;
use codex_hepta_agentd::NativeTerminalCaptureBindingV1;
use codex_hepta_agentd::NativeTerminalDecisionV1;
use codex_hepta_agentd::NativeTerminalObservationV1;
use codex_hepta_agentd::NativeTerminalPhysicalStatusV1;
use codex_hepta_agentd::SharedTerminalRuntimeErrorV1;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1;
use codex_hepta_agentd::SignedNativeTerminalOutcomeV1;
use codex_hepta_agentd::native_terminal_outcome_relation_payload_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio::time::Instant;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeAdmission;
use super::NativeIntelligenceRunBinding;
use super::NativeOwnerAuthority;
use super::NativeRunOutput;
use super::NativeRunStatus;
use super::Result;

/// An external existing Observer supplies both signatures. Implementations
/// must use their already authorized identity and retain their signed intent.
pub trait NativeTerminalObserverV1: Send + Sync {
    fn attest<'a>(
        &'a self,
        binding: &'a NativeTerminalCaptureBindingV1,
        expected_predecessor: Digest32,
        output: &'a NativeRunOutput,
    ) -> Pin<
        Box<
            dyn Future<Output = std::result::Result<SignedNativeTerminalOutcomeV1, String>>
                + Send
                + 'a,
        >,
    >;
}

/// Explicit host composition. No signer, credential, trust root or wire
/// request can be minted from this configuration.
pub struct NativeTerminalLearningV1 {
    runtime: SharedTerminalRuntimeHandleV1,
    policy_id: Sha256Digest,
    decision: NativeTerminalDecisionV1,
    observer: Arc<dyn NativeTerminalObserverV1>,
    timeout: Duration,
}

impl NativeTerminalLearningV1 {
    /// Read the acknowledged original from the configured product owner.
    /// Evicted or restarted owners cannot reconstruct a fresh capture input.
    pub async fn from_owner(
        runtime: SharedTerminalRuntimeHandleV1,
        policy_id: Sha256Digest,
        episode_id: StableId,
        observer: Arc<dyn NativeTerminalObserverV1>,
        timeout: Duration,
        cancellation: &CancellationToken,
    ) -> Result<Self> {
        let decision = original_from_owner(&runtime, episode_id, timeout, cancellation).await?;
        Self::new(runtime, policy_id, decision, observer, timeout)
    }

    /// Consume the exact acknowledged product Decision. The runtime keeps its
    /// existing history, active-Decision and source checks before every capture.
    pub fn from_policy_receipt(
        runtime: SharedTerminalRuntimeHandleV1,
        policy_id: Sha256Digest,
        receipt: &AgentdIntuitionDecisionReceiptV2,
        observer: Arc<dyn NativeTerminalObserverV1>,
        timeout: Duration,
    ) -> Result<Self> {
        Self::new(runtime, policy_id, receipt.try_into()?, observer, timeout)
    }

    pub fn new(
        runtime: SharedTerminalRuntimeHandleV1,
        policy_id: Sha256Digest,
        decision: NativeTerminalDecisionV1,
        observer: Arc<dyn NativeTerminalObserverV1>,
        timeout: Duration,
    ) -> Result<Self> {
        if timeout.is_zero() || timeout > Duration::from_secs(30) {
            return Err("native learning timeout must be positive and at most 30 seconds".into());
        }
        Ok(Self {
            runtime,
            policy_id,
            decision,
            observer,
            timeout,
        })
    }
}

pub(super) async fn original_from_owner(
    runtime: &SharedTerminalRuntimeHandleV1,
    episode_id: StableId,
    timeout: Duration,
    cancellation: &CancellationToken,
) -> Result<NativeTerminalDecisionV1> {
    if timeout.is_zero() || timeout > Duration::from_secs(/*secs*/ 30) {
        return Err("native original query timeout must be positive and at most 30 seconds".into());
    }
    let lookup =
        runtime.call(SharedTerminalRuntimeRequestV1::RetainedPolicyDecision { episode_id });
    let reply = tokio::select! {
        biased;
        _ = cancellation.cancelled() => return Err("native original query cancelled".into()),
        result = timeout_at(Instant::now() + timeout, lookup) => result.map_err(|_| "native original query timed out")??,
    };
    match reply {
        SharedTerminalRuntimeReplyV1::RetainedPolicyDecision(Some(original)) => Ok(*original),
        SharedTerminalRuntimeReplyV1::RetainedPolicyDecision(None) => Err(
            "acknowledged policy original unavailable from this owner; no capture was started"
                .into(),
        ),
        _ => Err("unexpected native original reply".into()),
    }
}

pub struct NativeIntelligenceLearningRunV1 {
    pub admission: NativeAdmission,
    pub prompt: String,
    pub context_query: Option<String>,
    pub intelligence: NativeIntelligenceRunBinding,
}

pub struct NativeLearningRunOutputV1 {
    pub output: NativeRunOutput,
    pub capture: NativeLearningCaptureV1,
}

/// Capture status never upgrades the physical model result. Unknown retains
/// the exact original append intent for the owner's read-only historical API.
pub enum NativeLearningCaptureV1 {
    Refused {
        reason: String,
    },
    Acknowledged(Box<NativeTerminalCaptureAcknowledgementV1>),
    KnownCommit {
        attempt: Box<NativeTerminalCaptureAttemptV1>,
        recovery: Box<SharedTerminalRuntimeRecoveryV1>,
        reason: String,
    },
    Unknown {
        attempt: Box<NativeTerminalCaptureAttemptV1>,
        reason: String,
    },
}

impl AppServerModelDriver {
    /// The actual durable driver executes first, including exact correlation
    /// checks. A resumed terminal never dispatches a second model request.
    pub async fn run_intelligence_with_learning(
        &self,
        control: &mut DurableInferenceControl,
        request: NativeIntelligenceLearningRunV1,
        learning: Option<&NativeTerminalLearningV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeLearningRunOutputV1> {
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
        let capture = self
            .capture_native_terminal(
                control,
                &request_id,
                &intelligence,
                &output,
                learning,
                cancellation,
            )
            .await;
        Ok(NativeLearningRunOutputV1 { output, capture })
    }

    async fn capture_native_terminal(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        intelligence: &NativeIntelligenceRunBinding,
        output: &NativeRunOutput,
        learning: Option<&NativeTerminalLearningV1>,
        cancellation: &CancellationToken,
    ) -> NativeLearningCaptureV1 {
        let Some(learning) = learning else {
            return refused("independent Observer configuration is missing");
        };
        if cancellation.is_cancelled() {
            return refused("capture cancelled before append");
        }
        let observation = match self.capture_observation(control, request_id, intelligence, output)
        {
            Ok(value) => value,
            Err(error) => return refused(error.to_string()),
        };
        let deadline = Instant::now() + learning.timeout;
        let prepare =
            learning
                .runtime
                .call(SharedTerminalRuntimeRequestV1::PrepareNativeTerminal {
                    policy_id: learning.policy_id.clone(),
                    observation: Box::new(observation),
                    decision: Box::new(learning.decision.clone()),
                });
        let prepared = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return refused("capture cancelled before append"),
            result = timeout_at(deadline, prepare) => match result {
                Ok(Ok(SharedTerminalRuntimeReplyV1::NativeTerminalPrepared(value))) => value,
                Ok(Ok(_)) => return refused("unexpected capture preparation reply"),
                Ok(Err(error)) => return refused(error.to_string()),
                Err(_) => return refused("capture preparation timed out before append"),
            },
        };
        let signed = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return refused("capture cancelled before append"),
            result = timeout_at(deadline, learning.observer.attest(prepared.binding(), prepared.expected_predecessor(), output)) => match result {
                Ok(Ok(value)) => value,
                Ok(Err(reason)) => return refused(reason),
                Err(_) => return refused("independent Observer timed out before append"),
            },
        };
        if let Err(error) =
            native_terminal_outcome_relation_payload_v1(prepared.binding(), &signed.outcome)
        {
            return refused(error.to_string());
        }
        if cancellation.is_cancelled() || Instant::now() >= deadline {
            return refused("capture cancelled or timed out before append");
        }
        let attempt = Box::new(NativeTerminalCaptureAttemptV1 {
            binding: prepared.binding().clone(),
            intent: NativeTerminalAppendIntentV1 {
                predecessor: prepared.expected_predecessor(),
                outcome: signed.outcome.clone(),
                evidence: signed.outcome_evidence.clone(),
            },
            relation_evidence: signed.relation_evidence.clone(),
        });
        let commit = learning
            .runtime
            .call(SharedTerminalRuntimeRequestV1::CommitNativeTerminal {
                prepared,
                signed: Box::new(signed),
            });
        let reply = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return NativeLearningCaptureV1::Unknown {
                attempt, reason: "capture cancelled after append may have been admitted".to_string(),
            },
            result = timeout_at(deadline, commit) => match result {
                Ok(value) => value,
                Err(_) => return NativeLearningCaptureV1::Unknown {
                    attempt, reason: "append reply timed out; query the exact historical intent".to_string(),
                },
            },
        };
        match reply {
            Ok(SharedTerminalRuntimeReplyV1::Append(append)) => {
                let NativeTerminalCaptureAttemptV1 {
                    binding,
                    intent,
                    relation_evidence,
                } = *attempt;
                NativeLearningCaptureV1::Acknowledged(Box::new(
                    NativeTerminalCaptureAcknowledgementV1 {
                        binding,
                        intent,
                        relation_evidence,
                        append: *append,
                    },
                ))
            }
            Ok(_) => NativeLearningCaptureV1::Unknown {
                attempt,
                reason: "unexpected append reply; reconcile exact intent".to_string(),
            },
            Err(error) => {
                if let Some(recovery) = error.recovery() {
                    NativeLearningCaptureV1::KnownCommit {
                        attempt,
                        recovery: Box::new(recovery),
                        reason: error.to_string(),
                    }
                } else if matches!(
                    error,
                    SharedTerminalRuntimeErrorV1::Busy
                        | SharedTerminalRuntimeErrorV1::NotReady
                        | SharedTerminalRuntimeErrorV1::Binding(_)
                        | SharedTerminalRuntimeErrorV1::CaptureRefused(_)
                ) {
                    refused(error.to_string())
                } else {
                    NativeLearningCaptureV1::Unknown {
                        attempt,
                        reason: error.to_string(),
                    }
                }
            }
        }
    }

    pub(super) fn capture_observation(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        intelligence: &NativeIntelligenceRunBinding,
        output: &NativeRunOutput,
    ) -> Result<NativeTerminalObservationV1> {
        if !output.terminal_observed
            || output.owner_authority != NativeOwnerAuthority::ObservedReady
        {
            return Err(
                "capture requires exact terminal correlation and observed ready owner".into(),
            );
        }
        let record = control
            .native_record(request_id)
            .ok_or("missing durable native record")?;
        let dispatch = record
            .dispatch
            .as_ref()
            .ok_or("missing durable native dispatch")?;
        if record.observation.as_ref() != Some(output)
            || record.request.principal_id != self.config.agent_id.as_str()
            || record.request.worker_generation != self.config.generation
            || record.request.model != output.model
            || dispatch.model_provider != output.model_provider
            || dispatch.thread_id != output.thread_id
            || record.turn_id.as_deref() != Some(output.turn_id.as_str())
        {
            return Err("capture durable native identity mismatch".into());
        }
        Ok(NativeTerminalObservationV1 {
            agent_id: self.config.agent_id.clone(),
            spawn_generation: self.config.generation,
            run_id: StableId::new(intelligence.run_id.clone())?,
            handoff_revision: intelligence.expected_revision,
            context_digest: intelligence.context_digest.parse()?,
            envelope_digest: intelligence.envelope_digest.parse()?,
            operation_id: StableId::new(request_id)?,
            native_payload_digest: record.request.payload_digest.parse()?,
            thread_id: StableId::new(output.thread_id.clone())?,
            turn_id: StableId::new(output.turn_id.clone())?,
            model: output.model.clone(),
            model_provider: output.model_provider.clone(),
            codex_request_digest: dispatch
                .codex_request_digest
                .as_deref()
                .ok_or("missing exact Codex request digest")?
                .parse()?,
            source_admission_digest: dispatch
                .codex_source_admission_digest
                .as_deref()
                .ok_or("missing source admission digest")?
                .parse()?,
            correlation_digest: output
                .codex_terminal_correlation_digest
                .as_deref()
                .ok_or("missing exact terminal correlation")?
                .parse()?,
            output_digest: Digest32::of_bytes(output.output.as_bytes()),
            output_tokens: output.observed_output_tokens,
            physical_status: match output.status {
                NativeRunStatus::Completed => NativeTerminalPhysicalStatusV1::Completed,
                NativeRunStatus::Failed => NativeTerminalPhysicalStatusV1::Failed,
                NativeRunStatus::Interrupted => NativeTerminalPhysicalStatusV1::Interrupted,
                NativeRunStatus::Indeterminate => return Err("nonterminal capture".into()),
            },
            boundary: match output.boundary_status {
                NativeBoundaryStatus::Succeeded => NativeTerminalBoundaryV1::Succeeded,
                NativeBoundaryStatus::Interrupted => NativeTerminalBoundaryV1::Interrupted,
                NativeBoundaryStatus::Failed => NativeTerminalBoundaryV1::Failed,
                NativeBoundaryStatus::Cancelled => NativeTerminalBoundaryV1::Cancelled,
                NativeBoundaryStatus::TimedOut => NativeTerminalBoundaryV1::TimedOut,
                NativeBoundaryStatus::Quarantined => NativeTerminalBoundaryV1::Quarantined,
                NativeBoundaryStatus::Indeterminate => NativeTerminalBoundaryV1::Indeterminate,
            },
        })
    }
}

fn refused(reason: impl Into<String>) -> NativeLearningCaptureV1 {
    NativeLearningCaptureV1::Refused {
        reason: reason.into().chars().take(1024).collect(),
    }
}
