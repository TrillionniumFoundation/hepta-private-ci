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

async fn insert_history_payload(
    store: &DurableCompactionStoreV1,
    owner_id: &str,
    payload: &[u8],
    bytes_digest: Digest32,
) -> Result<(), DurableCompactionError> {
    sqlx::query(
        "INSERT INTO compaction_payloads
         (owner_id, payload_digest, payload_bytes, payload_bytes_digest,
          encoded_bytes, token_count, generator_key_id, generator_trust_epoch,
          tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, 1, 'generator', 1, 'tokenizer', 1, 1)",
    )
    .bind(owner_id)
    .bind(Digest32::of_bytes(payload).to_string())
    .bind(payload)
    .bind(bytes_digest.to_string())
    .bind(i64::try_from(payload.len()).expect("fixture length"))
    .execute(&store.pool)
    .await?;
    Ok(())
}

#[tokio::test]
async fn history_keyset_keeps_digest_order_and_checks_the_last_payload() {
    let temp = TempDir::new().expect("tempdir");
    let store = DurableCompactionStoreV1::open(&database_url(&temp), "agent-owner")
        .await
        .expect("open store");
    let mut payloads: Vec<&[u8]> = vec![b"alpha", b"beta", b"gamma", b"delta"];
    payloads.sort_by_key(|payload| Digest32::of_bytes(payload).to_string());
    let (tail, valid) = payloads.split_last().expect("nonempty fixtures");
    let mut expected = Vec::new();
    for payload in valid {
        let digest = Digest32::of_bytes(payload);
        insert_history_payload(&store, store.owner_id(), payload, digest)
            .await
            .expect("insert valid historical row");
        expected.push(digest.to_string());
    }
    let mut snapshot = store.pool.begin().await.expect("begin snapshot");
    let mut after_digest: Option<String> = None;
    let mut seen = Vec::new();
    while let Some(row) = next_payload_row(
        &mut snapshot,
        store.owner_id(),
        after_digest.as_deref(),
        MAX_DURABLE_COMPACTION_ARTIFACT_BYTES,
    )
    .await
    .expect("bounded next row")
    {
        let digest: String = row.try_get("payload_digest").expect("digest");
        seen.push(digest.clone());
        after_digest = Some(digest);
    }
    assert_eq!(seen, expected);
    verify_payload_snapshot(&mut snapshot, store.owner_id())
        .await
        .expect("all valid historical rows");
    snapshot.commit().await.expect("finish snapshot");

    insert_history_payload(&store, store.owner_id(), tail, digest("wrong-bytes"))
        .await
        .expect("insert corrupt final row");
    assert!(matches!(
        verify_payload_rows(&store.pool, store.owner_id()).await,
        Err(DurableCompactionError::Corrupt(_))
    ));
}

#[tokio::test]
async fn payload_history_snapshot_excludes_append_until_next_verification() {
    let temp = TempDir::new().expect("tempdir");
    let url = database_url(&temp);
    let store = DurableCompactionStoreV1::open(&url, "agent-owner")
        .await
        .expect("open reader");
    let writer = DurableCompactionStoreV1::open(&url, "agent-owner")
        .await
        .expect("open independent writer");
    insert_history_payload(&store, store.owner_id(), b"old", digest("old"))
        .await
        .expect("old row");
    let mut snapshot = store.pool.begin().await.expect("begin snapshot");
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM compaction_payloads WHERE owner_id = ?")
            .bind(store.owner_id())
            .fetch_one(&mut *snapshot)
            .await
            .expect("establish read snapshot");
    assert_eq!(count, 1);
    insert_history_payload(&writer, writer.owner_id(), b"new", digest("wrong-new"))
        .await
        .expect("append through other WAL connection");
    verify_payload_snapshot(&mut snapshot, store.owner_id())
        .await
        .expect("old snapshot remains valid");
    snapshot.commit().await.expect("finish old snapshot");
    assert!(matches!(
        verify_payload_rows(&store.pool, store.owner_id()).await,
        Err(DurableCompactionError::Corrupt(_))
    ));
}

#[tokio::test]
async fn payload_sql_projection_rejects_body_above_its_bound_before_decode() {
    let temp = TempDir::new().expect("tempdir");
    let store = DurableCompactionStoreV1::open(&database_url(&temp), "agent-owner")
        .await
        .expect("open store");
    insert_history_payload(&store, "at-bound", b"abc", digest("abc"))
        .await
        .expect("at-bound row");
    insert_history_payload(&store, "over-bound", b"abcd", digest("abcd"))
        .await
        .expect("over-bound row");
    let mut snapshot = store.pool.begin().await.expect("begin snapshot");
    let at_bound = next_payload_row(
        &mut snapshot,
        "at-bound",
        /*after_digest*/ None,
        /*maximum_payload_bytes*/ 3,
    )
    .await
    .expect("read bounded row")
    .expect("row exists");
    assert_eq!(
        at_bound
            .try_get::<Option<Vec<u8>>, _>("bounded_payload_bytes")
            .expect("decode bounded bytes"),
        Some(b"abc".to_vec())
    );
    let over_bound = next_payload_row(
        &mut snapshot,
        "over-bound",
        /*after_digest*/ None,
        /*maximum_payload_bytes*/ 3,
    )
    .await
    .expect("read only metadata")
    .expect("oversize row is not skipped");
    assert_eq!(
        over_bound
            .try_get::<Option<Vec<u8>>, _>("bounded_payload_bytes")
            .expect("decode absent body"),
        None
    );
    assert_eq!(
        over_bound
            .try_get::<i64, _>("encoded_bytes")
            .expect("length"),
        4
    );
    snapshot.commit().await.expect("finish snapshot");
}
