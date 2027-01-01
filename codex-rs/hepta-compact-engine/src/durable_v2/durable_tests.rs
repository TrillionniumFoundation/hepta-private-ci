use super::*;

use tempfile::TempDir;

fn database_url(temp: &TempDir) -> String {
    format!("sqlite://{}", temp.path().join("compact.db").display())
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

#[tokio::test]
async fn exact_schema_opens_and_reopens_with_integrity_verification() {
    let temp = TempDir::new().expect("tempdir");
    let url = database_url(&temp);
    let store = DurableCompactionStoreV1::open(&url, "agent-owner")
        .await
        .expect("open store");
    store.verify_integrity().await.expect("verify store");
    drop(store);

    let reopened = DurableCompactionStoreV1::open(&url, "agent-owner")
        .await
        .expect("reopen store");
    reopened
        .verify_integrity()
        .await
        .expect("verify reopened store");
}

#[tokio::test]
async fn claimed_outbox_is_reconciled_after_restart_and_completed_once() {
    let temp = TempDir::new().expect("tempdir");
    let url = database_url(&temp);
    let owner = StableId::new("agent-owner").expect("owner");
    let trust = crate::durable_v2::product_e2e_tests::ProductTrustFixture::new(&owner);
    let now = 1_800_000_000;
    crate::durable_v2::MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
        &url,
        owner.as_str(),
        trust.root.verifying_key().to_bytes(),
        std::slice::from_ref(&trust.manifest_bytes),
        "outbox-test-lease",
        1,
        now + 100,
        now,
    )
    .await
    .expect("root-authenticated owner");
    let fence = |time| PublicationFenceV2 {
        root_key_digest: Digest32::of_bytes(&trust.root.verifying_key().to_bytes()),
        manifest_digest: trust.registry.manifest_digest(),
        lease_token_digest: Digest32::of_bytes(b"outbox-test-lease"),
        lease_epoch: 1,
        now_unix_seconds: time,
    };
    let store = DurableCompactionStoreV1::open(&url, "agent-owner")
        .await
        .expect("open store");
    let publication = digest("publication");
    let mut connection = store.pool.acquire().await.expect("connection");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *connection)
        .await
        .expect("begin");
    insert_outbox_raw(
        &mut connection,
        store.owner_id(),
        &publication.to_string(),
        "checkpoint-published",
        b"event".to_vec(),
        now + 10,
    )
    .await
    .expect("insert outbox");
    sqlx::query("COMMIT")
        .execute(&mut *connection)
        .await
        .expect("commit");
    drop(connection);

    let claimed = store
        .claim_next_outbox(now + 10, "claim-1", &fence(now + 10))
        .await
        .expect("claim")
        .expect("event");
    drop(store);

    let reopened = DurableCompactionStoreV1::open(&url, "agent-owner")
        .await
        .expect("reopen");
    assert_eq!(
        reopened
            .reconcile_claims(now + 11, &fence(now + 11))
            .await
            .expect("reconcile"),
        1
    );
    let reclaimed = reopened
        .claim_next_outbox(now + 11, "claim-2", &fence(now + 11))
        .await
        .expect("reclaim")
        .expect("event");
    assert_eq!(claimed.event_id, reclaimed.event_id);
    assert_eq!(reclaimed.attempt_count, 2);
    reopened
        .complete_outbox(&reclaimed, now + 12, &fence(now + 12))
        .await
        .expect("complete");
    assert!(
        reopened
            .claim_next_outbox(now + 12, "claim-3", &fence(now + 12))
            .await
            .expect("empty claim")
            .is_none()
    );
}

#[tokio::test]
async fn trust_revocation_is_one_way_and_epoch_scoped() {
    let temp = TempDir::new().expect("tempdir");
    let store = DurableCompactionStoreV1::open(&database_url(&temp), "agent-owner")
        .await
        .expect("open store");
    sqlx::query(
        "INSERT INTO compaction_trust_registry
         (owner_id, role, key_id, trust_epoch, valid_from_unix_seconds,
          valid_until_unix_seconds, predecessor_key_digest, implementation_digest,
          attestation_digest, key_digest, verifying_key, enrollment_digest,
          enrolled_at_unix_seconds, revoked_at_unix_seconds)
         VALUES (?, 'evaluator', 'eval-key', 7, 1, 100, NULL, ?, ?, ?, ?, ?, 2, NULL)",
    )
    .bind(store.owner_id())
    .bind(digest("implementation").to_string())
    .bind(digest("attestation").to_string())
    .bind(digest("key").to_string())
    .bind(vec![7_u8; 32])
    .bind(digest("enrollment").to_string())
    .execute(&store.pool)
    .await
    .expect("insert trust");
    let key_id = StableId::new("eval-key".to_string()).expect("key id");
    store
        .revoke_trust(CompactionTrustRoleV1::Evaluator, &key_id, 7, 50)
        .await
        .expect("revoke");
    assert!(matches!(
        store
            .revoke_trust(CompactionTrustRoleV1::Evaluator, &key_id, 7, 51)
            .await,
        Err(DurableCompactionError::Conflict(_))
    ));
}

#[tokio::test]
async fn immutable_candidate_rows_reject_semantic_drift() {
    let temp = TempDir::new().expect("tempdir");
    let store = DurableCompactionStoreV1::open(&database_url(&temp), "agent-owner")
        .await
        .expect("open store");
    let payload = b"payload".to_vec();
    let payload_digest = Digest32::of_bytes(&payload);
    sqlx::query(
        "INSERT INTO compaction_payloads
         (owner_id, payload_digest, payload_bytes, payload_bytes_digest,
          encoded_bytes, token_count, generator_key_id, generator_trust_epoch,
          tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, 1, 'generator', 1, 'tokenizer', 1, 1)",
    )
    .bind(store.owner_id())
    .bind(payload_digest.to_string())
    .bind(&payload)
    .bind(payload_digest.to_string())
    .bind(i64::try_from(payload.len()).expect("length"))
    .execute(&store.pool)
    .await
    .expect("insert payload");
    sqlx::query(
        "INSERT INTO compaction_candidates
         (owner_id, idempotency_key, scope_id, purpose_id, generation,
          predecessor_checkpoint_digest, source_snapshot_digest,
          source_memory_snapshot_digest, source_retention_fence_digest,
          retain_source_until_unix_seconds, policy_digest, candidate_digest,
          candidate_image, candidate_image_digest, payload_digest,
          selector_key_id, selector_trust_epoch, generator_key_id,
          generator_trust_epoch, tokenizer_key_id, tokenizer_trust_epoch,
          accepted_at_unix_seconds)
         VALUES (?, 'idempotency', 'scope', 'purpose', 1, NULL, ?, ?, ?, 10, ?, ?, ?, ?, ?,
                 'selector', 1, 'generator', 1, 'tokenizer', 1, 1)",
    )
    .bind(store.owner_id())
    .bind(digest("snapshot").to_string())
    .bind(digest("memory").to_string())
    .bind(digest("retention").to_string())
    .bind(digest("policy").to_string())
    .bind(digest("candidate").to_string())
    .bind(b"candidate".to_vec())
    .bind(Digest32::of_bytes(b"candidate").to_string())
    .bind(payload_digest.to_string())
    .execute(&store.pool)
    .await
    .expect("insert candidate");
    assert!(
        sqlx::query(
            "UPDATE compaction_candidates SET policy_digest = ?
             WHERE owner_id = ? AND candidate_digest = ?",
        )
        .bind(digest("drift").to_string())
        .bind(store.owner_id())
        .bind(digest("candidate").to_string())
        .execute(&store.pool)
        .await
        .is_err()
    );
}

#[test]
fn artifact_limits_cover_the_production_ceiling() {
    let images = CompactionArtifactImagesV1 {
        candidate_image: vec![0_u8; MAX_DURABLE_COMPACTION_ARTIFACT_BYTES],
        evaluation_image: vec![1],
        proof_image: vec![2],
        checkpoint_image: vec![3],
    };
    images.validate().expect("64 MiB ceiling accepted");
    let oversized = CompactionArtifactImagesV1 {
        candidate_image: vec![0_u8; MAX_DURABLE_COMPACTION_ARTIFACT_BYTES + 1],
        evaluation_image: vec![1],
        proof_image: vec![2],
        checkpoint_image: vec![3],
    };
    assert!(oversized.validate().is_err());
}

#[cfg(target_os = "linux")]
async fn seed_payload_history(url: &str, owner: &str, rows: u64, payload_bytes: usize) {
    let store = DurableCompactionStoreV1::open(url, owner)
        .await
        .expect("seed store");
    let mut transaction = store.pool.begin().await.expect("seed transaction");
    let mut payload = vec![0x5a; payload_bytes];
    for index in 0..rows {
        payload[..8].copy_from_slice(&index.to_be_bytes());
        let digest = Digest32::of_bytes(&payload).to_string();
        sqlx::query(
            "INSERT INTO compaction_payloads
             (owner_id, payload_digest, payload_bytes, payload_bytes_digest,
              encoded_bytes, token_count, generator_key_id, generator_trust_epoch,
              tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?, 1, 'generator', 1, 'tokenizer', 1, 1)",
        )
        .bind(owner)
        .bind(&digest)
        .bind(&payload)
        .bind(&digest)
        .bind(i64::try_from(payload.len()).expect("bounded fixture length"))
        .execute(&mut *transaction)
        .await
        .expect("persist independent payload");
    }
    transaction.commit().await.expect("seed commit");
    store.pool.close().await;
}

#[cfg(target_os = "linux")]
fn peak_rss_kib() -> u64 {
    std::fs::read_to_string("/proc/self/status")
        .expect("Linux process status")
        .lines()
        .find_map(|line| line.strip_prefix("VmHWM:"))
        .and_then(|line| line.split_whitespace().next())
        .expect("Linux peak RSS")
        .parse()
        .expect("peak RSS in KiB")
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn cold_reopen_does_not_materialize_retained_payload_history() {
    const HISTORY_ROWS: u64 = 64;
    const PAYLOAD_BYTES: usize = 1024 * 1024;
    const MAX_REOPEN_GROWTH_KIB: u64 = 24 * 1024;
    let temp = TempDir::new().expect("tempdir");
    let url = database_url(&temp);
    let owner = "payload-memory-owner";
    seed_payload_history(&url, owner, HISTORY_ROWS, PAYLOAD_BYTES).await;
    let before = peak_rss_kib();
    let reopened = DurableCompactionStoreV1::open(&url, owner)
        .await
        .expect("cold reopen verifies complete retained history");
    let after = peak_rss_kib();
    let growth = after.saturating_sub(before);
    reopened.pool.close().await;
    println!(
        "COMPACTION_PAYLOAD_REOPEN rows={HISTORY_ROWS} bytes_per_row={PAYLOAD_BYTES} peak_before_kib={before} peak_after_kib={after} growth_kib={growth}"
    );
    assert!(
        growth <= MAX_REOPEN_GROWTH_KIB,
        "cold reopen retained {growth} KiB; fixture budget is {MAX_REOPEN_GROWTH_KIB} KiB"
    );
}

#[tokio::test]
async fn cold_reopen_rejects_a_corrupt_payload_after_valid_cursor_pages() {
    let temp = TempDir::new().expect("tempdir");
    let url = database_url(&temp);
    let owner = "later-page-owner";
    let store = DurableCompactionStoreV1::open(&url, owner)
        .await
        .expect("seed store");
    for index in 0_u64..3 {
        let payload = index.to_be_bytes();
        let digest = Digest32::of_bytes(&payload).to_string();
        sqlx::query(
            "INSERT INTO compaction_payloads
             (owner_id, payload_digest, payload_bytes, payload_bytes_digest,
              encoded_bytes, token_count, generator_key_id, generator_trust_epoch,
              tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?, 1, 'generator', 1, 'tokenizer', 1, 1)",
        )
        .bind(owner)
        .bind(&digest)
        .bind(payload.as_slice())
        .bind(&digest)
        .bind(i64::try_from(payload.len()).expect("fixture length"))
        .execute(&store.pool)
        .await
        .expect("seed valid payload");
    }
    let keys: Vec<String> = sqlx::query_scalar(
        "SELECT payload_digest FROM compaction_payloads
         WHERE owner_id = ? ORDER BY payload_digest",
    )
    .bind(owner)
    .fetch_all(&store.pool)
    .await
    .expect("all fixture keys");
    assert_eq!(keys.len(), 3);
    assert!(keys[0] < keys[1] && keys[1] < keys[2]);
    store.pool.close().await;

    // Simulate on-disk corruption while the production store is closed.
    // Reopen reinstalls this trigger; the encoded length still satisfies SQL's
    // range constraint, so the original payload verifier must reject it.
    let tamper = codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(
        &url,
        sqlx::sqlite::SqlitePoolOptions::new().max_connections(1),
    )
    .expect("configure existing corruption fixture");
    drop(
        tamper
            .acquire()
            .await
            .expect("open closed fixture for corruption"),
    );
    sqlx::query("DROP TRIGGER compaction_payloads_no_update")
        .execute(&tamper)
        .await
        .expect("remove fixture immutability trigger");
    let changed = sqlx::query(
        "UPDATE compaction_payloads SET encoded_bytes = encoded_bytes + 1
         WHERE owner_id = ? AND payload_digest = ?",
    )
    .bind(owner)
    .bind(&keys[2])
    .execute(&tamper)
    .await
    .expect("corrupt only the final ordered payload");
    assert_eq!(changed.rows_affected(), 1);
    tamper.close().await;

    let reopened = DurableCompactionStoreV1::open(&url, owner).await;
    assert!(matches!(
        reopened,
        Err(DurableCompactionError::Corrupt(message))
            if message == "payload row fails digest/length verification"
    ));
}

#[tokio::test]
async fn payload_verifier_rejects_duplicate_keys_without_a_primary_key() {
    let pool = codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(
        "sqlite::memory:",
        sqlx::sqlite::SqlitePoolOptions::new().max_connections(1),
    )
    .expect("configure in-memory damaged-schema fixture");
    drop(
        pool.acquire()
            .await
            .expect("single-connection damaged-schema fixture"),
    );
    sqlx::query(
        "CREATE TABLE compaction_payloads (
            owner_id TEXT NOT NULL,
            payload_digest TEXT NOT NULL,
            payload_bytes BLOB NOT NULL,
            payload_bytes_digest TEXT NOT NULL,
            encoded_bytes INTEGER NOT NULL
        )",
    )
    .execute(&pool)
    .await
    .expect("table deliberately has no primary-key constraint");
    let owner = "duplicate-key-owner";
    let payload = b"individually valid duplicate payload".as_slice();
    let digest = Digest32::of_bytes(payload).to_string();
    for _ in 0..2 {
        sqlx::query(
            "INSERT INTO compaction_payloads
             (owner_id, payload_digest, payload_bytes, payload_bytes_digest, encoded_bytes)
             VALUES (?, ?, ?, ?, ?)",
        )
        .bind(owner)
        .bind(&digest)
        .bind(payload)
        .bind(&digest)
        .bind(i64::try_from(payload.len()).expect("fixture length"))
        .execute(&pool)
        .await
        .expect("persist a duplicate of the same valid row");
    }
    let result = verify_payload_rows(&pool, owner).await;
    pool.close().await;
    assert!(matches!(
        result,
        Err(DurableCompactionError::Corrupt(message))
            if message == "payload rows contain duplicate digests"
    ));
}
