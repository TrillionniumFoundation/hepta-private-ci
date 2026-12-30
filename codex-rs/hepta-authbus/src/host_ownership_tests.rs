#![allow(clippy::expect_used)]

use std::sync::Arc;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::checkpoint_fault::CheckpointStage;
use crate::AuthBusAuthorityError;
use crate::AuthBusMutationDisposition;
use crate::IssuerLifecycleState;
use crate::IssuerPurpose;
use crate::ownership_test_support::Fixture;
use crate::ownership_test_support::epoch;
use crate::ownership_test_support::id;
use crate::ownership_test_support::issuer;

#[tokio::test]
async fn failed_rotation_rolls_back_old_key_and_survives_reopen() {
    let fixture = Fixture::new();
    let host = fixture.bootstrap().await;
    let before = host
        .admin()
        .enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:atomic", /*generation*/ 1),
        )
        .await
        .expect("enroll");
    let witness = host.host.checkpoint.read().expect("witness");
    sqlx::query("CREATE TRIGGER inject_rotation_failure BEFORE INSERT ON authbus_issuer_registry
        WHEN NEW.key_epoch = x'0000000000000002' BEGIN SELECT RAISE(ABORT, 'injected insert failure'); END")
        .execute(&host.host.store.pool).await.expect("failpoint");
    assert!(
        host.admin()
            .rotate_issuer(
                IssuerPurpose::Message,
                issuer("issuer:atomic", /*generation*/ 2),
                epoch(/*value*/ 1),
                /*expected_revision*/ 1
            )
            .await
            .is_err()
    );
    assert_eq!(
        host.read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:atomic"),
                epoch(/*value*/ 1)
            )
            .await
            .expect("old key"),
        before
    );
    assert!(matches!(
        host.read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:atomic"),
                epoch(/*value*/ 2)
            )
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    assert_eq!(host.host.checkpoint.read().expect("witness"), witness);
    sqlx::query("DROP TRIGGER inject_rotation_failure")
        .execute(&host.host.store.pool)
        .await
        .expect("remove fault");
    host.close().await.expect("orderly close");
    let reopened = fixture.reopen().await;
    assert_eq!(
        reopened
            .read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:atomic"),
                epoch(/*value*/ 1)
            )
            .await
            .expect("reopened"),
        before
    );
    reopened.close().await.expect("orderly close");
}

#[tokio::test]
async fn failed_revoke_and_retire_preserve_exact_previous_state() {
    let fixture = Fixture::new();
    let host = fixture.bootstrap().await;
    host.admin()
        .enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:states", /*generation*/ 1),
        )
        .await
        .expect("enroll");
    for (target, expected_revision, expected_state) in [
        ("revoked", 1, IssuerLifecycleState::Active),
        ("retired", 2, IssuerLifecycleState::Revoked),
    ] {
        let before = host
            .read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:states"),
                epoch(/*value*/ 1),
            )
            .await
            .expect("before");
        assert_eq!(before.state, expected_state);
        let sql = match target {
            "revoked" => {
                "CREATE TRIGGER inject_state_failure BEFORE UPDATE ON authbus_issuer_registry
            WHEN NEW.state = 'revoked' BEGIN SELECT RAISE(ABORT, 'injected state failure'); END"
            }
            "retired" => {
                "CREATE TRIGGER inject_state_failure BEFORE UPDATE ON authbus_issuer_registry
            WHEN NEW.state = 'retired' BEGIN SELECT RAISE(ABORT, 'injected state failure'); END"
            }
            _ => unreachable!("only revoked and retired states are tested"),
        };
        sqlx::query(sql)
            .execute(&host.host.store.pool)
            .await
            .expect("fault");
        let result = if target == "revoked" {
            host.admin()
                .revoke_issuer(
                    IssuerPurpose::Message,
                    &id("issuer:states"),
                    epoch(/*value*/ 1),
                    expected_revision,
                )
                .await
                .map(|_| ())
        } else {
            host.admin()
                .retire_issuer_epoch(
                    IssuerPurpose::Message,
                    &id("issuer:states"),
                    epoch(/*value*/ 1),
                    expected_revision,
                )
                .await
                .map(|_| ())
        };
        assert!(result.is_err());
        assert_eq!(
            host.read()
                .issuer_record(
                    IssuerPurpose::Message,
                    &id("issuer:states"),
                    epoch(/*value*/ 1)
                )
                .await
                .expect("after"),
            before
        );
        sqlx::query("DROP TRIGGER inject_state_failure")
            .execute(&host.host.store.pool)
            .await
            .expect("remove fault");
        if target == "revoked" {
            host.admin()
                .revoke_issuer(
                    IssuerPurpose::Message,
                    &id("issuer:states"),
                    epoch(/*value*/ 1),
                    /*expected_revision*/ 1,
                )
                .await
                .expect("revoke without fault");
        }
    }
    host.close().await.expect("orderly close");
    let reopened = fixture.reopen().await;
    assert_eq!(
        reopened
            .read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:states"),
                epoch(/*value*/ 1)
            )
            .await
            .expect("reopen")
            .state,
        IssuerLifecycleState::Revoked
    );
    reopened.close().await.expect("orderly close");
}

#[tokio::test]
async fn concurrent_mutations_publish_one_consistent_frontier() {
    let fixture = Fixture::new();
    let host = Arc::new(fixture.bootstrap().await);
    let mut tasks = tokio::task::JoinSet::new();
    for number in 0..24 {
        let host = Arc::clone(&host);
        tasks.spawn(async move {
            host.admin()
                .enroll_issuer(
                    IssuerPurpose::Message,
                    issuer(&format!("issuer:parallel-{number}"), /*generation*/ 1),
                )
                .await
        });
    }
    while let Some(result) = tasks.join_next().await {
        result.expect("task").expect("publication");
    }
    let external = host.host.checkpoint.read().expect("external");
    assert_eq!(
        host.host.store.authority_checkpoint().await.expect("local"),
        Some(external)
    );
    assert_eq!(
        host.host
            .store
            .authority_frontier_digest()
            .await
            .expect("frontier"),
        external.digest
    );
    assert_eq!(host.read().owner_diagnostics().committed, 24);
    Arc::try_unwrap(host)
        .ok()
        .expect("joined callers")
        .close()
        .await
        .expect("orderly close");
    let reopened = fixture.reopen().await;
    for number in 0..24 {
        let registration = reopened
            .read()
            .message_issuer(
                &id(&format!("issuer:parallel-{number}")),
                epoch(/*value*/ 1),
            )
            .await
            .expect("same committed issuer after reopen");
        assert!(!registration.revoked);
    }
    reopened.close().await.expect("close reopened");
}

#[tokio::test]
async fn pending_checkpoint_blocks_new_mutation_and_is_not_a_rollback() {
    let fixture = Fixture::new();
    let host = fixture.bootstrap().await;
    host.host
        .set_checkpoint_failpoint(CheckpointStage::FileSynced);
    let committed = host.mutation_observation();
    let error = committed
        .scope(host.admin().enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:committed", /*generation*/ 1),
        ))
        .await
        .expect_err("publication fails");
    assert!(matches!(error, AuthBusAuthorityError::Storage(_)));
    assert_eq!(
        committed.snapshot().disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    let not_started = host.mutation_observation();
    let blocked = not_started
        .scope(host.admin().enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:not-started", /*generation*/ 1),
        ))
        .await
        .expect_err("preflight blocks");
    assert!(matches!(blocked, AuthBusAuthorityError::Storage(_)));
    assert_eq!(
        not_started.snapshot().disposition,
        Some(AuthBusMutationDisposition::NotStarted)
    );
    assert!(matches!(
        host.read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:not-started"),
                epoch(/*value*/ 1)
            )
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    assert_eq!(
        host.read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:committed"),
                epoch(/*value*/ 1)
            )
            .await
            .expect("readback")
            .revision,
        1
    );
    let diagnostics = host.read().owner_diagnostics();
    assert!(diagnostics.checkpoint_pending);
    assert_eq!(diagnostics.checkpoint_pending_returns, 1);
    assert_eq!(diagnostics.not_started, 1);
    host.host
        .set_checkpoint_failpoint(CheckpointStage::Disabled);
    host.close().await.expect("orderly close");
    let reopened = fixture.reopen().await;
    assert!(
        reopened
            .read()
            .message_issuer(&id("issuer:committed"), epoch(/*value*/ 1))
            .await
            .is_ok()
    );
    reopened.close().await.expect("orderly close");
}

#[tokio::test]
async fn checkpoint_faults_are_isolated_between_owner_instances() {
    let left = Fixture::new();
    let right = Fixture::new();
    let a = left.bootstrap().await;
    let b = right.bootstrap().await;
    a.host
        .set_checkpoint_failpoint(CheckpointStage::TemporaryCreated);
    let (failed, successful) = {
        let a_admin = a.admin();
        let b_admin = b.admin();
        tokio::join!(
            a_admin.enroll_issuer(IssuerPurpose::Message, issuer("issuer:a", /*generation*/ 1)),
            b_admin.enroll_issuer(IssuerPurpose::Message, issuer("issuer:b", /*generation*/ 1))
        )
    };
    assert!(failed.is_err());
    assert!(successful.is_ok());
    a.host.set_checkpoint_failpoint(CheckpointStage::Disabled);
    a.admin().sync_checkpoint().await.expect("repair");
    a.close().await.expect("close left");
    b.close().await.expect("close right");
}

#[tokio::test]
async fn tampered_checkpoint_rejects_before_starting_the_next_mutation() {
    let fixture = Fixture::new();
    let host = fixture.bootstrap().await;
    let original = std::fs::read(&fixture.checkpoint).expect("original");
    let mut document: serde_json::Value = serde_json::from_slice(&original).expect("json");
    document["digest"] = serde_json::Value::String(Digest32::of_bytes(b"tampered").to_string());
    std::fs::write(
        &fixture.checkpoint,
        serde_json::to_vec(&document).expect("encode"),
    )
    .expect("tamper");
    let observation = host.mutation_observation();
    let result = observation
        .scope(host.admin().enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:forbidden", /*generation*/ 1),
        ))
        .await
        .expect_err("must reject");
    assert!(matches!(result, AuthBusAuthorityError::RollbackDetected));
    assert_eq!(
        observation.snapshot().disposition,
        Some(AuthBusMutationDisposition::NotStarted)
    );
    assert!(matches!(
        host.read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:forbidden"),
                epoch(/*value*/ 1)
            )
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    std::fs::write(&fixture.checkpoint, original).expect("restore original");
    host.admin().sync_checkpoint().await.expect("repair");
    host.close().await.expect("orderly close");
}

#[tokio::test]
async fn checkpoint_stage_failures_remain_recoverable() {
    for stage in [
        CheckpointStage::TemporaryCreated,
        CheckpointStage::BytesWritten,
        CheckpointStage::FileSynced,
        CheckpointStage::Renamed,
    ] {
        let fixture = Fixture::new();
        let host = fixture.bootstrap().await;
        let issuer_id = id(&format!("issuer:fault-{}", stage as u8));
        let observation = host.mutation_observation();
        host.host.set_checkpoint_failpoint(stage);
        let result = observation
            .scope(
                host.admin().enroll_issuer(
                    IssuerPurpose::Message,
                    crate::IssuerSpec {
                        issuer_id: issuer_id.clone(),
                        key_epoch: epoch(/*value*/ 1),
                        verifying_key: ed25519_dalek::SigningKey::from_bytes(&[stage as u8; 32])
                            .verifying_key()
                            .into(),
                    },
                ),
            )
            .await;
        host.host
            .set_checkpoint_failpoint(CheckpointStage::Disabled);
        assert!(matches!(result, Err(AuthBusAuthorityError::Storage(_))));
        assert_eq!(
            observation.snapshot().disposition,
            Some(AuthBusMutationDisposition::Committed)
        );
        host.admin()
            .sync_checkpoint()
            .await
            .expect("recover checkpoint");
        host.read()
            .message_issuer(&issuer_id, epoch(/*value*/ 1))
            .await
            .expect("committed issuer remains available");
        host.close().await.expect("close");
        let reopened = fixture.reopen().await;
        reopened
            .read()
            .message_issuer(&issuer_id, epoch(/*value*/ 1))
            .await
            .expect("reopened committed issuer");
        reopened.close().await.expect("close reopened");
    }
}
