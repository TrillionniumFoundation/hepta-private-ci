//! Public daemon composition with the actual signed process descriptor loader.
//! One original learning writer is closed and recovered once before startup.
//! This fixture admits the legacy coordinator RunStart; it does not assert that
//! a signed ObjectiveStart journal or a default Cell registry has been installed.
use std::fs::Permissions;
use std::os::unix::fs::PermissionsExt;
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
use codex_hepta_infer_core::durable_control::NativeRetrievalInputV1;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;

use crate::TestResult;
use crate::context::Context;
use crate::descriptors;
use crate::effect;
use crate::owners;
use crate::owners::digest;

pub(super) struct PhysicalHost {
    pub root: tempfile::TempDir,
    pub identity: AgentdIdentity,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub context: Arc<Context>,
    pub original: NativeTerminalDecisionV1,
    pub input: NativeRetrievalInputV1,
    pub driver: AppServerModelDriver,
    pub capture: Arc<NativeTurnObservationOwnerV1>,
    pub signing: Arc<owners::Signing>,
    runtime: tokio::task::JoinHandle<Result<(), AgentdError>>,
    issuer: tokio::task::JoinHandle<TestResult<()>>,
}

impl PhysicalHost {
    pub async fn start(base_url: &str) -> TestResult<Self> {
        let mut builder = tempfile::Builder::new();
        builder
            .prefix("nret")
            .permissions(Permissions::from_mode(0o700));
        let socket_root = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("/tmp"));
        let root = builder.tempdir_in(socket_root)?;
        let canonical = root.path().canonicalize()?;
        let fleet_path = canonical.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let workspace = canonical.join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000032")?;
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
        for path in [&identity.control_socket, &identity.app_server_socket] {
            std::os::unix::net::SocketAddr::from_pathname(path)?;
        }
        let (mut writer, signing) = owners::learning(
            &canonical.join("learning"),
            owners::WitnessMode::Writable,
            owners::now_ms()?,
        )?;
        let decision = owners::decision("retrieval-physical")?;
        let evidence = signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&decision)?,
        )?;
        let append =
            writer.append_decision(Digest32::ZERO, decision.clone(), &evidence, signing.now)?;
        let original = NativeTerminalDecisionV1 {
            predecessor: Digest32::ZERO,
            decision,
            evidence,
        };
        let (descriptor, pin) = descriptors::create(
            &canonical,
            &identity,
            &signing,
            LedgerAnchor {
                sequence: append.sequence.get(),
                chain_digest: append.chain_digest,
            },
        )?;
        // No second learning writer is opened while the original is live.
        drop(writer);
        let (bootstrap, activation) =
            load_shared_terminal_process_bootstrap_v1(&descriptor, pin, &identity)?;
        let memory = CognitiveStore::open(&identity.layout).await?;
        let context = Context::seed(&memory, &identity).await?;
        let provider: Arc<dyn CurrentMemoryRetrievalContext> = context.clone();
        let config = config
            .with_cognitive_retrieval_mode(CognitiveRetrievalMode::HnmfRequired)
            .with_cognitive_retrieval_context(provider)?
            .with_shared_terminal_process_bootstrap(bootstrap)?
            .with_shared_terminal_retrieval_learning()?;
        drop(memory);

        let executable = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
            PathBuf::from(path)
        } else if codex_utils_cargo_bin::runfiles_available() {
            codex_utils_cargo_bin::resolve_bazel_runfile(
                Some("codex-rs/cli"),
                std::path::Path::new("codex"),
            )?
        } else {
            codex_utils_cargo_bin::cargo_bin("codex")?
        };
        if !executable.is_absolute() || !executable.is_file() {
            return Err("retrieval physical fixture requires the actual source-built Codex".into());
        }
        std::fs::write(
            identity.home_root.join("config.toml"),
            format!(
                "model = \"mock-model\"\napproval_policy = \"never\"\nsandbox_mode = \"read-only\"\nmodel_provider = \"retrieval_fixture\"\n[model_providers.retrieval_fixture]\nname = \"Original retrieval delivery qualification\"\nbase_url = \"{base_url}/v1\"\nwire_api = \"responses\"\nrequest_max_retries = 0\nstream_max_retries = 0\n"
            ),
        )?;
        codex_utils_home_dir::set_process_codex_home_override(
            AbsolutePathBuf::from_absolute_path(identity.home_root.clone())?,
        )?;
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
                        "actual daemon exited before readiness: {:?}",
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
        let handle = tokio::time::timeout(Duration::from_secs(2), activation.wait()).await??;
        let input = admit(&client, &identity, &registry, &original).await?;
        let (authorizer, issuer) =
            effect::start(&canonical.join("effect"), agent.as_str().to_owned(), 1).await?;
        let capture = Arc::new(NativeTurnObservationOwnerV1::new(
            agent.clone(),
            1,
            "mock-model".into(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 1,
                maximum_payload_bytes: 1024 * 1024,
            },
        )?);
        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: identity.control_socket.clone(),
            agent_id: agent,
            generation: 1,
            model: "mock-model".into(),
            timeout: Duration::from_secs(20),
        })?
        .with_turn_start_authorizer(Arc::new(authorizer))
        .with_observation_owner(Arc::clone(&capture))?;
        Ok(Self {
            root,
            identity,
            handle,
            context,
            original,
            input,
            driver,
            capture,
            signing: Arc::new(signing),
            runtime,
            issuer,
        })
    }

    pub async fn records(&self) -> TestResult<Vec<LedgerRecord>> {
        let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = self
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await?
        else {
            return Err("unexpected original Snapshot reply".into());
        };
        Ok(snapshot.records().to_vec())
    }

    pub async fn shutdown(self) -> TestResult<()> {
        self.runtime.abort();
        let _ = self.runtime.await;
        // The one expected original FinalUse request must actually complete.
        tokio::time::timeout(Duration::from_secs(2), self.issuer).await???;
        Ok(())
    }
}

async fn admit(
    client: &AgentdClient,
    identity: &AgentdIdentity,
    registry: &FleetRegistry,
    original: &NativeTerminalDecisionV1,
) -> TestResult<NativeRetrievalInputV1> {
    let generation = registry
        .load()?
        .agent(&identity.agent_id)
        .ok_or("missing original Fleet owner")?
        .lifecycle
        .generation;
    let mut material = b"hepta:agentd:objective-fence:v1\0".to_vec();
    material.extend_from_slice(identity.agent_id.as_str().as_bytes());
    material.extend_from_slice(&identity.spawn_generation.to_be_bytes());
    material.extend_from_slice(&generation.to_be_bytes());
    let snapshot = AgentRunSnapshot {
        run_id: original.decision.episode_id.to_string(),
        request_digest: digest("retrieval-physical-run").to_string(),
        objective_digest: original.decision.objective_digest.to_string(),
        body_digest: digest("native-body").to_string(),
        artifact_set_digest: digest("native-artifacts").to_string(),
        authority_epoch: 13,
        generation,
        fence_digest: Sha256Digest::for_bytes(&material).as_str().to_owned(),
        deadline_ms: owners::now_ms()? + 30_000,
    };
    let admitted = client.run_start(snapshot.clone()).await?;
    let context_digest = digest("retained-coordinator-context").to_string();
    let envelope_digest = digest("retained-coordinator-envelope").to_string();
    let attached = client
        .run_attach_context(
            admitted.revision,
            AgentContextAttachment {
                run_id: snapshot.run_id.clone(),
                request_digest: snapshot.request_digest,
                objective_digest: snapshot.objective_digest,
                body_digest: snapshot.body_digest,
                artifact_set_digest: snapshot.artifact_set_digest,
                authority_epoch: snapshot.authority_epoch,
                generation: snapshot.generation,
                fence_digest: snapshot.fence_digest,
                deadline_ms: snapshot.deadline_ms,
                context_digest: context_digest.clone(),
                compilation_receipt_digest: envelope_digest.clone(),
            },
        )
        .await?;
    Ok(NativeRetrievalInputV1 {
        query: "lemon".into(),
        limit: 4,
        ledger_binding_digest: digest("native-ledger-binding").to_string(),
        run_id: snapshot.run_id,
        run_revision: attached.revision,
        run_context_digest: context_digest,
        run_envelope_digest: envelope_digest,
    })
}
