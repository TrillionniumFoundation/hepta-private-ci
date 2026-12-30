use super::*;
use tempfile::TempDir;

async fn fenced_store(
    owner_id: &str,
    root: Digest32,
    token: Digest32,
    manifest: Digest32,
) -> (TempDir, DurableCompactionStoreV1) {
    let temp = TempDir::new().expect("temp dir");
    let database_url = format!("sqlite://{}", temp.path().join("fence.db").display());
    let seed = DurableCompactionStoreV1::open(&database_url, owner_id)
        .await
        .expect("seed store");
    sqlx::raw_sql(
        "CREATE TABLE compaction_owner_fence_v2 (
            owner_id TEXT PRIMARY KEY NOT NULL,
            root_key_digest TEXT NOT NULL,
            lease_token_digest TEXT NOT NULL,
            lease_epoch INTEGER NOT NULL,
            lease_expires_at_unix_seconds INTEGER NOT NULL,
            updated_at_unix_seconds INTEGER NOT NULL
         ) WITHOUT ROWID;
         CREATE TABLE compaction_manifest_log_v2 (
            owner_id TEXT NOT NULL,
            manifest_digest TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            predecessor_manifest_digest TEXT,
            root_key_digest TEXT NOT NULL,
            manifest_bytes BLOB NOT NULL,
            activated_at_unix_seconds INTEGER NOT NULL,
            PRIMARY KEY (owner_id, manifest_digest)
         ) WITHOUT ROWID;
         CREATE TABLE active_compaction_manifest_v2 (
            owner_id TEXT PRIMARY KEY NOT NULL,
            manifest_digest TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            updated_at_unix_seconds INTEGER NOT NULL
         ) WITHOUT ROWID;",
    )
    .execute(&seed.pool)
    .await
    .expect("metadata schema");
    sqlx::query(
        "INSERT INTO compaction_owner_fence_v2
         VALUES (?, ?, ?, 1, 1000, 1)",
    )
    .bind(owner_id)
    .bind(root.to_string())
    .bind(token.to_string())
    .execute(&seed.pool)
    .await
    .expect("owner fence");
    sqlx::query(
        "INSERT INTO compaction_manifest_log_v2
         VALUES (?, ?, 1, NULL, ?, X'01', 1)",
    )
    .bind(owner_id)
    .bind(manifest.to_string())
    .bind(root.to_string())
    .execute(&seed.pool)
    .await
    .expect("manifest");
    sqlx::query(
        "INSERT INTO active_compaction_manifest_v2
         VALUES (?, ?, 1, 1)",
    )
    .bind(owner_id)
    .bind(manifest.to_string())
    .execute(&seed.pool)
    .await
    .expect("active manifest");
    seed.pool.close().await;
    let store = DurableCompactionStoreV1::open(&database_url, owner_id)
        .await
        .expect("fenced store");
    (temp, store)
}

#[tokio::test]
async fn replaced_owner_is_rejected_inside_artifact_transaction() {
    let owner = StableId::new("compact-owner").expect("owner");
    let root = Digest32::of_bytes(b"root");
    let token = Digest32::of_bytes(b"lease-one");
    let manifest = Digest32::of_bytes(b"manifest-one");
    let (_temp, store) = fenced_store(owner.as_str(), root, token, manifest).await;

    sqlx::query(
        "UPDATE compaction_owner_fence_v2
         SET lease_token_digest = ?, lease_epoch = 2,
             lease_expires_at_unix_seconds = 2000
         WHERE owner_id = ?",
    )
    .bind(Digest32::of_bytes(b"lease-two").to_string())
    .bind(owner.as_str())
    .execute(&store.pool)
    .await
    .expect("replace lease");

    let mut connection = store.pool.acquire().await.expect("connection");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *connection)
        .await
        .expect("begin");
    let error = verify_publication_fence(
        &mut connection,
        owner.as_str(),
        &PublicationFenceV2 {
            root_key_digest: root,
            manifest_digest: manifest,
            lease_token_digest: token,
            lease_epoch: 1,
            now_unix_seconds: 1,
        },
    )
    .await
    .expect_err("stale owner must fail");
    assert!(matches!(error, DurableCompactionError::Conflict(_)));
    sqlx::query("ROLLBACK")
        .execute(&mut *connection)
        .await
        .expect("rollback");
}

#[tokio::test]
async fn stale_manifest_is_rejected_inside_artifact_transaction() {
    let owner = StableId::new("compact-owner").expect("owner");
    let root = Digest32::of_bytes(b"root");
    let token = Digest32::of_bytes(b"lease-one");
    let manifest = Digest32::of_bytes(b"manifest-one");
    let (_temp, store) = fenced_store(owner.as_str(), root, token, manifest).await;
    let mut connection = store.pool.acquire().await.expect("connection");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *connection)
        .await
        .expect("begin");
    let error = verify_publication_fence(
        &mut connection,
        owner.as_str(),
        &PublicationFenceV2 {
            root_key_digest: root,
            manifest_digest: Digest32::of_bytes(b"stale-manifest"),
            lease_token_digest: token,
            lease_epoch: 1,
            now_unix_seconds: 1,
        },
    )
    .await
    .expect_err("stale manifest must fail");
    assert!(matches!(error, DurableCompactionError::Conflict(_)));
    sqlx::query("ROLLBACK")
        .execute(&mut *connection)
        .await
        .expect("rollback");
}

#[tokio::test]
async fn null_predecessor_cannot_bypass_monotonic_trigger() {
    assert!(
        include_str!("compaction_schema.sql")
            .contains("NEW.predecessor_checkpoint_digest IS NOT OLD.checkpoint_digest")
    );
    let pool = codex_state::SqliteConfig::open_in_memory_pool_for_testing()
        .await
        .expect("memory database");
    let mut connection = pool.acquire().await.expect("memory database connection");
    sqlx::raw_sql(include_str!("compaction_schema.sql"))
        .execute(&mut *connection)
        .await
        .expect("current production schema");
    assert_eq!(
        sqlx::query_scalar::<_, i64>("PRAGMA foreign_keys")
            .fetch_one(&mut *connection)
            .await
            .expect("foreign-key setting"),
        1
    );
    // Both checkpoint generations have their complete foreign-key dependencies.
    // The rejected UPDATE must fail at the actual production trigger, not at a
    // missing parent row or a malformed digest in this fixture.
    sqlx::raw_sql(
        "INSERT INTO compaction_payloads (
            owner_id, payload_digest, payload_bytes, payload_bytes_digest,
            encoded_bytes, token_count, generator_key_id, generator_trust_epoch,
            tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds
         ) VALUES (
            'owner', printf('%064x', 100), X'01', printf('%064x', 101),
            1, 1, 'generator', 1, 'tokenizer', 1, 1
         );
         WITH versions(generation) AS (VALUES (1), (2))
         INSERT INTO compaction_candidates (
            owner_id, idempotency_key, scope_id, purpose_id, generation,
            predecessor_checkpoint_digest, source_snapshot_digest,
            source_memory_snapshot_digest, source_retention_fence_digest,
            retain_source_until_unix_seconds, policy_digest, candidate_digest,
            candidate_image, candidate_image_digest, payload_digest,
            selector_key_id, selector_trust_epoch, generator_key_id,
            generator_trust_epoch, tokenizer_key_id, tokenizer_trust_epoch,
            accepted_at_unix_seconds
         ) SELECT
            'owner', 'candidate-' || generation, 'scope', 'purpose', generation,
            CASE WHEN generation = 1 THEN NULL ELSE printf('%064x', 501) END,
            printf('%064x', 701), printf('%064x', 702), printf('%064x', 703),
            1000, printf('%064x', 704), printf('%064x', 200 + generation),
            X'01', printf('%064x', 800 + generation), printf('%064x', 100),
            'selector', 1, 'generator', 1, 'tokenizer', 1, 1
         FROM versions;
         WITH versions(generation) AS (VALUES (1), (2))
         INSERT INTO compaction_evaluations (
            owner_id, evaluation_digest, candidate_digest, evaluator_key_id,
            evaluator_trust_epoch, evaluation_image, evaluation_image_digest,
            accepted_at_unix_seconds
         ) SELECT
            'owner', printf('%064x', 300 + generation),
            printf('%064x', 200 + generation), 'evaluator', 1, X'01',
            printf('%064x', 900 + generation), 1
         FROM versions;
         WITH versions(generation) AS (VALUES (1), (2))
         INSERT INTO compaction_proofs (
            owner_id, proof_digest, candidate_digest, checkpoint_digest,
            evaluation_digest, proof_image, proof_image_digest, proof_witness,
            accepted_at_unix_seconds
         ) SELECT
            'owner', printf('%064x', 400 + generation),
            printf('%064x', 200 + generation), printf('%064x', 500 + generation),
            printf('%064x', 300 + generation), X'01',
            printf('%064x', 1000 + generation), zeroblob(96), 1
         FROM versions;
         WITH versions(generation) AS (VALUES (1), (2))
         INSERT INTO compaction_checkpoints (
            owner_id, scope_id, purpose_id, generation, checkpoint_digest,
            predecessor_checkpoint_digest, source_snapshot_digest,
            source_memory_snapshot_digest, candidate_digest, payload_digest,
            proof_digest, checkpoint_image, checkpoint_image_digest,
            publication_digest, published_at_unix_seconds
         ) SELECT
            'owner', 'scope', 'purpose', generation,
            printf('%064x', 500 + generation),
            CASE WHEN generation = 1 THEN NULL ELSE printf('%064x', 501) END,
            printf('%064x', 701), printf('%064x', 702),
            printf('%064x', 200 + generation), printf('%064x', 100),
            printf('%064x', 400 + generation), X'01',
            printf('%064x', 1100 + generation), printf('%064x', 600 + generation), 1
         FROM versions;
         INSERT INTO active_compaction_checkpoint (
            owner_id, scope_id, purpose_id, generation, checkpoint_digest,
            predecessor_checkpoint_digest, publication_digest, updated_at_unix_seconds
         ) VALUES (
            'owner', 'scope', 'purpose', 1, printf('%064x', 501),
            NULL, printf('%064x', 601), 1
         );",
    )
    .execute(&mut *connection)
    .await
    .expect("complete checkpoint lineage fixture");
    let result = sqlx::query(
        "UPDATE active_compaction_checkpoint
         SET generation = 2, checkpoint_digest = printf('%064x', 502),
             predecessor_checkpoint_digest = NULL,
             publication_digest = printf('%064x', 602),
             updated_at_unix_seconds = 2
         WHERE owner_id = 'owner'",
    )
    .execute(&mut *connection)
    .await;
    assert!(result.is_err());
    let error = result.expect_err("NULL predecessor must fail");
    assert_eq!(
        error.as_database_error().expect("SQLite error").message(),
        "active compaction checkpoint CAS is not monotonic"
    );
    let successor = sqlx::query(
        "UPDATE active_compaction_checkpoint
         SET generation = 2, checkpoint_digest = printf('%064x', 502),
             predecessor_checkpoint_digest = printf('%064x', 501),
             publication_digest = printf('%064x', 602),
             updated_at_unix_seconds = 2
         WHERE owner_id = 'owner'",
    )
    .execute(&mut *connection)
    .await
    .expect("same valid successor with the correct predecessor");
    assert_eq!(successor.rows_affected(), 1);
    drop(connection);
    pool.close().await;
}
