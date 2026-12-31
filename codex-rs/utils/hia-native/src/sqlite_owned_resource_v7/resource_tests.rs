use std::num::NonZeroU64;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

use super::BeginMode;
use super::Bind;
use super::BoundaryError;
use super::Cancellation;
use super::Cell;
use super::Outcome;
use super::Session;
use super::Snapshot;

#[derive(Debug)]
struct Guard(Arc<AtomicUsize>);

impl Drop for Guard {
    fn drop(&mut self) {
        self.0.fetch_add(1, Ordering::SeqCst);
    }
}

fn fixture(name: &str, source: &str) -> PathBuf {
    let root = PathBuf::from(std::env::var_os("HSO7_BOUNDARY_FIXTURES").expect("fixture root"));
    let path = root.join(format!("{name}-{}.sqlite", std::process::id()));
    assert!(!path.exists());
    std::fs::copy(root.join(format!("{source}.sqlite")), &path).expect("copy closed fixture");
    path
}

fn snapshot(outcome: Outcome) -> Snapshot {
    assert_eq!(outcome.status, 0);
    let result = outcome
        .effect
        .expect("actual detached effect")
        .snapshot()
        .expect("snapshot");
    assert_eq!(result.status, 0);
    assert_eq!(result.abi_version, 7);
    result
}

fn open(path: &Path, released: Arc<AtomicUsize>) -> Session<Guard> {
    let mut session = Session::create(path, [11, 12], [21, 22], Guard(released)).expect("create");
    let opened = snapshot(session.open().expect("open call"));
    assert_eq!(opened.sqlite_rc, 0);
    assert_eq!(opened.connection_live, 1);
    session
}

fn begin(session: &mut Session<Guard>, cancel: &Cancellation) {
    let started = snapshot(
        session
            .begin(
                NonZeroU64::new(1).expect("nonzero"),
                BeginMode::Immediate,
                cancel,
            )
            .expect("begin call"),
    );
    assert_eq!(started.transaction_active, 1);
    assert_eq!(started.policy[18], 0);
}

fn insert(session: &mut Session<Guard>) {
    let zero = b"0000000000000000000000000000000000000000000000000000000000000000";
    let bindings = [
        Bind::Text(b"L"),
        Bind::Integer(2),
        Bind::Text(b"E2"),
        Bind::Text(b"O2"),
        Bind::Text(b"00000000-0000-0000-0000-000000000001"),
        Bind::Integer(1),
        Bind::Text(b"fence1"),
        Bind::Text(b"admitted"),
        Bind::Text(b"{}"),
        Bind::Text(zero),
        Bind::Text(zero),
        Bind::Text(zero),
        Bind::Integer(2),
    ];
    assert_eq!(
        snapshot(session.prepare(10, &bindings).expect("prepare")).sqlite_rc,
        0
    );
    let stepped = snapshot(session.step().expect("step"));
    assert_eq!(stepped.sqlite_rc, 101);
    assert_eq!(stepped.changes, 1);
    assert_eq!(
        snapshot(session.finalize().expect("finalize")).statement_live,
        0
    );
}

#[test]
fn real_result_recipient_ack_is_required_before_guard_release() {
    let path = fixture("recipient-ack", "success_delivery");
    let released = Arc::new(AtomicUsize::new(0));
    let observed = Arc::clone(&released);
    let (result_tx, result_rx) = mpsc::sync_channel(0);
    let (ack_tx, ack_rx) = mpsc::sync_channel(0);
    let worker = thread::spawn(move || {
        let mut session = open(&path, observed);
        let cancel = Cancellation::new().expect("cancel token");
        begin(&mut session, &cancel);
        insert(&mut session);
        let committed = snapshot(session.finish(0, 0).expect("finish"));
        assert_eq!(committed.policy[11], 1);
        assert_eq!(
            snapshot(session.close().expect("physical close")).connection_live,
            0
        );
        let retained = session.try_destroy().expect_err("unacknowledged recipient");
        assert_eq!(retained.error, BoundaryError(-8));
        let mut session = retained.session;
        result_tx.send(committed).expect("actual result delivery");
        ack_rx
            .recv_timeout(Duration::from_secs(5))
            .expect("actual recipient ACK");
        assert_eq!(
            snapshot(session.acknowledge_recipient().expect("record ACK")).policy[18],
            1
        );
        drop(session.try_destroy().expect("confirmed destruction"));
    });
    let result = result_rx
        .recv_timeout(Duration::from_secs(5))
        .expect("actual result");
    assert_eq!(result.policy[11], 1);
    assert_eq!(released.load(Ordering::SeqCst), 0);
    ack_tx.send(()).expect("deliver recipient ACK");
    worker.join().expect("owner exit");
    assert_eq!(released.load(Ordering::SeqCst), 1);
}

#[test]
fn lost_recipient_ack_retains_original_guard_after_owner_exit() {
    let path = fixture("lost-ack", "success_delivery");
    let released = Arc::new(AtomicUsize::new(0));
    let observed = Arc::clone(&released);
    let (result_tx, result_rx) = mpsc::sync_channel(0);
    let (ack_tx, ack_rx) = mpsc::sync_channel::<()>(0);
    let worker = thread::spawn(move || {
        let mut session = open(&path, observed);
        let cancel = Cancellation::new().expect("cancel token");
        begin(&mut session, &cancel);
        insert(&mut session);
        let committed = snapshot(session.finish(0, 0).expect("finish"));
        assert_eq!(committed.policy[11], 1);
        result_tx.send(committed).expect("actual result delivery");
        assert_eq!(ack_rx.recv(), Err(mpsc::RecvError));
        cancel.request();
        let cancelled = snapshot(session.observe().expect("observe actual cancellation"));
        assert_eq!(cancelled.policy[11], 1);
        assert_eq!(cancelled.policy[7], 1);
        assert_eq!(
            snapshot(session.close().expect("physical close")).connection_live,
            0
        );
        let retained = session.try_destroy().expect_err("recipient did not ACK");
        assert_eq!(retained.error, BoundaryError(-8));
        drop(retained);
    });
    assert_eq!(
        result_rx
            .recv_timeout(Duration::from_secs(5))
            .expect("result")
            .policy[11],
        1
    );
    drop(ack_tx);
    worker.join().expect("owner exit");
    assert_eq!(released.load(Ordering::SeqCst), 0);
}

#[test]
fn dropped_live_session_does_not_release_the_guard() {
    let path = fixture("live-drop", "success_delivery");
    let released = Arc::new(AtomicUsize::new(0));
    drop(open(&path, Arc::clone(&released)));
    assert_eq!(released.load(Ordering::SeqCst), 0);
}

#[test]
fn failed_explicit_destroy_returns_the_same_guarded_session() {
    let path = fixture("destroy-retry", "success_delivery");
    let released = Arc::new(AtomicUsize::new(0));
    let session = open(&path, Arc::clone(&released));
    let retained = session
        .try_destroy()
        .expect_err("live resource remains owned");
    assert_eq!(retained.error, BoundaryError(-8));
    assert_eq!(released.load(Ordering::SeqCst), 0);
    let mut session = retained.session;
    assert_eq!(snapshot(session.close().expect("close")).connection_live, 0);
    drop(session.try_destroy().expect("closed resource"));
    assert_eq!(released.load(Ordering::SeqCst), 1);
}

#[test]
fn cancellation_token_crosses_threads_without_moving_sqlite_owner() {
    let path = fixture("remote-cancel", "success_delivery");
    let released = Arc::new(AtomicUsize::new(0));
    let mut session = open(&path, Arc::clone(&released));
    let cancel = Cancellation::new().expect("cancel token");
    begin(&mut session, &cancel);
    insert(&mut session);
    let remote = cancel.try_clone().expect("retain token");
    thread::spawn(move || remote.request())
        .join()
        .expect("actual remote request");
    let rolled_back = snapshot(session.finish(0, 0).expect("settle cancellation"));
    assert_eq!(rolled_back.policy[11], 4);
    assert_eq!(rolled_back.policy[7], 1);
    assert_eq!(rolled_back.transaction_active, 0);
    assert_eq!(snapshot(session.close().expect("close")).connection_live, 0);
    assert_eq!(released.load(Ordering::SeqCst), 0);
    snapshot(
        session
            .acknowledge_recipient()
            .expect("ACK observed cancellation"),
    );
    drop(session.try_destroy().expect("closed acknowledged resource"));
    assert_eq!(released.load(Ordering::SeqCst), 1);
}

#[test]
fn detached_raw_storage_classes_survive_session_and_guard_destruction() {
    let path = fixture("detached-row", "detached_storage_classes");
    let released = Arc::new(AtomicUsize::new(0));
    let mut session = open(&path, Arc::clone(&released));
    let cancel = Cancellation::new().expect("cancel token");
    begin(&mut session, &cancel);
    assert_eq!(
        snapshot(
            session
                .prepare(1, &[Bind::Text(b"L"), Bind::Integer(4097)])
                .expect("prepare")
        )
        .sqlite_rc,
        0
    );
    let mut stepped = session.step().expect("step");
    let row = stepped.row.take().expect("actual detached row");
    assert_eq!(snapshot(stepped).sqlite_rc, 100);
    snapshot(session.finalize().expect("finalize original statement"));
    snapshot(session.finish(0, 0).expect("settlement"));
    snapshot(session.acknowledge_recipient().expect("recipient ACK"));
    snapshot(session.close().expect("close actual database"));
    drop(session.try_destroy().expect("destroy actual session"));
    assert_eq!(released.load(Ordering::SeqCst), 1);
    assert_eq!(row.columns(), 10);
    assert_eq!(row.cell(2), Ok(Cell::Integer(i64::MAX)));
    assert_eq!(row.cell(3), Ok(Cell::Text(b"A\0B")));
    assert_eq!(row.cell(4), Ok(Cell::Blob(b"")));
    assert_eq!(row.cell(5), Ok(Cell::Null));
    assert_eq!(row.cell(6), Ok(Cell::RealBits(1.5_f64.to_bits())));
    assert_eq!(row.cell(7), Ok(Cell::Integer(i64::MIN)));
    assert_eq!(row.cell(8), Ok(Cell::Text(&[255, 254])));
    assert_eq!(row.cell(10), Err(BoundaryError(-1)));
}

#[test]
fn pre_open_creation_error_returns_original_guard_without_native_effect() {
    let released = Arc::new(AtomicUsize::new(0));
    let result = Session::create(
        Path::new("relative.sqlite"),
        [11, 12],
        [21, 22],
        Guard(Arc::clone(&released)),
    );
    let rejected = result.expect_err("relative path rejected before opening");
    assert_eq!(rejected.error, BoundaryError(-1));
    assert_eq!(released.load(Ordering::SeqCst), 0);
    drop(rejected.guard);
    assert_eq!(released.load(Ordering::SeqCst), 1);
}
