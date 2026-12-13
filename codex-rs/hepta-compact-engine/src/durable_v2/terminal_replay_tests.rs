//! Exact terminal replay must not attempt another durable mutation.
//! The deny triggers are test-only observations after real product commits;
//! production identity, lease and clock checks remain active.

use super::*;

type RemainingOutboxImage = (
    String,
    String,
    String,
    i64,
    i64,
    Option<i64>,
    Option<String>,
);

async fn remaining_outbox_image(fixture: &Fixture) -> Vec<RemainingOutboxImage> {
    sqlx::query_as(
        "SELECT owner_id, event_id, payload_digest, next_attempt_at_unix_seconds,
                created_at_unix_seconds, delivered_at_unix_seconds, terminal_error_digest
         FROM compaction_outbox ORDER BY owner_id, event_id",
    )
    .fetch_all(&fixture.observer)
    .await
    .expect("remaining immutable and delivery outbox fields")
}

async fn deny_publication_replay_writes(fixture: &Fixture) {
    sqlx::raw_sql(
        "CREATE TRIGGER test_terminal_no_nonce_insert
         BEFORE INSERT ON compaction_nonce_reservations_v2 BEGIN
           SELECT RAISE(ABORT, 'terminal replay attempted nonce insertion');
         END;
         CREATE TRIGGER test_terminal_no_admission_update
         BEFORE UPDATE ON compaction_publication_admissions_v2 BEGIN
           SELECT RAISE(ABORT, 'terminal replay attempted admission update');
         END;",
    )
    .execute(&fixture.writer_pool)
    .await
    .expect("install observations after the original product commit");
}

#[tokio::test]
async fn exact_clocked_publication_replay_performs_no_nonce_or_admission_write() {
    let fixture = Fixture::new(/*published*/ false).await;
    let first = fixture
        .coordinator
        .publish_verified_checkpoint_with_clock(
            OPERATION_KEY,
            &fixture.publication,
            NOW + 5,
            &fixture.clock,
        )
        .await
        .expect("original clocked publication");
    let before = fixture.image().await;
    let outbox_before = remaining_outbox_image(&fixture).await;
    deny_publication_replay_writes(&fixture).await;
    fixture.clock.set((NOW + 1) * 1_000 + 500);
    let repeated = fixture
        .coordinator
        .publish_verified_checkpoint_with_clock(
            OPERATION_KEY,
            &fixture.publication,
            NOW + 5,
            &fixture.clock,
        )
        .await
        .expect("terminal replay must pass even when repeated writes are rejected");
    assert_eq!(repeated.checkpoint_digest, first.checkpoint_digest);
    assert_eq!(repeated.publication_digest, first.publication_digest);
    assert_eq!(repeated.outbox_event_id, first.outbox_event_id);
    assert_eq!(fixture.image().await, before);
    assert_eq!(remaining_outbox_image(&fixture).await, outbox_before);
}

#[tokio::test]
async fn exact_compatibility_publication_replay_performs_no_nonce_or_admission_write() {
    let fixture = Fixture::new(/*published*/ true).await;
    let before = fixture.image().await;
    let outbox_before = remaining_outbox_image(&fixture).await;
    let original_publication = before.admissions[0]
        .publication
        .as_deref()
        .expect("original committed publication");
    deny_publication_replay_writes(&fixture).await;
    let repeated = fixture
        .coordinator
        .publish_verified_checkpoint(
            OPERATION_KEY,
            &fixture.publication,
            NOW + 5,
            NOW + 1,
        )
        .await
        .expect("compatibility path must also verify without repeated writes");
    assert_eq!(repeated.checkpoint_digest, fixture.checkpoint());
    assert_eq!(repeated.publication_digest.to_string(), original_publication);
    assert_eq!(fixture.image().await, before);
    assert_eq!(remaining_outbox_image(&fixture).await, outbox_before);
}

#[tokio::test]
async fn settled_clocked_revocation_replay_preserves_every_event_and_delivery_field() {
    let fixture = Fixture::new(/*published*/ true).await;
    fixture.settle_for_release().await;
    let before = fixture.image().await;
    let outbox_before = remaining_outbox_image(&fixture).await;
    assert_eq!(before.revocations.len(), 1);
    assert_eq!(before.revocations[0].4, (NOW + 1) as i64);
    assert!(!before.outbox.is_empty());
    assert!(before.outbox.iter().all(|row| row.4 == "delivered"));
    sqlx::raw_sql(
        "CREATE TRIGGER test_terminal_no_revocation_insert
         BEFORE INSERT ON compaction_checkpoint_revocations BEGIN
           SELECT RAISE(ABORT, 'terminal replay attempted revocation insertion');
         END;
         CREATE TRIGGER test_terminal_no_outbox_insert
         BEFORE INSERT ON compaction_outbox BEGIN
           SELECT RAISE(ABORT, 'terminal replay attempted outbox insertion');
         END;",
    )
    .execute(&fixture.writer_pool)
    .await
    .expect("observe replay without disabling any production guard");
    fixture.clock.set((NOW + 11) * 1_000 + 500);
    let repeated = fixture
        .coordinator
        .revoke_checkpoint_with_clock(
            fixture.checkpoint(),
            Digest32::of_bytes(b"original reason"),
            NOW + 1,
            &fixture.clock,
        )
        .await
        .expect("settled original revocation is read-only");
    assert_eq!(repeated.to_string(), before.revocations[0].2);
    assert_eq!(fixture.image().await, before);
    assert_eq!(remaining_outbox_image(&fixture).await, outbox_before);
}

#[tokio::test]
async fn known_retention_release_remains_read_only_after_terminal_replay_changes() {
    let fixture = Fixture::new(/*published*/ true).await;
    fixture.settle_for_release().await;
    fixture
        .coordinator
        .release_source_retention_with_clock(fixture.checkpoint(), &fixture.clock)
        .await
        .expect("original release with all settlement prerequisites");
    let before = fixture.image().await;
    let outbox_before = remaining_outbox_image(&fixture).await;
    assert_eq!(before.admissions[0].released, Some((NOW + 10) as i64));
    deny_publication_replay_writes(&fixture).await;
    fixture.clock.set((NOW + 11) * 1_000 + 500);
    fixture
        .coordinator
        .release_source_retention_with_clock(fixture.checkpoint(), &fixture.clock)
        .await
        .expect("known release verifies without changing the original time");
    assert_eq!(fixture.image().await, before);
    assert_eq!(remaining_outbox_image(&fixture).await, outbox_before);
}
