//! Consume the actual canonical host handoff with the existing durable driver.
//!
//! The host still supplies its original task text, current source policy and
//! protected independent Observer endpoint. Canonical digests are not decoded
//! into text, weights, credentials or new authority.

use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agentd::AgentdCanonicalHandoffClaimV1;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeAdmission;
use super::NativeDurableLearningRunOutputV1;
use super::NativeDurableTerminalLearningV1;
use super::NativeIntelligenceLearningRunV1;
use super::NativeIntelligenceRunBinding;
use super::Result;
use super::UnixNativeTerminalObserverV1;

pub struct NativeCanonicalLearningRunV1 {
    pub claim: Arc<AgentdCanonicalHandoffClaimV1>,
    pub admission: NativeAdmission,
    pub prompt: String,
    pub context_query: Option<String>,
}

/// Explicit host composition of existing live owners. It cannot create an
/// invocation provider or Observer, and does not accept replacement signatures
/// or caller-manufactured canonical binding fields.
pub struct NativeCanonicalLearningComposerV1 {
    runtime: SharedTerminalRuntimeHandleV1,
    policy_id: Sha256Digest,
    observer: UnixNativeTerminalObserverV1,
    timeout: Duration,
}

impl NativeCanonicalLearningComposerV1 {
    pub fn new(
        runtime: SharedTerminalRuntimeHandleV1,
        policy_id: Sha256Digest,
        observer: UnixNativeTerminalObserverV1,
        timeout: Duration,
    ) -> Result<Self> {
        if timeout.is_zero() || timeout > Duration::from_secs(30) {
            return Err(
                "canonical learning timeout must be positive and at most 30 seconds".into(),
            );
        }
        Ok(Self {
            runtime,
            policy_id,
            observer,
            timeout,
        })
    }

    pub async fn run(
        &self,
        driver: &AppServerModelDriver,
        control: &mut DurableInferenceControl,
        request: NativeCanonicalLearningRunV1,
        cancellation: &CancellationToken,
    ) -> Result<NativeDurableLearningRunOutputV1> {
        let ready = request.claim.ready();
        if request.claim.request_id().as_str() != request.admission.request_id
            || ready.original().owner() != &driver.config.agent_id
            || ready.original().spawn_generation() != driver.config.generation
        {
            return Err("canonical learning claim does not match the worker request owner".into());
        }
        if driver.turn_start_authorizer.is_none() {
            return Err("canonical learning requires the existing FinalUse authorizer".into());
        }
        let run = ready.run_receipt();
        let envelope = &ready.prepared().envelope;
        let learning = NativeDurableTerminalLearningV1::new(
            self.runtime.clone(),
            self.policy_id.clone(),
            ready.original().original().clone(),
            self.observer.clone(),
            self.timeout,
        )?;
        let request = NativeIntelligenceLearningRunV1 {
            admission: request.admission,
            prompt: request.prompt,
            context_query: request.context_query,
            intelligence: NativeIntelligenceRunBinding {
                run_id: run.run_id.clone(),
                expected_revision: run.revision,
                context_digest: envelope.context_receipt_digest.to_string(),
                envelope_digest: envelope.envelope_digest.to_string(),
            },
        };
        // The original driver reserves/journals first, checks current Agentd and
        // FinalUse at dispatch, and never dispatches a resumed native request.
        // The retaining owner keeps the claim even if this future is dropped.
        driver
            .run_intelligence_with_durable_learning(control, request, Some(&learning), cancellation)
            .await
    }
}
