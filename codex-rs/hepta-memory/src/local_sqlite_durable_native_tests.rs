//! Root-only actual artifact tests, all on separate fresh databases.
//! No production owner, append preservation or restart authority is inferred.
use super::*;
use codex_utils_hia_native::sqlite_error_capture::Artifact;
use codex_utils_hia_native::sqlite_error_capture::Artifacts;
use codex_utils_hia_native::sqlite_error_capture::Bind;
use codex_utils_hia_native::sqlite_error_capture::Call;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::Library;
use codex_utils_hia_native::sqlite_error_capture::Statement;
use codex_utils_hia_native::sqlite_error_capture::durable::CommitDisposition;
use codex_utils_hia_native::sqlite_error_capture::durable::DurableSession;
use codex_utils_hia_native::sqlite_error_capture::durable::InsertObservationFacts;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use sha2::Digest;
use sqlx::Connection;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteConnection;
use sqlx::sqlite::SqliteJournalMode;
use sqlx::sqlite::SqliteSynchronous;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

const ORIGINAL_MIGRATION: &str = include_str!("../migrations/0005_local_lease_outbox.sql");
const OWNER: &str = "00000000-0000-0000-0000-000000000041";
const DIGEST: &str = "0000000000000000000000000000000000000000000000000000000000000000";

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
            u8::from_str_radix(&text[2 * index..2 * index + 2], /*radix*/ 16).expect("receipt SHA");
    }
    result
}
pub(crate) fn library() -> Library {
    let path =
        std::env::var_os("HIA_SQLITE_ERROR_CAPTURE_INPUTS").expect("new v6 artifact receipt");
    let expected =
        std::env::var("HIA_SQLITE_ERROR_CAPTURE_INPUTS_SHA256").expect("bound v6 receipt SHA");
    let bytes = std::fs::read(path).expect("full receipt");
    let actual: [u8; 32] = sha2::Sha256::digest(&bytes).into();
    assert_eq!(actual, digest(&expected));
    let input: Inputs = serde_json::from_slice(&bytes).expect("v6 receipt schema");
    assert_eq!(input.schema, "hepta.sqlite-durable-session-artifacts.v6");
    assert_eq!(
        input.frozen_c_sha256,
        "4bf85cf9ce4a769b6d0332db18353a05f60d86509e5fe95da3dd74324932437b"
    );
    let convert = |value: ArtifactInput| Artifact {
        path: value.path,
        bytes: value.bytes,
        sha256: digest(&value.sha256),
    };
    let library = Library::load(&Artifacts {
        bridge: convert(input.bridge),
        sqlite: convert(input.sqlite),
        policy: convert(input.policy),
    })
    .expect("new actual private namespace with all 24 provider imports");
    assert_eq!(library.observation().import_owners.len(), 25);
    assert_ne!(library.observation().namespace_id, 0);
    library
}
async fn connect(path: &Path) -> SqliteConnection {
    SqliteConnection::connect_with(
        &SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(false),
    )
    .await
    .expect("fresh fixture reference connection")
}
pub(crate) fn open(library: &Library, path: &Path) -> DurableSession {
    let mut session = library
        .create_durable_reconcile(/*owner*/ 41, /*database*/ 73, path)
        .expect("fixed existing-file profile");
    reopen(&mut session);
    session
}
fn reopen(session: &mut DurableSession) {
    let expected = session.expected(&session.snapshot().expect("pre-open resource state"));
    let opened = session
        .open(&expected)
        .expect("actual durable initializer call");
    assert!(
        initializer_error(&opened, UnlockNotify::Disabled)
            .expect("typed initializer classification")
            .is_none()
    );
    let result = opened
        .effect
        .result
        .as_ref()
        .expect("actual resource result");
    assert_eq!(
        (
            opened.effect.returned,
            result.bridge_status,
            result.semantic_code,
            result.request_event,
            result.acknowledgement_event,
            result.sqlite_rc,
            result.connection_slot_live,
            result.physical_slots_known
        ),
        (0, 0, 0, 1, 2, 0, 1, 1)
    );
    assert_eq!(opened.profile.configuration_calls_succeeded, 1);
    assert_eq!(opened.profile.busy_timeout_ms, 5000);
    assert_eq!(
        opened.profile.open_flags,
        0x00040000 | 0x00008000 | 0x00000040 | 0x00000002
    );
    assert_eq!(opened.profile.accepted_pending_state[5], 1);
}
pub(crate) fn call(session: &mut DurableSession, action: Call, ack: u64) -> Effect {
    let expected = session.expected(&session.snapshot().expect("pre-call resource state"));
    let effect = session
        .call(action, &expected)
        .expect("actual original operation");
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
fn insert(session: &mut DurableSession, occurrence: &str) -> InsertObservationFacts {
    // Schema-valid literals exercise transport, not production hash-chain validity.
    let bindings = [
        Bind::Text("lease"),
        Bind::Integer(1),
        Bind::Text("event"),
        Bind::Text(occurrence),
        Bind::Text(OWNER),
        Bind::Integer(1),
        Bind::Text("fence"),
        Bind::Text("reconcile_committed"),
        Bind::Text("{}"),
        Bind::Text(DIGEST),
        Bind::Text(DIGEST),
        Bind::Text(DIGEST),
        Bind::Integer(1),
    ];
    let expected = session.expected(&session.snapshot().expect("pre-prepare state"));
    let prepared = session
        .prepare(Statement::InsertEvent, &bindings, &expected)
        .expect("SQL10 prepare/binds");
    let result = prepared.result.as_ref().expect("actual prepare result");
    assert_eq!(
        (
            prepared.returned,
            result.bridge_status,
            result.semantic_code,
            result.acknowledgement_event,
            result.sqlite_rc,
            result.data_status,
            result.bind_sqlite_rc
        ),
        (0, 0, 0, 8, 0, 0, 0)
    );
    let expected = session.expected(&session.snapshot().expect("pre-step state"));
    let observed = session.step(&expected).expect("actual observed SQL10 STEP");
    let result = observed.effect.result.as_ref().expect("actual step result");
    assert_eq!(
        (
            observed.effect.returned,
            result.bridge_status,
            result.semantic_code,
            result.acknowledgement_event,
            result.sqlite_rc,
            result.data_status
        ),
        (0, 0, 0, 12, 101, 0)
    );
    assert!(observed.effect.row.is_none());
    assert_eq!(observed.observation.version, 1);
    assert_eq!(observed.observation.statement_id, 10);
    assert_eq!(observed.observation.accepted_pending_state[10], 3);
    assert_ne!(observed.observation.accepted_pending_state[14], 0);
    call(session, Call::Finalize, /*ack*/ 15);
    observed.observation
}
fn commit(session: &mut DurableSession, observation: InsertObservationFacts) {
    let expected = session.expected(&session.snapshot().expect("pre-commit state"));
    let committed = session.commit(&expected).expect("one actual COMMIT");
    assert_eq!(committed.disposition, CommitDisposition::Committed);
    assert_eq!(committed.last_insert_observation, Some(observation));
    assert!(!session.commit_unresolved());
    println!(
        "HIA_SQLITE_DURABLE_INSERT={{\"status\":{},\"rowid\":{},\"changes\":{},\"commit_ack\":18}}",
        observation.status, observation.last_insert_rowid, observation.changes
    );
}
pub(crate) fn close(session: &mut DurableSession) {
    call(session, Call::Close, /*ack*/ 24);
}

#[tokio::test]
async fn actual_durable_session_observes_insert_commits_and_reopens_same_profile() {
    let library = library();
    let file = tempfile::NamedTempFile::new().expect("fresh database only");
    let path = file.path().canonicalize().expect("absolute fixture");
    let mut reference = connect(&path).await;
    sqlx::raw_sql(ORIGINAL_MIGRATION)
        .execute(&mut reference)
        .await
        .expect("original schema");
    reference
        .close()
        .await
        .expect("fixture writer closed before native writer");
    let mut session = open(&library, &path);
    call(&mut session, Call::Begin, /*ack*/ 5);
    let observation = insert(&mut session, "ordinary");
    assert_eq!((observation.status, observation.changes), (1, 1));
    commit(&mut session, observation);
    close(&mut session);
    reopen(&mut session);
    call(&mut session, Call::Begin, /*ack*/ 5);
    let expected = session.expected(&session.snapshot().expect("snapshot"));
    let prepared = session
        .prepare(Statement::EventHead, &[Bind::Text("lease")], &expected)
        .expect("SQL9 prepare");
    assert_eq!(prepared.result.as_ref().unwrap().acknowledgement_event, 8);
    let expected = session.expected(&session.snapshot().expect("snapshot"));
    let row = session.step(&expected).expect("first SQL9 ROW only");
    assert_eq!(
        row.effect.result.as_ref().unwrap().acknowledgement_event,
        11
    );
    assert_eq!(row.observation.status, 0);
    assert_eq!(
        crate::local_sqlite_error_bridge::row_string(
            row.effect.row.as_ref().unwrap(),
            /*index*/ 0,
            "event_sha256"
        )
        .unwrap(),
        DIGEST
    );
    // No extra STEP introduces a new error after the original fetch_optional cut.
    call(&mut session, Call::Finalize, /*ack*/ 15);
    call(&mut session, Call::Rollback, /*ack*/ 22);
    close(&mut session);
    session.destroy().expect("no live or unknown resources");
    library
        .verify_artifacts()
        .expect("all actual loader inputs unchanged");
}

#[tokio::test]
async fn actual_ignore_insert_can_commit_with_zero_changes_and_no_event() {
    let library = library();
    let file = tempfile::NamedTempFile::new().expect("fresh database only");
    let path = file.path().canonicalize().expect("absolute fixture");
    let mut reference = connect(&path).await;
    sqlx::raw_sql(ORIGINAL_MIGRATION)
        .execute(&mut reference)
        .await
        .expect("original schema");
    sqlx::raw_sql("CREATE TRIGGER qualification_ignore BEFORE INSERT ON cognitive_local_events BEGIN SELECT RAISE(IGNORE); END;")
        .execute(&mut reference).await.expect("explicit fresh counterexample trigger");
    reference.close().await.expect("fixture writer closed");
    let mut session = open(&library, &path);
    call(&mut session, Call::Begin, /*ack*/ 5);
    let observation = insert(&mut session, "ignored");
    assert_eq!((observation.status, observation.changes), (1, 0));
    commit(&mut session, observation);
    close(&mut session);
    session.destroy().expect("fully closed resource");
    let mut reference = connect(&path).await;
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_events")
        .fetch_one(&mut reference)
        .await
        .expect("independent fixture observation");
    assert_eq!(count, 0);
    reference.close().await.expect("reference close");
    // Absence and INSERT observations cannot independently resolve UNKNOWN.
    library.verify_artifacts().expect("actual inputs unchanged");
}

// POSIX locks are process-owned. A SQLx connection in this process cannot
// reliably block another SQLite image loaded into a private GNU namespace.
struct ExclusiveDatabaseLock {
    child: Child,
    _directory: tempfile::TempDir,
}

impl ExclusiveDatabaseLock {
    fn acquire(path: &Path) -> Self {
        let directory = tempfile::tempdir().expect("fresh lock handshake directory");
        let ready = directory.path().join("ready");
        let script = r#"
import json, os, sqlite3, sys
connection = sqlite3.connect(sys.argv[1], isolation_level=None, timeout=5)
connection.execute("CREATE TABLE qualification_lock (value INTEGER)")
connection.execute("BEGIN EXCLUSIVE")
with open(sys.argv[2] + ".pending", "x") as marker:
    marker.write(str(os.getpid()))
os.replace(sys.argv[2] + ".pending", sys.argv[2])
print("HIA_SQLITE_EXTERNAL_LOCK=" + json.dumps({"pid": os.getpid(), "phase": "exclusive", "sqlite_version": sqlite3.sqlite_version}), flush=True)
if sys.stdin.buffer.read(1) != b"R":
    raise RuntimeError("missing explicit parent release")
connection.execute("ROLLBACK")
connection.close()
print("HIA_SQLITE_EXTERNAL_LOCK=" + json.dumps({"pid": os.getpid(), "phase": "rolled_back_and_closed"}), flush=True)
"#;
        let child = Command::new("python3")
            .args(["-I", "-u", "-c", script])
            .arg(path)
            .arg(&ready)
            .stdin(Stdio::piped())
            .stdout(Stdio::inherit())
            .stderr(Stdio::inherit())
            .spawn()
            .expect("start independent SQLite lock process");
        let mut fixture = Self {
            child,
            _directory: directory,
        };
        let deadline = Instant::now() + Duration::from_secs(10);
        while !ready.exists() {
            assert!(
                fixture
                    .child
                    .try_wait()
                    .expect("lock child status")
                    .is_none(),
                "lock child exited before establishing the exclusive transaction"
            );
            assert!(Instant::now() < deadline, "lock child readiness deadline");
            std::thread::sleep(Duration::from_millis(10));
        }
        assert_eq!(
            std::fs::read_to_string(ready).expect("lock readiness PID"),
            fixture.child.id().to_string()
        );
        fixture
    }

    fn release(mut self) {
        self.child
            .stdin
            .take()
            .expect("lock release channel")
            .write_all(b"R")
            .expect("release independent lock");
        let deadline = Instant::now() + Duration::from_secs(5);
        loop {
            if let Some(status) = self.child.try_wait().expect("lock release status") {
                assert!(
                    status.success(),
                    "lock child must roll back and close successfully"
                );
                break;
            }
            assert!(Instant::now() < deadline, "lock child release deadline");
            std::thread::sleep(Duration::from_millis(10));
        }
    }
}

impl Drop for ExclusiveDatabaseLock {
    fn drop(&mut self) {
        if self.child.try_wait().ok().flatten().is_none() {
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
    }
}

#[tokio::test]
async fn actual_post_open_pragma_failure_reconstructs_original_sqlx_error() {
    let library = library();
    let file = tempfile::NamedTempFile::new().expect("fresh database only");
    let path = file.path().canonicalize().expect("absolute fixture");
    let locker = ExclusiveDatabaseLock::acquire(&path);
    let mut session = library
        .create_durable_reconcile(/*owner*/ 41, /*database*/ 73, &path)
        .expect("durable profile");
    let expected = session.expected(&session.snapshot().expect("snapshot"));
    let opened = session
        .open(&expected)
        .expect("real open then PRAGMA failure");
    assert_eq!(opened.effect.result.as_ref().unwrap().sqlite_rc, 0);
    assert_eq!(opened.profile.first_failure_stage, 3);
    let reconstructed = initializer_error(&opened, UnlockNotify::Disabled)
        .unwrap()
        .unwrap();
    let options = SqliteConnectOptions::new()
        .filename(&path)
        .create_if_missing(false)
        .journal_mode(SqliteJournalMode::Wal)
        .foreign_keys(true)
        .synchronous(SqliteSynchronous::Full)
        .pragma("recursive_triggers", "ON")
        .busy_timeout(Duration::from_secs(5));
    let original = SqliteConnection::connect_with(&options)
        .await
        .expect_err("same locked original initializer");
    let old = original
        .as_database_error()
        .expect("original database error");
    let new = reconstructed
        .error
        .as_database_error()
        .expect("reconstructed database error");
    assert_eq!(new.code(), old.code());
    assert_eq!(new.message(), old.message());
    assert_eq!(new.kind(), old.kind());
    assert_eq!(reconstructed.error.to_string(), original.to_string());
    assert_eq!(
        opened.effect.result.as_ref().unwrap().acknowledgement_event,
        3
    );
    session
        .destroy()
        .expect("failed initializer physically closed");
    locker.release();
    library.verify_artifacts().expect("actual inputs unchanged");
}

#[test]
fn actual_missing_file_is_not_created_and_generic_open_is_refused() {
    let library = library();
    let directory = tempfile::tempdir().expect("fresh directory");
    let path = directory
        .path()
        .canonicalize()
        .unwrap()
        .join("absent.sqlite");
    let mut session = library
        .create_durable_reconcile(/*owner*/ 41, /*database*/ 73, &path)
        .expect("durable profile");
    let expected = session.expected(&session.snapshot().expect("snapshot"));
    assert!(session.call(Call::Open, &expected).is_err());
    let opened = session.open(&expected).expect("actual missing-file open");
    let failure = initializer_error(&opened, UnlockNotify::Disabled)
        .unwrap()
        .unwrap();
    assert_eq!(failure.stage, Some(InitializerStage::Open));
    assert!(!path.exists());
    session.destroy().expect("closed failed-open session");
    library.verify_artifacts().expect("actual inputs unchanged");
}
