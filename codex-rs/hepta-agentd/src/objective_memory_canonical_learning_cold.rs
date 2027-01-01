//! Cold recovery after caller retirement or a complete supervised host restart.
//! A host restart also closes the original policy and Ledger before recovery.
use std::fs::OpenOptions;
use std::sync::atomic::Ordering;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;

use codex_app_server::AppServerObjectiveTurnOwnerV1;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use pretty_assertions::assert_eq;

use super::super::super::super::ranking_count;
use super::super::Fixture;
use super::super::InputFixture;
use super::super::Runtime;
use super::super::attach;
use super::*;

pub(in super::super) enum ColdRestartCut {
    Graceful,
    AfterAppend,
}

enum RestartOwners {
    Caller,
    Host,
}

pub(in super::super) struct ColdLearningFixture {
    pub(in super::super) fixture: Fixture,
    pub(in super::super) client: crate::AgentdClient,
    pub(in super::super) handle: SharedTerminalRuntimeHandleV1,
    pub(in super::super) owners: Arc<LearningOwners>,
    pub(in super::super) run_id: String,
    app: Runtime,
    _authority: tempfile::TempDir,
    cancellation: CancellationToken,
    server: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
    runtime_cancellation: CancellationToken,
    runtime_task: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
    ledger_before_restart: Option<[Vec<u8>; 2]>,
}

impl LearningFixture {
    pub(in super::super) async fn reopen_caller(
        self,
        server: &MockServer,
        aborted_after_append: bool,
    ) -> Result<ColdLearningFixture> {
        let cut = if aborted_after_append {
            ColdRestartCut::AfterAppend
        } else {
            ColdRestartCut::Graceful
        };
        self.reopen(server, cut, RestartOwners::Caller).await
    }

    pub(in super::super) async fn reopen_host(
        self,
        server: &MockServer,
        cut: ColdRestartCut,
    ) -> Result<ColdLearningFixture> {
        self.reopen(server, cut, RestartOwners::Host).await
    }

    async fn reopen(
        self,
        server: &MockServer,
        cut: ColdRestartCut,
        scope: RestartOwners,
    ) -> Result<ColdLearningFixture> {
        let completed_rankings = self
            .completed_rankings
            .ok_or_else(|| anyhow::anyhow!("actual Completed ranking baseline absent"))?;
        assert_eq!(
            ranking_count(&self.generation),
            completed_rankings,
            "recovery and replay preserve the actual Completed ranking baseline"
        );
        let LearningFixture {
            base,
            generation,
            completed_rankings: _,
            owners,
            handle,
            artifact_configuration_time,
            append_pause: _,
            cancellation: runtime_cancellation,
            task,
        } = self;
        if matches!(cut, ColdRestartCut::AfterAppend) {
            task.abort();
            let error = task
                .await
                .expect_err("actual actor interrupted after its committed append");
            anyhow::ensure!(error.is_cancelled(), "actual task cancellation boundary");
        } else {
            runtime_cancellation.cancel();
            task.await??;
        }
        drop(handle);
        let old_rankings = ranking_count(&generation);
        assert_eq!(
            old_rankings, completed_rankings,
            "retiring the caller adds no ranked Memory read"
        );
        let FullFixture {
            agentd,
            app,
            observed,
            adapters,
            thread: _,
            _memory,
            _host,
        } = base;
        assert_eq!(observed.build_calls.load(Ordering::SeqCst), 1);
        assert_eq!(observed.plan_calls.load(Ordering::SeqCst), 1);
        app.client.shutdown().await?;
        drop(app.evidence);
        drop(_host);
        drop(_memory);
        drop(adapters);
        drop(observed);
        assert_eq!(
            ranking_count(&generation),
            completed_rankings,
            "the old ranker remains at its Completed baseline until retirement"
        );
        drop(generation);
        let InputFixture {
            _fixture,
            _authority,
            owner,
            request,
            client,
            cancellation,
            server: old_server,
        } = agentd;
        cancellation.cancel();
        old_server.await??;
        drop(client);
        drop(owner);
        let Fixture {
            _temp,
            state,
            mut config,
            cognitive,
            registry,
            key,
            trust_file,
            checkpoint_file,
        } = _fixture;
        let identity = state.identity().clone();
        let old_state = Arc::downgrade(&state);
        let old_prompt = Arc::downgrade(&state.prompt_pipeline_owner().runtime_owner());
        drop(state);
        if matches!(scope, RestartOwners::Host) {
            drop(config.take());
        }
        anyhow::ensure!(old_state.upgrade().is_none(), "old Agentd owner retired");
        anyhow::ensure!(old_prompt.upgrade().is_none(), "old Prompt writer retired");
        let cognitive = Arc::try_unwrap(cognitive)
            .map_err(|_| anyhow::anyhow!("old Memory store still has a live owner"))?;
        cognitive.close().await;
        let (identity, owners, config, restarted_generation, ledger_before_restart) = match scope {
            RestartOwners::Caller => (identity, owners, config, None, None),
            RestartOwners::Host => {
                let old_host = Arc::downgrade(&owners.host);
                let old_ledger = Arc::downgrade(&owners.learning);
                let LearningOwners {
                    root,
                    signing,
                    host,
                    learning,
                    profile,
                    original: decision,
                } = Arc::try_unwrap(owners).map_err(|_| {
                    anyhow::anyhow!("old provider still retains the learning owners")
                })?;
                drop((host, learning));
                anyhow::ensure!(
                    old_host.upgrade().is_none(),
                    "old product host fully retired"
                );
                anyhow::ensure!(
                    old_ledger.upgrade().is_none(),
                    "old Ledger writer fully retired"
                );
                let path = root.path().join("learning");
                let physical = super::super::recovery_support::ledger_bytes(&path)?;
                let mut lifecycle = registry.load_agent(&identity.agent_id)?.lifecycle;
                assert_eq!(lifecycle.lifecycle, AgentLifecycle::Running);
                for requested in [
                    AgentLifecycle::Draining,
                    AgentLifecycle::Stopped,
                    AgentLifecycle::Starting,
                ] {
                    lifecycle = registry.compare_and_transition(
                        &identity.agent_id,
                        lifecycle.generation,
                        requested,
                    )?;
                }
                let generation = lifecycle.generation;
                anyhow::ensure!(
                    generation > identity.spawn_generation,
                    "actual new Fleet incarnation"
                );
                let open = |name| {
                    OpenOptions::new()
                        .read(true)
                        .write(true)
                        .open(path.join(name))
                };
                let binding =
                    Digest32::of_bytes(b"qualification.canonical-output.original-ledger.v1");
                let witness = LedgerWitnessStore::recover(open("witness")?, binding)?;
                let frontier = witness.frontier()?;
                let recovery = if frontier.anchor.sequence == 0 {
                    LedgerRecovery::Unacknowledged
                } else {
                    LedgerRecovery::Acknowledged(frontier.anchor)
                };
                let maximum_records = 64;
                let ledger =
                    DurableLedger::recover(open("ledger")?, binding, maximum_records, recovery)?;
                let parent = owners::open_directory(&path)?;
                let writer = LedgerWriter::from_durable(
                    ledger,
                    witness,
                    signing.activated_trust.clone(),
                    &parent,
                    &parent,
                )?;
                let learning = Arc::new(crate::IntuitionPolicyLearningSink::new(writer));
                let host = Arc::new(crate::AgentdIntuitionPolicyHostV1::new_product(
                    identity.agent_id.clone(),
                    generation,
                    Arc::clone(&signing.verifier),
                    super::super::policy::pins(&profile)?,
                    Arc::clone(&learning),
                )?);
                let config = crate::AgentdConfig::load(
                    identity.fleet_root.clone(),
                    identity.agent_id.clone(),
                    generation,
                    identity.layout.home_root().to_path_buf(),
                    identity.layout.run_root().to_path_buf(),
                    identity.layout.home_root().to_path_buf(),
                    identity.workspace.clone(),
                )?
                .with_intuition_policy_host(Arc::clone(&host))?;
                let identity = config.identity().clone();
                let owners = Arc::new(LearningOwners {
                    root,
                    signing,
                    host,
                    learning,
                    profile,
                    original: decision,
                });
                (
                    identity,
                    owners,
                    Some(Arc::new(std::sync::Mutex::new(config))),
                    Some(generation),
                    Some(physical),
                )
            }
        };
        let state = Arc::new(crate::AgentdState::new_with_intuition_profile(
            identity,
            registry.clone(),
            16,
            ServingProfile::Production,
        )?);
        if restarted_generation.is_none() {
            state.refresh_generation()?;
        }
        let cognitive = Arc::new(DurableCognitiveStore::open(&state.identity().layout).await?);
        state.attach_cognitive_store(Arc::clone(&cognitive))?;
        state.mark_runtime_prerequisites_ready()?;
        anyhow::ensure!(
            state.intuition_policy.set(Arc::clone(&owners.host)).is_ok(),
            "independently configured product policy writer"
        );
        let ingress = crate::authbus_ingress::TextIngress::open(
            state.identity(),
            trust_file.clone(),
            checkpoint_file.clone(),
        )
        .await?;
        anyhow::ensure!(
            state.authbus.set(Arc::new(ingress)).is_ok(),
            "fresh SQLite ingress owner"
        );
        let fixture = Fixture {
            _temp,
            state,
            config,
            cognitive,
            registry,
            key,
            trust_file,
            checkpoint_file,
        };
        let memory = Arc::new(
            ObjectiveMemoryInputOwnerV1::new(2).map_err(|error| anyhow::anyhow!("{error:?}"))?,
        );
        let host = Arc::new(
            AppServerObjectiveTurnOwnerV1::new(memory.host())
                .map_err(|error| anyhow::anyhow!("{error:?}"))?,
        );
        anyhow::ensure!(
            fixture
                .state
                .objective_memory_input_host
                .set(memory.host())
                .is_ok(),
            "new actual input host"
        );
        anyhow::ensure!(
            fixture
                .state
                .objective_turn_owner
                .set(Arc::clone(&host))
                .is_ok(),
            "new actual App Server owner"
        );
        let resource = GenerationFixture::load()?;
        let prompt = fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner()
            .host()?;
        let app = Runtime::start_for_model(
            fixture.state.identity(),
            server,
            host.host(),
            prompt,
            &resource.selection.provider_id,
            &resource.selection.model,
        )
        .await?;
        fixture.state.mark_app_server_ready()?;
        if let Some(generation) = restarted_generation {
            fixture.registry.compare_and_transition(
                &fixture.state.identity().agent_id,
                generation,
                AgentLifecycle::Running,
            )?;
            fixture.state.refresh_generation()?;
        }
        let objective = Arc::new(crate::AgentdObjectiveInputOwnerV1::new(
            fixture.state.identity().agent_id.clone(),
            fixture.state.identity().spawn_generation,
            crate::ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )?);
        let (client, cancellation, control) = attach(&fixture, objective).await;
        let objective = fixture
            .state
            .objective_runtime
            .get()
            .ok_or_else(|| anyhow::anyhow!("actual reopened Objective journal"))?;
        objective
            .reconcile(
                &fixture.state,
                fixture.state.current_generation()?,
                crate::authbus_ingress::now_ms()?,
            )
            .await?;
        let run = client
            .run_status(request.body.run_id.clone())
            .await?
            .ok_or_else(|| anyhow::anyhow!("original cold projection"))?;
        assert_eq!(run.phase, crate::AgentRunPhase::Indeterminate);
        assert!(!run.terminal_observed);
        assert!(
            fixture.state.cognitive_ranker.get().is_none(),
            "no adopted old model owner"
        );
        let replay = AgentdSharedReplayHostV1::new(
            Arc::clone(&fixture.cognitive),
            FederationConsumerAccess::new(
                fixture.state.identity().agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&fixture.state.identity().workspace),
            ),
            "canonical.output".into(),
            fixture.state.identity().agent_id.clone(),
        )?;
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            fixture.state.identity().agent_id.clone(),
            fixture.state.identity().spawn_generation,
            replay,
            Arc::clone(&owners.learning),
            original(owners::reopen_artifact_owner(
                &owners.root.path().join("artifacts"),
                artifact_configuration_time,
                crate::authbus_ingress::now_ms()?,
                None,
            ))?,
            1,
        )?;
        let mut fixture = fixture;
        let config = fixture
            .config
            .take()
            .ok_or_else(|| anyhow::anyhow!("original Config"))?;
        let mut config = Arc::try_unwrap(config)
            .map_err(|_| anyhow::anyhow!("original Config remains shared"))?
            .into_inner()
            .map_err(|_| anyhow::anyhow!("original Config mutex poisoned"))?
            .with_shared_terminal_runtime(bootstrap)?;
        let runtime = config
            .take_shared_terminal_runtime()
            .ok_or_else(|| anyhow::anyhow!("one recovered caller runtime"))?;
        fixture.config = Some(Arc::new(std::sync::Mutex::new(config)));
        let runtime_cancellation = CancellationToken::new();
        let runtime_task =
            tokio::spawn(runtime.run(Arc::clone(&fixture.state), runtime_cancellation.clone()));
        Ok(ColdLearningFixture {
            fixture,
            client,
            handle,
            owners,
            run_id: request.body.run_id,
            app,
            _authority,
            cancellation,
            server: control,
            runtime_cancellation,
            runtime_task,
            ledger_before_restart,
        })
    }
}

impl ColdLearningFixture {
    pub(in super::super) fn cancel_runtime(&self) {
        self.runtime_cancellation.cancel();
    }

    pub(in super::super) async fn stop(self) -> Result<()> {
        let Self {
            fixture,
            client,
            handle,
            owners,
            run_id: _,
            app,
            _authority,
            cancellation,
            server,
            runtime_cancellation,
            runtime_task,
            ledger_before_restart,
        } = self;
        runtime_cancellation.cancel();
        runtime_task.await??;
        drop(handle);
        app.client.shutdown().await?;
        drop(app.evidence);
        cancellation.cancel();
        server.await??;
        drop(client);
        if let Some(before) = ledger_before_restart {
            let Fixture {
                _temp,
                state,
                config,
                cognitive,
                registry: _,
                key: _,
                trust_file: _,
                checkpoint_file: _,
            } = fixture;
            let old_state = Arc::downgrade(&state);
            let old_prompt = Arc::downgrade(&state.prompt_pipeline_owner().runtime_owner());
            drop((state, config));
            anyhow::ensure!(
                old_state.upgrade().is_none(),
                "recovered Agentd owner retired"
            );
            anyhow::ensure!(
                old_prompt.upgrade().is_none(),
                "recovered Prompt writer retired"
            );
            let cognitive = Arc::try_unwrap(cognitive)
                .map_err(|_| anyhow::anyhow!("recovered Memory store still has a live owner"))?;
            cognitive.close().await;
            let old_host = Arc::downgrade(&owners.host);
            let old_ledger = Arc::downgrade(&owners.learning);
            let LearningOwners {
                root,
                host,
                learning,
                ..
            } = Arc::try_unwrap(owners)
                .map_err(|_| anyhow::anyhow!("recovered learning owners remain shared"))?;
            drop((host, learning));
            anyhow::ensure!(
                old_host.upgrade().is_none(),
                "recovered product host retired"
            );
            anyhow::ensure!(
                old_ledger.upgrade().is_none(),
                "recovered Ledger writer retired"
            );
            // Windows can reject separate-handle reads while the owner is locked.
            // Both snapshots are taken only after all original writers retire.
            let after =
                super::super::recovery_support::ledger_bytes(&root.path().join("learning"))?;
            assert_eq!(
                after, before,
                "cold recovery and readonly reconciliation change neither original durable file"
            );
        }
        Ok(())
    }
}
