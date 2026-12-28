//! Public AgentdConfig/run composition; no private AgentdState test export.
use std::fs::Permissions;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd as recovery_api;
use codex_hepta_agentd::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_utils_absolute_path::AbsolutePathBuf;

use crate::TestResult;
use crate::effect;
use crate::owners::Signing;
use crate::owners::digest;
use crate::owners::{self};

#[path = "recovery.rs"]
mod recovery;

pub(super) struct DriverHost {
    pub root: tempfile::TempDir,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub signing: Arc<Signing>,
    pub policy: Sha256Digest,
    pub original: NativeTerminalDecisionV1,
    pub intelligence: NativeIntelligenceRunBinding,
    pub driver: AppServerModelDriver,
    runtime: tokio::task::JoinHandle<Result<(), AgentdError>>,
    issuer: tokio::task::JoinHandle<TestResult<()>>,
}

fn observe_capture_host_phase(started: Instant, phase: &'static str) {
    let elapsed_us = started.elapsed().as_micros();
    eprintln!("CAPTURE_HOST_PHASE phase={phase} elapsed_us={elapsed_us}");
}

enum Admission {
    Append,
    Deferred,
}

impl DriverHost {
    pub async fn start(base_url: &str) -> TestResult<(Self, AgentdIdentity, FleetRegistry)> {
        Self::start_configured(base_url, None).await
    }

    pub async fn start_configured(
        base_url: &str,
        book: Option<Arc<OrdinaryDecisionJournalV1>>,
    ) -> TestResult<(Self, AgentdIdentity, FleetRegistry)> {
        let observed_start = Instant::now();
        observe_capture_host_phase(observed_start, "start-enter");
        // The Observer requires protected socket ancestry even under a
        // group-writable umask.
        let retain_fixture = std::env::var("HEPTA_CAPTURE_RETAIN_FIXTURE").as_deref() == Ok("1");
        let mut fixture = tempfile::Builder::new();
        if retain_fixture {
            fixture.disable_cleanup(/*disable_cleanup*/ true);
        }
        fixture
            .prefix("ncap")
            .permissions(Permissions::from_mode(0o700));
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000032")?;
        // Keep the protected system root by default. A caller may explicitly
        // select a short private disk root; production ancestry checks still run.
        let root = if let Some(socket_tmp) = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR") {
            let socket_tmp = PathBuf::from(socket_tmp);
            if !socket_tmp.is_absolute() {
                return Err(
                    "HEPTA_TEST_SOCKET_TMPDIR must be an absolute existing directory".into(),
                );
            }
            let socket_tmp = socket_tmp.canonicalize()?;
            if !socket_tmp.is_dir() {
                return Err("HEPTA_TEST_SOCKET_TMPDIR must be a directory".into());
            }
            fixture.tempdir_in(socket_tmp)?
        } else {
            #[cfg(any(target_os = "linux", target_os = "macos"))]
            {
                // Preserve the dedicated scratch override when the common
                // socket root is absent; production ancestry checks still run.
                let fixture_root = std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR");
                #[cfg(target_os = "linux")]
                let fixture_root =
                    fixture_root.or_else(|| std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR"));
                fixture.tempdir_in(
                    fixture_root
                        .as_deref()
                        .map_or_else(|| std::path::Path::new("/tmp"), std::path::Path::new),
                )?
            }
            #[cfg(not(any(target_os = "linux", target_os = "macos")))]
            {
                let root = fixture.tempdir()?;
                let fleet = HeptaFleetRoot::parse(root.path().canonicalize()?.join("fleet"))?;
                let layout = fleet.layout().agent(&agent);
                if std::os::unix::net::SocketAddr::from_pathname(layout.app_server_socket()).is_ok()
                {
                    root
                } else {
                    fixture.tempdir_in("/tmp")?
                }
            }
        };
        let canonical = root.path().canonicalize()?;
        if retain_fixture {
            eprintln!("CAPTURE_HOST_RETAINED_ROOT path={}", canonical.display());
        }
        let fleet_path = canonical.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
        let layout = fleet.layout().agent(&agent);
        let observer_socket = canonical.join("observer-timeout/observer.sock");
        for socket in [
            layout.agentd_control_socket(),
            layout.matrixd_control_socket(),
            layout.app_server_socket(),
            observer_socket.as_path(),
        ] {
            if socket.as_os_str().as_bytes().len() >= 104 {
                return Err(format!(
                    "fixture socket exceeds portable Unix limit: {}",
                    socket.display()
                )
                .into());
            }
            std::os::unix::net::SocketAddr::from_pathname(socket)?;
        }
        let registry = FleetRegistry::initialize(fleet.clone())?;
        observe_capture_host_phase(observed_start, "registry-initialized");
        let workspace = canonical.join("workspace");
        std::fs::create_dir(&workspace)?;
        let record = registry.register(AgentManifest::new(
            agent.clone(),
            WorkspaceBinding::new(&workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        observe_capture_host_phase(observed_start, "consumer-registered");
        // The real owner prepares the fresh image before ordinary startup can
        // acquire its writer; the frontier stays outside the Fleet rollback root.
        let (recovery_frontier, recovery_trust) = recovery::stage_initial_with_owner(
            canonical.clone(),
            fleet_path.clone(),
            agent.clone(),
            record.lifecycle.generation,
        )?;
        registry.compare_and_transition(&agent, 0, AgentLifecycle::Starting)?;
        let config = AgentdConfig::load(
            fleet_path,
            agent.clone(),
            1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )?
        .with_evidence_recovery_frontier_files(recovery_frontier, recovery_trust);
        let identity = config.identity().clone();
        let now = owners::now_ms()?;
        let (writer, signing) = owners::learning(
            &canonical.join("learning"),
            |witness, _binding| Ok(witness),
            now,
        )?;
        let (learning, admission) = match book {
            None => (IntuitionPolicyLearningSink::new(writer), Admission::Append),
            Some(book) => (
                IntuitionPolicyLearningSink::with_decision_journal(writer, book)?,
                Admission::Deferred,
            ),
        };
        let learning = Arc::new(learning);
        let signing = Arc::new(signing);
        let policy_host = Arc::new(AgentdIntuitionPolicyHostV1::new_product(
            agent.clone(),
            1,
            Arc::clone(&signing.verifier),
            AgentdIntuitionPolicyPinsV2 {
                policy_profile_digest: digest("native-policy-profile"),
                policy_digest: digest("native-policy"),
                policy_generation: codex_hepta_intuition::PolicyGeneration::new(1)?,
                objective_class_digest: digest("native-objective-class"),
                model_artifact_digest: digest("native-model"),
                scorer_contract_digest: digest("native-scorer"),
                calibration_artifact_digest: digest("native-calibration"),
                ood_artifact_digest: digest("native-ood"),
                risk_rule_digest: digest("native-risk-rule"),
                rng_owner_digest: None,
            },
            Arc::clone(&learning),
        )?);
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
        observe_capture_host_phase(observed_start, "source-store-open-start");
        let source = Arc::new(CognitiveStore::open(&source_record.layout).await?);
        observe_capture_host_phase(observed_start, "source-store-open-done");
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
            learning,
            owners::artifact_owner(&canonical.join("artifacts"), now)?,
            4,
        )?;
        let config = config
            .with_intuition_policy_host(policy_host)?
            .with_shared_terminal_runtime(bootstrap)?;
        observe_capture_host_phase(observed_start, "seed-replay-start");
        let policy = seed_replay(&source, &consumer).await?;
        observe_capture_host_phase(observed_start, "seed-replay-done");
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
        observe_capture_host_phase(observed_start, "config-written");
        codex_utils_home_dir::set_process_codex_home_override(
            AbsolutePathBuf::from_absolute_path(identity.home_root.clone())?,
        )?;
        observe_capture_host_phase(observed_start, "runtime-spawn-start");
        // Keep the real Agentd future on the fixture LocalSet; do not require
        // the test harness to move it between executor threads on ARM.
        let mut runtime = tokio::task::spawn_local(codex_hepta_agentd::run(
            config,
            Arg0DispatchPaths {
                codex_self_exe: Some(executable),
                ..Arg0DispatchPaths::default()
            },
        ));
        observe_capture_host_phase(observed_start, "runtime-spawn-done");
        let client = AgentdClient::new(identity.control_socket.clone(), agent.clone(), 1)?;
        let mut promoted = false;
        let mut health_probe_count = 0_u64;
        let mut last_health = None;
        let mut last_health_error = None;
        tokio::time::timeout(Duration::from_secs(10), async {
            loop {
                if runtime.is_finished() {
                    return Err(format!(
                        "actual Agentd runtime exited: {:?}",
                        (&mut runtime).await
                    )
                    .into());
                }
                health_probe_count += 1;
                match client.health().await {
                    Ok(health) => {
                        if health.promotion_ready && !promoted {
                            registry.compare_and_transition(&agent, 1, AgentLifecycle::Running)?;
                            promoted = true;
                        }
                        if health.ready {
                            return Ok::<(), Box<dyn std::error::Error + Send + Sync>>(());
                        }
                        last_health = Some(health);
                    }
                    Err(error) => last_health_error = Some(error.to_string()),
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        })
        .await
        .map_err(|error| {
            format!(
                "DriverHost::start readiness: {error}; control_socket={} ({} bytes); app_server_socket={} ({} bytes); runtime_finished={}; health_probe_count={health_probe_count}; promoted={promoted}; last_health={last_health:?}; last_health_error={last_health_error:?}",
                identity.control_socket.display(),
                identity.control_socket.as_os_str().as_encoded_bytes().len(),
                record.layout.app_server_socket().display(),
                record.layout.app_server_socket().as_os_str().as_encoded_bytes().len(),
                runtime.is_finished(),
            )
        })??;
        observe_capture_host_phase(observed_start, "readiness-complete");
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
        let (original, intelligence) = prepare(
            &handle,
            &signing,
            &identity,
            &registry,
            "capture-first",
            admission,
        )
        .await?;
        Ok((
            Self {
                root,
                handle,
                signing,
                policy,
                original,
                intelligence,
                driver,
                runtime,
                issuer,
            },
            identity,
            registry,
        ))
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
        drop(self.stop_preserving_root().await);
    }

    pub async fn stop_preserving_root(self) -> tempfile::TempDir {
        self.runtime.abort();
        let _ = self.runtime.await;
        self.issuer.abort();
        let _ = self.issuer.await;
        self.root
    }
}

pub(super) async fn admit(
    handle: &SharedTerminalRuntimeHandleV1,
    signing: &Signing,
    identity: &AgentdIdentity,
    registry: &FleetRegistry,
    name: &str,
) -> TestResult<(NativeTerminalDecisionV1, NativeIntelligenceRunBinding)> {
    prepare(handle, signing, identity, registry, name, Admission::Append).await
}

pub(super) async fn admit_reserved(
    handle: &SharedTerminalRuntimeHandleV1,
    signing: &Signing,
    identity: &AgentdIdentity,
    registry: &FleetRegistry,
    name: &str,
) -> TestResult<(NativeTerminalDecisionV1, NativeIntelligenceRunBinding)> {
    prepare(
        handle,
        signing,
        identity,
        registry,
        name,
        Admission::Deferred,
    )
    .await
}

async fn prepare(
    handle: &SharedTerminalRuntimeHandleV1,
    signing: &Signing,
    identity: &AgentdIdentity,
    registry: &FleetRegistry,
    name: &str,
    admission: Admission,
) -> TestResult<(NativeTerminalDecisionV1, NativeIntelligenceRunBinding)> {
    let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = handle
        .call(SharedTerminalRuntimeRequestV1::Snapshot)
        .await?
    else {
        return Err("Snapshot reply".into());
    };
    let decision = owners::decision(name)?;
    let evidence = signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision)?,
    )?;
    if matches!(admission, Admission::Append) {
        handle
            .call(SharedTerminalRuntimeRequestV1::Decision {
                predecessor: snapshot.head_digest,
                decision: Box::new(decision.clone()),
                evidence: Box::new(evidence.clone()),
            })
            .await?;
    }
    let original = NativeTerminalDecisionV1 {
        predecessor: snapshot.head_digest,
        decision,
        evidence,
    };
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
        original,
        NativeIntelligenceRunBinding {
            run_id: run.run_id,
            expected_revision: attached.revision,
            context_digest: context,
            envelope_digest: envelope,
        },
    ))
}

pub(super) async fn seed_replay(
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
