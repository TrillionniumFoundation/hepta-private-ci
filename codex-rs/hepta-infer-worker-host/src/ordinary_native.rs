//! Only a post-admission, single-consumer handoff enters the existing
//! authorized worker. The worker reports physical status and capture separately.
use super::NativeAppendTraceV1;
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
    bound_provider: std::sync::Weak<AgentdOrdinaryProviderV1>,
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
        let bound_provider = Arc::downgrade(&provider);
        let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> = provider;
        let bootstrap = compose(Arc::clone(&provider));
        if !Arc::ptr_eq(&provider,&bootstrap.invocation_provider) {
            return Err("bootstrap substituted native handoff provider".into());
        }
        let runtime = bootstrap.shared_terminal.paired_handle();
        bootstrap_agentd_intelligence_v1(agentd, bootstrap)?;
        Ok(Self { bound_provider, driver, config, runtime, turns })
    }

    /// Run this outside Agentd's own request task. Admission and enqueue do
    /// not acknowledge a model call, a ledger append or a positive evaluation.
    pub async fn run_next(
        &mut self,
        control: &mut DurableInferenceControl,
        cancellation: &CancellationToken,
    ) -> Result<NativeDurableLearningRunOutputV1> {
        self.run_next_detailed(control, cancellation).await.map(|(out, _)| out)
    }

    pub async fn run_next_detailed(
        &mut self,
        control: &mut DurableInferenceControl,
        cancellation: &CancellationToken,
    ) -> Result<(NativeDurableLearningRunOutputV1, NativeAppendTraceV1)> {
        let turn = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err("native worker cancelled".into()),
            value = self.turns.recv() => value.ok_or("ordinary owner closed")?,
        };
        self.execute_turn(turn, control, cancellation).await
    }

    async fn execute_turn(
        &mut self,
        turn: AgentdAdmittedTurnV1,
        control: &mut DurableInferenceControl,
        cancellation: &CancellationToken,
    ) -> Result<(NativeDurableLearningRunOutputV1, NativeAppendTraceV1)> {
        let (expected_revision,context,envelope,prompt,decision,guard) = turn.into_local_turn(
            &self.driver.config.agent_id.to_string(),
            self.driver.config.generation,
            self.config.model_tuple,
        )?;
        guard.require_current(&self.config.model)?;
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
        let actual = &self.driver.config;
        let authorizer = GuardedAuthorizer {
            inner:self.driver.turn_start_authorizer.clone().ok_or("missing native authorizer")?,
            guard, model:actual.model.clone(),
        };
        let driver=AppServerModelDriver {
            config:super::NativeWorkerConfig {
                agentd_socket:actual.agentd_socket.clone(), agent_id:actual.agent_id.clone(),
                generation:actual.generation, model:actual.model.clone(), timeout:actual.timeout,
            },
            observation_owner:self.driver.observation_owner.clone(),
            turn_start_authorizer:Some(Arc::new(authorizer)),
        };
        driver.run_intelligence_with_durable_learning_detailed(
            control,request,Some(&learning),cancellation,
        ).await
    }
}

struct GuardedAuthorizer {
    inner:Arc<dyn super::TurnStartAuthorizer>,
    guard:codex_hepta_agentd::AgentdPromptGuardV1,
    model:String,
}

impl super::TurnStartAuthorizer for GuardedAuthorizer {
    fn claim<'a>(
        &'a self, binding: codex_hepta_contracts::FinalUseBinding,
    ) -> super::TurnStartAuthorityFuture<'a> {
        Box::pin(async move {
            self.guard.require_current(&self.model)?;
            self.inner.claim(binding).await
        })
    }

    fn recheck_prompt(&self, model:&str) -> Result<()> {
        self.inner.recheck_prompt(model)?;
        self.guard.require_current(model)?;
        Ok(())
    }
}

/// No derived "success" bit. Preserve both physical and observation states.
/// Per-turn errors do not become a second enqueue or an inferred Outcome.
pub struct OrdinaryNativeReportV1 {
    pub run_id: String,
    pub result: Result<NativeDurableLearningRunOutputV1>,
}

impl OrdinaryNativeWorkerV1 {
    /// A consuming entry for a deployment that has already bound real owners
    /// through Self::bind. Keep the sole journal owner on this worker. The
    /// local report acceptor must be bounded, nonblocking and fail on loss.
    pub async fn serve<R>(
        self,
        agentd: AgentdConfig,
        arg0_paths: codex_hepta_agentd::AgentdArg0PathsV1,
        control: DurableInferenceControl,
        mut report: R,
    ) -> std::result::Result<(), codex_hepta_agentd::AgentdError>
    where
        R: FnMut(OrdinaryNativeReportV1) -> std::result::Result<(), codex_hepta_agentd::AgentdError>
            + Send + 'static,
    {
        self.serve_detailed(
            agentd, arg0_paths, control, move |old, _| report(old),
        ).await
    }

    /// Reports the live-only trace alongside the original unmodified result.
    pub async fn serve_detailed<R>(
        mut self,
        agentd: AgentdConfig,
        arg0_paths: codex_hepta_agentd::AgentdArg0PathsV1,
        mut control: DurableInferenceControl,
        mut report: R,
    ) -> std::result::Result<(), codex_hepta_agentd::AgentdError>
    where
        R: FnMut(OrdinaryNativeReportV1, NativeAppendTraceV1) -> std::result::Result<(), codex_hepta_agentd::AgentdError>
            + Send + 'static,
    {
        let provider = self.bound_provider.upgrade().ok_or_else(|| {
            codex_hepta_agentd::AgentdError::Invalid("ordinary provider was dropped".into())
        })?;
        codex_hepta_agentd::run_ordinary_agentd_v1(
            agentd, arg0_paths, provider, move |cancellation| async move {
                loop {
                    let turn = tokio::select! {
                        biased;
                        _ = cancellation.cancelled() => return Ok(()),
                        turn = self.turns.recv() => turn.ok_or_else(|| {
                            codex_hepta_agentd::AgentdError::Protocol(
                                "ordinary handoff channel closed".into(),
                            )
                        })?,
                    };
                    let run_id = turn.run_id().to_string();
                    let (result, trace) = match self.execute_turn(turn, &mut control, &cancellation).await {
                        Ok((out, trace)) => (Ok(out), trace),
                        Err(error) => (Err(error), NativeAppendTraceV1::unavailable()),
                    };
                    report(OrdinaryNativeReportV1 { run_id, result }, trace)?;
                }
            },
        ).await
    }
}
