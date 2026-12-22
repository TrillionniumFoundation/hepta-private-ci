use std::io;
use std::os::fd::AsRawFd;
use std::os::unix::fs::PermissionsExt;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;
use std::path::Path;
use std::process::Command;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::thread;

use super::super::RetainedFiles;
use super::super::retry_retained_resources;
use super::BoundStartFailure;
use super::BoundaryError;
use super::Cancellation;
use super::FileBindingError;
use super::Guard;
use super::ResourceGuard;
use super::Session;
use super::State;
use super::begin;
use super::fixture;
use super::insert;
use super::open;
use super::result;

fn incident(path: &Path, state: &Arc<State>) -> RetainedFiles<Guard> {
    let invalid = path.with_extension("invalid");
    std::fs::write(&invalid, b"invalid database header").expect("bad header fixture");
    std::fs::set_permissions(&invalid, std::fs::Permissions::from_mode(0o600))
        .expect("private invalid database");
    match Session::create_bound_guarded(&invalid, [11, 12], [31, 32], Guard(Arc::clone(state))) {
        Err(BoundStartFailure::Retained {
            error: FileBindingError::Native(code),
            resource,
        }) => {
            assert_eq!(code, 1802); // SQLITE_IOERR_FSTAT, after native descriptors exist.
            assert!(!state.allowed.load(Ordering::SeqCst));
            resource
        }
        other => panic!("expected actual retained construction incident: {other:?}"),
    }
}

fn finish_rollback(mut session: Session<Guard>) {
    let (rolled_back, _) = result(session.finish(3, 77).expect("actual rollback"), 0);
    assert_eq!(
        (rolled_back.policy[11], rolled_back.transaction_active),
        (2, 0)
    );
    assert_eq!(
        result(session.close().expect("physical close"), 0)
            .0
            .connection_live,
        0
    );
    assert_eq!(
        result(session.acknowledge_recipient().expect("recipient ACK"), 0)
            .0
            .policy[18],
        1
    );
    drop(session.try_destroy().expect("real owner release"));
}

#[test]
fn construction_busy_keeps_retryable_handle_and_same_guard() {
    let path = fixture("retained-retry");
    let state = State::new();
    let mut owner = open(&path, &state);
    let cancel = Cancellation::new().expect("token");
    begin(&mut owner, &cancel);
    let retained = incident(&path, &state);
    let busy = retained
        .try_release()
        .expect_err("other owner remains registered");
    assert_eq!(busy.error, BoundaryError(5));
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    assert!(!state.allowed.load(Ordering::SeqCst));
    finish_rollback(owner);
    assert_eq!(state.released.load(Ordering::SeqCst), 1);
    drop(
        busy.retained
            .try_release()
            .expect("same retained binding after physical owner release"),
    );
    assert_eq!(state.released.load(Ordering::SeqCst), 2);
    assert!(!state.allowed.load(Ordering::SeqCst));
    assert!(retry_retained_resources().queue_is_drained());
}

#[test]
fn panic_drops_construction_error_into_owned_queue_until_actual_close() {
    let path = fixture("retained-unwind");
    let state = State::new();
    let mut owner = open(&path, &state);
    let cancel = Cancellation::new().expect("token");
    begin(&mut owner, &cancel);
    let unwound = catch_unwind(AssertUnwindSafe(|| {
        let _retained = incident(&path, &state);
        panic!("fixture caller unwind after actual construction failure");
    }));
    assert!(unwound.is_err());
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    let pending = retry_retained_resources();
    assert_eq!(pending.pending, 1);
    assert_eq!(pending.errors, vec![BoundaryError(5)]);
    assert!(!pending.queue_is_drained());
    finish_rollback(owner);
    assert_eq!(state.released.load(Ordering::SeqCst), 1);
    assert!(retry_retained_resources().queue_is_drained());
    assert_eq!(state.released.load(Ordering::SeqCst), 2);
    assert!(!state.allowed.load(Ordering::SeqCst));
}

#[test]
fn thread_exit_with_unresolved_resources_retains_handles_and_guards_permanently() {
    let path = fixture("retained-thread-exit");
    let state = State::new();
    let before = retry_retained_resources();
    assert!(before.queue_is_drained());
    let observed = Arc::clone(&state);
    thread::spawn(move || {
        let mut owner = open(&path, &observed);
        let cancel = Cancellation::new().expect("token");
        begin(&mut owner, &cancel);
        drop(incident(&path, &observed));
        assert_eq!(retry_retained_resources().pending, 1);
        // No fabricated rollback/close/ACK. This deliberate owner loss is a
        // permanent HOLD, even after the creating OS thread actually exits.
        drop(owner);
        let pending = retry_retained_resources();
        assert_eq!(pending.pending, 2);
        assert!(!pending.queue_is_drained());
    })
    .join()
    .expect("owner thread exited");
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    assert!(!state.allowed.load(Ordering::SeqCst));
    let after = retry_retained_resources();
    assert_eq!(after.pending, 0);
    assert_eq!(after.permanent_holds, before.permanent_holds + 2);
    assert!(!after.queue_is_drained());
}

#[test]
fn dropped_committed_owner_does_not_fabricate_recipient_ack() {
    let path = fixture("retained-commit");
    let state = State::new();
    let mut owner = open(&path, &state);
    let cancel = Cancellation::new().expect("token");
    begin(&mut owner, &cancel);
    insert(&mut owner);
    let (committed, _) = result(owner.finish(0, 0).expect("actual COMMIT"), 0);
    assert_eq!((committed.policy[11], committed.policy[18]), (1, 0));
    assert_eq!(
        result(owner.close().expect("actual physical close"), 0)
            .0
            .connection_live,
        0
    );
    drop(owner);
    assert!(!state.allowed.load(Ordering::SeqCst));
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    let pending = retry_retained_resources();
    assert_eq!(pending.pending, 1);
    assert_eq!(pending.errors, vec![BoundaryError(-8)]);
    assert!(!pending.queue_is_drained());
    // The immutable observation remains Committed; retirement never submits
    // compensating rollback, another COMMIT, or an invented delivery ACK.
    assert_eq!((committed.policy[11], committed.policy[18]), (1, 0));
}

#[test]
fn bound_duplicate_owner_keeps_real_child_observed_posix_locks() {
    const CHILD: &str = "HSO7_BOUND_LOCK_PROBE";
    if let Some(path) = std::env::var_os(CHILD) {
        let file = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(path)
            .expect("child file");
        // SAFETY: every field of the POSIX integer-only flock accepts zero.
        let mut lock: libc::flock = unsafe { std::mem::zeroed() };
        lock.l_type = libc::F_WRLCK as _;
        lock.l_whence = libc::SEEK_SET as _;
        lock.l_start = 0x4000_0002;
        lock.l_len = 510;
        // SAFETY: this separate process owns its fd and supplies a valid flock.
        let rc = unsafe { libc::fcntl(file.as_raw_fd(), libc::F_SETLK, &lock) };
        assert_eq!(
            rc, -1,
            "duplicate rejection must preserve the actual owner lock"
        );
        assert!(matches!(
            io::Error::last_os_error().raw_os_error(),
            Some(libc::EACCES) | Some(libc::EAGAIN)
        ));
        return;
    }
    let path = fixture("duplicate-lock");
    let state = State::new();
    let mut owner = open(&path, &state);
    let cancel = Cancellation::new().expect("token");
    begin(&mut owner, &cancel);
    match Session::create_bound_guarded(&path, [11, 12], [21, 22], Guard(Arc::clone(&state))) {
        Err(BoundStartFailure::Released {
            error: FileBindingError::Native(14),
            guard,
        }) => drop(guard),
        other => panic!("duplicate must be rejected before opening any file: {other:?}"),
    }
    assert_eq!(state.released.load(Ordering::SeqCst), 1);
    assert!(state.allowed.load(Ordering::SeqCst));
    let module = module_path!().split_once("::").expect("crate prefix").1;
    let name = format!("{module}::bound_duplicate_owner_keeps_real_child_observed_posix_locks");
    let output = Command::new(std::env::current_exe().expect("current actual test ELF"))
        .args(["--exact", &name, "--nocapture", "--test-threads=1"])
        .env(CHILD, &path)
        .output()
        .expect("real child process");
    assert!(
        output.status.success(),
        "child failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let stdout = String::from_utf8(output.stdout).expect("child output");
    assert!(stdout.contains(&format!("test {name} ... ok")), "{stdout}");
    assert!(stdout.contains("1 passed; 0 failed; 0 ignored"), "{stdout}");
    finish_rollback(owner);
    assert_eq!(state.released.load(Ordering::SeqCst), 2);
}

struct Reentry {
    fence_armed: AtomicBool,
    drop_armed: AtomicBool,
    calls: AtomicUsize,
    unavailable: AtomicUsize,
    false_drain: AtomicBool,
}

impl Reentry {
    fn observe(&self) {
        let nested = retry_retained_resources();
        self.calls.fetch_add(1, Ordering::SeqCst);
        if nested.thread_unavailable {
            self.unavailable.fetch_add(1, Ordering::SeqCst);
        }
        if nested.queue_is_drained() {
            self.false_drain.store(true, Ordering::SeqCst);
        }
    }
}

struct ReentrantGuard {
    original: Guard,
    observed: Arc<Reentry>,
}

impl ResourceGuard for ReentrantGuard {
    fn commit_allowed(&self) -> bool {
        self.original.commit_allowed()
    }
    fn fence_unknown(&self) {
        self.original.fence_unknown();
        if self.observed.fence_armed.swap(false, Ordering::SeqCst) {
            self.observed.observe();
        }
    }
}

impl Drop for ReentrantGuard {
    fn drop(&mut self) {
        if self.observed.drop_armed.swap(false, Ordering::SeqCst) {
            self.observed.observe();
        }
    }
}

#[test]
fn reentrant_fence_and_guard_drop_cannot_report_the_inflight_batch_drained() {
    let path = fixture("retained-reentry");
    let state = State::new();
    let mut owner = open(&path, &state);
    let cancel = Cancellation::new().expect("token");
    begin(&mut owner, &cancel);
    let probe = Arc::new(Reentry {
        fence_armed: AtomicBool::new(false),
        drop_armed: AtomicBool::new(false),
        calls: AtomicUsize::new(0),
        unavailable: AtomicUsize::new(0),
        false_drain: AtomicBool::new(false),
    });
    let invalid = path.with_extension("invalid");
    std::fs::write(&invalid, b"invalid database header").expect("bad header fixture");
    std::fs::set_permissions(&invalid, std::fs::Permissions::from_mode(0o600))
        .expect("private fixture");
    let guard = ReentrantGuard {
        original: Guard(Arc::clone(&state)),
        observed: Arc::clone(&probe),
    };
    match Session::create_bound_guarded(&invalid, [11, 12], [31, 32], guard) {
        Err(BoundStartFailure::Retained { resource, .. }) => drop(resource),
        other => panic!("expected actual construction incident: {other:?}"),
    }
    probe.fence_armed.store(true, Ordering::SeqCst);
    let blocked = retry_retained_resources();
    assert_eq!(
        (blocked.pending, probe.calls.load(Ordering::SeqCst)),
        (1, 1)
    );
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    finish_rollback(owner);
    probe.drop_armed.store(true, Ordering::SeqCst);
    assert!(retry_retained_resources().queue_is_drained());
    assert_eq!(probe.calls.load(Ordering::SeqCst), 2);
    assert_eq!(probe.unavailable.load(Ordering::SeqCst), 2);
    assert!(
        !probe.false_drain.load(Ordering::SeqCst),
        "in-flight resource batch reported as drained"
    );
    assert_eq!(state.released.load(Ordering::SeqCst), 2);
}
