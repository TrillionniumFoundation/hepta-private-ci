//! Opt-in real ordinary live-owner/Host qualification, using the same exact
//! pinned CLI and packet family as the cold suite. Missing artifacts fail.

use super::*;
use codex_hepta_agent_protocol::AGENTD_CAPABILITY_PON_NATIVE_LIVE_V1;
use codex_hepta_agent_protocol::PonLiveReconcileSnapshotV1;

#[path = "automation_effect_host_pon_live_fixture.rs"]
mod native;
use native::LiveOwner;
use native::LiveSetup;
use native::configure_live;
use native::initialize_namespace;
use native::push;

#[path = "automation_effect_host_pon_live_refusal_tests.rs"]
mod refusals;

#[path = "automation_effect_host_pon_live_recovery_tests.rs"]
mod recovery;

fn live_current(
    result: AgentdAutomationEffectReconcileOutcome,
) -> anyhow::Result<PonLiveReconcileSnapshotV1> {
    let AgentdAutomationEffectReconcileOutcome::PonLive(value) = result else {
        anyhow::bail!("ordinary Host did not return the separate live namespace");
    };
    anyhow::ensure!(
        value.historical_delivery.is_none(),
        "read-only query must not settle delivery"
    );
    Ok(value.current)
}

fn deny_authority(value: &codex_hepta_agent_protocol::PonNativeObservationV3) {
    assert!(value.local_target_only);
    assert!(
        !value.global_absence_authority
            && !value.confirmation_authority
            && !value.finality_authority
            && !value.execution_authority
            && !value.production_activation
    );
}

async fn live_frontdoor_restart_reorg_and_endpoint_loss(backend: &str) -> anyhow::Result<()> {
    let inputs = qualification::qualification()?;
    let fixture = Fixture::new().await?;
    let mut setup = configure_live(&fixture, &inputs)?;
    initialize_namespace(&setup, backend)?;
    let first = qualification::artifact(
        &inputs.first_packet,
        MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
    )?;
    let next = qualification::artifact(
        &inputs.next_packet,
        MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
    )?;
    let forks: Vec<Vec<u8>> = inputs
        .reorg_packets
        .iter()
        .map(|packet| qualification::artifact(packet, MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64))
        .collect::<anyhow::Result<_>>()?;
    let state = ready_state(&fixture, Arc::clone(&setup.host)).await?;
    let mut intent = effect_intent(&setup.host.final_use_scope_digest);
    intent.destination_id = setup.host.destination_id.clone();
    intent.payload_digest = Sha256Digest::for_bytes(&first);
    let now = now_ms()?;
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    let socket = fixture._temp.path().join("l.sock");
    let cancellation = CancellationToken::new();
    let control = crate::control::AgentdControlServer::bind(
        socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let serving = tokio::spawn(control.run());
    let client = crate::AgentdClient::new(socket, fixture.identity.agent_id.clone(), 1)?;

    // The fixture, all packets, grant, private configuration, real SQLx owner,
    // and UDS route are ready before the original twelve-second server starts.
    let mut owner = LiveOwner::start(&mut setup, backend)?;
    let capabilities = client.capabilities().await?;
    assert!(
        capabilities
            .capabilities
            .iter()
            .any(|capability| capability.id == AGENTD_CAPABILITY_PON_NATIVE_LIVE_V1)
    );
    assert!(
        !capabilities
            .capabilities
            .iter()
            .any(|capability| capability.id
                == codex_hepta_agent_protocol::AGENTD_CAPABILITY_PON_CLOSED_LOCAL_V1)
    );
    assert!(
        client
            .automation_execute_pon_closed_local_packet(
                intent.clone(),
                &first,
                grant.clone(),
                "wrong-cold-entry".to_string()
            )
            .await
            .is_err()
    );
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    let receipt = client
        .automation_execute_pon_native_live_packet(
            intent.clone(),
            &first,
            grant,
            "actual-live-pon-delivery".to_string(),
        )
        .await?;
    assert_eq!(
        receipt.observation,
        crate::AutomationEffectObservation::Succeeded
    );
    owner.assert_running()?;
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .context("durable live packet")?;
    assert_eq!(
        fixture
            .store
            .authorized_pon_packet_recovery(&pending)
            .await?
            .context("original live bytes")?
            .as_bytes(),
        first
    );
    let before = journal_snapshot(&fixture.store).await?;
    let authority_before = setup.host.authority.capacity()?;
    assert_eq!(authority_before.used_nonces, 1);
    let snapshot = client
        .automation_reconcile_effect(
            intent.run_id.clone(),
            intent.step_id.clone(),
            intent.attempt,
        )
        .await?;
    assert!(snapshot.pon_local.is_none());
    let current = snapshot.pon_live.context("ordinary live response")?;
    assert_eq!(current.settlement, PonLocalSettlementModeV1::ReadOnly);
    assert_eq!(current.current, PonLocalCurrentStateV1::Current);
    assert!(current.verified_transport_response);
    let original = current.observation.context("actual live generation")?;
    assert!(original.stored_exact && original.active_chain_member);
    deny_authority(&original);
    assert_eq!(journal_snapshot(&fixture.store).await?, before);
    owner.assert_running()?;

    cancellation.cancel();
    serving.await??;
    drop(client);
    drop(state);
    let LiveSetup {
        host,
        host_file,
        configuration,
        signer,
        executable,
        namespace,
        server_secret,
        listener_reservation,
    } = setup;
    drop(host);
    let Fixture {
        _temp,
        identity,
        store,
        ..
    } = fixture;
    drop(store);
    let store = AutomationStore::open(&identity.layout).await?;
    let host = Arc::new(AgentdAutomationEffectHost::open(&identity, &host_file)?);
    let setup = LiveSetup {
        host,
        host_file,
        configuration,
        signer,
        executable,
        namespace,
        server_secret,
        listener_reservation,
    };
    owner.assert_running()?;
    push(&setup, &next)?;
    let later = live_current(
        setup
            .host
            .reconcile(
                &store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                now_ms()?,
            )
            .await?,
    )?;
    assert_eq!(later.settlement, PonLocalSettlementModeV1::ReadOnly);
    let later = later
        .observation
        .context("fresh same-owner generation after Host reopen")?;
    assert!(
        later.stored_exact && later.active_chain_member && later.generation > original.generation
    );
    deny_authority(&later);
    for packet in &forks {
        push(&setup, packet)?;
    }
    let reorg = live_current(
        setup
            .host
            .reconcile(
                &store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                now_ms()?,
            )
            .await?,
    )?;
    let reorg = reorg.observation.context("fresh live reorg")?;
    assert!(
        reorg.stored_exact && !reorg.active_chain_member && reorg.generation > later.generation
    );
    assert!(reorg.active_depth.is_none() && reorg.accepted_task.is_none());
    deny_authority(&reorg);
    owner.assert_running()?;
    assert_eq!(journal_snapshot(&store).await?, before);
    assert_eq!(setup.host.authority.capacity()?, authority_before);

    // A lost live endpoint must yield a fresh Unknown, never an old accepted
    // observation, a cold fallback, another push or a replacement grant.
    owner.finish_naturally().await?;
    let native_before = Sha256Digest::for_bytes(&fs::read(setup.namespace.join("native.sqlite"))?);
    let unavailable = live_current(
        setup
            .host
            .reconcile(
                &store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                now_ms()?,
            )
            .await?,
    )?;
    assert_eq!(unavailable.current, PonLocalCurrentStateV1::Unknown);
    assert_eq!(unavailable.settlement, PonLocalSettlementModeV1::ReadOnly);
    assert!(!unavailable.verified_transport_response && unavailable.observation.is_none());
    assert_eq!(journal_snapshot(&store).await?, before);
    assert_eq!(setup.host.authority.capacity()?, authority_before);
    assert_eq!(
        Sha256Digest::for_bytes(&fs::read(setup.namespace.join("native.sqlite"))?),
        native_before
    );
    assert!(_temp.path().exists());
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_live_legacy_owner_frontdoor_restart_reorg_and_endpoint_loss() -> anyhow::Result<()>
{
    live_frontdoor_restart_reorg_and_endpoint_loss("legacy-v2").await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_live_authenticated_owner_frontdoor_restart_reorg_and_endpoint_loss()
-> anyhow::Result<()> {
    live_frontdoor_restart_reorg_and_endpoint_loss("authenticated-v1").await
}
