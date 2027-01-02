//! Public AgentdConfig/run composition; no private AgentdState test export.
use std::fs::Permissions;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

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
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_utils_absolute_path::AbsolutePathBuf;

use super::TestResult;
use super::effect;
use super::observer::Observer;
use super::owners::Signing;
use super::owners::digest;
use super::owners::{self};

use codex_hepta_agentd as recovery_api;

#[path = "recovery.rs"]
mod recovery;

#[path = "native_capture_retrieval_profile.rs"]
mod retrieval_profile;

pub(super) struct PreparedRanker {
    pub ranker: Arc<PinnedCognitiveRanker>,
    pub expected_order: Vec<CognitiveContextItem>,
    pub payload_digest: codex_hepta_types::Digest32,
}

pub(super) type EvaluatedRankerFactory =
    fn(&Path, AgentId, u64, &[CognitiveContextItem]) -> TestResult<PreparedRanker>;

enum ObjectiveEntry {
    ExistingFixture,
    PublicIngress,
}

pub(super) struct ObjectivePublication {
    pub record_digest: codex_hepta_types::Digest32,
    pub chain_digest: codex_hepta_types::Digest32,
}

pub struct DriverHost {
    pub root: tempfile::TempDir,
    pub identity: AgentdIdentity,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub signing: Arc<Signing>,
    pub policy: Sha256Digest,
    pub replay_source: Arc<CognitiveStore>,
    pub replay_source_use: SharedExperienceUseV1,
    pub original: NativeTerminalDecisionV1,
    pub objective_owner: Option<Arc<super::objective_owner::ObjectiveOwner>>,
    pub objective_publication: Option<ObjectivePublication>,
    pub intelligence: NativeIntelligenceRunBinding,
    pub driver: AppServerModelDriver,
    pub evaluated_ranker: Option<Arc<PinnedCognitiveRanker>>,
    pub learned_context_order: Vec<CognitiveContextItem>,
    pub initial_recall_order: Vec<CognitiveContextItem>,
    pub ranker_payload_digest: Option<codex_hepta_types::Digest32>,
    pub retained_retrieval_context: Option<RetrievalExecutionContextV1>,
    registry: FleetRegistry,
    retrieval_enabled: bool,
    runtime: tokio::task::JoinHandle<Result<(), AgentdError>>,
    issuer: tokio::task::JoinHandle<TestResult<()>>,
}

fn observe_capture_host_phase(started: Instant, phase: &'static str) {
    let elapsed_us = started.elapsed().as_micros();
    eprintln!("CAPTURE_HOST_PHASE phase={phase} elapsed_us={elapsed_us}");
}

impl DriverHost {
    pub async fn start(base_url: &str) -> TestResult<Self> {
        Self::start_profile(base_url, false, None, false).await
    }

    pub async fn start_with_retrieval(base_url: &str) -> TestResult<Self> {
        Self::start_profile(base_url, true, None, false).await
    }

    pub async fn start_with_evaluated_ranker(
        base_url: &str,
        factory: EvaluatedRankerFactory,
    ) -> TestResult<Self> {
        Self::start_profile(base_url, true, Some(factory), false).await
    }

    /// The original Generator signs the exact query/Memory action domain before
    /// the physical request. No post-hoc relabeling of read/abstain records.
    pub async fn start_with_context_action_ranker(
        base_url: &str,
        factory: EvaluatedRankerFactory,
    ) -> TestResult<Self> {
        Self::start_profile(base_url, true, Some(factory), true).await
    }

    pub async fn start_with_objective(base_url: &str) -> TestResult<Self> {
        Self::start_profile_with_entry(
            base_url,
            /*retrieval_enabled*/ true,
            /*evaluated*/ None,
            /*context_actions*/ false,
            ObjectiveEntry::PublicIngress,
        )
        .await
    }

    async fn start_profile(
        base_url: &str,
        retrieval_enabled: bool,
        evaluated: Option<EvaluatedRankerFactory>,
        context_actions: bool,
    ) -> TestResult<Self> {
        Self::start_profile_with_entry(
            base_url,
            retrieval_enabled,
            evaluated,
            context_actions,
            ObjectiveEntry::ExistingFixture,
        )
        .await
    }

    async fn start_profile_with_entry(
        base_url: &str,
        retrieval_enabled: bool,
        evaluated: Option<EvaluatedRankerFactory>,
        context_actions: bool,
        objective_entry: ObjectiveEntry,
    ) -> TestResult<Self> {
        Box::pin(ReadyHost::launch_profile(
            base_url,
            LaunchProfile {
                retrieval_enabled,
                evaluated,
                context_actions,
                objective_entry,
                claims: if retrieval_enabled { 3 } else { 2 },
            },
            |path, now, objective| {
                let (writer, signing) = match objective {
                    Some(objective) => owners::learning_with_objective(
                        path,
                        owners::WitnessMode::Writable,
                        now,
                        digest("native-ledger-binding"),
                        objective,
                    )?,
                    None => owners::learning(path, owners::WitnessMode::Writable, now)?,
                };
                Ok((writer, signing, None))
            },
        ))
        .await?
        .admit_first()
        .await
    }
}

struct LaunchProfile {
    retrieval_enabled: bool,
    evaluated: Option<EvaluatedRankerFactory>,
    context_actions: bool,
    objective_entry: ObjectiveEntry,
    claims: u8,
}

// Read-only reconciliation can start the original owner without a fresh Decision.
pub(super) struct ReadyHost {
    root: tempfile::TempDir,
    identity: AgentdIdentity,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub signing: Arc<Signing>,
    pub policy: Sha256Digest,
    replay_source: Arc<CognitiveStore>,
    replay_source_use: Option<SharedExperienceUseV1>,
    objective_owner: Option<Arc<super::objective_owner::ObjectiveOwner>>,
    pub driver: AppServerModelDriver,
    evaluated_ranker: Option<Arc<PinnedCognitiveRanker>>,
    learned_context_order: Vec<CognitiveContextItem>,
    initial_recall_order: Vec<CognitiveContextItem>,
    ranker_payload_digest: Option<codex_hepta_types::Digest32>,
    retained_retrieval_context: Option<RetrievalExecutionContextV1>,
    registry: FleetRegistry,
    retrieval_enabled: bool,
    context_actions: bool,
    pub runtime: tokio::task::JoinHandle<Result<(), AgentdError>>,
    pub issuer: tokio::task::JoinHandle<TestResult<()>>,
}

impl ReadyHost {
    pub async fn launch(
        base_url: &str,
        claims: u8,
        open: impl FnOnce(&Path, u64) -> TestResult<(LedgerWriter, Signing, Option<Sha256Digest>)>,
    ) -> TestResult<Self> {
        Self::launch_profile(
            base_url,
            LaunchProfile {
                retrieval_enabled: false,
                evaluated: None,
                context_actions: false,
                objective_entry: ObjectiveEntry::ExistingFixture,
                claims,
            },
            |path, now, _| open(path, now),
        )
        .await
    }

    async fn launch_profile(
        base_url: &str,
        profile: LaunchProfile,
        open: impl FnOnce(
            &Path,
            u64,
            Option<codex_hepta_types::Digest32>,
        ) -> TestResult<(LedgerWriter, Signing, Option<Sha256Digest>)>,
    ) -> TestResult<Self> {
        let LaunchProfile {
            retrieval_enabled,
            evaluated,
            context_actions,
            objective_entry,
            claims,
        } = profile;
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
        let socket_tmp = if let Some(path) = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR") {
            let path = PathBuf::from(path);
            if !path.is_absolute() {
                return Err(
                    "HEPTA_TEST_SOCKET_TMPDIR must be an absolute existing directory".into(),
                );
            }
            let path = path.canonicalize()?;
            if !path.is_dir() {
                return Err("HEPTA_TEST_SOCKET_TMPDIR must be a directory".into());
            }
            Some(path)
        } else {
            None
        };
        // An explicit short fixture directory can avoid a /tmp quota. Keep
        // Bazel's existing private Linux root and all Observer ancestry checks.
        #[cfg(target_os = "linux")]
        let root = if let Some(socket_tmp) = socket_tmp.as_deref() {
            fixture.tempdir_in(socket_tmp)?
        } else {
            fixture.tempdir_in(
                std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR")
                    .or_else(|| std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR"))
                    .map_or_else(|| PathBuf::from("/tmp"), PathBuf::from),
            )?
        };
        // The root-owned sticky system directory keeps Darwin sockets short.
        #[cfg(target_os = "macos")]
        let root = if let Some(socket_tmp) = socket_tmp.as_deref() {
            fixture.tempdir_in(socket_tmp)?
        } else {
            fixture.tempdir_in(
                std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR")
                    .map_or_else(|| PathBuf::from("/tmp"), PathBuf::from),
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
                    "fixture socket exceeds portable Unix limit: {}; select a shorter HEPTA_TEST_SOCKET_TMPDIR",
                    socket.display()
                ).into());
            }
            std::os::unix::net::SocketAddr::from_pathname(socket).map_err(|error| {
                format!(
                    "cannot use socket {}: {error}; select a shorter HEPTA_TEST_SOCKET_TMPDIR",
                    socket.display(),
                )
            })?;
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
        let (recovery_frontier, recovery_trust) =
            recovery::stage_initial(&canonical, &fleet_path, &agent, record.lifecycle.generation)?;
        observe_capture_host_phase(observed_start, "consumer-registered");
        registry.compare_and_transition(&agent, 0, AgentLifecycle::Starting)?;
        // A cancelled pre-launch preparation has no provider or daemon effects.
        // Use only the original Fleet transition owner to allocate the next
        // legal process incarnation required by independent model selection.
        let body_generation = if evaluated.is_some() {
            registry.compare_and_transition(&agent, 1, AgentLifecycle::Stopped)?;
            registry.compare_and_transition(&agent, 2, AgentLifecycle::Starting)?;
            3
        } else {
            1
        };
        let config = AgentdConfig::load(
            fleet_path,
            agent.clone(),
            body_generation,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )?
        .with_evidence_recovery_frontier_files(recovery_frontier, recovery_trust);
        let identity = config.identity().clone();
        let now = owners::now_ms()?;
        let objective_source = match objective_entry {
            ObjectiveEntry::ExistingFixture => None,
            ObjectiveEntry::PublicIngress => Some(Arc::new(
                super::objective_source::ObjectiveSource::new(now)?,
            )),
        };
        let (writer, signing, prior) = open(
            &canonical.join("learning"),
            now,
            objective_source
                .as_ref()
                .map(|source| source.objective_digest),
        )?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
        let signing = Arc::new(signing);
        let policy_host = Arc::new(AgentdIntuitionPolicyHostV1::new_product(
            agent.clone(),
            body_generation,
            Arc::clone(&signing.verifier),
            if objective_source.is_some() {
                super::objective_policy::pins(&super::objective_policy::profile()?)?
            } else {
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
                }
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
            body_generation,
            replay,
            learning,
            owners::artifact_owner(&canonical.join("artifacts"), now)?,
            /*capacity*/ 4,
        )?;
        let config = config
            .with_intuition_policy_host(Arc::clone(&policy_host))?
            .with_shared_terminal_runtime(bootstrap)?;
        observe_capture_host_phase(observed_start, "seed-replay-start");
        let mut evaluated_ranker = None;
        let mut learned_context_order = Vec::new();
        let mut initial_recall_order = Vec::new();
        let mut ranker_payload_digest = None;
        let mut retained_retrieval_context = None;
        let mut objective_owner = None;
        let config = if let Some(source) = objective_source {
            let seed = CognitiveStore::open(&record.layout).await?;
            let memory = super::objective_memory::seed(
                &seed,
                &canonical,
                now,
                body_generation,
                source.objective_digest,
            )
            .await?;
            retained_retrieval_context = Some(memory.current.current(&agent, body_generation)?);
            initial_recall_order = vec![memory.evidence.context_item.clone()];
            let owner = Arc::new(super::objective_owner::ObjectiveOwner::new(
                Arc::clone(&source),
                memory.evidence,
                Arc::clone(&policy_host),
                Arc::clone(&signing),
                now,
            )?);
            drop(seed);
            let config = config
                .with_cognitive_retrieval_mode(CognitiveRetrievalMode::HnmfRequired)
                .with_cognitive_retrieval_context(memory.current)?
                .with_cognitive_retrieval_learning(memory.learning)?;
            let config = source.configure(config, &canonical).await?;
            let config = owner.configure(config, &canonical)?;
            objective_owner = Some(owner);
            config
        } else if retrieval_enabled {
            let seed = CognitiveStore::open(&record.layout).await?;
            let (current, retrieval, items) = if evaluated.is_some() {
                retrieval_profile::enroll_ranked(&seed, &canonical, now, body_generation).await?
            } else {
                let (current, retrieval) =
                    retrieval_profile::enroll(&seed, &canonical, now).await?;
                (current, retrieval, Vec::new())
            };
            let mut config = config;
            if let Some(factory) = evaluated {
                let selected = factory(
                    &canonical.join("evaluated-ranker"),
                    agent.clone(),
                    body_generation,
                    &items,
                )?;
                ranker_payload_digest = Some(selected.payload_digest);
                initial_recall_order = items;
                learned_context_order = selected.expected_order;
                evaluated_ranker = Some(Arc::clone(&selected.ranker));
                config = config.with_cognitive_ranker(selected.ranker)?;
            }
            retained_retrieval_context = Some(current.current(&agent, body_generation)?);
            // The real daemon owns this CognitiveStore after startup.
            drop(seed);
            config
                .with_cognitive_retrieval_mode(CognitiveRetrievalMode::HnmfRequired)
                .with_cognitive_retrieval_context(current)?
                .with_cognitive_retrieval_learning(retrieval)?
        } else {
            config
        };
        let (policy, replay_source_use) = match prior {
            Some(policy) => (policy, None),
            None => {
                let retained = seed_replay(&source, &consumer).await?;
                (retained.policy_id().clone(), Some(retained))
            }
        };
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
        // Keep the real Agentd future on the fixture LocalSet; do not require
        // the test harness to move it between executor threads on ARM.
        observe_capture_host_phase(observed_start, "runtime-spawn-start");
        let mut runtime = tokio::task::spawn_local(codex_hepta_agentd::run(
            config,
            Arg0DispatchPaths {
                codex_self_exe: Some(executable),
                ..Arg0DispatchPaths::default()
            },
        ));
        observe_capture_host_phase(observed_start, "runtime-spawn-done");
        let client = AgentdClient::new(
            identity.control_socket.clone(),
            agent.clone(),
            body_generation,
        )?;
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
                        last_health = Some(health.clone());
                        last_health_error = None;
                        if health.promotion_ready && !promoted {
                            registry.compare_and_transition(&agent, body_generation, AgentLifecycle::Running)?;
                            promoted = true;
                        }
                        if health.ready {
                            return Ok::<(), Box<dyn std::error::Error + Send + Sync>>(());
                        }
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
            effect::start(&canonical.join("effect"), agent.clone().to_string(), claims).await?;
        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: identity.control_socket.clone(),
            agent_id: agent,
            generation: body_generation,
            model: "mock-model".into(),
            timeout: Duration::from_secs(20),
        })?
        .with_turn_start_authorizer(Arc::new(authorizer));
        Ok(Self {
            root,
            identity,
            handle,
            signing,
            policy,
            replay_source: source,
            replay_source_use,
            objective_owner,
            driver,
            evaluated_ranker,
            learned_context_order,
            initial_recall_order,
            ranker_payload_digest,
            retained_retrieval_context,
            registry,
            retrieval_enabled,
            context_actions,
            runtime,
            issuer,
        })
    }

    pub async fn admit_first(self) -> TestResult<DriverHost> {
        let Self {
            root,
            identity,
            handle,
            signing,
            policy,
            replay_source: source,
            replay_source_use,
            objective_owner,
            driver,
            evaluated_ranker,
            learned_context_order,
            initial_recall_order,
            ranker_payload_digest,
            retained_retrieval_context,
            registry,
            retrieval_enabled,
            context_actions,
            runtime,
            issuer,
        } = self;
        // A historical-only owner intentionally has no fresh replay authority.
        let replay_source_use = replay_source_use
            .ok_or("a new capture Decision requires the original live replay source use")?;
        let client = AgentdClient::new(
            identity.control_socket.clone(),
            identity.agent_id.clone(),
            identity.spawn_generation,
        )?;
        let mut objective_publication = None;
        let (original, intelligence) = if let Some(owner) = &objective_owner {
            use codex_hepta_types::Digest32;
            use std::str::FromStr;
            let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = handle
                .call(SharedTerminalRuntimeRequestV1::Snapshot)
                .await?
            else {
                return Err("original Objective predecessor Snapshot missing".into());
            };
            if !snapshot.records().is_empty() {
                return Err("Objective writer was not fresh".into());
            }
            owner.arm_original_predecessor(snapshot.head_digest)?;
            // This public ingress publishes the authenticated RunStart and runs
            // Objective/NDU/Neuron/Prompt/Intuition/Context/Evaluation. There is
            // no fixture run_start, context attachment, or Decision append here.
            let ObjectiveStartOutcome::Admitted { receipt } = client
                .objective_start(owner.source.request(&identity)?)
                .await?
            else {
                return Err("real ObjectiveStart was not admitted".into());
            };
            let published = owner.published()?;
            if receipt.disposition != "canonical_ready"
                || receipt.idempotent
                || receipt.run_id != published.record.snapshot.run_id.as_str()
                || receipt.objective_digest
                    != published.record.snapshot.objective_digest.to_string()
                || receipt.hard_constraint_digest
                    != published.record.snapshot.hard_constraint_digest.to_string()
            {
                return Err(
                    "actual Objective publication did not complete all canonical owners".into(),
                );
            }
            let record_digest = Digest32::from_str(&receipt.publication_digest)?;
            let chain_digest = Digest32::from_str(&receipt.chain_digest)?;
            if record_digest.is_zero() || chain_digest.is_zero() {
                return Err("actual Objective publication lacks durable receipt".into());
            }
            let attached = client
                .run_status(receipt.run_id.clone())
                .await?
                .ok_or("canonical run owner did not retain the Objective run")?;
            let context_digest = attached
                .context_digest
                .clone()
                .ok_or("canonical run lacks its actual context")?;
            let envelope_digest = attached
                .compilation_receipt_digest
                .clone()
                .ok_or("canonical run lacks its actual compilation receipt")?;
            if attached.phase != AgentRunPhase::ContextAttached
                || context_digest != published.expected.context_digest.to_string()
                || Digest32::from_str(&envelope_digest)?.is_zero()
            {
                return Err("actual run/context receipt differs from owner composition".into());
            }
            objective_publication = Some(ObjectivePublication {
                record_digest,
                chain_digest,
            });
            (
                published.original,
                NativeIntelligenceRunBinding {
                    run_id: receipt.run_id,
                    expected_revision: attached.revision,
                    context_digest,
                    envelope_digest,
                },
            )
        } else if context_actions {
            admit_context_action(
                &handle,
                &signing,
                &identity,
                &registry,
                "context-action-first",
                "kumquat",
                &initial_recall_order,
                0,
            )
            .await?
        } else {
            admit(
                &handle,
                &signing,
                &identity,
                &registry,
                "capture-first",
                "read",
            )
            .await?
        };
        Ok(DriverHost {
            root,
            identity,
            handle,
            signing,
            policy,
            replay_source: source,
            replay_source_use,
            original,
            objective_owner,
            objective_publication,
            intelligence,
            driver,
            evaluated_ranker,
            learned_context_order,
            initial_recall_order,
            ranker_payload_digest,
            retained_retrieval_context,
            registry,
            retrieval_enabled,
            runtime,
            issuer,
        })
    }
}

impl DriverHost {
    pub async fn admit_next(&mut self) -> TestResult<()> {
        self.admit_named("capture-recovery").await
    }

    pub async fn admit_named(&mut self, name: &str) -> TestResult<()> {
        self.admit_named_action(name, "read").await
    }

    pub async fn admit_named_action(&mut self, name: &str, action: &str) -> TestResult<()> {
        let (original, intelligence) = admit(
            &self.handle,
            &self.signing,
            &self.identity,
            &self.registry,
            name,
            action,
        )
        .await?;
        self.original = original;
        self.intelligence = intelligence;
        Ok(())
    }

    pub async fn admit_named_context_action(&mut self, name: &str, index: usize) -> TestResult<()> {
        let (original, intelligence) = admit_context_action(
            &self.handle,
            &self.signing,
            &self.identity,
            &self.registry,
            name,
            "kumquat",
            &self.initial_recall_order,
            index,
        )
        .await?;
        self.original = original;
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
            context_query: self.retrieval_enabled.then(|| "kumquat".to_string()),
            intelligence: self.intelligence.clone(),
        }
    }

    pub fn learning(
        &self,
        observer: Arc<Observer>,
        timeout: Duration,
    ) -> TestResult<NativeTerminalLearningV1> {
        NativeTerminalLearningV1::new(
            self.handle.clone(),
            self.policy.clone(),
            self.original.clone(),
            observer,
            timeout,
        )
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

    /// The two physical effects and their independent Observer ACKs must have
    /// completed before this fixture method is called. The original Fleet
    /// owner retires the process; the runtime's existing task host joins every
    /// required service before the next process can acquire the same writer.
    pub async fn shutdown_preserving_files(self) -> TestResult<PathBuf> {
        let current = self.registry.load_agent(&self.identity.agent_id)?.lifecycle;
        if current.lifecycle != AgentLifecycle::Running {
            return Err("physical parent must finish in its original Running state".into());
        }
        let draining = self.registry.compare_and_transition(
            &self.identity.agent_id,
            current.generation,
            AgentLifecycle::Draining,
        )?;
        drain_current_runtime(&self.identity).await?;
        self.registry.compare_and_transition(
            &self.identity.agent_id,
            draining.generation,
            AgentLifecycle::Stopped,
        )?;
        match self.runtime.await? {
            Err(AgentdError::GenerationFenced(_)) => {}
            observed => {
                return Err(format!(
                    "original Fleet retirement did not fence and join runtime: {observed:?}"
                )
                .into());
            }
        }
        // Both completed physical turns were already ACKed. The fixture's
        // otherwise idle external authorization endpoint retains no new work.
        self.issuer.abort();
        let _ = self.issuer.await;
        require_runtime_owner_locks_released(&self.identity)?;
        // This replay donor belongs to the fixture, not the cold Agentd owner.
        // Await its SQLite workers before the caller freezes the cold write set.
        let replay_source = Arc::try_unwrap(self.replay_source)
            .map_err(|_| "retired runtime still retains the replay source owner")?;
        replay_source.close().await;
        Ok(self.root.keep())
    }

    pub async fn shutdown(self) {
        self.runtime.abort();
        let _ = self.runtime.await;
        self.issuer.abort();
        let _ = self.issuer.await;
    }
}

/// Await the existing owner acknowledgement before the Fleet stop fence.
/// A joined outer task does not acknowledge separately spawned inner owners.
pub(super) async fn drain_current_runtime(identity: &AgentdIdentity) -> TestResult<()> {
    let client = AgentdClient::new(
        identity.control_socket.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
    )?;
    tokio::time::timeout(Duration::from_secs(10), async {
        loop {
            let observed = client.drain().await?;
            if observed.lifecycle != AgentLifecycle::Draining
                || observed.fenced
                || !observed.admission_closed
            {
                return Err("original runtime drain did not close current admission".into());
            }
            if observed.drained {
                if observed.running_turns != 0 {
                    return Err("original runtime acknowledged drain with running turns".into());
                }
                return Ok::<(), Box<dyn std::error::Error + Send + Sync>>(());
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .map_err(|error| format!("original runtime drain acknowledgement exceeded 10s: {error}"))?
}

/// Probe existing files after the original runtime has joined. This never
/// unlinks a lock, opens another store, or certifies an external effect.
pub(super) fn require_runtime_owner_locks_released(identity: &AgentdIdentity) -> TestResult<()> {
    let paths = [
        identity.layout.writer_lock().to_path_buf(),
        identity.run_root.join("prompt-runtime/prompt-runtime.lock"),
    ];
    for path in paths {
        let owner_lock = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(&path)?;
        owner_lock.try_lock().map_err(|error| {
            format!(
                "original runtime owner lock remains held: {}: {error}",
                path.display()
            )
        })?;
        owner_lock.unlock()?;
    }
    Ok(())
}

async fn admit(
    handle: &SharedTerminalRuntimeHandleV1,
    signing: &Signing,
    identity: &AgentdIdentity,
    registry: &FleetRegistry,
    name: &str,
    action: &str,
) -> TestResult<(NativeTerminalDecisionV1, NativeIntelligenceRunBinding)> {
    let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = handle
        .call(SharedTerminalRuntimeRequestV1::Snapshot)
        .await?
    else {
        return Err("Snapshot reply".into());
    };
    let mut decision = owners::decision(name)?;
    decision.selected_candidate_id = owners::id(action)?;
    if !decision
        .candidate_ids
        .contains(&decision.selected_candidate_id)
    {
        return Err("fixture action is outside the original complete candidate set".into());
    }
    admit_decision(
        handle, signing, identity, registry, name, decision, snapshot,
    )
    .await
}

#[allow(clippy::too_many_arguments)]
async fn admit_context_action(
    handle: &SharedTerminalRuntimeHandleV1,
    signing: &Signing,
    identity: &AgentdIdentity,
    registry: &FleetRegistry,
    name: &str,
    query: &str,
    items: &[CognitiveContextItem],
    index: usize,
) -> TestResult<(NativeTerminalDecisionV1, NativeIntelligenceRunBinding)> {
    use codex_hepta_learning_ledger::candidate_ids_digest_v2;
    use codex_hepta_learning_ledger::candidate_order_digest_v2;
    let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = handle
        .call(SharedTerminalRuntimeRequestV1::Snapshot)
        .await?
    else {
        return Err("original Snapshot reply".into());
    };
    let actions = items
        .iter()
        .map(cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()?;
    let selected = actions
        .get(index)
        .ok_or("unknown original Memory choice")?
        .clone();
    let mut decision = owners::decision(name)?;
    decision.candidate_ids = actions.clone();
    decision.candidate_ids.push(owners::id("abstain")?);
    decision.selected_candidate_id = selected;
    decision.completeness.state_digest =
        codex_hepta_types::Digest32::of_bytes(cognitive_sensor_id(query)?.as_str().as_bytes());
    decision.completeness.candidates_digest = candidate_ids_digest_v2(&decision.candidate_ids);
    decision.completeness.canonical_order_digest =
        candidate_order_digest_v2(&decision.candidate_ids);
    decision.completeness.candidate_count = decision.candidate_ids.len().try_into()?;
    let context = CognitiveRankEvaluationContextV1 {
        decision_id: decision.record_id.clone(),
        query: query.to_owned(),
        items: items.to_vec(),
    };
    decision.support_digest = cognitive_rank_context_digest_v1(&[context])?;
    admit_decision(
        handle, signing, identity, registry, name, decision, snapshot,
    )
    .await
}

async fn admit_decision(
    handle: &SharedTerminalRuntimeHandleV1,
    signing: &Signing,
    identity: &AgentdIdentity,
    registry: &FleetRegistry,
    name: &str,
    decision: codex_hepta_learning_ledger::ProductionDecisionV2,
    snapshot: Box<codex_hepta_learning_ledger::LedgerSnapshot>,
) -> TestResult<(NativeTerminalDecisionV1, NativeIntelligenceRunBinding)> {
    let evidence = signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision)?,
    )?;
    handle
        .call(SharedTerminalRuntimeRequestV1::Decision {
            predecessor: snapshot.head_digest,
            decision: Box::new(decision.clone()),
            evidence: Box::new(evidence.clone()),
        })
        .await?;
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
        identity.spawn_generation,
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

async fn seed_replay(
    source: &CognitiveStore,
    consumer: &FederationConsumerAccess,
) -> TestResult<SharedExperienceUseV1> {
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
            /*expected_revision*/ 0,
        )
        .await?;
    Ok(granted)
}

#[cfg(test)]
mod retirement_tests {
    use super::*;

    fn fixture() -> TestResult<(
        tempfile::TempDir,
        AgentdIdentity,
        std::fs::File,
        std::fs::File,
    )> {
        let root = tempfile::tempdir()?;
        let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032")?;
        let fleet_root = HeptaFleetRoot::parse(root.path().join("fleet"))?;
        let layout = fleet_root.layout().agent(&agent_id);
        let identity = AgentdIdentity {
            agent_id,
            workspace: root.path().join("workspace"),
            home_root: layout.home_root().to_path_buf(),
            run_root: layout.run_root().to_path_buf(),
            control_socket: layout.agentd_control_socket().to_path_buf(),
            app_server_socket: layout.app_server_socket().to_path_buf(),
            layout,
            spawn_generation: 1,
            fleet_root: fleet_root.as_path().to_path_buf(),
            resources: ResourceBudget::local_default(),
        };
        let writer_path = identity.layout.writer_lock();
        let prompt_path = identity.run_root.join("prompt-runtime/prompt-runtime.lock");
        for path in [writer_path, prompt_path.as_path()] {
            std::fs::create_dir_all(path.parent().ok_or("lock parent missing")?)?;
        }
        let writer = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(writer_path)?;
        let prompt = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(prompt_path)?;
        Ok((root, identity, writer, prompt))
    }

    #[test]
    fn retirement_probe_rejects_a_live_prompt_runtime_owner() -> TestResult<()> {
        let (_root, identity, _writer, prompt) = fixture()?;
        prompt.try_lock()?;
        assert!(require_runtime_owner_locks_released(&identity).is_err());
        prompt.unlock()?;
        require_runtime_owner_locks_released(&identity)?;
        assert_eq!(prompt.metadata()?.len(), 0);
        Ok(())
    }

    #[test]
    fn retirement_probe_requires_daemon_release_and_both_existing_lock_files() -> TestResult<()> {
        let (_root, identity, writer, prompt) = fixture()?;
        writer.try_lock()?;
        assert!(require_runtime_owner_locks_released(&identity).is_err());
        writer.unlock()?;
        require_runtime_owner_locks_released(&identity)?;
        drop(prompt);
        let prompt_path = identity.run_root.join("prompt-runtime/prompt-runtime.lock");
        std::fs::remove_file(&prompt_path)?;
        assert!(require_runtime_owner_locks_released(&identity).is_err());
        assert!(!prompt_path.exists());
        assert_eq!(writer.metadata()?.len(), 0);
        Ok(())
    }
}
