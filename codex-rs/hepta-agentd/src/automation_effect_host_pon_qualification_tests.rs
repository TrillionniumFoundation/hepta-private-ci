//! Opt-in real native CLI interoperability. Missing inputs are failures; this
//! feature is never silently skipped or satisfied by the empty-output fixture.

use super::*;
use serde::Deserialize;
use std::process::Command;

#[path = "automation_effect_host_pon_race_tests.rs"]
mod races;

#[path = "automation_effect_host_pon_revocation_tests.rs"]
mod revocations;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Artifact {
    pub(super) path: PathBuf,
    pub(super) sha256: Sha256Digest,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Qualification {
    pub(super) schema_version: u32,
    pub(super) source_base_commit: String,
    pub(super) source_manifest: Artifact,
    pub(super) executable: Artifact,
    pub(super) first_packet: Artifact,
    pub(super) next_packet: Artifact,
    pub(super) reorg_packets: Vec<Artifact>,
}

pub(super) fn artifact(value: &Artifact, maximum: u64) -> anyhow::Result<Vec<u8>> {
    anyhow::ensure!(value.path.is_absolute() && value.path.canonicalize()? == value.path);
    let file = fs::File::open(&value.path)?;
    anyhow::ensure!(file.metadata()?.is_file() && file.metadata()?.len() <= maximum);
    let mut bytes = Vec::new();
    file.take(maximum + 1).read_to_end(&mut bytes)?;
    anyhow::ensure!(
        bytes.len() as u64 <= maximum && Sha256Digest::for_bytes(&bytes) == value.sha256
    );
    Ok(bytes)
}

pub(super) fn qualification() -> anyhow::Result<Qualification> {
    pon_qualification_phase!("qualification. loading pinned input manifest");
    let path = std::env::var_os("HEPTA_PON_NATIVE_QUALIFICATION_MANIFEST")
        .context("qualification feature requires a real native manifest")?;
    let mut bytes = Vec::new();
    fs::File::open(path)?.take(65_537).read_to_end(&mut bytes)?;
    anyhow::ensure!(bytes.len() <= 65_536);
    let value: Qualification = serde_json::from_slice(&bytes)?;
    anyhow::ensure!(
        value.schema_version == 1
            && value.source_base_commit.len() == 40
            && value
                .source_base_commit
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
            && (1..=8).contains(&value.reorg_packets.len())
    );
    // The binary may include an explicit, uncommitted source overlay. Bind the
    // real build manifest as well as the base; never attribute it to the base
    // commit alone or treat this interoperability test as a reproducible build.
    anyhow::ensure!(!artifact(&value.source_manifest, 4 * 1024 * 1024)?.is_empty());
    pon_qualification_phase!(
        "qualification. source manifest verified; initializing real SQLx fixture next"
    );
    Ok(value)
}

fn cli(
    executable: &Path,
    namespace: &Path,
    operation: &str,
    packet: &[u8],
) -> anyhow::Result<serde_json::Value> {
    pon_qualification_phase!("qualification. native {operation} starting");
    cli_in_context(executable, namespace, operation, packet, 1)
}

fn cli_in_context(
    executable: &Path,
    namespace: &Path,
    operation: &str,
    packet: &[u8],
    genesis_time_ms: u64,
) -> anyhow::Result<serde_json::Value> {
    let mut command = Command::new(executable);
    command
        .env_clear()
        .arg(operation)
        .args(["--development", "--store"])
        .arg(namespace)
        .arg("--genesis-time")
        .arg(genesis_time_ms.to_string())
        .args(["--state-backend", "legacy-v2", "--workers", "1"]);
    if !packet.is_empty() {
        command.arg("--packet-stdin");
    }
    let (success, stdout) = crate::automation_effect_pon::qualification_command(command, packet)?;
    pon_qualification_phase!("qualification. native {operation} returned, success={success}");
    anyhow::ensure!(
        success,
        "real native {operation} failed: {}",
        String::from_utf8_lossy(&stdout)
    );
    Ok(serde_json::from_slice(&stdout)?)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_wrong_context_namespace_is_refused_before_final_use_claim() -> anyhow::Result<()> {
    let inputs = qualification()?;
    let fixture = Fixture::new().await?;
    pon_qualification_phase!("qualification. wrong-context SQLx fixture ready");
    let root = fixture._temp.path().canonicalize()?;
    let executable = root.join("trnm-pon-node-wrong-context-qualified");
    private_write(
        &executable,
        &artifact(&inputs.executable, 512 * 1024 * 1024)?,
    )?;
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))?;
    let namespace = root.join("separate-genesis-2-namespace");
    let status = cli_in_context(&executable, &namespace, "status", &[], 2)?;
    assert_ne!(status["result"]["genesis"], DEVELOPMENT_GENESIS);
    let setup = configure(&fixture, &executable, namespace.clone())?;
    let first = artifact(
        &inputs.first_packet,
        MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
    )?;
    let intent = intent_for(&setup, &first);
    let now = now_ms()?;
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    let before = journal_snapshot(&fixture.store).await?;
    let native_before = Sha256Digest::for_bytes(&fs::read(namespace.join("native.sqlite"))?);
    let error = setup
        .host
        .execute(
            &fixture.store,
            &intent,
            &first,
            &grant,
            "wrong-native-context",
            now_ms()?,
        )
        .await
        .expect_err("existing genesis-2 namespace must fail a genesis-1 context probe");
    assert!(
        error
            .to_string()
            .contains("context could not be verified before FinalUse")
    );
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    assert!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .is_none()
    );
    assert_eq!(journal_snapshot(&fixture.store).await?, before);
    assert_eq!(
        Sha256Digest::for_bytes(&fs::read(namespace.join("native.sqlite"))?),
        native_before
    );
    setup
        .host
        .authority
        .claim(&grant, &intent.final_use_binding()?)?;
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 1);
    Ok(())
}

fn native_setup(
    fixture: &Fixture,
    inputs: &Qualification,
) -> anyhow::Result<(Setup, PathBuf, Vec<u8>)> {
    pon_qualification_phase!("qualification. SQLx fixture ready; validating real ELF");
    let root = fixture._temp.path().canonicalize()?;
    let executable = root.join("trnm-pon-node-qualified");
    let bytes = artifact(&inputs.executable, 512 * 1024 * 1024)?;
    private_write(&executable, &bytes)?;
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))?;
    pon_qualification_phase!("qualification. real ELF verified and copied");
    let namespace = root.join("actual-native-namespace");
    let status = cli(&executable, &namespace, "status", &[])?;
    assert_eq!(status["result"]["network"], DEVELOPMENT_NETWORK);
    assert_eq!(status["result"]["parameters"], DEVELOPMENT_PARAMETERS);
    assert_eq!(status["result"]["genesis"], DEVELOPMENT_GENESIS);
    let setup = configure(fixture, &executable, namespace)?;
    pon_qualification_phase!("qualification. pinned Host configuration ready");
    let first = artifact(
        &inputs.first_packet,
        MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
    )?;
    Ok((setup, executable, first))
}

fn current(
    result: AgentdAutomationEffectReconcileOutcome,
) -> anyhow::Result<crate::automation_effect_pon::PonReconcileOutcome> {
    let AgentdAutomationEffectReconcileOutcome::PonLocal(result) = result else {
        anyhow::bail!("missing native response namespace");
    };
    Ok(*result)
}

fn denied_authorities(value: &codex_hepta_agent_protocol::PonNativeObservationV3) {
    assert!(value.local_target_only);
    assert!(
        !value.global_absence_authority
            && !value.confirmation_authority
            && !value.finality_authority
            && !value.execution_authority
            && !value.production_activation
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_native_frontdoor_terminal_restart_observes_new_generation_and_reorg()
-> anyhow::Result<()> {
    let inputs = qualification()?;
    let fixture = Fixture::new().await?;
    let (setup, executable, first) = native_setup(&fixture, &inputs)?;
    let state = ready_state(&fixture, Arc::clone(&setup.host)).await?;
    let socket = fixture._temp.path().join("n.sock");
    let cancellation = CancellationToken::new();
    let server = crate::control::AgentdControlServer::bind(
        socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let serving = tokio::spawn(server.run());
    let client = crate::AgentdClient::new(socket, fixture.identity.agent_id.clone(), 1)?;
    let intent = intent_for(&setup, &first);
    let now = now_ms()?;
    pon_qualification_phase!("qualification.frontdoor.prepare.begin");
    prepare_effect(&fixture, now, &intent).await?;
    pon_qualification_phase!("qualification.frontdoor.prepare.end");
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    pon_qualification_phase!("qualification.frontdoor.execute.begin");
    let receipt = client
        .automation_execute_pon_closed_local_packet(
            intent.clone(),
            &first,
            grant,
            "actual-pon-delivery".to_string(),
        )
        .await?;
    pon_qualification_phase!("qualification.frontdoor.execute.end");
    assert_eq!(
        receipt.observation,
        crate::AutomationEffectObservation::Succeeded
    );
    assert!(
        fixture
            .store
            .taskflow_run(&intent.run_id)
            .await?
            .context("terminal run")?
            .lease_expires_at_ms
            .is_none()
    );
    let before = journal_snapshot(&fixture.store).await?;
    let authority_before = setup.host.authority.capacity()?;
    pon_qualification_phase!("qualification.frontdoor.reconcile.begin");
    let original = client
        .automation_reconcile_effect(
            intent.run_id.clone(),
            intent.step_id.clone(),
            intent.attempt,
        )
        .await?
        .pon_local
        .context("native current")?;
    pon_qualification_phase!("qualification.frontdoor.reconcile.end");
    assert_eq!(original.settlement, PonLocalSettlementModeV1::ReadOnly);
    let original = original.observation.context("fresh first generation")?;
    assert!(original.stored_exact && original.active_chain_member);
    denied_authorities(&original);
    cancellation.cancel();
    serving.await??;
    drop(state);
    let Setup {
        host,
        host_file,
        namespace,
        ..
    } = setup;
    drop(host);
    let Fixture {
        _temp,
        identity,
        store,
        ..
    } = fixture;
    drop(store);
    pon_qualification_phase!("qualification.reopen.begin");
    let store = AutomationStore::open(&identity.layout).await?;
    let host = AgentdAutomationEffectHost::open(&identity, &host_file)?;
    pon_qualification_phase!("qualification.reopen.end");
    let next = artifact(
        &inputs.next_packet,
        MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
    )?;
    cli(&executable, &namespace, "submit", &next)?;
    let later = current(
        host.reconcile(
            &store,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now_ms()?,
        )
        .await?,
    )?;
    assert_eq!(later.current.settlement, PonLocalSettlementModeV1::ReadOnly);
    assert!(later.historical_delivery.is_none());
    let later = later
        .current
        .observation
        .context("fresh post-restart generation")?;
    assert!(
        later.stored_exact && later.active_chain_member && later.generation > original.generation
    );
    denied_authorities(&later);
    for packet in &inputs.reorg_packets {
        cli(
            &executable,
            &namespace,
            "submit",
            &artifact(packet, MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64)?,
        )?;
    }
    let reorganized = current(
        host.reconcile(
            &store,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now_ms()?,
        )
        .await?,
    )?;
    assert_eq!(reorganized.current.current, PonLocalCurrentStateV1::Current);
    let reorganized = reorganized
        .current
        .observation
        .context("fresh reorg observation")?;
    assert!(
        reorganized.stored_exact
            && !reorganized.active_chain_member
            && reorganized.generation > later.generation
    );
    assert!(reorganized.active_depth.is_none() && reorganized.accepted_task.is_none());
    denied_authorities(&reorganized);
    assert_eq!(journal_snapshot(&store).await?, before);
    assert_eq!(host.authority.capacity()?, authority_before);
    assert!(_temp.path().exists());
    Ok(())
}

pub(super) enum ObservationWriteFault {
    Enable,
    Disable,
}

pub(super) async fn observation_write_fault(
    store: &AutomationStore,
    mode: ObservationWriteFault,
) -> anyhow::Result<()> {
    pon_qualification_phase!("qualification. opening observation fault control connection");
    let config = codex_state::SqliteConfig::from_sqlite_home(
        codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(
            store.path().parent().context("store parent")?,
        )?,
    );
    let pool = config.open_durable_evidence_pool(store.path()).await?;
    let statement = if matches!(mode, ObservationWriteFault::Enable) {
        "CREATE TRIGGER pon_qualification_observation_failure BEFORE INSERT ON taskflow_effect_dispatch_observations BEGIN SELECT RAISE(ABORT,'QUALIFIED_SQL_WRITE_FAILURE'); END"
    } else {
        "DROP TRIGGER pon_qualification_observation_failure"
    };
    sqlx::query(statement).execute(&pool).await?;
    pool.close().await;
    pon_qualification_phase!("qualification. observation fault control committed and closed");
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_native_acceptance_recovers_only_under_the_current_taskflow_fence()
-> anyhow::Result<()> {
    let inputs = qualification()?;
    let fixture = Fixture::new().await?;
    let (setup, _, first) = native_setup(&fixture, &inputs)?;
    let intent = intent_for(&setup, &first);
    let now = now_ms()?;
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    observation_write_fault(&fixture.store, ObservationWriteFault::Enable).await?;
    assert!(
        setup
            .host
            .execute(
                &fixture.store,
                &intent,
                &first,
                &grant,
                "native-observation-fault",
                now_ms()?
            )
            .await
            .is_err()
    );
    observation_write_fault(&fixture.store, ObservationWriteFault::Disable).await?;
    let authority_before = setup.host.authority.capacity()?;
    assert_eq!(authority_before.used_nonces, 1);
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .context("durable original")?;
    assert_eq!(
        fixture
            .store
            .authorized_pon_packet_recovery(&pending)
            .await?
            .context("exact original")?
            .as_bytes(),
        first
    );
    let result = current(
        setup
            .host
            .reconcile(
                &fixture.store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                now_ms()?,
            )
            .await?,
    )?;
    assert_eq!(
        result.current.settlement,
        PonLocalSettlementModeV1::CurrentTaskflowFence
    );
    assert_eq!(
        result
            .historical_delivery
            .context("settled delivery")?
            .observation,
        Some(TaskFlowStepObservation::Succeeded)
    );
    denied_authorities(
        &result
            .current
            .observation
            .context("real native observation")?,
    );
    assert_eq!(setup.host.authority.capacity()?, authority_before);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_native_expired_fence_observes_fresh_generation_without_settlement()
-> anyhow::Result<()> {
    let inputs = qualification()?;
    let fixture = Fixture::new().await?;
    let (setup, executable, first) = native_setup(&fixture, &inputs)?;
    let intent = intent_for(&setup, &first);
    let now = now_ms()?;
    prepare_effect_with_lease(&fixture, now, &intent, 3_000).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    observation_write_fault(&fixture.store, ObservationWriteFault::Enable).await?;
    assert!(
        setup
            .host
            .execute(
                &fixture.store,
                &intent,
                &first,
                &grant,
                "native-expired-fault",
                now_ms()?
            )
            .await
            .is_err()
    );
    observation_write_fault(&fixture.store, ObservationWriteFault::Disable).await?;
    let before = journal_snapshot(&fixture.store).await?;
    let authority_before = setup.host.authority.capacity()?;
    let expiry = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("run")?
        .lease_expires_at_ms
        .context("lease")?;
    tokio::time::sleep(Duration::from_millis(expiry.saturating_sub(now_ms()?) + 5)).await;
    let first_read = current(
        setup
            .host
            .reconcile(
                &fixture.store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                now_ms()?,
            )
            .await?,
    )?;
    assert_eq!(
        first_read.current.settlement,
        PonLocalSettlementModeV1::ReadOnly
    );
    assert!(first_read.historical_delivery.is_none());
    let first_generation = first_read
        .current
        .observation
        .context("first native generation")?
        .generation;
    let Setup {
        host,
        host_file,
        namespace,
        ..
    } = setup;
    drop(host);
    let Fixture {
        _temp,
        identity,
        store,
        ..
    } = fixture;
    drop(store);
    pon_qualification_phase!("qualification.reopen.begin");
    let store = AutomationStore::open(&identity.layout).await?;
    let host = AgentdAutomationEffectHost::open(&identity, &host_file)?;
    pon_qualification_phase!("qualification.reopen.end");
    cli(
        &executable,
        &namespace,
        "submit",
        &artifact(
            &inputs.next_packet,
            MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
        )?,
    )?;
    let later = current(
        host.reconcile(
            &store,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now_ms()?,
        )
        .await?,
    )?;
    assert_eq!(later.current.settlement, PonLocalSettlementModeV1::ReadOnly);
    assert!(later.historical_delivery.is_none());
    let observation = later
        .current
        .observation
        .context("fresh native generation")?;
    assert!(observation.stored_exact && observation.generation > first_generation);
    denied_authorities(&observation);
    assert_eq!(journal_snapshot(&store).await?, before);
    assert_eq!(host.authority.capacity()?, authority_before);
    assert!(_temp.path().exists());
    Ok(())
}
