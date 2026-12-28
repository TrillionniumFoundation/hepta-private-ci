//! Exact ordinary-owner revocation boundaries around real SQLx waits. These
//! cases use the Host's actual native wrapper and real pinned CLI preflight.

use super::*;
use codex_hepta_automation::AuthorizedEffectError;
use codex_hepta_contracts::FinalUseError;
use std::future::Future;
use std::task::Poll;
use std::time::Instant;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_sqlx_read_continuation_refreshes_revocations_before_final_use_claim()
-> anyhow::Result<()> {
    let inputs = qualification()?;
    let fixture = Fixture::new().await?;
    let (setup, executable, first) = native_setup(&fixture, &inputs)?;
    let intent = intent_for(&setup, &first);
    let prepared_at = now_ms()?;
    let fence = prepare_effect(&fixture, prepared_at, &intent).await?;
    let grant = signed_final_use(&intent, prepared_at, &setup.signer)?;
    let before = journal_snapshot(&fixture.store).await?;
    let invocation_now = now_ms()?;
    let invocation_started = Instant::now();
    let mut driver = setup.host.prepare_native(&first).await?;
    let run = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("prepared run")?;
    let expiry = run.lease_expires_at_ms.context("prepared lease")?;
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
        "native-read-revocation-cutoff",
        owner_now,
    ));
    let pending = std::future::poll_fn(|cx| Poll::Ready(execute.as_mut().poll(cx))).await;
    anyhow::ensure!(pending.is_pending(), "real SQLx owner read must yield");
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    let initial_head = setup.host.authority.revocation_head()?;
    let revoked = FinalUseRevocations {
        authority_epoch: initial_head.authority_epoch,
        revision: initial_head.revision + 1,
        revoked_grant_ids: BTreeSet::from([grant.grant.grant_id.clone()]),
    };
    // Only the file changes. No test invokes update_revocations or substitutes
    // a SQL result; the ordinary wrapper must commit this snapshot itself.
    private_write(&setup.host.revocations_file, &serde_json::to_vec(&revoked)?)?;
    assert_eq!(setup.host.authority.revocation_head()?, initial_head);
    pon_qualification_phase!(
        "qualification.revocation.read_continuation file_revision={} owner_revision={} nonce=0 lease_expires_at_ms={expiry}",
        revoked.revision,
        initial_head.revision
    );
    let result = execute.await;
    assert!(
        matches!(
            &result,
            Err(AuthorizedEffectError::FinalUse(FinalUseError::Revoked))
        ),
        "the original owner must reject the newly committed revocation: {result:?}"
    );
    assert_eq!(setup.host.authority.revocation_head()?, revoked);
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    assert_eq!(journal_snapshot(&fixture.store).await?, before);
    assert!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .is_none()
    );
    assert_eq!(
        cli(&executable, &setup.namespace, "status", &[])?["result"]["generation"],
        0
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_sqlite_writer_wait_refuses_changed_file_after_claim_without_reusing_nonce()
-> anyhow::Result<()> {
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
    let prepared_at = now_ms()?;
    let fence = prepare_effect(&fixture, prepared_at, &intent).await?;
    let grant = signed_final_use(&intent, prepared_at, &setup.signer)?;
    let locked = other_writer.begin_with("BEGIN IMMEDIATE").await?;
    let invocation_now = now_ms()?;
    let invocation_started = Instant::now();
    let mut driver = setup.host.prepare_native(&first).await?;
    let run = fixture
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .context("prepared run")?;
    let expiry = run.lease_expires_at_ms.context("prepared lease")?;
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
        "native-write-revocation-cutoff",
        owner_now,
    ));
    tokio::time::timeout(Duration::from_secs(2), async {
        loop {
            let pending = std::future::poll_fn(|cx| Poll::Ready(execute.as_mut().poll(cx))).await;
            anyhow::ensure!(
                pending.is_pending(),
                "the real durable attempt must wait for the held SQLite writer"
            );
            if setup.host.authority.capacity()?.used_nonces == 1 {
                break;
            }
            tokio::task::yield_now().await;
        }
        Ok::<(), anyhow::Error>(())
    })
    .await
    .context("claim must reach the real writer wait within the original native budget")??;
    let initial_head = setup.host.authority.revocation_head()?;
    let revoked = FinalUseRevocations {
        authority_epoch: initial_head.authority_epoch,
        revision: initial_head.revision + 1,
        revoked_grant_ids: BTreeSet::from([grant.grant.grant_id.clone()]),
    };
    private_write(&setup.host.revocations_file, &serde_json::to_vec(&revoked)?)?;
    assert_eq!(setup.host.authority.revocation_head()?, initial_head);
    pon_qualification_phase!(
        "qualification.revocation.writer_wait file_revision={} owner_revision={} nonce=1 lease_expires_at_ms={expiry}",
        revoked.revision,
        initial_head.revision
    );
    locked.rollback().await?;
    let result = execute.await;
    assert!(
        matches!(
            &result,
            Err(AuthorizedEffectError::Driver(
                AuthorizedEffectDriverError::BeforeProviderContact
            ))
        ),
        "changed file must refuse before any native push: {result:?}"
    );
    // The original entered-effect guard refused a head update. The file's new
    // snapshot was not committed while that effect was active.
    assert_eq!(setup.host.authority.revocation_head()?, initial_head);
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 1);
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .context("original attempt remains durable")?;
    let original = fixture
        .store
        .authorized_pon_packet_recovery(&pending)
        .await?
        .context("original packet remains durable")?;
    assert_eq!(original.as_bytes(), first);
    let observations: Vec<String> = sqlx::query_scalar(
        "SELECT observation FROM taskflow_effect_dispatch_observations
         WHERE owner_agent_id = ? AND run_id = ? AND step_id = ? AND attempt = ?",
    )
    .bind(fixture.identity.agent_id.as_str())
    .bind(&intent.run_id)
    .bind(&intent.step_id)
    .bind(i64::from(intent.attempt))
    .fetch_all(&other_writer)
    .await?;
    assert_eq!(observations, vec!["proven_absent".to_string()]);
    let attempts: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM taskflow_effect_dispatch_attempts")
            .fetch_one(&other_writer)
            .await?;
    assert_eq!(attempts, 1);
    assert_eq!(
        cli(&executable, &setup.namespace, "status", &[])?["result"]["generation"],
        0
    );
    assert!(matches!(
        setup.host.authority.claim(&grant, &binding),
        Err(FinalUseError::AlreadyClaimed)
    ));
    // Completion released the original active guard, so the usual trusted
    // refresh can now commit the file head. It does not issue or revive a grant.
    setup.host.refresh_revocations()?;
    assert_eq!(setup.host.authority.revocation_head()?, revoked);
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 1);
    other_writer.close().await;
    Ok(())
}
