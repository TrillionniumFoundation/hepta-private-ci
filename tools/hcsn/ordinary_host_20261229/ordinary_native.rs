//! Only a post-admission, single-consumer handoff enters the existing
//! authorized worker. The worker reports physical status and capture separately.
use std::sync::Arc;
use std::time::Duration;
use codex_hepta_agentd::{
    AgentdAdmittedTurnV1, AgentdConfig, AgentdOrdinaryOwnerV1, AgentdOrdinaryProviderV1,
    AgentdIntelligenceBootstrapV1, AgentdIntelligenceInvocationProviderV1,
    SharedTerminalRuntimeHandleV1, bootstrap_agentd_intelligence_v1,
};
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_types::Digest32;
use tokio::sync::mpsc;
use tokio_util::sync::CancellationToken;
use super::{
    AppServerModelDriver, NativeAdmission, NativeDurableLearningRunOutputV1,
    NativeDurableTerminalLearningV1, NativeIntelligenceLearningRunV1,
    NativeIntelligenceRunBinding, Result, UnixNativeTerminalObserverV1,
};

/// Trusted host configuration only. Pins must come from the current model
/// and source-policy owners, never from the ObjectiveStart request.
pub struct OrdinaryNativeConfigV1 {
    pub model: String,
    pub model_tuple: Digest32,
    pub policy_id: Sha256Digest,
    pub observer: UnixNativeTerminalObserverV1,
    pub observer_timeout: Duration,
    pub maximum_in_flight: usize,
}

pub struct OrdinaryNativeWorkerV1 {
    driver: AppServerModelDriver,
    config: OrdinaryNativeConfigV1,
    runtime: SharedTerminalRuntimeHandleV1,
    turns: mpsc::Receiver<AgentdAdmittedTurnV1>,
}

impl OrdinaryNativeWorkerV1 {
    /// Install the actual provider, policy, runner and terminal owner atomically.
    /// The runtime handle is derived from the very bootstrap being installed.
    pub fn bind(
        driver: AppServerModelDriver,
        config: OrdinaryNativeConfigV1,
        agentd: &mut AgentdConfig,
        owner: Arc<dyn AgentdOrdinaryOwnerV1>,
        compose: impl FnOnce(Arc<dyn AgentdIntelligenceInvocationProviderV1>)
            -> AgentdIntelligenceBootstrapV1,
    ) -> Result<Self> {
        let identity = agentd.identity();
        if identity.agent_id != driver.config.agent_id
            || identity.spawn_generation != driver.config.generation
            || identity.control_socket != driver.config.agentd_socket
            || driver.turn_start_authorizer.is_none()
            || config.model != driver.config.model
            || config.model_tuple.is_zero()
            || config.observer_timeout.is_zero()
            || config.observer_timeout > Duration::from_secs(30)
        {
            return Err("ordinary worker prerequisites not satisfied".into());
        }
        let (provider,turns) = AgentdOrdinaryProviderV1::bind(owner,config.maximum_in_flight)?;
        let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> = provider;
        let bootstrap = compose(Arc::clone(&provider));
        if !Arc::ptr_eq(&provider,&bootstrap.invocation_provider) {
            return Err("bootstrap substituted native handoff provider".into());
        }
        let runtime = bootstrap.shared_terminal.paired_handle();
        bootstrap_agentd_intelligence_v1(agentd, bootstrap)?;
        Ok(Self { driver, config, runtime, turns })
    }

    /// Run this outside Agentd's own request task. Admission and enqueue do
    /// not acknowledge a model call, a ledger append or a positive evaluation.
    pub async fn run_next(
        &mut self,
        control: &mut DurableInferenceControl,
        cancellation: &CancellationToken,
    ) -> Result<NativeDurableLearningRunOutputV1> {
        let turn = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err("native worker cancelled".into()),
            value = self.turns.recv() => value.ok_or("ordinary owner closed")?,
        };
        let (expected_revision,context,envelope,prompt,decision) = turn.into_local_turn(
            &self.driver.config.agent_id.to_string(),
            self.driver.config.generation,
            self.config.model_tuple,
        )?;
        let run_id = decision.decision.episode_id.to_string();
        let intelligence = NativeIntelligenceRunBinding {
            run_id:run_id.clone(),
            expected_revision,
            context_digest:context.to_string(),
            envelope_digest:envelope.to_string(),
        };
        let request = NativeIntelligenceLearningRunV1 {
            admission: NativeAdmission {
                request_id: run_id,
                maximum_in_flight:self.config.maximum_in_flight,
            },
            prompt,
            context_query:None,
            intelligence,
        };
        let learning = NativeDurableTerminalLearningV1::new(
            self.runtime.clone(), self.config.policy_id.clone(), decision,
            self.config.observer.clone(), self.config.observer_timeout,
        )?;
        self.driver.run_intelligence_with_durable_learning(
            control,request,Some(&learning),cancellation,
        ).await
    }
}
