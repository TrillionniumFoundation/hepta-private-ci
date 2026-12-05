//! Real owner rows change while observation database reads are delayed.
//! The pause belongs to one test host; production builds have no hook.
use super::pon_host_tests::local_host;
use super::pon_host_tests::now_ms;
use super::pon_observation::ObservationReadPause;
use super::pon_observation::ObservationReadPhase;
use super::tests::Fixture;
use super::tests::WIRE;
use super::tests::effect_intent;
use super::tests::prepare_effect_with_lease;
use super::tests::signed_final_use;
use super::*;
use anyhow::Context;
use codex_hepta_automation::TaskFlowCommand;
use codex_hepta_automation::TaskFlowTransition;

#[derive(Clone, Copy)]
enum DuringRead {
    ExpireLease,
    CancelOwner,
}

async fn delayed_read_is_fenced(
    phase: ObservationReadPhase,
    mutation: DuringRead,
) -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let scope = Sha256Digest::for_bytes(b"pon-delayed-owner-read");
    let intent = effect_intent(&scope);
    // Compile the real sealed-child fixture before starting the short lease.
    let mut local = local_host(&fixture, &scope)?;
    let now = now_ms()?;
    let fence = prepare_effect_with_lease(&fixture, now, &intent, 2_000).await?;
    let grant = signed_final_use(&intent, now, &local.final_use_signer)?;
    let receipt = local
        .host
        .execute(
            &fixture.store,
            &intent,
            WIRE,
            &grant,
            "pon-delayed-read",
            now_ms()?,
        )
        .await?;
    assert_eq!(
        receipt.observation,
        Some(TaskFlowStepObservation::Indeterminate)
    );
    let run = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("active run")?;
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?;
    // Positive control: the exact durable bytes reach the real native exchange
    // and can be observed while the same owner lease is still current.
    let positive = local
        .host
        .observe_chain_v1(
            &fixture.store,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now_ms()?,
        )
        .await?;
    assert_eq!(positive.observation, None);
    let AgentdProviderEffectAdapter::Pon(adapter) = &local.host.adapter else {
        anyhow::bail!("expected sealed native fixture");
    };
    let query_started = adapter.store.join("query.started");
    fs::write(adapter.store.join("query.gated"), b"")?;
    fs::write(adapter.store.join("query.release"), b"")?;
    let pause = Arc::new(ObservationReadPause {
        phase,
        entered: tokio::sync::Notify::new(),
        release: tokio::sync::Notify::new(),
    });
    local.host.observation_read_pause = Some(Arc::clone(&pause));
    let query = local.host.observe_chain_v1(
        &fixture.store,
        &intent.run_id,
        &intent.step_id,
        intent.attempt,
        now_ms()?,
    );
    let mutate = async {
        tokio::time::timeout(Duration::from_secs(5), pause.entered.notified())
            .await
            .context("observation did not reach the delayed-read boundary")?;
        let result = async {
            match mutation {
                DuringRead::ExpireLease => {
                    let expires = run.lease_expires_at_ms.context("active lease")?;
                    let remaining = expires.saturating_sub(now_ms()?);
                    tokio::time::sleep(Duration::from_millis(remaining + 25)).await;
                    assert!(now_ms()? >= expires);
                }
                DuringRead::CancelOwner => {
                    fixture
                        .store
                        .apply_taskflow_command(&TaskFlowCommand::new(
                            &intent.run_id,
                            "cancel-during-post-query-read",
                            fence,
                            run.revision,
                            TaskFlowTransition::Cancel {
                                reason: "owner-cancel".to_string(),
                            },
                            now_ms()?,
                        )?)
                        .await?;
                }
            }
            anyhow::Ok(())
        }
        .await;
        pause.release.notify_one();
        result
    };
    let (observed, mutated) = tokio::time::timeout(Duration::from_secs(10), async {
        tokio::join!(query, mutate)
    })
    .await
    .context("delayed-read query did not complete")?;
    mutated?;
    match mutation {
        DuringRead::ExpireLease => {
            assert!(matches!(observed, Err(AgentdError::Protocol(message))
                if message.contains("owner lease is not current")));
            assert_eq!(fixture.store.taskflow_run(&intent.run_id).await?, Some(run));
        }
        DuringRead::CancelOwner => {
            assert!(matches!(observed, Err(AgentdError::GenerationFenced(_))));
            let changed = fixture
                .store
                .taskflow_run(&intent.run_id)
                .await?
                .context("cancelled run")?;
            assert!(changed.cancel_requested);
        }
    }
    if phase == ObservationReadPhase::Entry {
        assert!(
            !query_started.exists(),
            "an expired entry lease must not start the native query"
        );
    } else {
        assert!(
            query_started.exists(),
            "the query must finish before the delayed owner read"
        );
    }
    assert_eq!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt,)
            .await?,
        pending
    );
    fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn entry_reads_expiring_lease_do_not_start_native_query() -> anyhow::Result<()> {
    delayed_read_is_fenced(ObservationReadPhase::Entry, DuringRead::ExpireLease).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn post_query_reads_expiring_lease_do_not_publish_observation() -> anyhow::Result<()> {
    delayed_read_is_fenced(ObservationReadPhase::PostQuery, DuringRead::ExpireLease).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn post_query_reads_changing_owner_do_not_publish_observation() -> anyhow::Result<()> {
    delayed_read_is_fenced(ObservationReadPhase::PostQuery, DuringRead::CancelOwner).await
}
