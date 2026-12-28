//! Real CLI observations delayed in the ordinary blocking queue. Native output
//! is never replaced; the async executor remains free to expire/revoke authority.

use super::*;
use std::future::Future;
use std::sync::mpsc;
use std::task::Poll;
use std::time::Instant;

type PausedWorker = tokio::task::JoinHandle<Result<(), mpsc::RecvTimeoutError>>;

async fn pause_one_worker() -> anyhow::Result<(mpsc::Sender<()>, PausedWorker)> {
    let (started_tx, started_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let blocker = tokio::task::spawn_blocking(move || {
        let _ = started_tx.send(());
        release_rx.recv_timeout(Duration::from_secs(5))
    });
    started_rx.await?;
    Ok((release_tx, blocker))
}

// Durable fixture writes precede the race. They must not consume the short
// operation window that this test is trying to exercise. The real lease still
// expires on its original wall clock; no clock, native deadline, or lease is
// renewed after the operation begins.
const PREPARATION_LEASE_MS: u64 = 10_000;

async fn enter_lease_window(expiry: u64, window_ms: u64) -> anyhow::Result<()> {
    let remaining = expiry
        .checked_sub(now_ms()?)
        .context("fixture lease expired during independent preparation")?;
    if remaining > window_ms {
        tokio::time::sleep(Duration::from_millis(remaining - window_ms)).await;
    }
    let remaining = expiry
        .checked_sub(now_ms()?)
        .filter(|remaining| *remaining > 0)
        .context("fixture must enter the operation with a current real lease")?;
    anyhow::ensure!(remaining <= window_ms, "lease window has not started");
    pon_qualification_phase!(
        "qualification.lease_window.ready remaining_ms={remaining} window_ms={window_ms}"
    );
    Ok(())
}

async fn wait_for_native_queue(
    profile: &crate::automation_effect_pon::NativeProfile,
) -> anyhow::Result<()> {
    tokio::time::timeout(Duration::from_millis(500), async {
        while profile.gate.available_permits() != 0 {
            tokio::time::sleep(Duration::from_millis(1)).await;
        }
    })
    .await
    .context("operation must reach the real native queue before changing authority")?;
    pon_qualification_phase!("qualification.native_queue.admission_observed");
    Ok(())
}

#[derive(Clone, Copy)]
enum PreflightRace {
    LeaseExpiry,
    Revocation,
}

#[test]
fn actual_native_preflight_rechecks_elapsed_lease_and_changed_revocations() -> anyhow::Result<()> {
    for race in [PreflightRace::LeaseExpiry, PreflightRace::Revocation] {
        let runtime = tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .max_blocking_threads(1)
            .enable_all()
            .build()?;
        runtime.block_on(async {
            let inputs = qualification()?;
            let fixture = Fixture::new().await?;
            let (setup, executable, first) = native_setup(&fixture, &inputs)?;
            let intent = intent_for(&setup, &first);
            let now = now_ms()?;
            let lease_ms = match race {
                PreflightRace::LeaseExpiry => PREPARATION_LEASE_MS,
                PreflightRace::Revocation => 60_000,
            };
            prepare_effect_with_lease(&fixture, now, &intent, lease_ms).await?;
            let grant = signed_final_use(&intent, now, &setup.signer)?;
            let before = journal_snapshot(&fixture.store).await?;
            let expiry = fixture
                .store
                .taskflow_run(&intent.run_id)
                .await?
                .context("run")?
                .lease_expires_at_ms
                .context("lease")?;
            if matches!(race, PreflightRace::LeaseExpiry) {
                enter_lease_window(expiry, /*window_ms*/ 1_000).await?;
            }
            let EffectBackend::Pon(profile) = &setup.host.backend else {
                anyhow::bail!("real native profile required");
            };
            let (release_tx, blocker) = pause_one_worker().await?;
            let execute = setup.host.execute(
                &fixture.store,
                &intent,
                &first,
                &grant,
                "native-preflight-race",
                now_ms()?,
            );
            let control = async {
                // A first pending poll could be a Store read. The held native
                // permit proves preflight has actually reached its queue after
                // the entry fence and revocation checks have completed.
                wait_for_native_queue(profile).await?;
                anyhow::ensure!(
                    now_ms()? < expiry,
                    "queued preflight must have a current lease"
                );
                match race {
                    PreflightRace::LeaseExpiry => {
                        tokio::time::sleep(Duration::from_millis(
                            expiry.saturating_sub(now_ms()?) + 10,
                        ))
                        .await;
                    }
                    PreflightRace::Revocation => {
                        tokio::time::sleep(Duration::from_millis(100)).await;
                        let head = FinalUseRevocations {
                            authority_epoch: 9,
                            revision: 2,
                            revoked_grant_ids: BTreeSet::from([grant.grant.grant_id.clone()]),
                        };
                        private_write(&setup.host.revocations_file, &serde_json::to_vec(&head)?)?;
                    }
                }
                release_tx
                    .send(())
                    .map_err(|_| anyhow::anyhow!("preflight queue worker disappeared"))?;
                Ok::<(), anyhow::Error>(())
            };
            let (result, controlled) = tokio::join!(execute, control);
            controlled?;
            blocker.await??;
            let error = result.expect_err("authority changed while real context preflight waited");
            match race {
                PreflightRace::LeaseExpiry => assert!(
                    error
                        .to_string()
                        .contains("PoN authority after native context preflight"),
                    "unexpected preflight rejection: {error}"
                ),
                PreflightRace::Revocation => {
                    assert_eq!(setup.host.authority.revocation_head()?.revision, 2)
                }
            }
            assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
            assert!(
                fixture
                    .store
                    .authorized_taskflow_effect_attempt(
                        &intent.run_id,
                        &intent.step_id,
                        intent.attempt
                    )
                    .await?
                    .is_none()
            );
            assert_eq!(journal_snapshot(&fixture.store).await?, before);
            let status = cli(&executable, &setup.namespace, "status", &[])?;
            assert_eq!(status["result"]["generation"], 0);
            Ok::<(), anyhow::Error>(())
        })?;
    }
    Ok(())
}

#[test]
fn actual_native_reconcile_loses_lease_during_query_and_remains_read_only() -> anyhow::Result<()> {
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .max_blocking_threads(1)
        .enable_all()
        .build()?;
    runtime.block_on(async {
        let inputs = qualification()?;
        let fixture = Fixture::new().await?;
        let (setup, _, first) = native_setup(&fixture, &inputs)?;
        let intent = intent_for(&setup, &first);
        observation_write_fault(&fixture.store, ObservationWriteFault::Enable).await?;
        let now = now_ms()?;
        let fence = prepare_effect_with_lease(&fixture, now, &intent, PREPARATION_LEASE_MS).await?;
        let grant = signed_final_use(&intent, now, &setup.signer)?;
        assert!(
            setup
                .host
                .execute(
                    &fixture.store,
                    &intent,
                    &first,
                    &grant,
                    "native-query-race",
                    now_ms()?
                )
                .await
                .is_err()
        );
        observation_write_fault(&fixture.store, ObservationWriteFault::Disable).await?;
        let pending = fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .context("committed packet")?;
        let expiry = fixture
            .store
            .taskflow_run(&intent.run_id)
            .await?
            .context("run")?
            .lease_expires_at_ms
            .context("lease")?;
        let before = journal_snapshot(&fixture.store).await?;
        let authority_before = setup.host.authority.capacity()?;
        let EffectBackend::Pon(profile) = &setup.host.backend else {
            anyhow::bail!("real native profile required");
        };
        enter_lease_window(expiry, /*window_ms*/ 1_000).await?;
        let (release_tx, blocker) = pause_one_worker().await?;
        let query_now = now_ms()?;
        anyhow::ensure!(
            query_now < expiry,
            "test must start with a genuinely current lease"
        );
        let query = profile.reconcile(
            &fixture.store,
            &pending,
            crate::automation_effect_pon::PonReconcileAuthority::CurrentFence(&fence),
            query_now,
        );
        let control = async {
            wait_for_native_queue(profile).await?;
            anyhow::ensure!(
                now_ms()? < expiry,
                "queued observation must have a current lease"
            );
            tokio::time::sleep(Duration::from_millis(expiry.saturating_sub(now_ms()?) + 10)).await;
            release_tx
                .send(())
                .map_err(|_| anyhow::anyhow!("observation queue worker disappeared"))?;
            Ok::<(), anyhow::Error>(())
        };
        let (result, controlled) = tokio::join!(query, control);
        controlled?;
        blocker.await??;
        let result = result?;
        assert_eq!(
            result.current.settlement,
            PonLocalSettlementModeV1::ReadOnly
        );
        assert_eq!(result.current.current, PonLocalCurrentStateV1::Current);
        assert!(result.historical_delivery.is_none());
        let observation = result
            .current
            .observation
            .context("actual fresh native observation")?;
        assert!(observation.stored_exact);
        denied_authorities(&observation);
        assert_eq!(journal_snapshot(&fixture.store).await?, before);
        assert_eq!(setup.host.authority.capacity()?, authority_before);
        Ok::<(), anyhow::Error>(())
    })
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_sqlx_read_continuation_after_lease_expiry_cannot_claim_final_use()
-> anyhow::Result<()> {
    let inputs = qualification()?;
    let fixture = Fixture::new().await?;
    let (setup, executable, first) = native_setup(&fixture, &inputs)?;
    let intent = intent_for(&setup, &first);
    let now = now_ms()?;
    let fence = prepare_effect_with_lease(&fixture, now, &intent, PREPARATION_LEASE_MS).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    let before = journal_snapshot(&fixture.store).await?;
    let expiry = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("prepared run")?
        .lease_expires_at_ms
        .context("prepared lease")?;
    enter_lease_window(expiry, /*window_ms*/ 1_500).await?;
    let invocation_now = now_ms()?;
    let invocation_started = Instant::now();
    let EffectBackend::Pon(profile) = &setup.host.backend else {
        anyhow::bail!("real native profile required");
    };
    let mut driver = profile.prepare_dispatch(&first).await?;
    let run = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("run")?;
    let expiry = run.lease_expires_at_ms.context("lease")?;
    setup.host.refresh_revocations()?;
    let owner_now = crate::automation_effect_pon::now_after(invocation_now, invocation_started)?;
    setup.host.current_fence(&run, owner_now)?;
    driver.bind_lease_deadline(invocation_started, invocation_now, expiry)?;
    let binding = intent.final_use_binding()?;
    let mut execute = Box::pin(fixture.store.execute_authorized_taskflow_effect_async(
        &setup.host.authority,
        &mut driver,
        &intent,
        &first,
        &fence,
        &grant,
        &binding,
        "native-sqlx-read-lease-race",
        owner_now,
    ));
    let pending = std::future::poll_fn(|cx| Poll::Ready(execute.as_mut().poll(cx))).await;
    anyhow::ensure!(pending.is_pending(), "real SQLx owner read must yield");
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    // Delay the continuation of the real SQLx await, without replacing a query
    // or its result. This is executor scheduling, not a fabricated DB lock.
    tokio::time::sleep(Duration::from_millis(expiry.saturating_sub(now_ms()?) + 10)).await;
    assert!(execute.await.is_err());
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    assert_eq!(journal_snapshot(&fixture.store).await?, before);
    assert!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt,)
            .await?
            .is_none()
    );
    assert_eq!(
        cli(&executable, &setup.namespace, "status", &[])?["result"]["generation"],
        0
    );
    // The lease failure did not burn an otherwise live grant.
    setup.host.authority.claim(&grant, &binding)?;
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 1);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_sqlite_writer_wait_after_claim_cannot_submit_after_lease_expiry() -> anyhow::Result<()>
{
    let inputs = qualification()?;
    let fixture = Fixture::new().await?;
    let (setup, executable, first) = native_setup(&fixture, &inputs)?;
    let intent = intent_for(&setup, &first);
    let config = codex_state::SqliteConfig::from_sqlite_home(
        codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(
            fixture.store.path().parent().context("store parent")?,
        )?,
    );
    let other_writer = config
        .open_durable_evidence_pool(fixture.store.path())
        .await?;
    let now = now_ms()?;
    let fence = prepare_effect_with_lease(&fixture, now, &intent, PREPARATION_LEASE_MS).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    let expiry = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("prepared run")?
        .lease_expires_at_ms
        .context("prepared lease")?;
    let locked = other_writer.begin_with("BEGIN IMMEDIATE").await?;
    enter_lease_window(expiry, /*window_ms*/ 1_500).await?;
    let invocation_now = now_ms()?;
    let invocation_started = Instant::now();
    let EffectBackend::Pon(profile) = &setup.host.backend else {
        anyhow::bail!("real native profile required");
    };
    let mut driver = profile.prepare_dispatch(&first).await?;
    let run = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("run")?;
    let expiry = run.lease_expires_at_ms.context("lease")?;
    setup.host.refresh_revocations()?;
    let owner_now = crate::automation_effect_pon::now_after(invocation_now, invocation_started)?;
    setup.host.current_fence(&run, owner_now)?;
    driver.bind_lease_deadline(invocation_started, invocation_now, expiry)?;
    let binding = intent.final_use_binding()?;
    let mut execute = Box::pin(fixture.store.execute_authorized_taskflow_effect_async(
        &setup.host.authority,
        &mut driver,
        &intent,
        &first,
        &fence,
        &grant,
        &binding,
        "native-sqlite-write-lease-race",
        owner_now,
    ));
    loop {
        let pending = std::future::poll_fn(|cx| Poll::Ready(execute.as_mut().poll(cx))).await;
        anyhow::ensure!(
            pending.is_pending(),
            "durable attempt must wait for the SQLite writer"
        );
        if setup.host.authority.capacity()?.used_nonces == 1 {
            break;
        }
        anyhow::ensure!(
            now_ms()? < expiry,
            "test must reach the real write queue before expiry"
        );
        tokio::task::yield_now().await;
    }
    tokio::time::sleep(Duration::from_millis(expiry.saturating_sub(now_ms()?) + 10)).await;
    locked.rollback().await?;
    let receipt = execute.await?;
    assert_eq!(
        receipt.observation,
        Some(TaskFlowStepObservation::Indeterminate)
    );
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 1);
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .context("original durable attempt")?;
    let original = fixture
        .store
        .authorized_pon_packet_recovery(&pending)
        .await?
        .context("original recovery bytes")?;
    assert_eq!(original.as_bytes(), first);
    assert_eq!(
        cli(&executable, &setup.namespace, "status", &[])?["result"]["generation"],
        0
    );
    assert!(setup.host.authority.claim(&grant, &binding).is_err());
    other_writer.close().await;
    Ok(())
}
