use std::num::NonZeroU64;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

use super::BeginMode;
use super::Bind;
use super::BoundStartFailure;
use super::BoundaryError;
use super::Cancellation;
use super::FileBindingError;
use super::FileResult;
use super::Outcome;
use super::ResourceGuard;
use super::Session;
use super::Snapshot;

#[derive(Debug)]
struct State {
    allowed: AtomicBool,
    released: AtomicUsize,
}

impl State {
    fn new() -> Arc<Self> {
        Arc::new(Self {
            allowed: AtomicBool::new(true),
            released: AtomicUsize::new(0),
        })
    }
}

#[derive(Debug)]
struct Guard(Arc<State>);

impl ResourceGuard for Guard {
    fn commit_allowed(&self) -> bool {
        self.0.allowed.load(Ordering::SeqCst)
    }
    fn fence_unknown(&self) {
        self.0.allowed.store(false, Ordering::SeqCst);
    }
}

impl Drop for Guard {
    fn drop(&mut self) {
        self.0.released.fetch_add(1, Ordering::SeqCst);
    }
}

fn fixture(name: &str) -> PathBuf {
    let root = PathBuf::from(std::env::var_os("HSO7_BOUNDARY_FIXTURES").expect("fixture root"));
    let directory = root.join(format!("bound-{name}-{}", std::process::id()));
    std::fs::DirBuilder::new()
        .mode(0o700)
        .create(&directory)
        .expect("private directory");
    let path = directory.join("state.sqlite");
    std::fs::copy(root.join("success_delivery.sqlite"), &path).expect("closed fixture copy");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600)).expect("private file");
    path
}

fn result(outcome: Outcome, status: i32) -> (Snapshot, FileResult) {
    assert_eq!(outcome.status, status);
    let effect = outcome.effect.expect("actual detached effect");
    let snapshot = effect.snapshot().expect("snapshot");
    assert_eq!(snapshot.status, status);
    let files = effect.files().expect("detached identity");
    assert_eq!(files.bound, 1);
    (snapshot, files)
}

fn open(path: &Path, state: &Arc<State>) -> Session<Guard> {
    let mut session =
        Session::create_bound_guarded(path, [11, 12], [21, 22], Guard(Arc::clone(state)))
            .expect("bound owner");
    let (snapshot, files) = result(session.open().expect("open"), 0);
    assert_eq!(
        (
            snapshot.sqlite_rc,
            snapshot.connection_live,
            snapshot.policy_initialized
        ),
        (0, 1, 1)
    );
    assert_eq!(
        (
            files.before_status,
            files.after_status,
            files.persist_rc,
            files.persist_value
        ),
        (0, 0, 0, 1)
    );
    session
}

fn begin(session: &mut Session<Guard>, cancel: &Cancellation) {
    let (snapshot, _) = result(
        session
            .begin(
                NonZeroU64::new(1).expect("operation"),
                BeginMode::Immediate,
                cancel,
            )
            .expect("BEGIN"),
        0,
    );
    assert_eq!(snapshot.transaction_active, 1);
}

fn insert(session: &mut Session<Guard>) {
    let zero = b"0000000000000000000000000000000000000000000000000000000000000000";
    let binds = [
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
        result(session.prepare(10, &binds).expect("prepare"), 0)
            .0
            .sqlite_rc,
        0
    );
    assert_eq!(result(session.step().expect("step"), 0).0.sqlite_rc, 101);
    assert_eq!(
        result(session.finalize().expect("finalize"), 0)
            .0
            .statement_live,
        0
    );
}

#[test]
fn bound_real_files_keep_identity_and_wait_for_recipient_ack() {
    let path = fixture("ack");
    let state = State::new();
    let observed = Arc::clone(&state);
    let (result_tx, result_rx) = mpsc::sync_channel(0);
    let (ack_tx, ack_rx) = mpsc::sync_channel(0);
    let worker = thread::spawn(move || {
        let mut session = open(&path, &observed);
        let cancel = Cancellation::new().expect("token");
        begin(&mut session, &cancel);
        insert(&mut session);
        let (committed, files) = result(session.finish(0, 0).expect("commit"), 0);
        assert_eq!(
            (
                committed.policy[11],
                files.after.present,
                files.after.sqlite_present
            ),
            (1, 15, 14)
        );
        let parent = path.parent().expect("parent").to_path_buf();
        let names = [
            parent,
            path.clone(),
            PathBuf::from(format!("{}-wal", path.display())),
            PathBuf::from(format!("{}-shm", path.display())),
        ];
        for (index, name) in names.into_iter().enumerate() {
            let info = std::fs::metadata(name).expect("namespace metadata");
            assert_eq!(
                (files.after.device[index], files.after.inode[index]),
                (info.dev(), info.ino())
            );
        }
        assert_eq!(
            result(session.close().expect("physical close"), 0)
                .0
                .connection_live,
            0
        );
        let retained = session.try_destroy().expect_err("no recipient ACK");
        assert_eq!(retained.error, BoundaryError(-8));
        let mut session = retained.session;
        result_tx.send(committed).expect("deliver actual result");
        ack_rx
            .recv_timeout(Duration::from_secs(5))
            .expect("receive actual ACK");
        assert_eq!(
            result(session.acknowledge_recipient().expect("record ACK"), 0)
                .0
                .policy[18],
            1
        );
        drop(session.try_destroy().expect("confirmed destruction"));
        let mut reopened = open(&path, &observed);
        assert_eq!(
            result(reopened.close().expect("close reopened owner"), 0)
                .0
                .connection_live,
            0
        );
        drop(reopened.try_destroy().expect("reopened resource release"));
    });
    assert_eq!(
        result_rx
            .recv_timeout(Duration::from_secs(5))
            .expect("result")
            .policy[11],
        1
    );
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    ack_tx.send(()).expect("real recipient ACK");
    worker.join().expect("owner exited");
    assert_eq!(state.released.load(Ordering::SeqCst), 2);
    assert!(state.allowed.load(Ordering::SeqCst));
}

#[test]
fn bound_cancel_rolls_back_before_close_and_does_not_release_before_ack() {
    let path = fixture("cancel");
    let state = State::new();
    let mut session = open(&path, &state);
    let cancel = Cancellation::new().expect("token");
    begin(&mut session, &cancel);
    insert(&mut session);
    cancel.request();
    let (rolled_back, files) = result(session.finish(0, 0).expect("finish cancellation"), 0);
    assert_eq!(
        (
            rolled_back.policy[11],
            rolled_back.transaction_active,
            files.after_status
        ),
        (4, 0, 0)
    );
    assert!(!state.allowed.load(Ordering::SeqCst));
    assert_eq!(
        result(session.close().expect("physical close"), 0)
            .0
            .connection_live,
        0
    );
    let mut session = session.try_destroy().expect_err("ACK not received").session;
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    assert_eq!(
        result(session.acknowledge_recipient().expect("ACK"), 0)
            .0
            .policy[18],
        1
    );
    drop(
        session
            .try_destroy()
            .expect("release after actual rollback/close/ACK"),
    );
    assert_eq!(state.released.load(Ordering::SeqCst), 1);
    assert!(!state.allowed.load(Ordering::SeqCst));
}

#[test]
fn bound_namespace_replacement_denies_open_and_retains_guard_after_close() {
    let path = fixture("replacement");
    let state = State::new();
    let mut session =
        Session::create_bound_guarded(&path, [11, 12], [21, 22], Guard(Arc::clone(&state)))
            .expect("bind actual file");
    std::fs::rename(&path, path.with_extension("saved")).expect("replace namespace after binding");
    let marker = b"a different file must not become the database";
    std::fs::write(&path, marker).expect("replacement");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))
        .expect("private replacement");
    let (denied, files) = result(session.open().expect("actual open call"), -9);
    assert_eq!(
        (
            denied.entered,
            denied.connection_live,
            denied.policy_initialized
        ),
        (0, 0, 0)
    );
    assert_ne!(files.before_status, 0);
    assert!(!state.allowed.load(Ordering::SeqCst));
    assert_eq!(
        result(session.close().expect("cleanup"), -9)
            .0
            .connection_live,
        0
    );
    drop(
        session
            .try_destroy()
            .expect_err("unknown identity remains retained"),
    );
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    assert_eq!(std::fs::read(path).expect("foreign file remains"), marker);
}

#[test]
fn bound_symlink_is_rejected_without_opening_sqlite_or_consuming_guard() {
    let path = fixture("symlink");
    let state = State::new();
    let link = path.with_extension("link");
    std::os::unix::fs::symlink(&path, &link).expect("fixture symlink");
    let failure =
        Session::create_bound_guarded(&link, [11, 12], [21, 22], Guard(Arc::clone(&state)))
            .expect_err("no symlink follow");
    match failure {
        BoundStartFailure::Released {
            error: FileBindingError::Native(error),
            guard,
        } => {
            assert_eq!(error, 14);
            assert_eq!(state.released.load(Ordering::SeqCst), 0);
            drop(guard);
        }
        other => panic!("unexpected rejection: {other:?}"),
    }
    assert_eq!(state.released.load(Ordering::SeqCst), 1);
    assert!(state.allowed.load(Ordering::SeqCst));
}

#[path = "bound_lifetime_tests.rs"]
mod lifetime;

#[test]
fn closed_shared_gate_rejects_before_missing_path_can_be_opened() {
    let path = fixture("closed-gate").with_extension("absent");
    let state = State::new();
    state.allowed.store(false, Ordering::SeqCst);
    match Session::create_bound_guarded(&path, [11, 12], [21, 22], Guard(Arc::clone(&state))) {
        Err(BoundStartFailure::Released {
            error: FileBindingError::Boundary(error),
            guard,
        }) => {
            assert_eq!(error, BoundaryError(-5));
            drop(guard);
        }
        other => panic!("gate must reject before path I/O: {other:?}"),
    }
    assert!(!path.exists());
    assert_eq!(state.released.load(Ordering::SeqCst), 1);
}
