use super::*;

use std::collections::BTreeMap;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::process::Stdio;
use std::sync::OnceLock;
use std::time::Instant;

use pretty_assertions::assert_eq;
use sqlx::Column;
use sqlx::sqlite::SqliteRow;

const CHILD_TEST: &str = "HEPTA_OPERATIONS_MIDTRANSACTION_CHILD";
const CHILD_DIRECTORY: &str = "HEPTA_OPERATIONS_MIDTRANSACTION_DIRECTORY";
const MARKER_PREFIX: &[u8] = b"operations-terminal-midtransaction-v1\n";
const CRASH_EXIT: i32 = 86;
static CRASH_POINT: OnceLock<CrashPoint> = OnceLock::new();

#[derive(Clone, Debug, Eq, PartialEq)]
enum Cell {
    Text(Option<String>),
    Integer(Option<i64>),
    Blob(Option<Vec<u8>>),
}

type RowImage = BTreeMap<String, Cell>;

#[derive(Clone, Debug, Eq, PartialEq)]
struct Rows {
    ledger: RowImage,
    outbox: RowImage,
}

#[derive(Debug)]
struct CrashPoint {
    intent: OperationIntentV1,
    receipt: ReconciliationReceiptV1,
    before: Rows,
    marker: PathBuf,
}

// Read every stored column, including the outbox identity and payload that
// decode_outbox obtains from the ledger's intent rather than its own SQL row.
fn row_image(row: &SqliteRow) -> RowImage {
    row.columns()
        .iter()
        .map(|column| {
            let name = column.name();
            let value = match name {
                "scope_id"
                | "operation_id"
                | "predecessor_operation_id"
                | "destination"
                | "state"
                | "terminal_outcome"
                | "terminal_observer_id"
                | "worker_id" => Cell::Text(row.try_get(name).expect("text column")),
                "semantic_digest"
                | "payload_digest"
                | "owner_generation"
                | "authority_epoch"
                | "authority_digest"
                | "dispatch_digest"
                | "indeterminate_digest"
                | "terminal_evidence_digest"
                | "terminal_observer_generation"
                | "acknowledgement_digest" => Cell::Blob(row.try_get(name).expect("blob column")),
                "revision"
                | "writer_fence"
                | "created_at_ms"
                | "updated_at_ms"
                | "terminal_at_ms"
                | "fence"
                | "attempts"
                | "lease_until_ms"
                | "next_eligible_at_ms" => {
                    Cell::Integer(row.try_get(name).expect("integer column"))
                }
                _ => panic!("unaccounted database column: {name}"),
            };
            (name.to_owned(), value)
        })
        .collect()
}

async fn rows_tx(tx: &mut Transaction<'_, Sqlite>, intent: &OperationIntentV1) -> Rows {
    let ledger =
        sqlx::query("SELECT * FROM operation_ledger WHERE scope_id = ? AND operation_id = ?")
            .bind(intent.scope_id.as_str())
            .bind(intent.operation_id.as_str())
            .fetch_one(&mut **tx)
            .await
            .expect("complete ledger row");
    let outbox = sqlx::query(
        "SELECT * FROM cross_owner_outbox
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(intent.destination.as_str())
    .bind(intent.scope_id.as_str())
    .bind(intent.operation_id.as_str())
    .fetch_one(&mut **tx)
    .await
    .expect("complete outbox row");
    Rows {
        ledger: row_image(&ledger),
        outbox: row_image(&outbox),
    }
}

async fn rows(store: &StandaloneSqliteOperationStore, intent: &OperationIntentV1) -> Rows {
    let mut tx = store.pool.begin().await.expect("snapshot transaction");
    let result = rows_tx(&mut tx, intent).await;
    tx.commit().await.expect("finish snapshot");
    result
}

fn integer(row: &RowImage, name: &str) -> i64 {
    match row.get(name) {
        Some(Cell::Integer(Some(value))) => *value,
        value => panic!("expected non-null integer {name}, got {value:?}"),
    }
}

fn replace(row: &mut RowImage, name: &str, value: Cell) {
    assert!(row.insert(name.to_owned(), value).is_some(), "{name}");
}

fn terminal_ledger(before: &RowImage, receipt: &ReconciliationReceiptV1, now: i64) -> RowImage {
    assert!(now >= integer(before, "updated_at_ms"));
    let state = match receipt.outcome {
        ReconciliationOutcome::Applied => "applied",
        ReconciliationOutcome::NotApplied => "not_applied",
        ReconciliationOutcome::Quarantined => "quarantined",
    };
    let mut expected = before.clone();
    for name in ["state", "terminal_outcome"] {
        replace(&mut expected, name, Cell::Text(Some(state.to_owned())));
    }
    replace(
        &mut expected,
        "revision",
        Cell::Integer(Some(
            integer(before, "revision")
                .checked_add(1)
                .expect("next revision"),
        )),
    );
    replace(
        &mut expected,
        "terminal_evidence_digest",
        Cell::Blob(Some(receipt.evidence_digest.as_array().to_vec())),
    );
    replace(
        &mut expected,
        "terminal_observer_id",
        Cell::Text(Some(receipt.observer_id.as_str().to_owned())),
    );
    replace(
        &mut expected,
        "terminal_observer_generation",
        Cell::Blob(Some(
            receipt.observer_generation.get().to_be_bytes().to_vec(),
        )),
    );
    for name in ["updated_at_ms", "terminal_at_ms"] {
        replace(&mut expected, name, Cell::Integer(Some(now)));
    }
    expected
}

fn committed_rows(before: &Rows, receipt: &ReconciliationReceiptV1, now: i64) -> Rows {
    let mut expected = Rows {
        ledger: terminal_ledger(&before.ledger, receipt, now),
        outbox: before.outbox.clone(),
    };
    replace(
        &mut expected.outbox,
        "state",
        Cell::Text(Some("acked".to_owned())),
    );
    replace(
        &mut expected.outbox,
        "fence",
        Cell::Integer(Some(
            integer(&before.outbox, "fence")
                .checked_add(1)
                .expect("next fence"),
        )),
    );
    replace(&mut expected.outbox, "worker_id", Cell::Text(None));
    replace(&mut expected.outbox, "lease_until_ms", Cell::Integer(None));
    replace(
        &mut expected.outbox,
        "acknowledgement_digest",
        Cell::Blob(Some(receipt.evidence_digest.as_array().to_vec())),
    );
    replace(
        &mut expected.outbox,
        "updated_at_ms",
        Cell::Integer(Some(now)),
    );
    // The unresolved fixture already has terminal_at_ms; the production
    // COALESCE must preserve it rather than substituting this observation time.
    assert!(matches!(
        expected.outbox.get("terminal_at_ms"),
        Some(Cell::Integer(Some(_)))
    ));
    expected
}

fn marker_bytes(observed: &Rows, now: i64) -> Vec<u8> {
    let mut bytes = MARKER_PREFIX.to_vec();
    bytes.extend_from_slice(&now.to_le_bytes());
    bytes.extend_from_slice(format!("{observed:#?}\n").as_bytes());
    bytes
}

fn new_file(path: &Path) -> File {
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .expect("create private test file")
}

pub(super) async fn after_ledger_update(
    tx: &mut Transaction<'_, Sqlite>,
    operation: &DurableOperationRecord,
    receipt: &ReconciliationReceiptV1,
    now: i64,
) {
    let Some(point) = CRASH_POINT.get() else {
        return;
    };
    assert_eq!(&operation.intent, &point.intent);
    assert_eq!(receipt, &point.receipt);
    let observed = rows_tx(tx, &point.intent).await;
    assert_eq!(
        observed.ledger,
        terminal_ledger(&point.before.ledger, receipt, now)
    );
    assert_eq!(observed.outbox, point.before.outbox);
    let mut marker = new_file(&point.marker);
    marker
        .write_all(&marker_bytes(&observed, now))
        .expect("write witness");
    marker.sync_all().expect("sync witness before process exit");
    // Deliberately terminate with the transaction still open. Neither rollback
    // nor any Rust destructor is allowed to make the recovery test pass.
    std::process::exit(CRASH_EXIT);
}

fn stable_id(value: &str) -> StableId {
    StableId::new(value).expect("test identifier")
}

fn intent() -> OperationIntentV1 {
    OperationIntentV1 {
        scope_id: stable_id("scope:midtransaction"),
        operation_id: stable_id("operation:midtransaction"),
        expected_predecessor: None,
        destination: stable_id("automation.taskflow"),
        payload_digest: Digest32::of_bytes(b"midtransaction payload"),
        owner_generation: Generation::new(1).expect("generation"),
    }
}

fn observation(
    intent: &OperationIntentV1,
    outcome: ReconciliationOutcome,
) -> ReconciliationReceiptV1 {
    ReconciliationReceiptV1 {
        outcome,
        evidence_digest: Digest32::of_bytes(b"midtransaction terminal evidence"),
        observer_id: stable_id("observer:midtransaction"),
        observer_generation: intent.owner_generation,
    }
}

async fn prepare_indeterminate(store: &StandaloneSqliteOperationStore, intent: &OperationIntentV1) {
    store.prepare_intent(intent).await.expect("prepare");
    let claim = store
        .claim_next(
            &intent.destination,
            &stable_id("worker:midtransaction"),
            intent.owner_generation,
            Duration::from_secs(/*secs*/ 1),
        )
        .await
        .expect("claim")
        .expect("claim row");
    assert_eq!(claim.intent, *intent);
    let claimed = rows(store, intent).await;
    assert_eq!(
        claimed.ledger.get("state"),
        Some(&Cell::Text(Some("prepared".to_owned())))
    );
    assert_eq!(
        claimed.outbox.get("state"),
        Some(&Cell::Text(Some("leased".to_owned())))
    );

    // Match terminal_transition_store_tests' unresolved fixture, atomically
    // clearing the lease so reopening cannot cause an expiry transition.
    let mut tx = store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("fixture transaction");
    let now = now_millis().expect("fixture clock");
    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?,
         revision = revision + 1, updated_at_ms = ? WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(
        Digest32::of_bytes(b"unresolved midtransaction fixture")
            .as_array()
            .as_slice(),
    )
    .bind(now)
    .bind(intent.scope_id.as_str())
    .bind(intent.operation_id.as_str())
    .execute(&mut *tx)
    .await
    .expect("fixture ledger");
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'indeterminate', fence = fence + 1,
         worker_id = NULL, lease_until_ms = NULL, updated_at_ms = ?, terminal_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(now)
    .bind(now)
    .bind(intent.destination.as_str())
    .bind(intent.scope_id.as_str())
    .bind(intent.operation_id.as_str())
    .execute(&mut *tx)
    .await
    .expect("fixture outbox");
    tx.commit().await.expect("commit fixture");
}

struct ChildGuard(Child);

impl ChildGuard {
    fn wait(&mut self) -> Option<ExitStatus> {
        let started = Instant::now();
        loop {
            if let Some(status) = self.0.try_wait().expect("poll child") {
                return Some(status);
            }
            if started.elapsed() >= Duration::from_secs(/*secs*/ 25) {
                return None;
            }
            std::thread::sleep(Duration::from_millis(/*millis*/ 10));
        }
    }
}

impl Drop for ChildGuard {
    fn drop(&mut self) {
        if !matches!(self.0.try_wait(), Ok(Some(_))) {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }
}

async fn exercise(name: &str, outcome: ReconciliationOutcome) {
    let (_, module) = module_path!()
        .split_once("::")
        .expect("crate-qualified module");
    let test_id = format!("{module}::{name}");
    let intent = intent();
    let receipt = observation(&intent, outcome);
    if let Some(child_test) = std::env::var_os(CHILD_TEST) {
        assert_eq!(child_test.to_str().expect("child test id"), test_id);
        let directory = PathBuf::from(std::env::var_os(CHILD_DIRECTORY).expect("child directory"));
        let store = StandaloneSqliteOperationStore::open(&directory.join("operations.sqlite3"))
            .await
            .expect("child open");
        let before = rows(&store, &intent).await;
        CRASH_POINT
            .set(CrashPoint {
                intent: intent.clone(),
                receipt: receipt.clone(),
                before,
                marker: directory.join("midtransaction.marker"),
            })
            .expect("install child-only crash point");
        let result = store
            .observe_terminal(&intent.scope_id, &intent.operation_id, &receipt)
            .await;
        panic!("the crash point must terminate the child before returning: {result:?}");
    }

    assert!(
        CRASH_POINT.get().is_none(),
        "parent must never install the crash point"
    );
    let directory = tempfile::tempdir().expect("private tempdir");
    let path = directory.path().join("operations.sqlite3");
    let marker = directory.path().join("midtransaction.marker");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("parent open");
    prepare_indeterminate(&store, &intent).await;
    let before = rows(&store, &intent).await;
    assert_eq!(
        before.ledger.get("state"),
        Some(&Cell::Text(Some("indeterminate".to_owned())))
    );
    assert_eq!(
        before.outbox.get("state"),
        Some(&Cell::Text(Some("indeterminate".to_owned())))
    );
    assert_eq!(before.outbox.get("worker_id"), Some(&Cell::Text(None)));
    assert_eq!(
        before.outbox.get("lease_until_ms"),
        Some(&Cell::Integer(None))
    );
    store.close().await;

    let stdout_path = directory.path().join("child.stdout");
    let stderr_path = directory.path().join("child.stderr");
    let status = {
        let mut child = ChildGuard(
            Command::new(std::env::current_exe().expect("current test executable"))
                .args(["--exact", &test_id, "--nocapture", "--test-threads=1"])
                .env(CHILD_TEST, &test_id)
                .env(CHILD_DIRECTORY, directory.path())
                .stdin(Stdio::null())
                .stdout(Stdio::from(new_file(&stdout_path)))
                .stderr(Stdio::from(new_file(&stderr_path)))
                .spawn()
                .expect("spawn same test as child"),
        );
        child.wait()
    };
    let stdout = std::fs::read(&stdout_path).expect("child stdout");
    let stderr = std::fs::read(&stderr_path).expect("child stderr");
    assert_eq!(
        status.and_then(|status| status.code()),
        Some(CRASH_EXIT),
        "child timed out or failed; stdout={} stderr={}",
        String::from_utf8_lossy(&stdout),
        String::from_utf8_lossy(&stderr)
    );
    let witness = std::fs::read(&marker).expect("durable midtransaction witness");
    assert!(witness.starts_with(MARKER_PREFIX));
    let clock_end = MARKER_PREFIX.len() + 8;
    let now = i64::from_le_bytes(
        witness
            .get(MARKER_PREFIX.len()..clock_end)
            .expect("witness clock")
            .try_into()
            .expect("eight-byte clock"),
    );
    assert_eq!(
        witness,
        marker_bytes(
            &Rows {
                ledger: terminal_ledger(&before.ledger, &receipt, now),
                outbox: before.outbox.clone(),
            },
            now
        )
    );

    let recovered = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("recover after exit");
    assert_eq!(rows(&recovered, &intent).await, before);
    let terminal = recovered
        .observe_terminal(&intent.scope_id, &intent.operation_id, &receipt)
        .await
        .expect("normal terminal observation after recovery");
    let committed = rows(&recovered, &intent).await;
    assert_eq!(
        committed,
        committed_rows(
            &before,
            &receipt,
            integer(&committed.ledger, "updated_at_ms")
        )
    );
    recovered.close().await;

    let reopened = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen committed rows");
    assert_eq!(rows(&reopened, &intent).await, committed);
    assert_eq!(
        reopened
            .observe_terminal(&intent.scope_id, &intent.operation_id, &receipt)
            .await
            .expect("exact replay"),
        terminal
    );
    assert_eq!(rows(&reopened, &intent).await, committed);
    let conflict = ReconciliationReceiptV1 {
        evidence_digest: Digest32::of_bytes(b"conflicting midtransaction terminal evidence"),
        ..receipt
    };
    match reopened
        .observe_terminal(&intent.scope_id, &intent.operation_id, &conflict)
        .await
        .expect_err("conflicting evidence must fail")
    {
        DurableOperationError::Conflict(id) => assert_eq!(id, intent.operation_id),
        error => panic!("unexpected conflict result: {error}"),
    }
    assert_eq!(rows(&reopened, &intent).await, committed);
    reopened.close().await;
    let verified = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen after replay and conflict");
    assert_eq!(rows(&verified, &intent).await, committed);
    verified.close().await;
}

#[tokio::test]
async fn terminal_applied_midtransaction_exit_rolls_back_and_replays() {
    exercise(
        "terminal_applied_midtransaction_exit_rolls_back_and_replays",
        ReconciliationOutcome::Applied,
    )
    .await;
}

#[tokio::test]
async fn terminal_not_applied_midtransaction_exit_rolls_back_and_replays() {
    exercise(
        "terminal_not_applied_midtransaction_exit_rolls_back_and_replays",
        ReconciliationOutcome::NotApplied,
    )
    .await;
}

#[tokio::test]
async fn terminal_quarantined_midtransaction_exit_rolls_back_and_replays() {
    exercise(
        "terminal_quarantined_midtransaction_exit_rolls_back_and_replays",
        ReconciliationOutcome::Quarantined,
    )
    .await;
}
