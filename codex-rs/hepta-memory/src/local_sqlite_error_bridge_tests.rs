use super::ColumnFailure;
use super::captured_failure;
use super::row_i64;
use super::row_optional_i64;
use super::row_string;
use crate::cognitive_store::CognitiveStoreError;
use crate::local_lease_outbox::LocalLeaseOutboxError;
use crate::local_sqlite_error_capture::FailurePoint;
use crate::local_sqlite_error_capture::UnlockNotify;
use codex_utils_hia_native::sqlite_error_capture::Artifact;
use codex_utils_hia_native::sqlite_error_capture::Artifacts;
use codex_utils_hia_native::sqlite_error_capture::Bind;
use codex_utils_hia_native::sqlite_error_capture::Call;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::Library;
use codex_utils_hia_native::sqlite_error_capture::Session;
use codex_utils_hia_native::sqlite_error_capture::Statement;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use sha2::Digest;
use sqlx::Connection;
use sqlx::Row as _;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteConnection;
use sqlx::sqlite::SqliteError;
use std::path::Path;
use std::path::PathBuf;

const LEASE_QUERY: &str = r#"SELECT lease_sequence, owner_agent_id, generation, fencing_token,
                state, authority_epoch, owner_epoch,
                lease_expires_at_unix_seconds, previous_sha256, lease_sha256
         FROM cognitive_local_leases
         WHERE lease_id = ?
         ORDER BY lease_sequence
         LIMIT ?"#;
const INSERT_QUERY: &str = r#"INSERT INTO cognitive_local_events (
            lease_id, event_sequence, event_id, occurrence_key, owner_agent_id,
            generation, fencing_token, event_kind, payload_json, payload_sha256,
            previous_sha256, event_sha256, recorded_at_unix_seconds
         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"#;

#[derive(Deserialize)]
struct ArtifactInput {
    path: PathBuf,
    bytes: u64,
    sha256: String,
}
#[derive(Deserialize)]
struct Inputs {
    schema: String,
    frozen_c_sha256: String,
    bridge: ArtifactInput,
    sqlite: ArtifactInput,
    policy: ArtifactInput,
}
fn digest(text: &str) -> [u8; 32] {
    assert_eq!(text.len(), 64);
    let mut result = [0; 32];
    for (index, byte) in result.iter_mut().enumerate() {
        *byte =
            u8::from_str_radix(&text[2 * index..2 * index + 2], /*radix*/ 16).expect("hex SHA-256");
    }
    result
}
fn library() -> Library {
    let path = std::env::var_os("HIA_SQLITE_ERROR_CAPTURE_INPUTS")
        .expect("explicit new artifact receipt is required");
    let expected = std::env::var("HIA_SQLITE_ERROR_CAPTURE_INPUTS_SHA256")
        .expect("explicit new receipt SHA is required");
    let bytes = std::fs::read(path).expect("read bound new packaging receipt");
    let actual: [u8; 32] = sha2::Sha256::digest(&bytes).into();
    assert_eq!(actual, digest(&expected));
    let input: Inputs = serde_json::from_slice(&bytes).expect("artifact receipt schema");
    assert_eq!(input.schema, "hepta.sqlite-durable-session-artifacts.v6");
    assert_eq!(
        input.frozen_c_sha256,
        "4bf85cf9ce4a769b6d0332db18353a05f60d86509e5fe95da3dd74324932437b"
    );
    let convert = |input: ArtifactInput| Artifact {
        path: input.path,
        bytes: input.bytes,
        sha256: digest(&input.sha256),
    };
    let library = Library::load(&Artifacts {
        bridge: convert(input.bridge),
        sqlite: convert(input.sqlite),
        policy: convert(input.policy),
    })
    .expect("admit actual isolated C/provider/HIA image");
    let observed = library.observation();
    assert_ne!(observed.namespace_id, 0);
    assert_eq!(observed.import_owners.len(), 25);
    println!(
        "HIA_SQLITE_CAPTURE_LINK={}",
        serde_json::json!({"namespace_id": observed.namespace_id, "imports": observed.import_owners})
    );
    library
}
#[expect(
    clippy::disallowed_methods,
    reason = "Direct SQLx provides the original error oracle and fixture connection for native error-capture differential tests."
)]
async fn connect(path: &Path) -> SqliteConnection {
    SqliteConnection::connect_with(
        &SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(false),
    )
    .await
    .expect("fresh reference connection")
}
fn start(library: &Library, path: &Path) -> Session {
    let mut session = library
        .create_reconcile(/*owner*/ 41, /*database*/ 73, path)
        .expect("fresh fixed-registry session");
    call(&mut session, Call::Open, /*ack*/ 2);
    call(&mut session, Call::Begin, /*ack*/ 5);
    session
}
fn call(session: &mut Session, action: Call, ack: u64) -> Effect {
    let expected = session.expected(&session.snapshot().expect("exact resource snapshot"));
    let effect = session.call(action, &expected).expect("original C call");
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
        (0, 0, 0, action as u64, ack, 1)
    );
    assert!(effect.errors.is_ok());
    effect
}
fn close(session: &mut Session) {
    call(session, Call::Rollback, /*ack*/ 22);
    call(session, Call::Close, /*ack*/ 24);
    session
        .destroy()
        .expect("original HIA accepts fully closed resource");
}

#[derive(Debug, Eq, PartialEq)]
struct ErrorObservation {
    variant: &'static str,
    code: Option<String>,
    kind: Option<String>,
    message: Option<String>,
    original_sqlite_type: bool,
    column: Option<String>,
    utf8: Option<(usize, Option<usize>)>,
    display: String,
    source_chain: Vec<String>,
    store_detail: String,
    store_display: String,
}
fn observe(error: sqlx::Error) -> ErrorObservation {
    let database = error.as_database_error();
    let (variant, column, utf8) = match &error {
        sqlx::Error::Database(_) => ("Database", None, None),
        sqlx::Error::ColumnDecode { index, source } => (
            "ColumnDecode",
            Some(index.clone()),
            source
                .downcast_ref::<std::str::Utf8Error>()
                .map(|error| (error.valid_up_to(), error.error_len())),
        ),
        _ => panic!("unexpected original SQLx error: {error:?}"),
    };
    let mut observation = ErrorObservation {
        variant,
        code: database.and_then(|error| error.code().map(|code| code.into_owned())),
        kind: database.map(|error| format!("{:?}", error.kind())),
        message: database.map(|error| error.message().to_owned()),
        original_sqlite_type: database
            .is_some_and(|error| error.try_downcast_ref::<SqliteError>().is_some()),
        column,
        utf8,
        display: error.to_string(),
        source_chain: Vec::new(),
        store_detail: String::new(),
        store_display: String::new(),
    };
    let mut source = std::error::Error::source(&error);
    while let Some(current) = source {
        observation.source_chain.push(current.to_string());
        source = current.source();
    }
    let store: LocalLeaseOutboxError = crate::cognitive_store::unavailable(error).into();
    let LocalLeaseOutboxError::Store(CognitiveStoreError::Unavailable(detail)) = &store else {
        panic!("original Store wrapping");
    };
    observation.store_detail = detail.clone();
    observation.store_display = store.to_string();
    observation
}

#[tokio::test]
async fn actual_c_prepare_error_reaches_original_sqlx_and_store_after_cleanup() {
    let library = library();
    let file = tempfile::NamedTempFile::new().expect("fresh fixture only");
    let path = file.path().canonicalize().expect("absolute fixture path");
    let mut reference = connect(&path).await;
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut reference)
        .await
        .expect("reference begin");
    let original = sqlx::query(LEASE_QUERY)
        .bind("lease")
        .bind(/*value*/ 4097_i64)
        .fetch_all(&mut reference)
        .await
        .expect_err("original missing-table error");
    sqlx::query("ROLLBACK")
        .execute(&mut reference)
        .await
        .expect("reference rollback");
    reference.close().await.expect("reference close");
    let expected = observe(original);
    let mut session = start(&library, &path);
    let resource = session.expected(&session.snapshot().expect("snapshot"));
    let effect = session
        .prepare(
            Statement::LoadLeaseChain,
            &[Bind::Text("lease"), Bind::Integer(4097)],
            &resource,
        )
        .expect("actual C prepare");
    close(&mut session);
    // Detached facts survive close; no manually fabricated frame enters this comparison.
    let rebuilt = captured_failure(&effect, FailurePoint::Prepare, UnlockNotify::Disabled)
        .expect("original error reconstruction");
    assert_eq!(
        (
            rebuilt.effect.request_event,
            rebuilt.effect.acknowledgement_event
        ),
        (7, 9)
    );
    assert_eq!(observe(rebuilt.error), expected);
    library
        .verify_artifacts()
        .expect("artifacts unchanged after actual C use");
}

#[tokio::test]
async fn actual_c_step_constraint_error_preserves_original_database_and_store_objects() {
    let library = library();
    let file = tempfile::NamedTempFile::new().expect("fresh fixture only");
    let path = file.path().canonicalize().expect("absolute fixture path");
    let mut reference = connect(&path).await;
    sqlx::query("CREATE TABLE cognitive_local_events (lease_id, event_sequence, event_id UNIQUE, occurrence_key, owner_agent_id, generation, fencing_token, event_kind, payload_json, payload_sha256, previous_sha256, event_sha256, recorded_at_unix_seconds)").execute(&mut reference).await.expect("fixture schema");
    sqlx::query("INSERT INTO cognitive_local_events (event_id) VALUES ('duplicate')")
        .execute(&mut reference)
        .await
        .expect("fixture conflict");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut reference)
        .await
        .expect("reference begin");
    let original = sqlx::query(INSERT_QUERY)
        .bind("lease")
        .bind(/*value*/ 1_i64)
        .bind("duplicate")
        .bind("occurrence")
        .bind("owner")
        .bind(/*value*/ 2_i64)
        .bind("fence")
        .bind("completed")
        .bind("{}")
        .bind("payload")
        .bind("previous")
        .bind("event")
        .bind(/*value*/ 3_i64)
        .execute(&mut reference)
        .await
        .expect_err("original unique violation");
    sqlx::query("ROLLBACK")
        .execute(&mut reference)
        .await
        .expect("reference rollback");
    reference.close().await.expect("reference close");
    let mut session = start(&library, &path);
    let bindings = [
        Bind::Text("lease"),
        Bind::Integer(1),
        Bind::Text("duplicate"),
        Bind::Text("occurrence"),
        Bind::Text("owner"),
        Bind::Integer(2),
        Bind::Text("fence"),
        Bind::Text("completed"),
        Bind::Text("{}"),
        Bind::Text("payload"),
        Bind::Text("previous"),
        Bind::Text("event"),
        Bind::Integer(3),
    ];
    let resource = session.expected(&session.snapshot().expect("snapshot"));
    let prepare = session
        .prepare(Statement::InsertEvent, &bindings, &resource)
        .expect("actual C prepare");
    assert_eq!(prepare.result.expect("result").acknowledgement_event, 8);
    let resource = session.expected(&session.snapshot().expect("snapshot"));
    let effect = session.step(&resource).expect("actual C step");
    // SQLite finalize can return the prior STEP error. Keep it as cleanup,
    // not a new Store error; the original SQLx Drop ignores reset's result.
    call(&mut session, Call::Finalize, /*ack*/ 15);
    close(&mut session);
    let rebuilt = captured_failure(&effect, FailurePoint::Step, UnlockNotify::Disabled)
        .expect("original error reconstruction");
    assert_eq!(
        (
            rebuilt.effect.request_event,
            rebuilt.effect.acknowledgement_event
        ),
        (10, 13)
    );
    assert_eq!(observe(rebuilt.error), observe(original));
    library
        .verify_artifacts()
        .expect("artifacts unchanged after actual C use");
}

#[derive(Debug, Eq, PartialEq)]
enum Decoded {
    Integer(i64),
    Optional(Option<i64>),
    Text(String),
    Error(ErrorObservation),
}
fn decoded<T>(value: Result<T, sqlx::Error>, convert: impl FnOnce(T) -> Decoded) -> Decoded {
    match value {
        Ok(value) => convert(value),
        Err(error) => Decoded::Error(observe(error)),
    }
}
fn c_decoded<T>(value: Result<T, ColumnFailure>, convert: impl FnOnce(T) -> Decoded) -> Decoded {
    match value {
        Ok(value) => convert(value),
        Err(ColumnFailure::Sqlx(error)) => Decoded::Error(observe(error)),
        Err(ColumnFailure::Boundary(error)) => panic!("transport is not a SQLx error: {error}"),
    }
}
#[tokio::test]
async fn actual_detached_rows_match_original_type_utf8_null_and_i64_decoding() {
    let library = library();
    let expressions = [
        "1, 'a' || char(0) || 'b', 9223372036854775807, 'f', 'active', -9223372036854775808, 9223372036854775807, NULL, 'previous', 'digest'",
        "NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL",
        "1, CAST(x'61FF' AS TEXT), 2, 'f', 'active', 3, 4, 5, 'previous', 'digest'",
        "1, x'FF', 2, 'f', 'active', 3, 4, 5, 'previous', 'digest'",
        "'not an integer', 17, 2, 'f', 'active', 'not optional integer', 4, 5, 'previous', 'digest'",
    ];
    for expression in expressions {
        let file = tempfile::NamedTempFile::new().expect("fresh fixture only");
        let path = file.path().canonicalize().expect("absolute fixture path");
        let mut reference = connect(&path).await;
        sqlx::query("CREATE TABLE cognitive_local_leases (lease_id, lease_sequence, owner_agent_id, generation, fencing_token, state, authority_epoch, owner_epoch, lease_expires_at_unix_seconds, previous_sha256, lease_sha256)").execute(&mut reference).await.expect("untyped fixture columns preserve storage classes");
        let mut insert = sqlx::QueryBuilder::<sqlx::Sqlite>::new(
            "INSERT INTO cognitive_local_leases VALUES ('lease', ",
        );
        insert.push(expression).push(")");
        insert
            .build()
            .execute(&mut reference)
            .await
            .expect("fixed fixture values");
        // Original complete fetch precedes all typed/business row decoding.
        let originals = sqlx::query(LEASE_QUERY)
            .bind("lease")
            .bind(/*value*/ 4097_i64)
            .fetch_all(&mut reference)
            .await
            .expect("complete original fetch");
        reference.close().await.expect("reference close");
        let mut session = start(&library, &path);
        let resource = session.expected(&session.snapshot().expect("snapshot"));
        let prepare = session
            .prepare(
                Statement::LoadLeaseChain,
                &[Bind::Text("lease"), Bind::Integer(4097)],
                &resource,
            )
            .expect("actual fixed prepare");
        assert_eq!(prepare.result.expect("result").acknowledgement_event, 8);
        let mut rows = Vec::new();
        loop {
            let resource = session.expected(&session.snapshot().expect("snapshot"));
            let effect = session.step(&resource).expect("actual C row or DONE");
            let result = effect.result.expect("actual result");
            assert_eq!(
                (
                    effect.returned,
                    result.bridge_status,
                    result.semantic_code,
                    result.data_status
                ),
                (0, 0, 0, 0)
            );
            match (result.sqlite_rc, result.acknowledgement_event, effect.row) {
                (100, 11, Some(row)) => rows.push(row),
                (101, 12, None) => break,
                _ => panic!("unexpected actual fetch result"),
            }
        }
        assert_eq!((originals.len(), rows.len()), (1, 1));
        call(&mut session, Call::Finalize, /*ack*/ 15);
        close(&mut session);
        let original = &originals[0];
        let row = &rows[0];
        assert_eq!((row.statement_id(), row.column_count()), (1, 10));
        let expected = vec![
            decoded(
                original.try_get::<i64, _>("lease_sequence"),
                Decoded::Integer,
            ),
            decoded(
                original.try_get::<String, _>("owner_agent_id"),
                Decoded::Text,
            ),
            decoded(original.try_get::<i64, _>("generation"), Decoded::Integer),
            decoded(
                original.try_get::<String, _>("fencing_token"),
                Decoded::Text,
            ),
            decoded(original.try_get::<String, _>("state"), Decoded::Text),
            decoded(
                original.try_get::<Option<i64>, _>("authority_epoch"),
                Decoded::Optional,
            ),
            decoded(
                original.try_get::<Option<i64>, _>("owner_epoch"),
                Decoded::Optional,
            ),
            decoded(
                original.try_get::<Option<i64>, _>("lease_expires_at_unix_seconds"),
                Decoded::Optional,
            ),
            decoded(
                original.try_get::<String, _>("previous_sha256"),
                Decoded::Text,
            ),
            decoded(original.try_get::<String, _>("lease_sha256"), Decoded::Text),
        ];
        let actual = vec![
            c_decoded(
                row_i64(row, /*index*/ 0, "lease_sequence"),
                Decoded::Integer,
            ),
            c_decoded(
                row_string(row, /*index*/ 1, "owner_agent_id"),
                Decoded::Text,
            ),
            c_decoded(row_i64(row, /*index*/ 2, "generation"), Decoded::Integer),
            c_decoded(row_string(row, /*index*/ 3, "fencing_token"), Decoded::Text),
            c_decoded(row_string(row, /*index*/ 4, "state"), Decoded::Text),
            c_decoded(
                row_optional_i64(row, /*index*/ 5, "authority_epoch"),
                Decoded::Optional,
            ),
            c_decoded(
                row_optional_i64(row, /*index*/ 6, "owner_epoch"),
                Decoded::Optional,
            ),
            c_decoded(
                row_optional_i64(row, /*index*/ 7, "lease_expires_at_unix_seconds"),
                Decoded::Optional,
            ),
            c_decoded(
                row_string(row, /*index*/ 8, "previous_sha256"),
                Decoded::Text,
            ),
            c_decoded(row_string(row, /*index*/ 9, "lease_sha256"), Decoded::Text),
        ];
        assert_eq!(
            actual, expected,
            "complete original row decoding: {expression}"
        );
    }
    library
        .verify_artifacts()
        .expect("artifacts unchanged after actual C use");
}
