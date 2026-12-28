use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn missing_provider_identity_rejects_before_consuming_final_use() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "pon-no-key");
    let mut driver = PacketDriver::new(EFFECT_PAYLOAD);
    driver.provide_identity = false;
    assert!(matches!(
        store
            .execute_authorized_taskflow_effect(
                &authority,
                &mut driver,
                &effect,
                EFFECT_PAYLOAD,
                &owner,
                &signed,
                &expected,
                "pon-no-key-dispatch",
                /*now_ms*/ 30,
            )
            .await,
        Err(AuthorizedEffectError::TaskFlow(TaskFlowError::Invalid(_))),
    ));
    assert_eq!(driver.calls.load(Ordering::Relaxed), 0);
    assert!(
        store
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("pending")
            .is_empty()
    );
    authority
        .claim(&signed, &expected)
        .expect("the original grant remains usable");
}

#[tokio::test]
async fn failed_atomic_insert_does_not_dispatch_or_restore_consumed_grant() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "pon-write-failure");
    let pool = inspection_pool(&fixture, &store).await;
    sqlx::query("CREATE TRIGGER injected_pon_insert_failure BEFORE INSERT ON taskflow_effect_dispatch_attempts BEGIN SELECT RAISE(ABORT, 'injected PoN insert failure'); END")
        .execute(&pool).await.expect("install write fault");
    let mut driver = PacketDriver::new(EFFECT_PAYLOAD);
    assert!(matches!(
        store
            .execute_authorized_taskflow_effect(
                &authority,
                &mut driver,
                &effect,
                EFFECT_PAYLOAD,
                &owner,
                &signed,
                &expected,
                "pon-write-failure-dispatch",
                /*now_ms*/ 30,
            )
            .await,
        Err(AuthorizedEffectError::TaskFlow(_)),
    ));
    assert_eq!(driver.calls.load(Ordering::Relaxed), 0);
    assert!(
        store
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("no partial row")
            .is_empty()
    );
    sqlx::query("DROP TRIGGER injected_pon_insert_failure")
        .execute(&pool)
        .await
        .expect("remove fault");
    assert!(matches!(
        store
            .execute_authorized_taskflow_effect(
                &authority,
                &mut driver,
                &effect,
                EFFECT_PAYLOAD,
                &owner,
                &signed,
                &expected,
                "pon-write-failure-dispatch",
                /*now_ms*/ 31,
            )
            .await,
        Err(AuthorizedEffectError::FinalUse(
            FinalUseError::AlreadyClaimed
        )),
    ));
    assert_eq!(driver.calls.load(Ordering::Relaxed), 0);
}

#[tokio::test]
async fn cancellation_while_insert_waits_never_dispatches_or_unclaims_final_use() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "pon-cancelled-insert");
    let pool = inspection_pool(&fixture, &store).await;
    let blocker = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("hold insert boundary");
    let mut driver = PacketDriver::new(EFFECT_PAYLOAD);
    let calls = Arc::clone(&driver.calls);
    let worker_store = store.clone();
    let worker_authority = authority.clone();
    let worker_effect = effect.clone();
    let worker_owner = owner.clone();
    let worker_signed = signed.clone();
    let worker_expected = expected.clone();
    let worker = tokio::spawn(async move {
        worker_store
            .execute_authorized_taskflow_effect(
                &worker_authority,
                &mut driver,
                &worker_effect,
                EFFECT_PAYLOAD,
                &worker_owner,
                &worker_signed,
                &worker_expected,
                "pon-cancel-dispatch",
                /*now_ms*/ 30,
            )
            .await
    });
    tokio::time::timeout(Duration::from_secs(3), async {
        while authority
            .capacity()
            .expect("durable nonce capacity")
            .used_nonces
            == 0
        {
            tokio::time::sleep(Duration::from_millis(5)).await;
        }
    })
    .await
    .expect("nonce is consumed before the blocked SQL insert");
    worker.abort();
    assert!(
        worker
            .await
            .expect_err("cancelled execution")
            .is_cancelled()
    );
    blocker.rollback().await.expect("release fixture writer");
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout)
        .await
        .expect("reopen cancelled attempt");
    let pending = reopened
        .pending_authorized_taskflow_effects(/*limit*/ 8)
        .await
        .expect("pending");
    assert!(pending.len() <= 1);
    if let Some(attempt) = pending.first() {
        assert_eq!(
            reopened
                .authorized_pon_packet_recovery(attempt)
                .await
                .expect("whole committed row"),
            Some(PonPacketRecoveryV1::from_wire_packet(EFFECT_PAYLOAD).expect("packet"))
        );
    }
    assert!(matches!(
        authority.claim(&signed, &expected),
        Err(FinalUseError::AlreadyClaimed)
    ));
    let mut retry = PacketDriver::new(EFFECT_PAYLOAD);
    assert!(matches!(
        reopened
            .execute_authorized_taskflow_effect(
                &authority,
                &mut retry,
                &effect,
                EFFECT_PAYLOAD,
                &owner,
                &signed,
                &expected,
                "pon-cancel-dispatch",
                /*now_ms*/ 31,
            )
            .await,
        Err(AuthorizedEffectError::RecoveryRequired)
            | Err(AuthorizedEffectError::FinalUse(
                FinalUseError::AlreadyClaimed
            )),
    ));
    assert_eq!(calls.load(Ordering::Relaxed), 0);
    assert_eq!(retry.calls.load(Ordering::Relaxed), 0);
}
