//! Two actual executable entry points with local qualification authorities.
//! Fixture bootstrap is explicit; the production descriptor only opens history.

use std::fs::File;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Stdio;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agentd as recovery_api;
use codex_hepta_agentd::*;

#[path = "recovery.rs"]
mod recovery;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use tokio::io::AsyncWriteExt;
use tokio::process::Child;
use tokio::process::Command;

use crate::TestResult;
use crate::endpoint::Endpoint;
use crate::owners::Signing;
use crate::owners::digest;
use crate::owners::{self};

pub(super) struct ProcessHost {
    pub root: tempfile::TempDir,
    pub identity: AgentdIdentity,
    pub signing: Arc<Signing>,
    pub source: CognitiveStore,
    pub policy: Sha256Digest,
    pub originals: Vec<NativeTerminalDecisionV1>,
    pub descriptor_digest: Digest32,
    registry: FleetRegistry,
    daemon: Child,
    issuers: Vec<tokio::task::JoinHandle<TestResult<()>>>,
    final_use_path: PathBuf,
    concurrent_final_use_paths: [PathBuf; 2],
    worker: PathBuf,
}

pub(super) fn write_private(path: &Path, bytes: &[u8]) -> TestResult<()> {
    std::fs::write(path, bytes)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
    Ok(())
}

impl ProcessHost {
    pub async fn start(base_url: &str) -> TestResult<Self> {
        let mut fixture = tempfile::Builder::new();
        fixture
            .prefix("ncp")
            .permissions(std::fs::Permissions::from_mode(0o700));
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000042")?;
        let socket_tmp = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR").map(PathBuf::from);
        if socket_tmp.as_ref().is_some_and(|path| !path.is_absolute()) {
            return Err("HEPTA_TEST_SOCKET_TMPDIR must be an absolute directory".into());
        }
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
        let fleet_path = canonical.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
        if socket_tmp.is_some() {
            let layout = fleet.layout().agent(&agent);
            let capture_socket = native_capture_socket_path_v1(layout.agentd_control_socket());
            let forwarded_socket = capture_socket.with_file_name("native-capture-forward.sock");
            let observer_socket = canonical.join("repeat-preflight-observer/observer.sock");
            for socket in [
                layout.agentd_control_socket(),
                layout.matrixd_control_socket(),
                layout.app_server_socket(),
                capture_socket.as_path(),
                forwarded_socket.as_path(),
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
        let source_workspace = canonical.join("source-workspace");
        std::fs::create_dir(&workspace)?;
        std::fs::create_dir(&source_workspace)?;
        let record = registry.register(AgentManifest::new(
            agent.clone(),
            WorkspaceBinding::new(&workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        let source_record = registry.register(AgentManifest::new(
            AgentId::parse("00000000-0000-4000-8000-000000000041")?,
            WorkspaceBinding::new(&source_workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        // Prepare and sign the real initial image while this registered owner
        // is still Stopped. Ordinary process startup cannot mint this authority.
        let (recovery_frontier, recovery_trust) =
            recovery::stage_initial(&canonical, &fleet_path, &agent, record.lifecycle.generation)?;
        registry.compare_and_transition(&agent, 0, AgentLifecycle::Starting)?;
        let config = AgentdConfig::load(
            canonical.join("fleet"),
            agent.clone(),
            1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )?;
        let identity = config.identity().clone();
        drop(config); // Release the fixture inspection lock before the real binary.
        let source = CognitiveStore::open(&source_record.layout).await?;
        let consumer = FederationConsumerAccess::new(
            agent.clone(),
            workspace_binding_digest(&identity.workspace),
        );
        let policy = crate::legacy::seed_replay(&source, &consumer).await?;
        let learning_path = canonical.join("learning");
        let (mut writer, signing) = owners::learning(
            &learning_path,
            |witness, _binding| Ok(witness),
            owners::now_ms()?,
        )?;
        std::fs::set_permissions(&learning_path, std::fs::Permissions::from_mode(0o700))?;
        for name in ["ledger", "witness"] {
            std::fs::set_permissions(
                learning_path.join(name),
                std::fs::Permissions::from_mode(0o600),
            )?;
        }
        let mut originals = Vec::new();
        for name in [
            "process-default",
            "process-capture",
            "process-lost-reply",
            "process-revoke",
            "process-withdrawn",
            "process-concurrent-a",
            "process-concurrent-b",
        ] {
            let mut decision = owners::decision(name)?;
            decision.run_snapshot_digest = digest("artifacts");
            let evidence = signing.sign(
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&decision)?,
            )?;
            let predecessor = writer.snapshot()?.head_digest;
            writer.append_decision(predecessor, decision.clone(), &evidence, owners::now_ms()?)?;
            originals.push(NativeTerminalDecisionV1 {
                predecessor,
                decision,
                evidence,
            });
        }
        drop(writer);
        let descriptor = serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.agentd.native-capture-process.v1", "agent_id":agent,
            "spawn_generation":1, "source_owner":source.owner_agent_id(),
            "policy_id":policy, "parameter_scope":"native.terminal",
            "ledger_path":learning_path.join("ledger"), "witness_path":learning_path.join("witness"),
            "ledger_binding":digest("native-ledger-binding").to_string(), "max_records":64,
            "trust":NativeCaptureTrustWireV1 { root:signing.trust_root.clone(), signed:signing.distribution.clone() },
        }))?;
        let descriptor_path = identity.home_root.join("capture.json");
        write_private(&descriptor_path, &descriptor)?;
        let descriptor_digest = Digest32::of_bytes(&descriptor);
        write_private(&identity.home_root.join("config.toml"), format!(
            "model = \"mock-model\"\napproval_policy = \"never\"\nsandbox_mode = \"read-only\"\nmodel_provider = \"capture_fixture\"\n[model_providers.capture_fixture]\nname = \"Native capture process fixture\"\nbase_url = \"{base_url}/v1\"\nwire_api = \"responses\"\nrequest_max_retries = 0\nstream_max_retries = 0\n"
        ).as_bytes())?;
        let executable = codex_utils_cargo_bin::cargo_bin("codex-hepta-agentd")?;
        let worker = codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?;
        let mut daemon = Command::new(executable)
            .arg("--evidence-recovery-frontier-file")
            .arg(&recovery_frontier)
            .arg("--evidence-recovery-trust-file")
            .arg(&recovery_trust)
            .arg("--native-capture-descriptor")
            .arg(&descriptor_path)
            .arg("--native-capture-descriptor-digest")
            .arg(descriptor_digest.to_string())
            .env("HEPTA_FLEET_ROOT", &identity.fleet_root)
            .env(HEPTA_AGENT_ID_ENV, identity.agent_id.as_str())
            .env(HEPTA_AGENT_GENERATION_ENV, "1")
            .env(HEPTA_AGENT_HOME_ENV, &identity.home_root)
            .env(HEPTA_AGENT_RUN_ROOT_ENV, &identity.run_root)
            .env("CODEX_HOME", &identity.home_root)
            .current_dir(&identity.workspace)
            .kill_on_drop(true)
            .stdout(Stdio::from(File::create(canonical.join("agentd.stdout"))?))
            .stderr(Stdio::from(File::create(canonical.join("agentd.stderr"))?))
            .spawn()?;
        let client = AgentdClient::new(identity.control_socket.clone(), agent.clone(), 1)?;
        let ready = tokio::time::timeout(Duration::from_secs(20), async {
            let mut promoted = false;
            loop {
                if let Some(status) = daemon.try_wait()? {
                    return Err(format!(
                        "real Agentd binary exited {status}: {}",
                        std::fs::read_to_string(canonical.join("agentd.stderr"))?
                    )
                    .into());
                }
                if let Ok(health) = client.health().await {
                    if health.promotion_ready && !promoted {
                        registry.compare_and_transition(&agent, 1, AgentLifecycle::Running)?;
                        promoted = true;
                    }
                    if health.ready
                        && native_capture_socket_path_v1(&identity.control_socket).exists()
                    {
                        return Ok::<(), Box<dyn std::error::Error + Send + Sync>>(());
                    }
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        })
        .await;
        ready??;
        let effect_root = canonical.join("effect");
        let (_authorizer, issuer) =
            crate::effect::start(&effect_root, agent.to_string(), 4).await?;
        let final_use_path = canonical.join("effect.json");
        let effect_key = ed25519_dalek::SigningKey::from_bytes(&[79; 32]);
        write_private(
            &final_use_path,
            &serde_json::to_vec(&serde_json::json!({
                "issuer_socket":effect_root.join("issuer.sock"), "issuer_uid":std::fs::metadata(&effect_root)?.uid(),
                "signer_id":"capture-fixture-effect-authority", "verifying_key":effect_key.verifying_key().to_bytes(),
                "authority_state_dir":effect_root.join("binary-verifier"), "authority_epoch":9,
                "revocation_revision":1, "revoked_grant_ids":[], "issuer_timeout_ms":2000,
                "issuer_process_identity":null,
            }))?,
        )?;
        let mut issuers = vec![issuer];
        let concurrent_final_use_paths = [
            canonical.join("effect-a.json"),
            canonical.join("effect-b.json"),
        ];
        for (slot, (name, seed)) in [
            ("capture-fixture-effect-a", [80; 32]),
            ("capture-fixture-effect-b", [81; 32]),
        ]
        .into_iter()
        .enumerate()
        {
            let directory = canonical.join(name);
            let (_authorizer, issuer) =
                crate::effect::start_named(&directory, agent.to_string(), 1, name, seed).await?;
            let key = ed25519_dalek::SigningKey::from_bytes(&seed);
            write_private(
                &concurrent_final_use_paths[slot],
                &serde_json::to_vec(&serde_json::json!({
                    "issuer_socket":directory.join("issuer.sock"), "issuer_uid":std::fs::metadata(&directory)?.uid(),
                    "signer_id":name, "verifying_key":key.verifying_key().to_bytes(),
                    "authority_state_dir":directory.join("binary-verifier"), "authority_epoch":9,
                    "revocation_revision":1, "revoked_grant_ids":[], "issuer_timeout_ms":2000,
                    "issuer_process_identity":null,
                }))?,
            )?;
            issuers.push(issuer);
        }
        Ok(Self {
            root,
            identity,
            signing: Arc::new(signing),
            source,
            policy,
            originals,
            descriptor_digest,
            registry,
            daemon,
            issuers,
            final_use_path,
            concurrent_final_use_paths,
            worker,
        })
    }

    pub async fn admit(&self, index: usize) -> TestResult<NativeIntelligenceRunBinding> {
        self.admit_with_snapshot(index)
            .await
            .map(|(binding, _)| binding)
    }

    pub async fn admit_with_snapshot(
        &self,
        index: usize,
    ) -> TestResult<(NativeIntelligenceRunBinding, AgentRunSnapshot)> {
        let original = &self.originals[index];
        let generation = self
            .registry
            .load()?
            .agent(&self.identity.agent_id)
            .ok_or("Agent")?
            .lifecycle
            .generation;
        let mut material = b"hepta:agentd:objective-fence:v1\0".to_vec();
        material.extend_from_slice(self.identity.agent_id.as_str().as_bytes());
        material.extend_from_slice(&self.identity.spawn_generation.to_be_bytes());
        material.extend_from_slice(&generation.to_be_bytes());
        let run = AgentRunSnapshot {
            run_id: original.decision.episode_id.to_string(),
            request_digest: digest(&format!("request.{index}")).to_string(),
            objective_digest: original.decision.objective_digest.to_string(),
            body_digest: digest("body").to_string(),
            artifact_set_digest: digest("artifacts").to_string(),
            authority_epoch: 13,
            generation,
            fence_digest: Sha256Digest::for_bytes(&material).as_str().to_owned(),
            deadline_ms: owners::now_ms()? + 45_000,
        };
        let client = AgentdClient::new(
            self.identity.control_socket.clone(),
            self.identity.agent_id.clone(),
            1,
        )?;
        let retained = run.clone();
        let admitted = client.run_start(run.clone()).await?;
        let context = digest(&format!("context.{index}")).to_string();
        let envelope = digest(&format!("envelope.{index}")).to_string();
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
                    generation,
                    fence_digest: run.fence_digest,
                    deadline_ms: run.deadline_ms,
                    context_digest: context.clone(),
                    compilation_receipt_digest: envelope.clone(),
                },
            )
            .await?;
        Ok((
            NativeIntelligenceRunBinding {
                run_id: run.run_id,
                expected_revision: attached.revision,
                context_digest: context,
                envelope_digest: envelope,
            },
            retained,
        ))
    }

    pub fn capture_config(
        &self,
        index: usize,
        endpoint: &Endpoint,
        original: NativeTerminalDecisionV1,
        policy: &Sha256Digest,
    ) -> TestResult<(PathBuf, Digest32)> {
        let value = serde_json::json!({
            "schema":"hepta.worker.native-capture.v1", "agent_id":self.identity.agent_id,
            "generation":1, "owner_socket":native_capture_socket_path_v1(&self.identity.control_socket),
            "owner_descriptor_digest":self.descriptor_digest.to_string(), "policy_id":policy,
            "decision":NativeCaptureDecisionWireV1 { original }, "observer_socket":endpoint.socket,
            "observer_uid":std::fs::metadata(&endpoint.socket)?.uid(),
            "observer_principal":self.signing.principals[1].principal_id.to_string(), "timeout_ms":5000,
        });
        let bytes = serde_json::to_vec(&value)?;
        let path = self
            .root
            .path()
            .join(format!("worker-capture-{index}.json"));
        write_private(&path, &bytes)?;
        Ok((path, Digest32::of_bytes(&bytes)))
    }

    pub async fn worker(
        &self,
        index: usize,
        binding: &NativeIntelligenceRunBinding,
        capture: Option<&(PathBuf, Digest32)>,
    ) -> TestResult<std::process::Output> {
        let mut command = Command::new(&self.worker);
        // Concurrent workers retain two explicitly independent issuance and
        // nonce-owner domains. Never split one identity across fresh state dirs
        // to bypass the real authority's exclusive ownership/replay protection.
        let final_use_path = if (5..=6).contains(&index) {
            &self.concurrent_final_use_paths[index - 5]
        } else {
            &self.final_use_path
        };
        command
            .args(["--profile", "native-app-server", "--agentd-socket"])
            .arg(&self.identity.control_socket)
            .args([
                "--agent-id",
                self.identity.agent_id.as_str(),
                "--generation",
                "1",
                "--model",
                "mock-model",
                "--journal",
            ])
            .arg(self.journal(index))
            .args([
                "--request-id",
                &self.request_id(index),
                "--maximum-in-flight",
                "1",
                "--final-use-authority-config",
            ])
            .arg(final_use_path)
            .args([
                "--timeout-ms",
                "10000",
                "--intelligence-run-id",
                &binding.run_id,
                "--intelligence-revision",
                &binding.expected_revision.to_string(),
                "--intelligence-context-digest",
                &binding.context_digest,
                "--intelligence-envelope-digest",
                &binding.envelope_digest,
            ]);
        if let Some((path, digest)) = capture {
            command
                .arg("--native-capture-config")
                .arg(path)
                .arg("--native-capture-config-digest")
                .arg(digest.to_string());
        }
        let mut child = command
            .current_dir(&self.identity.workspace)
            .kill_on_drop(true)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        child
            .stdin
            .take()
            .ok_or("worker stdin")?
            .write_all(b"Return the qualification response.")
            .await?;
        Ok(tokio::time::timeout(Duration::from_secs(20), child.wait_with_output()).await??)
    }

    pub fn request_id(&self, index: usize) -> String {
        format!("{}.physical", self.originals[index].decision.episode_id)
    }
    pub fn journal(&self, index: usize) -> PathBuf {
        self.root.path().join(format!("worker-{index}.journal"))
    }

    pub async fn revoke(&self) -> TestResult<()> {
        let consumer = FederationConsumerAccess::new(
            self.identity.agent_id.clone(),
            workspace_binding_digest(&self.identity.workspace),
        );
        let source = self
            .source
            .read_shared_experience(
                &consumer,
                &self.policy,
                &SharedExperiencePurposeV1::Replay {
                    parameter_scope: "native.terminal".into(),
                    artifact_consumer: self.identity.agent_id.clone(),
                },
            )
            .await?;
        self.source
            .revoke_shared_experience(
                &CognitiveAccess::agent_private(self.source.owner_agent_id().clone()),
                &source,
            )
            .await?;
        Ok(())
    }

    pub async fn stop_and_records(&mut self) -> TestResult<Vec<LedgerRecord>> {
        self.daemon.kill().await?;
        self.daemon.wait().await?;
        for issuer in &self.issuers {
            issuer.abort();
        }
        let directory = self.root.path().join("learning");
        let binding = digest("native-ledger-binding");
        let witness = LedgerWitnessStore::recover(File::open(directory.join("witness"))?, binding)?;
        let snapshot = inspect_ledger(
            File::open(directory.join("ledger"))?,
            binding,
            64,
            witness.frontier()?.anchor,
        )?;
        Ok(snapshot.records().to_vec())
    }
}
