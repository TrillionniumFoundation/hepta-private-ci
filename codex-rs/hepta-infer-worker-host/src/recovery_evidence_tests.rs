#![cfg(test)]

use std::os::unix::fs::MetadataExt;
use std::path::PathBuf;

use codex_hepta_infer_core::control_contracts::TrustRole;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::recovery_contracts::verify_execution_plan_for_recovery;
use codex_hepta_infer_core::recovery_contracts::verify_recovery_reconciliation_receipt;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::RecoveryEvidenceError;
use super::RecoveryEvidenceStore;
use crate::NativeJournalWriterActor;
use crate::NativeReconcilerActor;
use crate::control_actor_signed_fixture as signed;

#[path = "recovery_evidence_test_support.rs"]
mod support;
use support::Fixture;
use support::sign_receipt;

#[path = "recovery_evidence_io_tests.rs"]
mod io_tests;
#[path = "recovery_evidence_retirement_tests.rs"]
mod retirement_tests;

fn receipt_path(fixture: &Fixture) -> PathBuf {
    let plan = verify_execution_plan_for_recovery(&fixture.keys, &fixture.bundle).unwrap();
    let verified = verify_recovery_reconciliation_receipt(
        fixture.now,
        &fixture.keys,
        &plan,
        &fixture.receipt(),
    )
    .unwrap();
    fixture
        .archive
        .join(format!("reconciliation-{}.json", verified.receipt_digest()))
}

async fn assert_unknown_is_retained(fixture: &Fixture) {
    assert_eq!(
        fixture
            .writer
            .record("archive-run".to_string())
            .await
            .unwrap(),
        Some(fixture.held.clone()),
    );
    let metrics = fixture.writer.metrics(fixture.now).await.unwrap();
    assert_eq!(metrics.indeterminate, 1);
    assert_eq!(metrics.released, 0);
    assert!(
        fixture
            .writer
            .reserve(
                signed::request("second-run"),
                /* maximum_in_flight */ 1,
            )
            .await
            .is_err()
    );
}

#[tokio::test]
async fn verified_receipt_is_archived_before_current_digest_only_mapping() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let signed = fixture.receipt();
    let settled = store
        .reconcile(
            &fixture.reconciler,
            fixture.now,
            &fixture.keys,
            &fixture.bundle,
            &signed,
        )
        .await
        .unwrap();
    let output = settled.observation.as_ref().unwrap();
    // The current journal stores a digest marker, never the old plaintext
    // payload. Keep that wire contract instead of replacing it with an empty string.
    assert_eq!(
        output.output,
        format!(
            "hepta-reconciled-output-v1:{}",
            signed.receipt.output_digest.as_ref().unwrap()
        ),
    );
    assert!(output.succeeded());
    assert_eq!(output.observed_output_tokens, Some(20));
    assert!(receipt_path(&fixture).is_file());
    assert_eq!(settled.state, NativeReservationState::Released);
    assert_eq!(
        settled.reconciliation.as_ref().unwrap().usage_microunits,
        Some(30)
    );
    let bytes = std::fs::read(receipt_path(&fixture)).unwrap();
    let archived: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(
        archived["schema"],
        "hepta.inference-control.signed-recovery-archive.v1"
    );
    assert_eq!(archived["evidence"], serde_json::to_value(&signed).unwrap());
    assert_eq!(
        archived["execution_authority"],
        serde_json::to_value(&fixture.bundle).unwrap()
    );
    assert_eq!(
        std::fs::metadata(receipt_path(&fixture)).unwrap().mode() & 0o7777,
        0o600
    );
    assert_eq!(
        std::fs::metadata(&fixture.archive).unwrap().mode() & 0o7777,
        0o700
    );
    fixture.actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn exact_receipt_retry_and_cold_reopen_do_not_append_or_release_twice() {
    let fixture = Fixture::new().await;
    let signed = fixture.receipt();
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let first = store
        .reconcile(
            &fixture.reconciler,
            fixture.now,
            &fixture.keys,
            &fixture.bundle,
            &signed,
        )
        .await
        .unwrap();
    let archive_path = receipt_path(&fixture);
    let original_bytes = std::fs::read(&archive_path).unwrap();
    let committed_bytes = fixture
        .writer
        .metrics(fixture.now)
        .await
        .unwrap()
        .journal_bytes;
    assert_eq!(
        store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &signed,
            )
            .await
            .unwrap(),
        first
    );
    assert_eq!(
        fixture
            .writer
            .metrics(fixture.now)
            .await
            .unwrap()
            .journal_bytes,
        committed_bytes
    );
    fixture.actor.shutdown().await.unwrap();
    drop(store);

    let actor = NativeJournalWriterActor::spawn(fixture.journal.clone(), /* capacity */ 8).unwrap();
    let writer = actor.handle();
    let reconciler = NativeReconcilerActor::new(writer.clone());
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let other = writer
        .reserve(
            signed::request("second-run"),
            /* maximum_in_flight */ 1,
        )
        .await
        .unwrap();
    let before_retry = writer.metrics(fixture.now).await.unwrap().journal_bytes;
    assert_eq!(
        store
            .reconcile(
                &reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &signed,
            )
            .await
            .unwrap(),
        first
    );
    assert_eq!(
        writer.metrics(fixture.now).await.unwrap().journal_bytes,
        before_retry
    );
    assert_eq!(
        writer.record("second-run".to_string()).await.unwrap(),
        Some(other)
    );
    assert!(
        writer
            .reserve(signed::request("third-run"), /* maximum_in_flight */ 1)
            .await
            .is_err()
    );
    assert_eq!(std::fs::read(&archive_path).unwrap(), original_bytes);
    actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn changed_signed_evidence_and_identity_leave_unknown_execution_owned() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let original_bytes = fixture
        .writer
        .metrics(fixture.now)
        .await
        .unwrap()
        .journal_bytes;
    for variant in 0..7 {
        let mut receipt = fixture.receipt().receipt;
        match variant {
            0 => receipt.request_id = "different-request".to_string(),
            1 => receipt.principal_id = "different-principal".to_string(),
            2 => receipt.execution_binding_digest = "a".repeat(/* n */ 64),
            3 => receipt.dispatch_digest = "b".repeat(/* n */ 64),
            4 => receipt.model_digest = "c".repeat(/* n */ 64),
            5 => receipt.thread_id = "different-thread".to_string(),
            6 => receipt.execution_authority_epoch += 1,
            _ => unreachable!(),
        }
        let signed = sign_receipt(receipt);
        assert!(
            store
                .reconcile(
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
async fn stale_future_and_tampered_receipts_fail_before_archive_or_admission() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    for variant in 0..3 {
        let mut receipt = fixture.receipt().receipt;
        match variant {
            0 => {
                receipt.issued_at_unix_ms = fixture.now - 60_000;
                receipt.expires_at_unix_ms = fixture.now;
            }
            1 => {
                receipt.issued_at_unix_ms = fixture.now + 60_000;
                receipt.expires_at_unix_ms = fixture.now + 120_000;
            }
            _ => {}
        }
        let mut signed = sign_receipt(receipt);
        if variant == 2 {
            signed.signature.signature[0] ^= 1;
        }
        assert!(matches!(
            store
                .reconcile(
                    &fixture.reconciler,
                    fixture.now,
                    &fixture.keys,
                    &fixture.bundle,
                    &signed,
                )
                .await,
            Err(RecoveryEvidenceError::Contract(_))
        ));
        assert_eq!(std::fs::read_dir(&fixture.archive).unwrap().count(), 0);
        assert_unknown_is_retained(&fixture).await;
    }
    fixture.actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn changed_receipt_or_signing_identity_cannot_rewrite_committed_recovery() {
    let mut fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let original = fixture.receipt();
    let settled = store
        .reconcile(
            &fixture.reconciler,
            fixture.now,
            &fixture.keys,
            &fixture.bundle,
            &original,
        )
        .await
        .unwrap();
    let journal_bytes = fixture
        .writer
        .metrics(fixture.now)
        .await
        .unwrap()
        .journal_bytes;
    let mut changed = original.receipt.clone();
    changed.observed_output_tokens = Some(21);
    assert!(matches!(
        store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &sign_receipt(changed),
            )
            .await,
        Err(RecoveryEvidenceError::Actor(_))
    ));

    let other_key = SigningKey::from_bytes(&[10; 32]);
    fixture.keys.push(signed::trust_key(
        "other-key",
        "reconciler",
        TrustRole::ReconciliationIssuer,
        &other_key,
    ));
    let mut other = original.clone();
    other.signature = signed::signature(
        "other-key",
        "reconciler",
        &other_key,
        &other.receipt.signing_bytes().unwrap(),
    );
    // A separate empty archive makes this reach the actual committed-key check.
    let other_store =
        RecoveryEvidenceStore::open(&fixture.archive.with_file_name("other-evidence")).unwrap();
    assert!(matches!(
        other_store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &other,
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
        Some(settled)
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
    fixture.actor.shutdown().await.unwrap();
}
