use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::recovery_contracts::verify_execution_plan_for_recovery;
use codex_hepta_infer_core::recovery_contracts::verify_recovery_retirement;
use pretty_assertions::assert_eq;

use super::RecoveryEvidenceError;
use super::RecoveryEvidenceStore;
use super::assert_unknown_is_retained;
use super::support::Fixture;
use super::support::sign_retirement;
use crate::NativeJournalWriterActor;
use crate::NativeReconcilerActor;
use crate::control_actor_signed_fixture as signed;

#[tokio::test]
async fn exact_two_person_retirement_retry_observes_one_committed_revision() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let signed = fixture.retirement();
    let retired = store
        .retire(
            &fixture.reconciler,
            fixture.now,
            &fixture.keys,
            &fixture.bundle,
            &signed,
        )
        .await
        .unwrap();
    assert_eq!(retired.state, NativeReservationState::Released);
    assert_eq!(retired.revision, fixture.held.revision + 1);
    // Retirement does not manufacture terminal output or zero token usage.
    assert_eq!(retired.observation, fixture.held.observation);
    assert_eq!(
        retired.observation.as_ref().unwrap().observed_output_tokens,
        None
    );
    assert_eq!(
        retired.retirement.as_ref().unwrap().operator_ids,
        ["operator-a".to_string(), "operator-b".to_string()],
    );
    let plan = verify_execution_plan_for_recovery(&fixture.keys, &fixture.bundle).unwrap();
    let verified = verify_recovery_retirement(fixture.now, &fixture.keys, &plan, &signed).unwrap();
    let path = fixture
        .archive
        .join(format!("retirement-{}.json", verified.retirement_digest()));
    let archived: serde_json::Value =
        serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap();
    assert_eq!(archived["evidence"], serde_json::to_value(&signed).unwrap());
    assert_eq!(
        archived["execution_authority"],
        serde_json::to_value(&fixture.bundle).unwrap()
    );
    let before_retry = fixture
        .writer
        .metrics(fixture.now)
        .await
        .unwrap()
        .journal_bytes;
    assert_eq!(
        store
            .retire(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &signed,
            )
            .await
            .unwrap(),
        retired
    );
    assert_eq!(
        fixture
            .writer
            .metrics(fixture.now)
            .await
            .unwrap()
            .journal_bytes,
        before_retry
    );
    fixture.actor.shutdown().await.unwrap();
    drop(store);

    let actor = NativeJournalWriterActor::spawn(fixture.journal.clone(), /* capacity */ 8).unwrap();
    let writer = actor.handle();
    let reconciler = NativeReconcilerActor::new(writer.clone());
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let next = writer
        .reserve(
            signed::request("second-run"),
            /* maximum_in_flight */ 1,
        )
        .await
        .unwrap();
    let before_retry = writer.metrics(fixture.now).await.unwrap().journal_bytes;
    assert_eq!(
        store
            .retire(
                &reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &signed,
            )
            .await
            .unwrap(),
        retired
    );
    assert_eq!(
        writer.metrics(fixture.now).await.unwrap().journal_bytes,
        before_retry
    );
    assert_eq!(
        writer.record("second-run".to_string()).await.unwrap(),
        Some(next)
    );
    assert!(
        writer
            .reserve(signed::request("third-run"), /* maximum_in_flight */ 1)
            .await
            .is_err()
    );
    actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn revision_identity_freshness_and_quorum_failures_cannot_retire_unknown_execution() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let original_bytes = fixture
        .writer
        .metrics(fixture.now)
        .await
        .unwrap()
        .journal_bytes;
    for variant in 0..7 {
        let mut retirement = fixture.retirement().retirement;
        match variant {
            0 => retirement.record_revision += 1,
            1 => retirement.execution_binding_digest = "a".repeat(/* n */ 64),
            2 => retirement.dispatch_digest = "b".repeat(/* n */ 64),
            3 => retirement.request_id = "other-request".to_string(),
            4 => {
                retirement.issued_at_unix_ms = fixture.now - 60_000;
                retirement.expires_at_unix_ms = fixture.now;
            }
            5 => {
                retirement.issued_at_unix_ms = fixture.now + 60_000;
                retirement.expires_at_unix_ms = fixture.now + 120_000;
            }
            _ => {}
        }
        let mut signed = sign_retirement(retirement);
        if variant == 6 {
            signed.approvals.pop();
        }
        assert!(
            store
                .retire(
                    &fixture.reconciler,
                    fixture.now,
                    &fixture.keys,
                    &fixture.bundle,
                    &signed,
                )
                .await
                .is_err()
        );
        assert_unknown_is_retained(&fixture).await;
    }
    assert_eq!(
        fixture
            .writer
            .metrics(fixture.now)
            .await
            .unwrap()
            .journal_bytes,
        original_bytes
    );
    fixture.actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn changed_retirement_or_new_terminal_receipt_cannot_release_again() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let signed = fixture.retirement();
    let retired = store
        .retire(
            &fixture.reconciler,
            fixture.now,
            &fixture.keys,
            &fixture.bundle,
            &signed,
        )
        .await
        .unwrap();
    let next = fixture
        .writer
        .reserve(
            signed::request("second-run"),
            /* maximum_in_flight */ 1,
        )
        .await
        .unwrap();
    let journal_bytes = fixture
        .writer
        .metrics(fixture.now)
        .await
        .unwrap()
        .journal_bytes;
    for variant in 0..2 {
        let mut changed = signed.retirement.clone();
        match variant {
            0 => changed.reason = "a different signed proposal".to_string(),
            1 => changed.record_revision = retired.revision,
            _ => unreachable!(),
        }
        assert!(matches!(
            store
                .retire(
                    &fixture.reconciler,
                    fixture.now,
                    &fixture.keys,
                    &fixture.bundle,
                    &sign_retirement(changed),
                )
                .await,
            Err(RecoveryEvidenceError::Actor(_))
        ));
    }
    assert!(matches!(
        store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &fixture.receipt(),
            )
            .await,
        Err(RecoveryEvidenceError::Actor(_))
    ));
    assert_eq!(
        fixture
            .writer
            .record("archive-run".to_string())
            .await
            .unwrap(),
        Some(retired)
    );
    assert_eq!(
        fixture
            .writer
            .record("second-run".to_string())
            .await
            .unwrap(),
        Some(next)
    );
    assert_eq!(
        fixture
            .writer
            .metrics(fixture.now)
            .await
            .unwrap()
            .journal_bytes,
        journal_bytes
    );
    assert!(
        fixture
            .writer
            .reserve(signed::request("third-run"), /* maximum_in_flight */ 1)
            .await
            .is_err()
    );
    fixture.actor.shutdown().await.unwrap();
}
