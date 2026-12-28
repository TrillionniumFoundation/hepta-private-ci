//! Public AgentdConfig/run composition; no private AgentdState test export.
use std::fs::Permissions;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_utils_absolute_path::AbsolutePathBuf;

use crate::TestResult;
use crate::effect;
use crate::observer::Observer;
use crate::owners::Signing;
use crate::owners::digest;
use crate::owners::{self};

#[path = "native_canonical_provider.rs"]
mod canonical;
#[path = "native_policy_handoff.rs"]
pub(super) mod handoff;
#[path = "native_capture_policy.rs"]
mod policy;
#[path = "native_provider_wait.rs"]
pub(super) mod provider_wait;

#[derive(Clone, Copy)]
enum AdmissionMode {
    Compatibility,
    Canonical,
    CanonicalLearning,
}

pub(super) struct DriverHost {
    pub root: tempfile::TempDir,
    pub identity: AgentdIdentity,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub signing: Arc<Signing>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub source: Arc<CognitiveStore>,
    pub policy_owner: Option<Arc<AgentdIntuitionPolicyOwnerV1>>,
    canonical_provider: Option<Arc<canonical::Provider>>,
    pub policy: Sha256Digest,
    pub original: NativeTerminalDecisionV1,
    pub objective_admission: Option<codex_hepta_agent_protocol::ObjectiveRunAdmission>,
    policy_host: Arc<AgentdIntuitionPolicyHostV1>,
    pub intelligence: NativeIntelligenceRunBinding,
    pub driver: AppServerModelDriver,
    registry: FleetRegistry,
    runtime: tokio::task::JoinHandle<Result<(), AgentdError>>,
    issuer: tokio::task::JoinHandle<TestResult<()>>,
}

impl DriverHost {
    pub async fn start(base_url: &str) -> TestResult<Self> {
        Self::start_with_admission(
            base_url,
            AdmissionMode::Compatibility,
            /*deadline*/ None,
        )
        .await
    }

    pub async fn start_canonical(base_url: &str) -> TestResult<Self> {
        Self::start_with_admission(base_url, AdmissionMode::Canonical, /*deadline*/ None).await
    }

    pub async fn start_canonical_learning(base_url: &str) -> TestResult<Self> {
        Self::start_with_admission(
            base_url,
            AdmissionMode::CanonicalLearning,
            /*deadline*/ None,
        )
        .await
    }

    pub async fn start_canonical_learning_with_deadline(
        base_url: &str,
        deadline: &str,
    ) -> TestResult<Self> {
        Self::start_with_admission(base_url, AdmissionMode::CanonicalLearning, Some(deadline)).await
    }

    async fn start_with_admission(
        base_url: &str,
        admission: AdmissionMode,
        deadline: Option<&str>,
    ) -> TestResult<Self> {
        // The Observer requires protected socket ancestry even under a
        // group-writable umask.
        let mut fixture = tempfile::Builder::new();
        fixture
            .prefix("ncap")
            .permissions(Permissions::from_mode(0o700));
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000032")?;
        let socket_tmp = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR").map(PathBuf::from);
        if socket_tmp.as_ref().is_some_and(|path| !path.is_absolute()) {
            return Err("HEPTA_TEST_SOCKET_TMPDIR must be an absolute directory".into());
        }
        // On Linux, Bazel may put TMPDIR under writable scratch ancestors
        // that the production Observer correctly rejects. The root-owned
        // sticky system directory also keeps the Darwin socket path short.
        #[cfg(any(target_os = "linux", target_os = "macos"))]
        let root = if let Some(socket_tmp) = socket_tmp.as_deref() {
            fixture.tempdir_in(socket_tmp)?
        } else {
            // Keep the existing native-capture override when no common socket
            // root was requested.
            let fixture_root = std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR");
            #[cfg(target_os = "linux")]
            let fixture_root =
                fixture_root.or_else(|| std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR"));
            fixture.tempdir_in(
                fixture_root
                    .as_deref()
                    .map_or_else(|| Path::new("/tmp"), Path::new),
            )?
        };
        #[cfg(not(any(target_os = "linux", target_os = "macos")))]
        let root = if let Some(socket_tmp) = socket_tmp.as_deref() {
            fixture.tempdir_in(socket_tmp)?
        } else {
            let root = fixture.tempdir()?;
            let fleet = HeptaFleetRoot::parse(root.path().canonicalize()?.join("fleet"))?;
            let layout = fleet.layout().agent(&agent);
            if std::os::unix::net::SocketAddr::from_pathname(layout.app_server_socket()).is_ok() {
                root
            } else {
                fixture.tempdir_in("/tmp")?
            }
        };
        let canonical = root.path().canonicalize()?;
        let fleet_path = canonical.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
        if socket_tmp.is_some() {
            let layout = fleet.layout().agent(&agent);
            let observer_socket = canonical.join("observer-timeout/observer.sock");
            for socket in [
                layout.agentd_control_socket(),
                layout.matrixd_control_socket(),
                layout.app_server_socket(),
                observer_socket.as_path(),
            ] {
                std::os::unix::net::SocketAddr::from_pathname(socket).map_err(|error| {
                    format!(
                        "cannot use socket {}: {error}; select a shorter HEPTA_TEST_SOCKET_TMPDIR",
                        socket.display(),
                    )
                })?;
            }
        }
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let workspace = canonical.join("workspace");
        std::fs::create_dir(&workspace)?;
        let record = registry.register(AgentManifest::new(
            agent.clone(),
            WorkspaceBinding::new(&workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(&agent, 0, AgentLifecycle::Starting)?;
        let config = AgentdConfig::load(
            fleet_path,
            agent.clone(),
            1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )?;
        let identity = config.identity().clone();
        let objective = match admission {
            AdmissionMode::Compatibility => None,
            AdmissionMode::Canonical | AdmissionMode::CanonicalLearning => {
                Some(canonical::objective::ObjectiveFixture::new(deadline)?)
            }
        };
        let now = owners::now_ms()?;
        let (writer, signing) = owners::learning_for_objective(
            &canonical.join("learning"),
            owners::WitnessMode::Writable,
            now,
            objective.as_ref().map_or_else(
                || digest("native-objective"),
                |fixture| fixture.objective_digest,
            ),
            /*max_records*/ 128,
        )?;
        let predecessor = writer.snapshot()?.head_digest;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
        let signing = Arc::new(signing);
        let policy_host = policy::new_host(&identity, Arc::clone(&learning), &signing)?;
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031")?;
        // The real daemon enumerates every physical agent root. Register the
        // source owner before opening its store so the Fleet remains complete.
        let source_workspace = canonical.join("source-workspace");
        std::fs::create_dir(&source_workspace)?;
        let source_record = registry.register(AgentManifest::new(
            source_id,
            WorkspaceBinding::new(&source_workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        let source = Arc::new(CognitiveStore::open(&source_record.layout).await?);
        let consumer = FederationConsumerAccess::new(
            agent.clone(),
            workspace_binding_digest(&identity.workspace),
        );
        let replay = AgentdSharedReplayHostV1::new(
            Arc::clone(&source),
            consumer.clone(),
            "native.terminal".into(),
            agent.clone(),
        )?;
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            agent.clone(),
            1,
            replay,
            Arc::clone(&learning),
            owners::artifact_owner(&canonical.join("artifacts"), now)?,
            4,
        )?;
        let policy_owner = if matches!(admission, AdmissionMode::CanonicalLearning) {
            Some(Arc::new(AgentdIntuitionPolicyOwnerV1::new(Arc::clone(
                &policy_host,
            ))?))
        } else {
            None
        };
        let config = if let Some(owner) = &policy_owner {
            config.with_intuition_policy_owner(Arc::clone(owner))?
        } else {
            config.with_intuition_policy_host(Arc::clone(&policy_host))?
        }
        .with_shared_terminal_runtime(bootstrap)?;
        let (config, canonical_provider) = if let Some(objective) = objective {
            let (config, provider) = canonical::Provider::configure(
                config,
                &canonical,
                objective,
                Arc::clone(&signing),
                Arc::clone(&policy_host),
                predecessor,
                policy_owner.as_ref().map(|owner| {
                    canonical::learning::LearningProvider::new(Arc::clone(owner), handle.clone())
                }),
            )
            .await?;
            (config, Some(provider))
        } else {
            (config, None)
        };
        let policy = seed_replay(&source, &consumer).await?;
        let executable = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
            std::path::PathBuf::from(path)
        } else if codex_utils_cargo_bin::runfiles_available() {
            codex_utils_cargo_bin::resolve_bazel_runfile(
                Some("codex-rs/cli"),
                std::path::Path::new("codex"),
            )?
        } else {
            codex_utils_cargo_bin::cargo_bin("codex")?
        };
        if !executable.is_absolute() || !executable.is_file() {
            return Err("capture test requires a real source-built Codex executable".into());
        }
        std::fs::write(
            identity.home_root.join("config.toml"),
            format!(
                "model = \"mock-model\"\napproval_policy = \"never\"\nsandbox_mode = \"read-only\"\nmodel_provider = \"capture_fixture\"\n[model_providers.capture_fixture]\nname = \"Native capture qualification\"\nbase_url = \"{base_url}/v1\"\nwire_api = \"responses\"\nrequest_max_retries = 0\nstream_max_retries = 0\n"
            ),
        )?;
        codex_utils_home_dir::set_process_codex_home_override(
            AbsolutePathBuf::from_absolute_path(identity.home_root.clone())?,
        )?;
        // Keep the real Agentd future on the fixture LocalSet; do not require
        // the test harness to move it between executor threads on ARM.
        let mut runtime = tokio::task::spawn_local(codex_hepta_agentd::run(
            config,
            Arg0DispatchPaths {
                codex_self_exe: Some(executable),
                ..Arg0DispatchPaths::default()
            },
        ));
        let client = AgentdClient::new(identity.control_socket.clone(), agent.clone(), 1)?;
        tokio::time::timeout(Duration::from_secs(10), async {
            let mut promoted = false;
            loop {
                if runtime.is_finished() {
                    return Err(format!(
                        "actual Agentd runtime exited: {:?}",
                        (&mut runtime).await
                    )
                    .into());
                }
                if let Ok(health) = client.health().await {
                    if health.promotion_ready && !promoted {
                        registry.compare_and_transition(&agent, 1, AgentLifecycle::Running)?;
                        promoted = true;
                    }
                    if health.ready {
                        return Ok::<(), Box<dyn std::error::Error + Send + Sync>>(());
                    }
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        })
        .await??;
        let (authorizer, issuer) =
            effect::start(&canonical.join("effect"), agent.clone().to_string(), 2).await?;
        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: identity.control_socket.clone(),
            agent_id: agent,
            generation: 1,
            model: "mock-model".into(),
            timeout: Duration::from_secs(20),
        })?
        .with_turn_start_authorizer(Arc::new(authorizer));
        let (original, intelligence, objective_admission) =
            if let Some(provider) = &canonical_provider {
                let (original, intelligence, receipt) = provider.admit(&identity, &handle).await?;
                (original, intelligence, Some(receipt))
            } else {
                let (receipt, intelligence) = admit(
                    &handle,
                    &policy_host,
                    &signing,
                    &identity,
                    &registry,
                    "capture-first",
                )
                .await?;
                (
                    NativeTerminalDecisionV1::try_from(&receipt)?,
                    intelligence,
                    None,
                )
            };
        Ok(Self {
            root,
            identity,
            handle,
            signing,
            learning,
            source,
            policy_owner,
            canonical_provider,
            policy,
            original,
            objective_admission,
            policy_host,
            intelligence,
            driver,
            registry,
            runtime,
            issuer,
        })
    }

    pub fn hold_canonical_request(
        &self,
        run_id: &str,
        sequence: u64,
        expires_at_ms: u64,
        mode: provider_wait::WaitMode,
    ) -> TestResult<(Arc<provider_wait::ProviderWait>, AuthBusObjectiveIngress)> {
        self.canonical_provider
            .as_ref()
            .ok_or("canonical provider absent")?
            .hold_request(&self.identity, run_id, sequence, expires_at_ms, mode)
    }

    pub fn canonical_provider_calls(&self) -> TestResult<usize> {
        Ok(self
            .canonical_provider
            .as_ref()
            .ok_or("canonical provider absent")?
            .calls
            .load(std::sync::atomic::Ordering::SeqCst))
    }

    pub async fn admit_next_canonical(&mut self) -> TestResult<()> {
        self.admit_canonical_run("canonical.native.next", /*sequence*/ 2)
            .await
    }

    pub async fn admit_canonical_run(&mut self, run_id: &str, sequence: u64) -> TestResult<()> {
        let provider = self
            .canonical_provider
            .as_ref()
            .ok_or("canonical provider absent")?;
        let (original, intelligence, receipt) = provider
            .admit_run(&self.identity, &self.handle, run_id, sequence)
            .await?;
        self.original = original;
        self.intelligence = intelligence;
        self.objective_admission = Some(receipt);
        Ok(())
    }

    pub fn prediction_trace(&self) -> TestResult<Vec<canonical::learning::PredictionTrace>> {
        self.canonical_provider
            .as_ref()
            .and_then(|provider| provider.learning.as_ref())
            .ok_or_else(|| "learning provider absent".into())
            .and_then(canonical::learning::LearningProvider::trace)
    }

    pub async fn admit_next(&mut self) -> TestResult<()> {
        let (policy_receipt, intelligence) = admit(
            &self.handle,
            &self.policy_host,
            &self.signing,
            &self.identity,
            &self.registry,
            "capture-recovery",
        )
        .await?;
        self.original = NativeTerminalDecisionV1::try_from(&policy_receipt)?;
        self.objective_admission = None;
        self.intelligence = intelligence;
        Ok(())
    }

    pub fn request(&self) -> NativeIntelligenceLearningRunV1 {
        NativeIntelligenceLearningRunV1 {
            admission: NativeAdmission {
                request_id: format!("{}.physical", self.original.decision.episode_id),
                maximum_in_flight: 1,
            },
            prompt: "Return the qualification response.".into(),
            context_query: None,
            intelligence: self.intelligence.clone(),
        }
    }

    pub async fn learning(
        &self,
        observer: Arc<Observer>,
        timeout: Duration,
    ) -> TestResult<NativeTerminalLearningV1> {
        NativeTerminalLearningV1::from_owner(
            self.handle.clone(),
            self.policy.clone(),
            self.original.decision.episode_id.clone(),
            observer,
            timeout,
            &tokio_util::sync::CancellationToken::new(),
        )
        .await
    }

    pub async fn evict_policy_original(&self) -> TestResult<()> {
        let episode_id = self.original.decision.episode_id.clone();
        let SharedTerminalRuntimeReplyV1::RetainedPolicyDecision(Some(original)) = self
            .handle
            .call(SharedTerminalRuntimeRequestV1::RetainedPolicyDecision {
                episode_id: episode_id.clone(),
            })
            .await?
        else {
            return Err("expected retained product original".into());
        };
        assert_eq!(*original, self.original);
        for index in 0..64 {
            let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = self
                .handle
                .call(SharedTerminalRuntimeRequestV1::Snapshot)
                .await?
            else {
                return Err("expected shared snapshot".into());
            };
            policy::commit(
                &self.policy_host,
                &self.identity,
                &self.signing,
                &format!("retention-{index}"),
                snapshot.head_digest,
            )?;
        }
        let before = self.records().await?;
        assert!(matches!(
            self.handle
                .call(SharedTerminalRuntimeRequestV1::RetainedPolicyDecision { episode_id })
                .await?,
            SharedTerminalRuntimeReplyV1::RetainedPolicyDecision(None),
        ));
        assert_eq!(
            self.records().await?,
            before,
            "missing original is a read-only fact"
        );
        Ok(())
    }

    pub async fn records(&self) -> TestResult<Vec<LedgerRecord>> {
        let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = self
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await?
        else {
            return Err("unexpected Snapshot reply".into());
        };
        Ok(snapshot.records().to_vec())
    }

    pub async fn shutdown(self) {
        self.runtime.abort();
        let _ = self.runtime.await;
        self.issuer.abort();
        let _ = self.issuer.await;
    }
}

async fn admit(
    handle: &SharedTerminalRuntimeHandleV1,
    policy_host: &AgentdIntuitionPolicyHostV1,
    signing: &Signing,
    identity: &AgentdIdentity,
    registry: &FleetRegistry,
    name: &str,
) -> TestResult<(
    AgentdIntuitionDecisionReceiptV2,
    NativeIntelligenceRunBinding,
)> {
    let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = handle
        .call(SharedTerminalRuntimeRequestV1::Snapshot)
        .await?
    else {
        return Err("Snapshot reply".into());
    };
    let receipt = policy::commit(policy_host, identity, signing, name, snapshot.head_digest)?;
    let original = NativeTerminalDecisionV1::try_from(&receipt)?;
    let generation = registry
        .load()?
        .agent(&identity.agent_id)
        .ok_or("missing Agent")?
        .lifecycle
        .generation;
    let mut material = b"hepta:agentd:objective-fence:v1\0".to_vec();
    material.extend_from_slice(identity.agent_id.as_str().as_bytes());
    material.extend_from_slice(&identity.spawn_generation.to_be_bytes());
    material.extend_from_slice(&generation.to_be_bytes());
    let run = AgentRunSnapshot {
        run_id: original.decision.episode_id.to_string(),
        request_digest: digest(name).to_string(),
        objective_digest: original.decision.objective_digest.to_string(),
        body_digest: digest("native-body").to_string(),
        artifact_set_digest: digest("native-artifacts").to_string(),
        authority_epoch: 13,
        generation,
        fence_digest: Sha256Digest::for_bytes(&material).as_str().to_string(),
        deadline_ms: owners::now_ms()? + 30_000,
    };
    let context = digest("capture-context").to_string();
    let envelope = digest("capture-envelope").to_string();
    let client = AgentdClient::new(
        identity.control_socket.clone(),
        identity.agent_id.clone(),
        1,
    )?;
    let admitted = client.run_start(run.clone()).await?;
    let attached = client
        .run_attach_context(
            admitted.revision,
            AgentContextAttachment {
                run_id: run.run_id.clone(),
                request_digest: run.request_digest,
                objective_digest: run.objective_digest,
                body_digest: run.body_digest,
                artifact_set_digest: run.artifact_set_digest,
                authority_epoch: run.authority_epoch,
                generation: run.generation,
                fence_digest: run.fence_digest,
                deadline_ms: run.deadline_ms,
                context_digest: context.clone(),
                compilation_receipt_digest: envelope.clone(),
            },
        )
        .await?;
    Ok((
        receipt,
        NativeIntelligenceRunBinding {
            run_id: run.run_id,
            expected_revision: attached.revision,
            context_digest: context,
            envelope_digest: envelope,
        },
    ))
}

async fn seed_replay(
    source: &CognitiveStore,
    consumer: &FederationConsumerAccess,
) -> TestResult<Sha256Digest> {
    let access = CognitiveAccess::agent_private(source.owner_agent_id().clone());
    let seconds = i64::try_from(owners::now_ms()? / 1_000)?;
    let citation = source
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "native.capture.qualification".into(),
                content: b"qualification terminal supervision".to_vec(),
                observed_at_unix_seconds: seconds,
            },
        )
        .await?;
    let memory = source
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "native.capture.replay".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "qualification terminal supervision".into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: seconds,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await?;
    let granted = source
        .grant_shared_experience(
            &access,
            &SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id,
                memory_revision: memory.id.revision,
                consumer: consumer.clone(),
                purpose: SharedExperiencePurposeV1::Replay {
                    parameter_scope: "native.terminal".into(),
                    artifact_consumer: consumer.agent_id().clone(),
                },
                expires_at_unix_seconds: seconds + 3_600,
            },
            0,
        )
        .await?;
    Ok(granted.policy_id().clone())
}
