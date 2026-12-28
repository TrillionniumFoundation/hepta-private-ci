//! Real Agentd/SQLx/control tests. `/bin/true` is an explicit transport-failure
//! fixture and its empty output can never establish native PoN acceptance.

use super::tests::Fixture;
use super::tests::effect_intent;
use super::tests::hex;
use super::tests::prepare_effect;
use super::tests::prepare_effect_with_lease;
use super::tests::signed_final_use;
use super::*;
use anyhow::Context;
use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES;
use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_PACKET_BYTES;
use codex_hepta_agent_protocol::PonLocalCurrentStateV1;
use codex_hepta_agent_protocol::PonLocalSettlementModeV1;
use codex_hepta_automation::AsyncAuthorizedEffectDriver;
use codex_hepta_automation::AuthorizedEffectFuture;
use codex_hepta_automation::AuthorizedProviderEffectRequest;
use codex_hepta_automation::PonPacketRecoveryV1;
use codex_hepta_fleet::AgentLifecycle;
use ed25519_dalek::SigningKey;
use std::assert_eq;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;
use tokio_util::sync::CancellationToken;

use crate::automation_effect_pon::DEVELOPMENT_GENESIS;
use crate::automation_effect_pon::DEVELOPMENT_NETWORK;
use crate::automation_effect_pon::DEVELOPMENT_PARAMETERS;
use crate::automation_effect_pon::NativeProfile;
use crate::automation_effect_pon::PonHostFileV2;

struct Setup {
    host: Arc<AgentdAutomationEffectHost>,
    host_file: PathBuf,
    namespace: PathBuf,
    configuration: serde_json::Value,
    signer: SigningKey,
}

fn now_ms() -> anyhow::Result<u64> {
    Ok(SystemTime::now()
        .duration_since(UNIX_EPOCH)?
        .as_millis()
        .try_into()?)
}

fn private_write(path: &Path, bytes: &[u8]) -> anyhow::Result<()> {
    fs::write(path, bytes)?;
    fs::set_permissions(path, fs::Permissions::from_mode(0o600))?;
    Ok(())
}

fn configure(fixture: &Fixture, executable: &Path, namespace: PathBuf) -> anyhow::Result<Setup> {
    let signer = SigningKey::from_bytes(&[29; 32]);
    let root = fixture.identity.layout.automation_root();
    let observation_temp_root = fixture
        ._temp
        .path()
        .canonicalize()?
        .join("pon-observation-tmp");
    fs::create_dir(&observation_temp_root)?;
    fs::set_permissions(&observation_temp_root, fs::Permissions::from_mode(0o700))?;
    let revocations = root.join("pon-revocations.json");
    private_write(
        &revocations,
        &serde_json::to_vec(&FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        })?,
    )?;
    let mut configuration = serde_json::json!({
        "schema_version": 2,
        "provider_kind": "trillionnium-pon-closed-local-v3",
        "final_use_scope_sha256": Sha256Digest::for_bytes(b"unbound-fixture"),
        "final_use_signer_id": "automation-security-owner",
        "final_use_verifying_key_hex": hex(&signer.verifying_key().to_bytes()),
        "final_use_revocations_file": revocations,
        "pon": {
            "profile": "closed-local-owner",
            "executable": executable,
            "executable_sha256": Sha256Digest::for_bytes(&fs::read(executable)?),
            "namespace": namespace,
            "observation_temp_root": observation_temp_root,
            "network": DEVELOPMENT_NETWORK,
            "parameters": DEVELOPMENT_PARAMETERS,
            "genesis": DEVELOPMENT_GENESIS,
            "genesis_time_ms": 1,
            "state_backend": "legacy-v2",
            "packet_max_bytes": MAX_PON_CLOSED_LOCAL_PACKET_BYTES,
            "control_frame_max_bytes": MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES,
            "timeout_ms": 2000,
            "observation_snapshot_max_bytes": 64 * 1024 * 1024
        }
    });
    let parsed: PonHostFileV2 = serde_json::from_value(configuration.clone())?;
    let profile = NativeProfile::open(parsed.pon)?;
    configuration["final_use_scope_sha256"] = serde_json::json!(profile.contract_digest);
    let host_file = root.join("pon-host.json");
    private_write(&host_file, &serde_json::to_vec(&configuration)?)?;
    let host = Arc::new(AgentdAutomationEffectHost::open(
        &fixture.identity,
        &host_file,
    )?);
    Ok(Setup {
        host,
        host_file,
        namespace,
        configuration,
        signer,
    })
}

fn transport_failure_fixture(fixture: &Fixture) -> anyhow::Result<Setup> {
    let root = fixture._temp.path().canonicalize()?;
    let executable = root.join("native-transport-empty-output");
    fs::copy(Path::new("/bin/true").canonicalize()?, &executable)?;
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))?;
    let namespace = root.join("transport-fixture-namespace");
    fs::create_dir(&namespace)?;
    fs::set_permissions(&namespace, fs::Permissions::from_mode(0o700))?;
    // Deliberately not a native database: no test may treat this as native work
    // validation or successful admission. The separate CLI qualification does.
    private_write(&namespace.join("native.sqlite"), b"transport fixture only")?;
    private_write(&namespace.join("owner.lock"), b"")?;
    configure(fixture, &executable, namespace)
}

fn identity_only_packet() -> anyhow::Result<Vec<u8>> {
    let mut packet = vec![0; 49_508];
    packet[..6].copy_from_slice(b"PNH1\x01\x00");
    packet[6..38].copy_from_slice(&decode_hex_array::<32>(DEVELOPMENT_NETWORK, "network")?);
    packet[38..70].copy_from_slice(&decode_hex_array::<32>(
        DEVELOPMENT_PARAMETERS,
        "parameters",
    )?);
    packet[102..110].copy_from_slice(&1_u64.to_le_bytes());
    Ok(packet)
}

fn intent_for(setup: &Setup, packet: &[u8]) -> AuthorizedEffectIntent {
    let mut intent = effect_intent(&setup.host.final_use_scope_digest);
    intent.destination_id = setup.host.destination_id.clone();
    intent.payload_digest = Sha256Digest::for_bytes(packet);
    intent
}

// This explicit failure injector creates only an indeterminate durable owner
// row. It never invokes or claims successful PoN validation or admission.
struct IndeterminatePacketDriver;

impl AsyncAuthorizedEffectDriver for IndeterminatePacketDriver {
    fn pon_packet_recovery(
        &self,
        _intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
    ) -> Result<Option<PonPacketRecoveryV1>, AuthorizedEffectDriverError> {
        PonPacketRecoveryV1::from_wire_packet(wire_payload)
            .map(Some)
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)
    }

    fn dispatch<'a>(
        &'a mut self,
        _request: AuthorizedProviderEffectRequest<'a>,
    ) -> AuthorizedEffectFuture<'a> {
        Box::pin(async {
            Ok(AuthorizedEffectProviderReceipt {
                outcome: AuthorizedEffectOutcome::Indeterminate,
                receipt_digest: Sha256Digest::for_bytes(b"explicit-indeterminate-test-fixture"),
            })
        })
    }
}

async fn journal_snapshot(store: &AutomationStore) -> anyhow::Result<Vec<String>> {
    let config = codex_state::SqliteConfig::from_sqlite_home(
        codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(
            store.path().parent().context("store parent")?,
        )?,
    );
    let pool = config.open_read_only_pool(store.path()).await?;
    let mut snapshot = Vec::new();
    for (table, statement) in [
        (
            "taskflow_effect_dispatch_attempts",
            "SELECT COUNT(*) FROM taskflow_effect_dispatch_attempts",
        ),
        (
            "taskflow_effect_dispatch_observations",
            "SELECT COUNT(*) FROM taskflow_effect_dispatch_observations",
        ),
        (
            "taskflow_effect_dispatch_reconciliations",
            "SELECT COUNT(*) FROM taskflow_effect_dispatch_reconciliations",
        ),
        ("taskflow_events", "SELECT COUNT(*) FROM taskflow_events"),
        (
            "taskflow_step_outbox",
            "SELECT COUNT(*) FROM taskflow_step_outbox",
        ),
    ] {
        let count: i64 = sqlx::query_scalar(statement).fetch_one(&pool).await?;
        snapshot.push(format!("{table}:{count}"));
    }
    let states: Vec<String> =
        sqlx::query_scalar("SELECT state_digest FROM taskflow_runs ORDER BY owner_agent_id,run_id")
            .fetch_all(&pool)
            .await?;
    snapshot.extend(states);
    let steps: Vec<String> = sqlx::query_scalar("SELECT event_digest FROM taskflow_step_outbox ORDER BY owner_agent_id,run_id,step_id,attempt,event_seq")
        .fetch_all(&pool).await?;
    snapshot.extend(steps);
    pool.close().await;
    Ok(snapshot)
}

async fn ready_state(
    fixture: &Fixture,
    host: Arc<AgentdAutomationEffectHost>,
) -> anyhow::Result<Arc<crate::AgentdState>> {
    pon_qualification_phase!("fixture.state.begin");
    fixture.registry.compare_and_transition(
        &fixture.identity.agent_id,
        0,
        AgentLifecycle::Starting,
    )?;
    let state = Arc::new(crate::AgentdState::new_with_intuition_profile(
        fixture.identity.clone(),
        fixture.registry.clone(),
        32,
        crate::intuition_policy_serving::ServingProfile::Test,
    )?);
    state.attach_automation_store(fixture.store.clone())?;
    state.attach_automation_effect_host(host)?;
    state.attach_cognitive_store(Arc::new(
        codex_hepta_cognitive_store::DurableCognitiveStore::open(&fixture.identity.layout).await?,
    ))?;
    pon_qualification_phase!("fixture.state.cognitive.opened");
    state.mark_runtime_prerequisites_ready()?;
    fixture.registry.compare_and_transition(
        &fixture.identity.agent_id,
        1,
        AgentLifecycle::Running,
    )?;
    state.refresh_generation()?;
    state.mark_app_server_ready()?;
    Ok(state)
}

#[tokio::test]
async fn profile_refuses_live_owner_and_context_drift_before_burning_grant() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let setup = transport_failure_fixture(&fixture)?;
    for (field, wrong) in [
        ("profile", serde_json::json!("live-owner")),
        ("genesis", serde_json::json!("ff".repeat(32))),
        ("network", serde_json::json!("ff".repeat(32))),
        ("parameters", serde_json::json!("ff".repeat(32))),
        ("genesis_time_ms", serde_json::json!(2)),
        ("packet_max_bytes", serde_json::json!(1_048_576)),
        ("control_frame_max_bytes", serde_json::json!(163_840)),
    ] {
        let mut invalid = setup.configuration.clone();
        invalid["pon"][field] = wrong;
        private_write(&setup.host_file, &serde_json::to_vec(&invalid)?)?;
        assert!(
            AgentdAutomationEffectHost::open(&fixture.identity, &setup.host_file).is_err(),
            "{field}"
        );
    }
    private_write(&setup.host_file, &serde_json::to_vec(&setup.configuration)?)?;
    let packet = identity_only_packet()?;
    let intent = intent_for(&setup, &packet);
    let now = now_ms()?;
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    let owner = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(setup.namespace.join("owner.lock"))?;
    rustix::fs::flock(&owner, rustix::fs::FlockOperation::NonBlockingLockExclusive)?;
    assert!(
        setup
            .host
            .execute(
                &fixture.store,
                &intent,
                &packet,
                &grant,
                "pon-busy",
                now_ms()?
            )
            .await
            .is_err()
    );
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    assert!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .is_none()
    );
    setup
        .host
        .authority
        .claim(&grant, &intent.final_use_binding()?)?;
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 1);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn ordinary_control_refuses_unverified_context_and_reads_original_unknown_attempt()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let setup = transport_failure_fixture(&fixture)?;
    let state = ready_state(&fixture, Arc::clone(&setup.host)).await?;
    let socket = fixture._temp.path().join("p.sock");
    let cancellation = CancellationToken::new();
    let server = crate::control::AgentdControlServer::bind(
        socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let serving = tokio::spawn(server.run());
    let client = crate::AgentdClient::new(socket, fixture.identity.agent_id.clone(), 1)?;
    let mut packet = identity_only_packet()?;
    packet.resize(MAX_PON_CLOSED_LOCAL_PACKET_BYTES, 0);
    let intent = intent_for(&setup, &packet);
    let now = now_ms()?;
    let fence = prepare_effect_with_lease(&fixture, now, &intent, 3_000).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    assert!(
        client
            .automation_execute_effect(
                intent.clone(),
                &packet,
                grant.clone(),
                "pon-attempt".to_string()
            )
            .await
            .is_err()
    );
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    let error = client
        .automation_execute_pon_closed_local_packet(
            intent.clone(),
            &packet,
            grant.clone(),
            "pon-attempt".to_string(),
        )
        .await
        .expect_err("empty native output cannot verify context");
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
    // Recovery fixtures use the real durable owner with an explicit failure
    // injector. The separate qualification suite proves real native dispatch.
    fixture
        .store
        .execute_authorized_taskflow_effect_async(
            &setup.host.authority,
            &mut IndeterminatePacketDriver,
            &intent,
            &packet,
            &fence,
            &grant,
            &intent.final_use_binding()?,
            "pon-attempt",
            now_ms()?,
        )
        .await?;
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .context("durable attempt")?;
    assert_eq!(
        fixture
            .store
            .authorized_pon_packet_recovery(&pending)
            .await?
            .context("original bytes")?
            .as_bytes(),
        packet
    );
    let before = journal_snapshot(&fixture.store).await?;
    let authority_before = setup.host.authority.capacity()?;
    let snapshot = client
        .automation_reconcile_effect(
            intent.run_id.clone(),
            intent.step_id.clone(),
            intent.attempt,
        )
        .await?;
    let current = snapshot.pon_local.context("PoN current namespace")?;
    assert_eq!(current.current, PonLocalCurrentStateV1::Unknown);
    assert_eq!(
        current.settlement,
        PonLocalSettlementModeV1::CurrentTaskflowFence
    );
    assert!(current.observation.is_none());
    assert_eq!(journal_snapshot(&fixture.store).await?, before);
    assert_eq!(setup.host.authority.capacity()?, authority_before);
    let expiry = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("run")?
        .lease_expires_at_ms
        .context("lease")?;
    tokio::time::sleep(Duration::from_millis(expiry.saturating_sub(now_ms()?) + 5)).await;
    cancellation.cancel();
    serving.await??;
    drop(state);
    let Setup {
        host, host_file, ..
    } = setup;
    drop(host);
    let Fixture {
        _temp,
        identity,
        store,
        ..
    } = fixture;
    drop(store);
    let reopened = AutomationStore::open(&identity.layout).await?;
    let host = AgentdAutomationEffectHost::open(&identity, &host_file)?;
    let result = host
        .reconcile(
            &reopened,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now_ms()?,
        )
        .await?;
    let AgentdAutomationEffectReconcileOutcome::PonLocal(result) = result else {
        anyhow::bail!("expected PoN read-only response");
    };
    assert_eq!(result.current.current, PonLocalCurrentStateV1::Unknown);
    assert_eq!(
        result.current.settlement,
        PonLocalSettlementModeV1::ReadOnly
    );
    assert!(result.historical_delivery.is_none());
    assert_eq!(journal_snapshot(&reopened).await?, before);
    assert_eq!(host.authority.capacity()?, authority_before);
    assert_eq!(
        reopened
            .authorized_pon_packet_recovery(&pending)
            .await?
            .context("same original")?
            .as_bytes(),
        packet
    );
    assert!(_temp.path().exists());
    Ok(())
}

#[tokio::test]
async fn default_control_socket_refuses_extended_frame_without_selecting_native_profile()
-> anyhow::Result<()> {
    use tokio::io::AsyncReadExt;
    use tokio::io::AsyncWriteExt;

    let fixture = Fixture::new().await?;
    fixture.registry.compare_and_transition(
        &fixture.identity.agent_id,
        0,
        AgentLifecycle::Starting,
    )?;
    let state = Arc::new(crate::AgentdState::new_with_intuition_profile(
        fixture.identity.clone(),
        fixture.registry.clone(),
        32,
        crate::intuition_policy_serving::ServingProfile::Test,
    )?);
    let socket = fixture._temp.path().join("d.sock");
    let cancellation = CancellationToken::new();
    let server =
        crate::control::AgentdControlServer::bind(socket.clone(), state, cancellation.clone())
            .await?;
    let serving = tokio::spawn(server.run());
    let client = crate::AgentdClient::new(socket.clone(), fixture.identity.agent_id.clone(), 1)?;
    let capabilities = client.capabilities().await?;
    assert!(
        !capabilities
            .capabilities
            .iter()
            .any(|value| value.id
                == codex_hepta_agent_protocol::AGENTD_CAPABILITY_PON_CLOSED_LOCAL_V1)
    );
    let mut stream = codex_uds::UnixStream::connect(&socket).await?;
    let mut oversized = vec![b' '; crate::MAX_CONTROL_FRAME_BYTES as usize];
    oversized.extend_from_slice(b"{}\n");
    // The writer may see a broken pipe once the server reaches its read bound.
    let _ = stream.write_all(&oversized).await;
    let mut response = [0; 32];
    match tokio::time::timeout(Duration::from_secs(2), stream.read(&mut response)).await? {
        Ok(count) => assert_eq!(count, 0),
        Err(error) => assert!(matches!(
            error.kind(),
            io::ErrorKind::ConnectionReset | io::ErrorKind::BrokenPipe
        )),
    }
    cancellation.cancel();
    serving.await??;
    Ok(())
}

#[cfg(feature = "qualification-pon-native-cli")]
#[path = "automation_effect_host_pon_qualification_tests.rs"]
mod qualification;

#[cfg(feature = "qualification-pon-native-cli")]
#[path = "automation_effect_host_pon_live_qualification_tests.rs"]
mod live_qualification;
