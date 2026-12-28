//! Real live push followed by an injected SQLite observation-write failure.
//! Reopen the ordinary Host and recover only its committed packet bytes.

use super::*;
use qualification::ObservationWriteFault;
use qualification::observation_write_fault;

#[derive(Clone, Copy)]
enum OriginalLease {
    Current,
    Expired,
}

async fn original_packet_recovery(lease: OriginalLease) -> anyhow::Result<()> {
    let inputs = qualification::qualification()?;
    let fixture = Fixture::new().await?;
    let mut setup = configure_live(&fixture, &inputs)?;
    initialize_namespace(&setup, "legacy-v2")?;
    let first = qualification::artifact(
        &inputs.first_packet,
        MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
    )?;
    let next = qualification::artifact(
        &inputs.next_packet,
        MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
    )?;
    let mut intent = effect_intent(&setup.host.final_use_scope_digest);
    intent.destination_id = setup.host.destination_id.clone();
    intent.payload_digest = Sha256Digest::for_bytes(&first);
    // Install independent fault-control state before starting the lease clock.
    observation_write_fault(&fixture.store, ObservationWriteFault::Enable).await?;
    let now = now_ms()?;
    match lease {
        OriginalLease::Current => {
            prepare_effect(&fixture, now, &intent).await?;
        }
        OriginalLease::Expired => {
            prepare_effect_with_lease(&fixture, now, &intent, 3_000).await?;
        }
    }
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    let mut owner = LiveOwner::start(&mut setup, "legacy-v2")?;
    assert!(
        setup
            .host
            .execute(
                &fixture.store,
                &intent,
                &first,
                &grant,
                "actual-live-observation-write-fault",
                now_ms()?,
            )
            .await
            .is_err()
    );
    observation_write_fault(&fixture.store, ObservationWriteFault::Disable).await?;
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .context("durable original live attempt survived the observation fault")?;
    assert_eq!(
        fixture
            .store
            .authorized_pon_packet_recovery(&pending)
            .await?
            .context("live attempt retained exact original bytes")?
            .as_bytes(),
        first
    );
    let authority_before = setup.host.authority.capacity()?;
    assert_eq!(authority_before.used_nonces, 1);
    let journal_before = journal_snapshot(&fixture.store).await?;
    if matches!(lease, OriginalLease::Expired) {
        let expiry = fixture
            .store
            .taskflow_run(&intent.run_id)
            .await?
            .context("original run")?
            .lease_expires_at_ms
            .context("original lease")?;
        tokio::time::sleep(Duration::from_millis(expiry.saturating_sub(now_ms()?) + 5)).await;
    }
    owner.assert_running()?;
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
    let result = setup
        .host
        .reconcile(
            &store,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now_ms()?,
        )
        .await?;
    let AgentdAutomationEffectReconcileOutcome::PonLive(result) = result else {
        anyhow::bail!("recovery must retain the separate live response namespace");
    };
    assert_eq!(result.current.current, PonLocalCurrentStateV1::Current);
    assert!(result.current.verified_transport_response);
    let observation = result
        .current
        .observation
        .context("real same-owner packet read")?;
    assert!(observation.stored_exact && observation.active_chain_member);
    deny_authority(&observation);
    match lease {
        OriginalLease::Current => {
            assert_eq!(
                result.current.settlement,
                PonLocalSettlementModeV1::CurrentTaskflowFence
            );
            assert_eq!(
                result
                    .historical_delivery
                    .context("delivery settled under original current fence")?
                    .observation,
                Some(TaskFlowStepObservation::Succeeded)
            );
            assert_ne!(journal_snapshot(&store).await?, journal_before);
        }
        OriginalLease::Expired => {
            assert_eq!(
                result.current.settlement,
                PonLocalSettlementModeV1::ReadOnly
            );
            assert!(result.historical_delivery.is_none());
            assert_eq!(journal_snapshot(&store).await?, journal_before);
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
                .context("fresh live generation after expired-fence reopen")?;
            assert!(later.stored_exact && later.generation > observation.generation);
            deny_authority(&later);
            assert_eq!(journal_snapshot(&store).await?, journal_before);
        }
    }
    assert_eq!(setup.host.authority.capacity()?, authority_before);
    owner.assert_running()?;
    owner.finish_naturally().await?;
    assert!(_temp.path().exists());
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_live_durable_original_recovers_only_under_current_fence() -> anyhow::Result<()> {
    original_packet_recovery(OriginalLease::Current).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_live_expired_fence_reopens_read_only_and_observes_fresh_generation()
-> anyhow::Result<()> {
    original_packet_recovery(OriginalLease::Expired).await
}
