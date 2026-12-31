//! Pure digest equivalence plus real current-schema corruption and repair.

use std::cell::Cell;

use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::super::*;
use super::MAX_RETAINED_INPUT_BYTES;
use super::MAX_RETAINED_PARTS;
use super::Memo;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

#[test]
fn exact_schema_inputs_keep_original_digest_and_bound_only_reuse() {
    let original = vec![
        (
            "second".to_string(),
            "trigger".to_string(),
            "CREATE TRIGGER second ...".to_string(),
        ),
        (
            "first".to_string(),
            "table".to_string(),
            "CREATE TABLE first ...".to_string(),
        ),
    ];
    let mut cases = Vec::new();
    for field in 0..3 {
        let mut changed = original.clone();
        match field {
            0 => changed[0].0.push_str(":changed"),
            1 => changed[0].1.push_str(":changed"),
            2 => changed[0].2.push_str(":changed"),
            _ => unreachable!(),
        }
        cases.push(changed);
    }
    let mut reordered = original.clone();
    reordered.reverse();
    cases.push(reordered);
    for changed in cases {
        let calls = Cell::new(/*value*/ 0_usize);
        let mut memo = Memo::default();
        let expected = original_digest(original.clone());
        assert_eq!(
            memo.digest_with(original.clone(), |parts| {
                calls.set(calls.get() + 1);
                original_digest(parts)
            }),
            expected,
        );
        assert_eq!(
            memo.digest_with(original.clone(), |_| panic!("full exact input is reusable")),
            expected,
        );
        assert_eq!(
            memo.digest_with(changed.clone(), |parts| {
                calls.set(calls.get() + 1);
                original_digest(parts)
            }),
            original_digest(changed),
        );
        assert_eq!(calls.get(), 2);
        assert_eq!(
            memo.digest_with(original.clone(), original_digest),
            expected
        );
    }

    let large = vec![(
        "x".to_string(),
        "table".to_string(),
        "x".repeat(MAX_RETAINED_INPUT_BYTES + 1),
    )];
    let many = vec![(String::new(), String::new(), String::new()); MAX_RETAINED_PARTS + 1];
    for input in [large, many] {
        let mut memo = Memo::default();
        assert_eq!(
            memo.digest_with(input.clone(), original_digest),
            original_digest(input),
        );
        assert!(memo.calculation.is_none());
    }
}

async fn current_schema_parts(pool: &SqlitePool) -> Vec<(String, String, String)> {
    let rows = read_required_schema_objects(pool)
        .await
        .expect("current complete rows");
    REQUIRED_SCHEMA_OBJECTS
        .iter()
        .zip(rows)
        .map(|((name, _), row)| {
            assert!(
                row.try_get::<Option<i64>, _>("schema_rowid")
                    .expect("row id")
                    .is_some()
            );
            (
                (*name).to_string(),
                row.try_get::<String, _>("type")
                    .expect("original typed class"),
                row.try_get::<Option<String>, _>("sql")
                    .expect("original typed SQL")
                    .expect("definition"),
            )
        })
        .collect()
}

#[tokio::test]
async fn schema_digest_reuse_rechecks_current_definition_and_error_priority() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 238);
    let foreign_owner = agent_id(/*suffix*/ 237);
    let agent_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&agent_layout).await.expect("store");
    let original_parts = current_schema_parts(&store.pool).await;
    assert_eq!(
        original_digest(original_parts.clone()).as_str(),
        REQUIRED_SCHEMA_ORACLE_SHA256
    );
    verify_store(&store.pool, &owner).await.expect("warm");
    verify_store(&store.pool, &owner)
        .await
        .expect("exact-input reuse");

    // Keep controlled DDL on one connection: CREATE checks that connection's
    // trigger-name cache before the statement executes.
    let mut mutation_connection = store
        .pool
        .acquire()
        .await
        .expect("schema fixture connection");

    let original_trigger: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
         WHERE type = 'trigger' AND name = 'cognitive_meta_no_update'",
    )
    .fetch_one(&mut *mutation_connection)
    .await
    .expect("original trigger");
    sqlx::query("DROP TRIGGER cognitive_meta_no_update")
        .execute(&mut *mutation_connection)
        .await
        .expect("controlled mutation");
    sqlx::query("UPDATE cognitive_meta SET owner_agent_id = ? WHERE singleton = 1")
        .bind(foreign_owner.as_str())
        .execute(&mut *mutation_connection)
        .await
        .expect("second, later fault");
    sqlx::query(
        "CREATE TRIGGER cognitive_meta_no_update
         BEFORE UPDATE ON cognitive_meta BEGIN
             SELECT RAISE(ABORT, 'a different complete trigger definition');
         END",
    )
    .execute(&mut *mutation_connection)
    .await
    .expect("same name and class, changed exact SQL");

    let changed_parts = current_schema_parts(&store.pool).await;
    assert_ne!(changed_parts, original_parts);
    let original_changed_digest = original_digest(changed_parts);
    let expected = CognitiveStoreError::Corrupt(format!(
        "required cognitive schema definition oracle mismatch: {}",
        original_changed_digest.as_str(),
    ))
    .to_string();
    assert_eq!(
        verify_store(&store.pool, &owner)
            .await
            .expect_err("schema precedes owner")
            .to_string(),
        expected,
    );

    sqlx::query("DROP TRIGGER cognitive_meta_no_update")
        .execute(&mut *mutation_connection)
        .await
        .expect("remove changed definition");
    sqlx::query(sqlx::AssertSqlSafe(original_trigger.clone()))
        .execute(&mut *mutation_connection)
        .await
        .expect("restore exact original definition");
    assert_eq!(current_schema_parts(&store.pool).await, original_parts);
    let expected_owner = CognitiveStoreError::AccessDenied(format!(
        "cognitive database belongs to agent {foreign_owner}, not {owner}",
    ))
    .to_string();
    assert_eq!(
        verify_store(&store.pool, &owner)
            .await
            .expect_err("current owner still checked")
            .to_string(),
        expected_owner,
    );

    sqlx::query("DROP TRIGGER cognitive_meta_no_update")
        .execute(&mut *mutation_connection)
        .await
        .expect("controlled owner repair");
    sqlx::query("UPDATE cognitive_meta SET owner_agent_id = ? WHERE singleton = 1")
        .bind(owner.as_str())
        .execute(&mut *mutation_connection)
        .await
        .expect("original owner restored");
    sqlx::query(sqlx::AssertSqlSafe(original_trigger.clone()))
        .execute(&mut *mutation_connection)
        .await
        .expect("exact trigger restored");
    verify_store(&store.pool, &owner)
        .await
        .expect("both current faults repaired");
    drop(mutation_connection);
    store.pool.close().await;
    drop(store);
    let reopened = CognitiveStore::open(&agent_layout)
        .await
        .expect("full normal reopen");
    assert_eq!(current_schema_parts(&reopened.pool).await, original_parts);
    reopened.close().await;
}

// The independent original hash body is appended from the fixed parent block.

fn original_digest(mut schema_oracle_parts: Vec<(String, String, String)>) -> Sha256Digest {
    schema_oracle_parts.sort_by(|left, right| left.0.cmp(&right.0));
    let mut schema_hasher = Sha256::new();
    frame_part(
        &mut schema_hasher,
        b"hepta:cognitive:required-schema-oracle:v1",
    );
    frame_part(
        &mut schema_hasher,
        &u64::try_from(schema_oracle_parts.len())
            .unwrap_or(u64::MAX)
            .to_be_bytes(),
    );
    for (name, object_type, sql) in &schema_oracle_parts {
        frame_part(&mut schema_hasher, name.as_bytes());
        frame_part(&mut schema_hasher, object_type.as_bytes());
        frame_part(&mut schema_hasher, sql.as_bytes());
    }
    Sha256Digest::from_sha256_output(schema_hasher.finalize())
}
