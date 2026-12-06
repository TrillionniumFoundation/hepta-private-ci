//! Real control transport with owner-local SQLite and explicit test readiness.
//! App Server startup is outside this fixture's scope; the production control
//! decoder, same-user peer check, generation checks and effect handlers run.
use super::AgentdAutomationEffectHost;
use super::tests::Fixture;
use crate::AgentdClient;
use crate::AgentdControlServer;
use crate::AgentdError;
use crate::AgentdState;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_memory::CognitiveStore;
use std::sync::Arc;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

pub(super) struct ControlHarness {
    pub(super) client: AgentdClient,
    pub(super) state: Arc<AgentdState>,
    cancellation: CancellationToken,
    task: Option<JoinHandle<Result<(), AgentdError>>>,
}

impl ControlHarness {
    pub(super) async fn start(
        fixture: &Fixture,
        host: AgentdAutomationEffectHost,
    ) -> anyhow::Result<Self> {
        let registry = fixture.registry.clone();
        let record = registry.load_agent(&fixture.identity.agent_id)?;
        if record.lifecycle.generation == 0 {
            registry.compare_and_transition(
                &fixture.identity.agent_id,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )?;
        }
        let state = Arc::new(AgentdState::new(
            fixture.identity.clone(),
            registry.clone(),
            /*event_capacity*/ 16,
        )?);
        state.attach_cognitive_store(Arc::new(
            CognitiveStore::open(&fixture.identity.layout).await?,
        ))?;
        state.attach_automation_store(fixture.store.clone())?;
        // Freeze the configured effect authority's actual durable revocation
        // head before opening this fixture's control admission.
        host.refresh_revocations()?;
        state.attach_automation_effect_host(Arc::new(host))?;
        let record = registry.load_agent(&fixture.identity.agent_id)?;
        if record.lifecycle.generation == fixture.identity.spawn_generation {
            registry.compare_and_transition(
                &fixture.identity.agent_id,
                fixture.identity.spawn_generation,
                AgentLifecycle::Running,
            )?;
        }
        state.refresh_generation()?;
        state.mark_runtime_prerequisites_ready()?;
        state.mark_app_server_ready()?;
        let cancellation = CancellationToken::new();
        let server = AgentdControlServer::bind(
            fixture.identity.control_socket.clone(),
            Arc::clone(&state),
            cancellation.clone(),
        )
        .await?;
        let task = tokio::spawn(server.run());
        let client = AgentdClient::new(
            fixture.identity.control_socket.clone(),
            fixture.identity.agent_id.clone(),
            fixture.identity.spawn_generation,
        )?;
        assert!(client.health().await?.ready);
        Ok(Self {
            client,
            state,
            cancellation,
            task: Some(task),
        })
    }

    pub(super) fn close_admission(&self) -> Result<(), AgentdError> {
        self.state.mark_draining()
    }

    pub(super) async fn shutdown(mut self) -> anyhow::Result<()> {
        self.cancellation.cancel();
        if let Some(task) = self.task.take() {
            task.await??;
        }
        Ok(())
    }
}

impl Drop for ControlHarness {
    fn drop(&mut self) {
        self.cancellation.cancel();
    }
}
