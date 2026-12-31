use super::FetchFailure;
use super::FetchTrace;
use crate::cognitive_store::CognitiveStoreError;
use crate::local_lease_outbox::LocalLeaseOutboxError;
use crate::local_sqlite_error_bridge::ColumnFailure;
use crate::local_sqlite_error_capture::UnlockNotify;
use crate::local_sqlite_fixed_rows::Column;
use crate::local_sqlite_fixed_rows::{self as columns};
use codex_utils_hia_native::sqlite_error_capture::Artifact;
use codex_utils_hia_native::sqlite_error_capture::Artifacts;
use codex_utils_hia_native::sqlite_error_capture::Call;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::Library;
use codex_utils_hia_native::sqlite_error_capture::Session;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;
use serde_json::json;
use sha2::Digest;
use sqlx::Connection;
use sqlx::Row as _;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteConnection;
use sqlx::sqlite::SqliteError;
use std::path::Path;
use std::path::PathBuf;

const SQL1: &str = "SELECT lease_sequence, owner_agent_id, generation, fencing_token,\n                state, authority_epoch, owner_epoch,\n                lease_expires_at_unix_seconds, previous_sha256, lease_sha256\n         FROM cognitive_local_leases\n         WHERE lease_id = ?\n         ORDER BY lease_sequence\n         LIMIT ?";
const SQL4: &str = "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n                generation, fencing_token, event_kind, payload_json,\n                payload_sha256, previous_sha256, event_sha256\n         FROM cognitive_local_events\n         WHERE lease_id = ? AND occurrence_key = ?\n         ORDER BY event_sequence";
const SQL8: &str = "SELECT MAX(event_sequence) FROM cognitive_local_events WHERE lease_id = ?";
const SQL9: &str = "SELECT event_sha256 FROM cognitive_local_events\n         WHERE lease_id = ? ORDER BY event_sequence DESC LIMIT 1";
const EVENTS: &str = "CREATE TABLE cognitive_local_events (lease_id, event_sequence, event_id, occurrence_key, owner_agent_id, generation, fencing_token, event_kind, payload_json, payload_sha256, previous_sha256, event_sha256)";

#[derive(Deserialize)]
struct InputArtifact {
    path: PathBuf,
    bytes: u64,
    sha256: String,
}
#[derive(Deserialize)]
struct Input {
    schema: String,
    frozen_c_sha256: String,
    bridge: InputArtifact,
    sqlite: InputArtifact,
    policy: InputArtifact,
}
fn digest(text: &str) -> [u8; 32] {
    assert_eq!(text.len(), 64);
    let mut bytes = [0; 32];
    for (i, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&text[2 * i..2 * i + 2], /*radix*/ 16).expect("SHA-256 hex");
    }
    bytes
}
fn library() -> Library {
    let path =
        std::env::var_os("HIA_SQLITE_ERROR_CAPTURE_INPUTS").expect("explicit artifact input");
    let expected =
        std::env::var("HIA_SQLITE_ERROR_CAPTURE_INPUTS_SHA256").expect("artifact input SHA");
    let bytes = std::fs::read(path).expect("actual packaging receipt");
    let actual: [u8; 32] = sha2::Sha256::digest(&bytes).into();
    assert_eq!(actual, digest(&expected));
    let input: Input = serde_json::from_slice(&bytes).expect("artifact input schema");
    assert_eq!(input.schema, "hepta.sqlite-durable-session-artifacts.v6");
    assert_eq!(
        input.frozen_c_sha256,
        "4bf85cf9ce4a769b6d0332db18353a05f60d86509e5fe95da3dd74324932437b"
    );
    let artifact = |a: InputArtifact| Artifact {
        path: a.path,
        bytes: a.bytes,
        sha256: digest(&a.sha256),
    };
    let library = Library::load(&Artifacts {
        bridge: artifact(input.bridge),
        sqlite: artifact(input.sqlite),
        policy: artifact(input.policy),
    })
    .expect("actual isolated C/provider/HIA image");
    assert_ne!(library.observation().namespace_id, 0);
    assert_eq!(library.observation().import_owners.len(), 25);
    println!(
        "HIA_SQLITE_SCALAR_LINK={}",
        json!({
            "namespace_id": library.observation().namespace_id,
            "imports": library.observation().import_owners,
        })
    );
    library
}
async fn connect(path: &Path) -> SqliteConnection {
    SqliteConnection::connect_with(
        &SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(/*create*/ false),
    )
    .await
    .expect("fresh reference connection")
}
fn call(session: &mut Session, action: Call, ack: u64) -> Effect {
    let expected = session.expected(&session.snapshot().expect("resource snapshot"));
    let effect = session.call(action, &expected).expect("actual C effect");
    let result = effect.result.as_ref().expect("actual result");
    assert_eq!(
        (
            effect.returned,
            result.bridge_status,
            result.semantic_code,
            result.request_event,
            result.acknowledgement_event,
            result.physical_slots_known
        ),
        (0, 0, 0, action as u64, ack, 1),
    );
    effect
}
fn start(library: &Library, path: &Path) -> Session {
    let mut session = library
        .create_reconcile(/*owner*/ 41, /*database*/ 73, path)
        .expect("fresh session");
    call(&mut session, Call::Open, /*ack*/ 2);
    call(&mut session, Call::Begin, /*ack*/ 5);
    session
}
fn close(session: &mut Session) {
    call(session, Call::Rollback, /*ack*/ 22);
    call(session, Call::Close, /*ack*/ 24);
    session.destroy().expect("closed resource");
}
fn cleanup(trace: &FetchTrace) {
    let effect = trace
        .cleanup
        .as_ref()
        .expect("explicit cleanup attempt")
        .as_ref()
        .expect("cleanup transport");
    let result = effect.result.as_ref().expect("cleanup result");
    assert_eq!(
        (
            effect.returned,
            result.bridge_status,
            result.semantic_code,
            result.request_event,
            result.acknowledgement_event,
            result.physical_slots_known,
            result.statement_slot_live
        ),
        (0, 0, 0, 14, 15, 1, 0),
    );
    // A finalize rc may repeat the primary STEP error. It remains separate.
    assert!(effect.errors.is_ok());
}
fn observe(error: sqlx::Error) -> Value {
    let variant = match &error {
        sqlx::Error::Database(_) => json!({"variant": "Database"}),
        sqlx::Error::ColumnDecode { index, source } => json!({
            "variant": "ColumnDecode", "index": index,
            "utf8": source.downcast_ref::<std::str::Utf8Error>().map(|e| (e.valid_up_to(), e.error_len())),
        }),
        sqlx::Error::ColumnNotFound(name) => json!({"variant": "ColumnNotFound", "name": name}),
        sqlx::Error::ColumnIndexOutOfBounds { index, len } => {
            json!({"variant": "ColumnIndexOutOfBounds", "index": index, "len": len})
        }
        sqlx::Error::RowNotFound => json!({"variant": "RowNotFound"}),
        other => panic!("unexpected original error: {other:?}"),
    };
    let database = error.as_database_error().map(|e| {
        json!({
            "code": e.code(), "kind": format!("{:?}", e.kind()), "message": e.message(),
            "original_type": e.try_downcast_ref::<SqliteError>().is_some(),
        })
    });
    let mut sources = Vec::new();
    let mut source = std::error::Error::source(&error);
    while let Some(current) = source {
        sources.push(current.to_string());
        source = current.source();
    }
    let display = error.to_string();
    let store: LocalLeaseOutboxError = crate::cognitive_store::unavailable(error).into();
    let LocalLeaseOutboxError::Store(CognitiveStoreError::Unavailable(detail)) = &store else {
        panic!("original Store wrapping");
    };
    json!({"error": variant, "database": database, "display": display, "sources": sources,
        "store_detail": detail, "store_display": store.to_string()})
}
fn original<T: Serialize>(value: Result<T, sqlx::Error>) -> Value {
    match value {
        Ok(value) => json!({"ok": value}),
        Err(error) => json!({"error": observe(error)}),
    }
}
fn actual<T: Serialize>(value: Result<T, FetchFailure>) -> Value {
    match value {
        Ok(value) => json!({"ok": value}),
        Err(FetchFailure::Sqlx(error)) => json!({"error": observe(error)}),
        Err(other) => panic!("not an original SQLx error: {other:?}"),
    }
}
fn column<T: Serialize>(value: Result<T, ColumnFailure>) -> Value {
    match value {
        Ok(value) => json!({"ok": value}),
        Err(ColumnFailure::Sqlx(error)) => json!({"error": observe(error)}),
        Err(other) => panic!("not an original SQLx column error: {other:?}"),
    }
}

#[tokio::test]
async fn actual_scalar_cardinality_and_values_match_original_sqlx() {
    let library = library();
    // Static SQL retains expression evaluation in SQLite, including invalid UTF-8.
    let cases = [
        None,
        Some(
            "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', NULL, NULL)",
        ),
        Some(
            "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', -9223372036854775808, 'negative')",
        ),
        Some(
            "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', 9223372036854775807, 'maximum')",
        ),
        Some(
            "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', 0, 'a' || char(0) || 'b')",
        ),
        Some(
            "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', 'wrong integer', CAST(x'61FF' AS TEXT))",
        ),
        Some(
            "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', x'FF', 17)",
        ),
        Some(
            "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', 1.5, x'FF')",
        ),
    ];
    for insert in cases {
        let file = tempfile::NamedTempFile::new().expect("fresh scalar fixture");
        let path = file.path().canonicalize().expect("absolute fixture");
        let mut reference = connect(&path).await;
        sqlx::query(EVENTS)
            .execute(&mut reference)
            .await
            .expect("schema");
        if let Some(insert) = insert {
            sqlx::query(insert)
                .execute(&mut reference)
                .await
                .expect("fixed fixture values");
        }
        let expected_sequence = original(
            sqlx::query_scalar::<_, Option<i64>>(SQL8)
                .bind("lease")
                .fetch_one(&mut reference)
                .await,
        );
        let expected_head = original(
            sqlx::query_scalar::<_, String>(SQL9)
                .bind("lease")
                .fetch_optional(&mut reference)
                .await,
        );
        let missing = if insert.is_none() {
            Some(original(
                sqlx::query_scalar::<_, Option<i64>>(SQL9)
                    .bind("lease")
                    .fetch_one(&mut reference)
                    .await,
            ))
        } else {
            None
        };
        reference.close().await.expect("reference close");
        let mut session = start(&library, &path);
        let sequence =
            super::next_event_sequence_value(&mut session, "lease", UnlockNotify::Disabled);
        cleanup(&sequence.trace);
        let head = super::event_head_value(&mut session, "lease", UnlockNotify::Disabled);
        cleanup(&head.trace);
        close(&mut session);
        assert_eq!(sequence.trace.steps.len(), 1);
        assert_eq!(head.trace.steps.len(), 1);
        assert_eq!(
            sequence.trace.steps[0]
                .result
                .as_ref()
                .expect("result")
                .sqlite_rc,
            100
        );
        assert_eq!(
            head.trace.steps[0]
                .result
                .as_ref()
                .expect("result")
                .sqlite_rc,
            if insert.is_none() { 101 } else { 100 },
        );
        if let Some(missing) = missing {
            // This is an actual empty SQL9 result exercising the shared
            // required-row decoder, not a claim that normal SQL8 lacks a row.
            assert_eq!(column(columns::sequence_scalar(&head.trace.rows)), missing);
            assert_eq!(sequence.trace.rows.len(), 1);
        }
        assert_eq!(
            (actual(sequence.value), actual(head.value)),
            (expected_sequence, expected_head),
            "fixed scalar fixture {insert:?}",
        );
    }
    library.verify_artifacts().expect("unchanged native inputs");
}

#[tokio::test]
async fn actual_scalar_columns_match_original_numeric_named_and_missing_errors() {
    let library = library();
    for insert in [
        "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', NULL, NULL)",
        "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', 42, 'text')",
        "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', 'bad', CAST(x'FF' AS TEXT))",
        "INSERT INTO cognitive_local_events (lease_id, event_sequence, event_sha256) VALUES ('lease', x'FF', 2.5)",
    ] {
        let file = tempfile::NamedTempFile::new().expect("fresh row fixture");
        let path = file.path().canonicalize().expect("absolute fixture");
        let mut reference = connect(&path).await;
        sqlx::query(EVENTS)
            .execute(&mut reference)
            .await
            .expect("schema");
        sqlx::query(insert)
            .execute(&mut reference)
            .await
            .expect("fixed values");
        let originals = [
            sqlx::query(SQL8)
                .bind("lease")
                .fetch_one(&mut reference)
                .await
                .expect("actual SQL8 row"),
            sqlx::query(SQL9)
                .bind("lease")
                .fetch_one(&mut reference)
                .await
                .expect("actual SQL9 row"),
        ];
        reference.close().await.expect("reference close");
        let mut session = start(&library, &path);
        let sequence =
            super::next_event_sequence_value(&mut session, "lease", UnlockNotify::Disabled);
        cleanup(&sequence.trace);
        let head = super::event_head_value(&mut session, "lease", UnlockNotify::Disabled);
        cleanup(&head.trace);
        close(&mut session);
        let rows = [&sequence.trace.rows[0], &head.trace.rows[0]];
        for ((expected, row), name) in originals
            .iter()
            .zip(rows)
            .zip(["MAX(event_sequence)", "event_sha256"])
        {
            assert_eq!(
                expected
                    .columns()
                    .iter()
                    .map(sqlx::Column::name)
                    .collect::<Vec<_>>(),
                vec![name]
            );
            for index in [0, 1, usize::MAX] {
                assert_eq!(
                    vec![
                        column(columns::integer(row, Column::Ordinal(index))),
                        column(columns::optional_integer(row, Column::Ordinal(index))),
                        column(columns::string(row, Column::Ordinal(index))),
                    ],
                    vec![
                        original(expected.try_get::<i64, _>(index)),
                        original(expected.try_get::<Option<i64>, _>(index)),
                        original(expected.try_get::<String, _>(index)),
                    ],
                );
            }
            for name in [name, "missing_column", "EVENT_SHA256"] {
                assert_eq!(
                    vec![
                        column(columns::integer(row, Column::Name(name))),
                        column(columns::optional_integer(row, Column::Name(name))),
                        column(columns::string(row, Column::Name(name))),
                    ],
                    vec![
                        original(expected.try_get::<i64, _>(name)),
                        original(expected.try_get::<Option<i64>, _>(name)),
                        original(expected.try_get::<String, _>(name)),
                    ],
                );
            }
        }
    }
    library.verify_artifacts().expect("unchanged native inputs");
}

#[tokio::test]
async fn actual_complete_fetch_keeps_late_step_failure_before_typed_row_failure() {
    let library = library();
    for (statement, query, owner_index) in [(1, SQL1, 1), (4, SQL4, 3)] {
        let file = tempfile::NamedTempFile::new().expect("fresh late-error fixture");
        let path = file.path().canonicalize().expect("absolute fixture");
        let mut reference = connect(&path).await;
        for sql in [
            "CREATE TABLE backing (lease_id, occurrence_key, seq INTEGER PRIMARY KEY)",
            "CREATE INDEX by_lease ON backing (lease_id, seq)",
            "CREATE INDEX by_occurrence ON backing (lease_id, occurrence_key, seq)",
            "INSERT INTO backing VALUES ('lease', 'occurrence', 1), ('lease', 'occurrence', 2)",
            "CREATE VIEW cognitive_local_leases AS SELECT lease_id, seq AS lease_sequence, CASE WHEN seq = 1 THEN x'FF' ELSE abs(-9223372036854775808) END AS owner_agent_id, 1 AS generation, 'fence' AS fencing_token, 'active' AS state, NULL AS authority_epoch, NULL AS owner_epoch, NULL AS lease_expires_at_unix_seconds, 'previous' AS previous_sha256, 'lease' AS lease_sha256 FROM backing",
            "CREATE VIEW cognitive_local_events AS SELECT lease_id, occurrence_key, seq AS event_sequence, 'event' AS event_id, CASE WHEN seq = 1 THEN x'FF' ELSE abs(-9223372036854775808) END AS owner_agent_id, 1 AS generation, 'fence' AS fencing_token, 'admitted' AS event_kind, '{}' AS payload_json, 'payload' AS payload_sha256, 'previous' AS previous_sha256, 'event' AS event_sha256 FROM backing",
        ] {
            sqlx::query(sql)
                .execute(&mut reference)
                .await
                .expect("fixed indexed view fixture");
        }
        let q = sqlx::query(query).bind("lease");
        let failure = if statement == 1 {
            q.bind(/*value*/ 4097_i64).fetch_all(&mut reference).await
        } else {
            q.bind("occurrence").fetch_all(&mut reference).await
        }
        .expect_err("later SQLite STEP fails before any fetch_all row is decoded");
        let expected = original::<()>(Err(failure));
        reference
            .close()
            .await
            .expect("close failed-fetch connection");
        let mut first_reference = connect(&path).await;
        let q = sqlx::query(query).bind("lease");
        let first = if statement == 1 {
            q.bind(/*value*/ 4097_i64)
                .fetch_optional(&mut first_reference)
                .await
        } else {
            q.bind("occurrence")
                .fetch_optional(&mut first_reference)
                .await
        }
        .expect("first ROW stops before the late STEP")
        .expect("first ROW");
        let first_error = original(first.try_get::<String, _>("owner_agent_id"));
        first_reference.close().await.expect("reference close");
        let mut session = start(&library, &path);
        let fetched = if statement == 1 {
            super::lease_chain(&mut session, "lease", UnlockNotify::Disabled)
        } else {
            super::current_outcome(&mut session, "lease", "occurrence", UnlockNotify::Disabled)
        };
        cleanup(&fetched.trace);
        close(&mut session);
        assert_eq!(
            (fetched.trace.rows.len(), fetched.trace.steps.len()),
            (1, 2)
        );
        assert_eq!(actual(fetched.value), expected);
        assert_eq!(
            column(columns::string(
                &fetched.trace.rows[0],
                Column::Name("owner_agent_id")
            )),
            first_error,
        );
        assert_eq!(
            fetched.trace.rows[0]
                .storage_type(owner_index)
                .expect("original raw class"),
            4
        );
    }
    library.verify_artifacts().expect("unchanged native inputs");
}

#[tokio::test]
async fn actual_complete_fetch_preserves_lease_4097_and_outcome_without_added_limit() {
    let library = library();
    let file = tempfile::NamedTempFile::new().expect("fresh capacity fixture");
    let path = file.path().canonicalize().expect("absolute fixture");
    let mut reference = connect(&path).await;
    sqlx::query("CREATE TABLE cognitive_local_leases (lease_id, lease_sequence, owner_agent_id, generation, fencing_token, state, authority_epoch, owner_epoch, lease_expires_at_unix_seconds, previous_sha256, lease_sha256)")
        .execute(&mut reference).await.expect("lease schema");
    sqlx::query(EVENTS)
        .execute(&mut reference)
        .await
        .expect("event schema");
    sqlx::query("WITH RECURSIVE n(x) AS (VALUES(1) UNION ALL SELECT x + 1 FROM n WHERE x < 4098) INSERT INTO cognitive_local_leases (lease_id, lease_sequence, owner_agent_id) SELECT 'lease', x, 'owner' FROM n")
        .execute(&mut reference).await.expect("original overflow sentinel fixture");
    sqlx::query("WITH RECURSIVE n(x) AS (VALUES(1) UNION ALL SELECT x + 1 FROM n WHERE x < 4098) INSERT INTO cognitive_local_events (lease_id, event_sequence, occurrence_key, owner_agent_id) SELECT 'lease', x, 'occurrence', 'owner' FROM n")
        .execute(&mut reference).await.expect("unlimited outcome fixture");
    let leases = sqlx::query(SQL1)
        .bind("lease")
        .bind(/*value*/ 4097_i64)
        .fetch_all(&mut reference)
        .await
        .expect("original complete lease fetch");
    let events = sqlx::query(SQL4)
        .bind("lease")
        .bind("occurrence")
        .fetch_all(&mut reference)
        .await
        .expect("original complete event fetch");
    reference.close().await.expect("reference close");
    let mut session = start(&library, &path);
    let actual_leases = super::lease_chain(&mut session, "lease", UnlockNotify::Disabled);
    actual_leases
        .value
        .expect("no typed decoding while collecting leases");
    cleanup(&actual_leases.trace);
    let actual_events =
        super::current_outcome(&mut session, "lease", "occurrence", UnlockNotify::Disabled);
    actual_events.value.expect("no added event row limit");
    cleanup(&actual_events.trace);
    close(&mut session);
    assert_eq!(
        (
            leases.len(),
            events.len(),
            actual_leases.trace.rows.len(),
            actual_events.trace.rows.len()
        ),
        (4097, 4098, 4097, 4098)
    );
    assert_eq!(
        (
            actual_leases.trace.steps.len(),
            actual_events.trace.steps.len()
        ),
        (4098, 4099)
    );
    for (statement, expected, observed) in [
        (1, &leases, &actual_leases.trace.rows),
        (4, &events, &actual_events.trace.rows),
    ] {
        let original_rows: Vec<Vec<Value>> = expected
            .iter()
            .map(|row| {
                (0..row.len())
                    .map(|i| match (statement, i) {
                        (1 | 4, 0) | (1, 2) | (4, 4) => original(row.try_get::<i64, _>(i)),
                        (1, 5..=7) => original(row.try_get::<Option<i64>, _>(i)),
                        _ => original(row.try_get::<String, _>(i)),
                    })
                    .collect()
            })
            .collect();
        let actual_rows: Vec<Vec<Value>> = observed
            .iter()
            .map(|row| {
                (0..row.column_count())
                    .map(|i| match (statement, i) {
                        (1 | 4, 0) | (1, 2) | (4, 4) => {
                            column(columns::integer(row, Column::Ordinal(i)))
                        }
                        (1, 5..=7) => column(columns::optional_integer(row, Column::Ordinal(i))),
                        _ => column(columns::string(row, Column::Ordinal(i))),
                    })
                    .collect()
            })
            .collect();
        assert_eq!(actual_rows, original_rows);
    }
    // The caller still applies the original 4096 acceptance/corruption order.
    // A complete 4097-row fetch here does not claim lease admission.
    library.verify_artifacts().expect("unchanged native inputs");
}
