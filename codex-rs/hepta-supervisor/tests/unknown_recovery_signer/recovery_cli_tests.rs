//! Real external signer -> recovery CLI -> existing daemon/owner boundary.
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::Command;
use std::process::Output;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_supervisor::H7H89ProductionGrantVerifier;
use codex_hepta_supervisor::H7H89ProductionTransition;
use codex_hepta_supervisor::ProductionMutationState;
use codex_hepta_supervisor::ProductionMutationStatus;
use codex_hepta_supervisor::ProductionRecoveryDecision;
use codex_hepta_supervisor::SIGNED_INTENT_FILE;
use codex_hepta_supervisor::SignResponse;
use codex_hepta_supervisor::SignedIntentStatus;
use codex_hepta_supervisor::SignedSupervisorIntent;
use codex_hepta_supervisor::SupervisorError;
use codex_hepta_supervisor::SupervisordClient;
use codex_hepta_supervisor::SupervisordControlFence;
use codex_hepta_supervisor::authority_epoch_for_supervisor_epoch;
use codex_hepta_supervisor::read_signed_intent;
use codex_hepta_supervisor::run_supervisord_with_grant_verifier;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tokio_util::sync::CancellationToken;

struct RecoveryFixture {
    temporary: tempfile::TempDir,
    root: HeptaFleetRoot,
    registry: FleetRegistry,
    agent: AgentId,
    run_root: PathBuf,
    intent: SignedSupervisorIntent,
}

impl RecoveryFixture {
    fn new() -> Result<Self> {
        // Keep the actual Unix socket short on both Linux and Darwin.
        let temporary = tempfile::Builder::new().prefix("hsr-").tempdir_in("/tmp")?;
        let parent = temporary.path().canonicalize()?;
        let root = HeptaFleetRoot::parse(parent.join("fleet"))?;
        let registry = FleetRegistry::initialize(root.clone())?;
        std::os::unix::net::SocketAddr::from_pathname(registry.layout().supervisor_socket())?;
        let workspace = parent.join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent =
            AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").map_err(anyhow::Error::msg)?;
        registry.register(AgentManifest::new(
            agent.clone(),
            WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
            ResourceBudget::local_default(),
        )?)?;
        let program = parent.join("admitted-program");
        std::fs::write(&program, b"#!/bin/sh\nexit 0\n")?;
        std::fs::set_permissions(&program, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let source = ReleaseId::parse("cli-recovery-source")?;
        let target = ReleaseId::parse("cli-recovery-target")?;
        for release in [&source, &target] {
            registry.install_release(release.clone(), &program, Vec::new())?;
            registry.allow_release(&agent, release)?;
        }
        registry.compare_and_set_release_state(
            &agent,
            /*expected_generation*/ 0,
            Some(source.clone()),
            /*previous*/ None,
        )?;
        let starting = registry.compare_and_transition(
            &agent,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        registry.compare_and_transition(&agent, starting.generation, AgentLifecycle::Failed)?;
        let record = registry.load_agent(&agent)?;
        let run_root = record.layout.run_root().to_path_buf();
        let intent = SignedSupervisorIntent::new(
            Sha256Digest::for_bytes(b"cli-recovery-unresolved-grant"),
            agent.to_string(),
            H7H89ProductionTransition::Upgrade,
            source.to_string(),
            target.to_string(),
            /*expected_control_revision*/ 0,
            record.lifecycle.generation,
            /*authority_epoch*/ 1,
            SignedIntentStatus::RecoveryRequired,
        )?;
        std::fs::create_dir_all(&run_root)?;
        std::fs::write(
            run_root.join(SIGNED_INTENT_FILE),
            serde_json::to_vec(&intent)?,
        )?;
        let now_ms = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        // Use the supported legacy main-budget input with a still-pending claim.
        // Its future eligibility keeps this transport fixture from spawning a child;
        // the recovery operation must preserve every byte and the pending claim.
        let budget = serde_json::json!({
            "schema_version": 1,
            "window_started_unix_ms": now_ms,
            "attempts": 1,
            "pending": true,
            "next_eligible_unix_ms": now_ms.checked_add(/*rhs*/ 60_000).context("budget time")?,
        });
        std::fs::write(
            run_root.join("supervisor-restart-budget.json"),
            serde_json::to_vec(&budget)?,
        )?;
        Ok(Self {
            temporary,
            root,
            registry,
            agent,
            run_root,
            intent,
        })
    }

    fn sign(
        &self,
        fence: &SupervisordControlFence,
        key: &SigningKey,
        issued_at: u64,
        expires_at: u64,
    ) -> Result<ProductionRecoveryDecision> {
        let record = self.registry.load_agent(&self.agent)?;
        let source = self.registry.resolve_release_binding(
            &self.agent,
            record
                .release_state
                .current
                .as_ref()
                .context("current source")?,
        )?;
        let request = serde_json::json!({
            "operation": "abandon_unknown", "signer_id": "operator", "signer_epoch": 4,
            "intent": self.intent,
            "source": {
                "release_id": source.release_id,
                "manifest_sha256": source.manifest_sha256,
                "agentd_program_sha256": source.agentd_program_sha256,
                "matrixd_program_sha256": source.matrixd_program_sha256,
                "admission_frontier_sha256": source.admission_frontier_sha256,
            },
            "release_state_generation": record.release_state.generation,
            "lifecycle_generation": fence.lifecycle_generation,
            "authority_epoch": authority_epoch_for_supervisor_epoch(fence.supervisor_epoch.as_str()),
            "issued_at_unix_seconds": issued_at, "expires_at_unix_seconds": expires_at,
        });
        let request_path = self.temporary.path().join("issuer-request.json");
        let key_path = self.temporary.path().join("external-test-key");
        std::fs::write(&request_path, serde_json::to_vec(&request)?)?;
        std::fs::write(&key_path, key.to_bytes())?;
        std::fs::set_permissions(&key_path, std::fs::Permissions::from_mode(/*mode*/ 0o600))?;
        let signed = Command::new(codex_utils_cargo_bin::cargo_bin("hepta-authority-signer")?)
            .arg("--sign")
            .arg("--key-file")
            .arg(key_path)
            .arg("--request")
            .arg(request_path)
            .output()?;
        ensure!(
            signed.status.success(),
            "{}",
            String::from_utf8_lossy(&signed.stderr)
        );
        let SignResponse::ProductionRecovery { decision } = serde_json::from_slice(&signed.stdout)?
        else {
            anyhow::bail!("external signer returned the wrong response");
        };
        Ok(decision)
    }

    async fn resolve(
        &self,
        fence: &SupervisordControlFence,
        decision: &ProductionRecoveryDecision,
    ) -> Result<Output> {
        let request_path = self.temporary.path().join("signed-recovery.json");
        std::fs::write(
            &request_path,
            serde_json::to_vec(&serde_json::json!({
                "fence": fence, "decision": decision,
            }))?,
        )?;
        let binary = codex_utils_cargo_bin::cargo_bin("hepta-supervisor-intent-recovery")?;
        let socket = self.registry.layout().supervisor_socket().to_path_buf();
        Ok(tokio::task::spawn_blocking(move || {
            Command::new(binary)
                .arg("resolve-signed")
                .arg("--socket")
                .arg(socket)
                .arg("--request")
                .arg(request_path)
                .output()
        })
        .await??)
    }
}

struct DaemonTask {
    cancellation: CancellationToken,
    task: Option<tokio::task::JoinHandle<std::result::Result<(), SupervisorError>>>,
}

impl DaemonTask {
    async fn start(fixture: &RecoveryFixture) -> Result<(Self, SupervisordClient)> {
        let cancellation = CancellationToken::new();
        let verifier = H7H89ProductionGrantVerifier::new(
            "operator",
            /*signer_epoch*/ 4,
            SigningKey::from_bytes(&[9; 32]).verifying_key(),
        )?;
        let task = tokio::spawn(run_supervisord_with_grant_verifier(
            fixture.root.clone(),
            cancellation.clone(),
            verifier,
        ));
        let owner = Self {
            cancellation,
            task: Some(task),
        };
        let client =
            SupervisordClient::new(fixture.registry.layout().supervisor_socket().to_path_buf())?;
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 10);
        loop {
            match client.health().await {
                Ok(health) => {
                    assert_eq!(health.observed_faults, 0);
                    return Ok((owner, client));
                }
                Err(error) => ensure!(Instant::now() < deadline, "daemon readiness: {error}"),
            }
            tokio::time::sleep(Duration::from_millis(/*millis*/ 25)).await;
        }
    }

    async fn stop(mut self) -> Result<()> {
        self.cancellation.cancel();
        if let Some(task) = self.task.as_mut() {
            let joined = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), task)
                .await
                .context("daemon cancellation deadline")?;
            joined.context("join real daemon")??;
        }
        let _ = self.task.take();
        Ok(())
    }
}

impl Drop for DaemonTask {
    fn drop(&mut self) {
        self.cancellation.cancel();
        if let Some(task) = self.task.as_ref() {
            task.abort();
        }
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_recovery_cli_reaches_the_real_owner_and_retains_unknown_and_pending_budget()
-> Result<()> {
    let fixture = RecoveryFixture::new()?;
    let (daemon, client) = DaemonTask::start(&fixture).await?;
    let snapshot = client.snapshot(fixture.agent.clone()).await?;
    let release_state = fixture.registry.load_agent(&fixture.agent)?.release_state;
    let budget_path = fixture.run_root.join("supervisor-restart-budget.json");
    let budget_before = std::fs::read(&budget_path)?;
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    let decision = fixture.sign(
        &snapshot.control_fence,
        &SigningKey::from_bytes(&[9; 32]),
        now,
        now + 60,
    )?;
    let output = fixture.resolve(&snapshot.control_fence, &decision).await?;
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let state: ProductionMutationState = serde_json::from_slice(&output.stdout)?;
    assert_eq!(state.receipt.status, ProductionMutationStatus::Aborted);
    assert!(!state.receipt.promotion);
    assert_eq!(state.unknown_effects.len(), 1);
    assert_eq!(state.unknown_effects[0].decision, decision);
    assert_eq!(
        client
            .production_mutation_status(fixture.agent.clone())
            .await?,
        Some(state.clone())
    );
    assert!(
        client
            .release_selection(fixture.agent.clone())
            .await?
            .is_none()
    );
    assert_eq!(
        fixture.registry.load_agent(&fixture.agent)?.release_state,
        release_state
    );
    assert_eq!(std::fs::read(&budget_path)?, budget_before);
    let terminal = read_signed_intent(&fixture.run_root)?.context("durable unknown disposition")?;
    assert_eq!(terminal.status, SignedIntentStatus::Aborted);
    assert_eq!(terminal.unknown_effects, state.unknown_effects);
    daemon.stop().await?;
    let (reopened, client) = DaemonTask::start(&fixture).await?;
    let cold = client
        .production_mutation_status(fixture.agent.clone())
        .await?
        .context("cold disposition")?;
    assert_eq!(cold.intent_sha256, state.intent_sha256);
    assert_eq!(cold.receipt.status, ProductionMutationStatus::Aborted);
    assert_eq!(cold.unknown_effects, state.unknown_effects);
    assert!(
        client
            .release_selection(fixture.agent.clone())
            .await?
            .is_none()
    );
    assert_eq!(
        fixture.registry.load_agent(&fixture.agent)?.release_state,
        release_state
    );
    assert_eq!(std::fs::read(&budget_path)?, budget_before);
    assert_eq!(read_signed_intent(&fixture.run_root)?, Some(terminal));
    reopened.stop().await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_recovery_cli_rejects_wrong_signature_expiry_and_fence_without_writes() -> Result<()>
{
    let fixture = RecoveryFixture::new()?;
    let (daemon, client) = DaemonTask::start(&fixture).await?;
    let snapshot = client.snapshot(fixture.agent.clone()).await?;
    let state_before = client
        .production_mutation_status(fixture.agent.clone())
        .await?
        .context("unresolved intent")?;
    assert_eq!(
        state_before.receipt.status,
        ProductionMutationStatus::RecoveryRequired
    );
    let release_state = fixture.registry.load_agent(&fixture.agent)?.release_state;
    let intent_path = fixture.run_root.join(SIGNED_INTENT_FILE);
    let budget_path = fixture.run_root.join("supervisor-restart-budget.json");
    let intent_before = std::fs::read(&intent_path)?;
    let budget_before = std::fs::read(&budget_path)?;
    for case in ["wrong signature", "expired", "wrong fence"] {
        let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
        let (key, issued, expires) = match case {
            "wrong signature" => (SigningKey::from_bytes(&[8; 32]), now, now + 60),
            "expired" => (SigningKey::from_bytes(&[9; 32]), now - 120, now - 60),
            "wrong fence" => (SigningKey::from_bytes(&[9; 32]), now, now + 60),
            _ => unreachable!(),
        };
        let decision = fixture.sign(&snapshot.control_fence, &key, issued, expires)?;
        let mut fence = snapshot.control_fence.clone();
        let expected_code = if case == "wrong fence" {
            fence.lifecycle_generation += 1;
            "(stale_control_fence)"
        } else {
            // Existing daemon semantics: an entered recovery error is not a
            // proof of no write. This fixture independently observes no write.
            "(operation_indeterminate)"
        };
        let output = fixture.resolve(&fence, &decision).await?;
        assert!(!output.status.success(), "{case}");
        assert!(output.stdout.is_empty(), "{case}");
        assert!(
            String::from_utf8_lossy(&output.stderr).contains(expected_code),
            "{case}: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert_eq!(std::fs::read(&intent_path)?, intent_before, "{case}");
        assert_eq!(std::fs::read(&budget_path)?, budget_before, "{case}");
        assert_eq!(
            fixture.registry.load_agent(&fixture.agent)?.release_state,
            release_state,
            "{case}"
        );
        assert_eq!(
            client
                .production_mutation_status(fixture.agent.clone())
                .await?,
            Some(state_before.clone()),
            "{case}"
        );
        assert!(
            client
                .release_selection(fixture.agent.clone())
                .await?
                .is_none(),
            "{case}"
        );
    }
    // Prove that the unchanged owner/fence is a valid recovery cut after all
    // three refusals; the negative cases did not merely use an unusable fixture.
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    let decision = fixture.sign(
        &snapshot.control_fence,
        &SigningKey::from_bytes(&[9; 32]),
        now,
        now + 60,
    )?;
    let accepted = fixture.resolve(&snapshot.control_fence, &decision).await?;
    assert!(
        accepted.status.success(),
        "{}",
        String::from_utf8_lossy(&accepted.stderr)
    );
    let state: ProductionMutationState = serde_json::from_slice(&accepted.stdout)?;
    assert_eq!(state.receipt.status, ProductionMutationStatus::Aborted);
    assert_eq!(state.unknown_effects[0].decision, decision);
    assert_eq!(std::fs::read(&budget_path)?, budget_before);
    daemon.stop().await?;
    Ok(())
}
