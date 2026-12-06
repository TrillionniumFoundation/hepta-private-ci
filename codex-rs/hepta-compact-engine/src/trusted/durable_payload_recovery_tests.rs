//! Retained-history recovery exercises the real durable open path.
use super::*;

async fn seed_payload_history(
    url: &str,
    owner: &str,
    rows: u64,
    payload_bytes: usize,
) -> String {
    let store = DurableCompactionStoreV1::open(url, owner)
        .await
        .expect("seed store");
    let mut transaction = store.pool.begin().await.expect("seed transaction");
    let mut payload = vec![0x5a; payload_bytes];
    let mut last_digest = String::new();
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
        last_digest = last_digest.max(digest);
    }
    transaction.commit().await.expect("seed commit");
    store.pool.close().await;
    last_digest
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
async fn last_payload_corruption_is_rejected_on_cold_reopen() {
    const HISTORY_ROWS: u64 = 7;
    const PAYLOAD_BYTES: usize = 256;
    let temp = TempDir::new().expect("tempdir");
    let url = database_url(&temp);
    let owner = "payload-corruption-owner";
    let last_digest = seed_payload_history(&url, owner, HISTORY_ROWS, PAYLOAD_BYTES).await;
    let pool = codex_state::SqliteConfig::open_compaction_pool(&url)
        .await
        .expect("fixture database");

    // Simulate persisted corruption outside the immutable publication interface.
    // All earlier primary-key rows remain valid, so recovery must reach the last row.
    sqlx::query("DROP TRIGGER compaction_payloads_no_update")
        .execute(&pool)
        .await
        .expect("fixture corruption access");
    sqlx::query(
        "UPDATE compaction_payloads SET payload_bytes_digest = ?
         WHERE owner_id = ? AND payload_digest = ?",
    )
    .bind(Digest32::of_bytes(b"corrupted persisted content address").to_string())
    .bind(owner)
    .bind(last_digest)
    .execute(&pool)
    .await
    .expect("corrupt final payload digest");
    pool.close().await;

    let result = DurableCompactionStoreV1::open(&url, owner).await;
    assert!(matches!(
        result,
        Err(DurableCompactionError::Corrupt(message))
            if message == "payload row fails digest/length verification"
    ));
}

#[tokio::test]
async fn duplicate_payload_key_corruption_is_rejected_on_cold_reopen() {
    let temp = TempDir::new().expect("tempdir");
    let url = database_url(&temp);
    let owner = "payload-duplicate-owner";
    let pool = codex_state::SqliteConfig::open_compaction_pool(&url)
        .await
        .expect("fixture database");

    // A missing payload primary key alone is rejected by foreign_key_check.
    // Model a persisted schema that also lost both foreign keys to that key.
    // Keep all other tables, columns, checks, indexes, and triggers unchanged.
    let damaged_schema = include_str!("compaction_schema.sql")
        .replace(
            ",\n    PRIMARY KEY (owner_id, payload_digest)\n) WITHOUT ROWID;",
            "\n);",
        )
        .replace(
            ",\n    FOREIGN KEY (owner_id, payload_digest)\n        REFERENCES compaction_payloads(owner_id, payload_digest) ON DELETE RESTRICT",
            "",
        );
    // This fixture SQL contains only the embedded schema and fixed literal removals.
    sqlx::raw_sql(sqlx::AssertSqlSafe(damaged_schema))
        .execute(&pool)
        .await
        .expect("persist damaged key and foreign-key schema");
    pool.close().await;

    let duplicate_digest = seed_payload_history(&url, owner, 1, 256).await;
    let pool = codex_state::SqliteConfig::open_compaction_pool(&url)
        .await
        .expect("fixture database");
    sqlx::query(
        "INSERT INTO compaction_payloads
         (owner_id, payload_digest, payload_bytes, payload_bytes_digest,
          encoded_bytes, token_count, generator_key_id, generator_trust_epoch,
          tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds)
         SELECT owner_id, payload_digest, payload_bytes, ?, encoded_bytes,
                token_count, generator_key_id, generator_trust_epoch,
                tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds
         FROM compaction_payloads WHERE owner_id = ? AND payload_digest = ?",
    )
    .bind(Digest32::of_bytes(b"corrupted duplicate content address").to_string())
    .bind(owner)
    .bind(duplicate_digest)
    .execute(&pool)
    .await
    .expect("persist corrupt duplicate after valid payload");
    pool.close().await;

    let result = DurableCompactionStoreV1::open(&url, owner).await;
    assert!(matches!(
        result,
        Err(DurableCompactionError::Corrupt(message))
            if message == "payload row fails digest/length verification"
                || message == "payload rows contain duplicate digests"
    ));
}
