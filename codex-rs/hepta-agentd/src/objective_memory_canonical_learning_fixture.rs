//! Actual App Server and production policy share one original learning writer.
//! The Replay grant is explicit and names an actual previously retrieved Memory.

use std::sync::Arc;
use std::sync::OnceLock;

use anyhow::Result;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::StableMemoryId;
use pretty_assertions::assert_eq;
use tokio_util::sync::CancellationToken;
use wiremock::MockServer;

use crate::AgentdSharedReplayHostV1;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::intuition_policy_serving::ServingProfile;

use super::FullFixture;
use super::GenerationFixture;
use super::GenerationProvider;
use super::GenerationState;
use super::Observed;
use super::owner::LearningOwners;
use super::owner::original;
use super::owners;
use super::provider::PolicyProvider;

#[path = "objective_memory_canonical_learning_cold.rs"]
mod cold;
pub(super) use cold::ColdLearningFixture;
pub(super) use cold::ColdRestartCut;

pub(super) struct LearningFixture {
    pub(super) base: FullFixture,
    pub(super) generation: Arc<GenerationState>,
    pub(super) completed_rankings: Option<u64>,
    pub(super) owners: Arc<LearningOwners>,
    pub(super) handle: SharedTerminalRuntimeHandleV1,
    artifact_configuration_time: u64,
    pub(super) append_pause: Option<(Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>)>,
    cancellation: CancellationToken,
    task: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
}

impl LearningFixture {
    pub(super) async fn start(server: &MockServer) -> Result<Self> {
        Self::start_with_append_pause(server, false).await
    }

    pub(super) async fn start_with_append_pause(server: &MockServer, pause: bool) -> Result<Self> {
        let resource = Arc::new(GenerationFixture::load()?);
        let generation = Arc::new(GenerationState::new(Arc::clone(&resource), false));
        let observed = Arc::new(Observed::default());
        let slot = Arc::new(OnceLock::new());
        let setup_slot = Arc::clone(&slot);
        let provider_slot = Arc::clone(&slot);
        let captured = Arc::clone(&observed);
        let captured_generation = Arc::clone(&generation);
        let mut base = FullFixture::start_original_with_setup(
            server,
            observed,
            move |inner| {
                Arc::new(PolicyProvider {
                    inner: GenerationProvider {
                        inner,
                        observed: captured,
                        generation: captured_generation,
                    },
                    owners: provider_slot,
                })
            },
            Some((&resource.selection.provider_id, &resource.selection.model)),
            ServingProfile::Production,
            move |state, config, request| {
                let owners = LearningOwners::new(state, config, request, &super::profile_json())
                    .expect("real independent product trust and original Config");
                assert!(setup_slot.set(owners).is_ok(), "one setup");
            },
        )
        .await?;
        let owners = Arc::clone(slot.get().ok_or_else(|| anyhow::anyhow!("actual owners"))?);
        let identity = base.agentd._fixture.state.identity();
        let replay = AgentdSharedReplayHostV1::new(
            Arc::clone(&base.agentd._fixture.cognitive),
            FederationConsumerAccess::new(
                identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            ),
            "canonical.output".into(),
            identity.agent_id.clone(),
        )?;
        let artifact_configuration_time = crate::authbus_ingress::now_ms()?;
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            replay,
            Arc::clone(&owners.learning),
            original(owners::artifact_owner(
                &owners.root.path().join("artifacts"),
                artifact_configuration_time,
            ))?,
            1,
        )?;
        // The same Config enforces original agent and policy-writer identity.
        // Move its sole runtime owner exactly once before sharing the Config.
        let config = base
            .agentd
            ._fixture
            .config
            .take()
            .ok_or_else(|| anyhow::anyhow!("original Config absent"))?;
        let mut config = Arc::try_unwrap(config)
            .map_err(|_| anyhow::anyhow!("original Config already shared"))?
            .into_inner()
            .map_err(|_| anyhow::anyhow!("original Config mutex poisoned"))?
            .with_shared_terminal_runtime(bootstrap)?;
        let runtime = config
            .take_shared_terminal_runtime()
            .ok_or_else(|| anyhow::anyhow!("original runtime owner absent"))?;
        assert!(config.take_shared_terminal_runtime().is_none());
        base.agentd._fixture.config = Some(Arc::new(std::sync::Mutex::new(config)));
        generation.bind_actual_host(&base).await?;
        let append_pause = pause.then(|| runtime.pause_next_retrieval_append_for_test());
        let cancellation = CancellationToken::new();
        let task = tokio::spawn(runtime.run(
            Arc::clone(&base.agentd._fixture.state),
            cancellation.clone(),
        ));
        Ok(Self {
            base,
            generation,
            completed_rankings: None,
            owners,
            handle,
            artifact_configuration_time,
            append_pause,
            cancellation,
            task,
        })
    }

    pub(super) async fn grant_original_memory(&self) -> Result<SharedExperienceUseV1> {
        let observed = self
            .base
            .observed
            .candidates
            .lock()
            .map_err(|_| anyhow::anyhow!("original Memory poisoned"))?
            .clone()
            .ok_or_else(|| anyhow::anyhow!("original retrieved Memory absent"))?;
        assert_eq!(observed.candidates.len(), 2);
        assert_eq!(
            observed.candidate_receipt_digest,
            observed.recompute_candidate_receipt()?
        );
        let item = &observed.candidates[0];
        let identity = self.base.agentd._fixture.state.identity();
        let grant = SharedExperienceGrantV1 {
            memory_id: StableMemoryId::parse(&item.memory_id)
                .map_err(|error| anyhow::anyhow!("{error}"))?,
            memory_revision: item.revision,
            consumer: FederationConsumerAccess::new(
                identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            ),
            purpose: SharedExperiencePurposeV1::Replay {
                parameter_scope: "canonical.output".into(),
                artifact_consumer: identity.agent_id.clone(),
            },
            expires_at_unix_seconds: i64::try_from(crate::authbus_ingress::now_ms()? / 1_000)?
                + 3_600,
        };
        Ok(self
            .base
            .agentd
            ._fixture
            .cognitive
            .grant_shared_experience(
                &CognitiveAccess::agent_private(identity.agent_id.clone()),
                &grant,
                0,
            )
            .await?)
    }

    pub(super) async fn stop(self) -> Result<()> {
        if let Some(completed_rankings) = self.completed_rankings {
            assert_eq!(
                super::ranking_count(&self.generation),
                completed_rankings,
                "recovery and replay add no ranked Memory reads after Completed"
            );
        }
        self.cancellation.cancel();
        self.task.await??;
        self.base.stop().await;
        if let Some(completed_rankings) = self.completed_rankings {
            assert_eq!(
                super::ranking_count(&self.generation),
                completed_rankings,
                "shutdown preserves the original Completed ranking baseline"
            );
        }
        Ok(())
    }
}
