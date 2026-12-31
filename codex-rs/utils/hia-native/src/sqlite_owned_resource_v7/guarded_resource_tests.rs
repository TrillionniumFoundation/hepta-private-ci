use std::num::NonZeroU64;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use super::BeginMode;
use super::Cancellation;
use super::Outcome;
use super::ResourceGuard;
use super::Session;
use super::Snapshot;

#[derive(Debug)]
struct State {
    allowed: AtomicBool,
    fences: AtomicUsize,
    released: AtomicUsize,
    address: AtomicUsize,
    panic_once: AtomicBool,
}

impl State {
    fn open() -> Arc<Self> {
        Arc::new(Self {
            allowed: AtomicBool::new(true),
            fences: AtomicUsize::new(0),
            released: AtomicUsize::new(0),
            address: AtomicUsize::new(0),
            panic_once: AtomicBool::new(false),
        })
    }
}

#[derive(Debug)]
struct Guard {
    state: Arc<State>,
    fence_changes_permission: bool,
}

struct PanickingPayload;

impl Drop for PanickingPayload {
    fn drop(&mut self) {
        panic!("a caught payload must not cause another FFI unwind");
    }
}

impl ResourceGuard for Guard {
    fn commit_allowed(&self) -> bool {
        let address = std::ptr::from_ref(self) as usize;
        match self
            .state
            .address
            .compare_exchange(0, address, Ordering::SeqCst, Ordering::SeqCst)
        {
            Ok(_) => {}
            Err(before) => assert_eq!(before, address, "callback Box must remain stable"),
        }
        if self.state.panic_once.swap(false, Ordering::SeqCst) {
            std::panic::panic_any(PanickingPayload);
        }
        self.state.allowed.load(Ordering::SeqCst)
    }

    fn fence_unknown(&self) {
        self.state.fences.fetch_add(1, Ordering::SeqCst);
        if self.fence_changes_permission {
            self.state.allowed.store(false, Ordering::SeqCst);
        }
    }
}

impl Drop for Guard {
    fn drop(&mut self) {
        self.state.released.fetch_add(1, Ordering::SeqCst);
    }
}

fn fixture(name: &str) -> PathBuf {
    let root = PathBuf::from(std::env::var_os("HSO7_BOUNDARY_FIXTURES").expect("fixture root"));
    let path = root.join(format!("guarded-{name}-{}.sqlite", std::process::id()));
    assert!(!path.exists());
    std::fs::copy(root.join("success_delivery.sqlite"), &path).expect("closed fixture copy");
    path
}

fn result(outcome: Outcome, status: i32) -> Snapshot {
    assert_eq!(outcome.status, status);
    let result = outcome
        .effect
        .expect("actual effect")
        .snapshot()
        .expect("actual snapshot");
    assert_eq!(result.status, status);
    result
}

fn session(name: &str, state: &Arc<State>) -> Session<Guard> {
    Session::create_guarded(
        &fixture(name),
        [11, 12],
        [21, 22],
        Guard {
            state: Arc::clone(state),
            fence_changes_permission: true,
        },
    )
    .expect("guarded native resource")
}

#[test]
fn live_session_drop_fences_before_retaining_guard_and_rejects_another_open() {
    let state = State::open();
    let mut first = session("drop-first", &state);
    let opened = result(first.open().expect("first open"), 0);
    assert_eq!((opened.sqlite_rc, opened.connection_live), (0, 1));
    drop(first);
    assert!(!state.allowed.load(Ordering::SeqCst));
    assert_eq!(state.fences.load(Ordering::SeqCst), 1);
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    // Different owners have different Box addresses but the same live gate.
    state.address.store(0, Ordering::SeqCst);
    let mut second = session("drop-second", &state);
    let denied = result(second.open().expect("second open"), -5);
    assert_eq!(
        (denied.entered, denied.connection_live, denied.open_stage),
        (0, 0, 0)
    );
    drop(second.try_destroy().expect("never opened second owner"));
    assert_eq!(state.released.load(Ordering::SeqCst), 1);
    assert!(!state.allowed.load(Ordering::SeqCst));
}

#[test]
fn moving_session_keeps_callback_context_and_real_ack_release_order() {
    let state = State::open();
    let mut owner = session("move", &state);
    let opened = result(owner.open().expect("open"), 0);
    assert_eq!((opened.sqlite_rc, opened.connection_live), (0, 1));
    let address = state.address.load(Ordering::SeqCst);
    let mut moved = vec![owner].pop().expect("move actual Rust owner");
    let cancel = Cancellation::new().expect("token");
    let begun = result(
        moved
            .begin(
                NonZeroU64::new(1).expect("operation"),
                BeginMode::Immediate,
                &cancel,
            )
            .expect("begin"),
        0,
    );
    assert_eq!(begun.transaction_active, 1);
    let committed = result(moved.finish(0, 0).expect("finish"), 0);
    assert_eq!(
        (
            committed.sqlite_rc,
            committed.policy[11],
            committed.policy[18]
        ),
        (0, 1, 0)
    );
    let (send, receive) = std::sync::mpsc::sync_channel(1);
    send.send(committed).expect("actual result send");
    assert_eq!(receive.recv().expect("actual result receive").policy[11], 1);
    let acknowledged = result(
        moved.acknowledge_recipient().expect("ack received result"),
        0,
    );
    assert_eq!(acknowledged.policy[18], 1);
    let closed = result(moved.close().expect("close"), 0);
    assert_eq!((closed.sqlite_rc, closed.connection_live), (0, 0));
    drop(moved.try_destroy().expect("confirmed destruction"));
    assert_eq!(state.address.load(Ordering::SeqCst), address);
    assert_eq!(state.released.load(Ordering::SeqCst), 1);
    assert_eq!(state.fences.load(Ordering::SeqCst), 0);
    assert!(state.allowed.load(Ordering::SeqCst));
}

#[test]
fn caught_callback_and_panicking_payload_cannot_unwind_through_c() {
    let state = State::open();
    state.panic_once.store(true, Ordering::SeqCst);
    let mut owner = session("callback-panic", &state);
    let denied = result(owner.open().expect("callback caught by boundary"), -6);
    assert_eq!(
        (
            denied.entered,
            denied.connection_live,
            denied.host_quarantine
        ),
        (0, 0, 1)
    );
    assert!(!state.allowed.load(Ordering::SeqCst));
    assert_eq!(state.fences.load(Ordering::SeqCst), 1);
    let retained = owner
        .try_destroy()
        .expect_err("quarantined owner remains retained");
    drop(retained);
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
    assert_eq!(state.fences.load(Ordering::SeqCst), 2);
}

#[test]
fn a_fence_that_does_not_close_the_same_gate_is_never_confirmed() {
    let state = State::open();
    let mut owner = Session::create_guarded(
        &fixture("dishonest-fence"),
        [11, 12],
        [21, 22],
        Guard {
            state: Arc::clone(&state),
            fence_changes_permission: false,
        },
    )
    .expect("create");
    assert_eq!(result(owner.open().expect("open"), 0).connection_live, 1);
    let cancel = Cancellation::new().expect("token");
    assert_eq!(
        result(
            owner
                .begin(
                    NonZeroU64::new(1).expect("operation"),
                    BeginMode::Immediate,
                    &cancel
                )
                .expect("begin"),
            0
        )
        .transaction_active,
        1
    );
    cancel.request();
    let denied = result(owner.finish(0, 0).expect("actual fence failure"), -6);
    assert_eq!(
        (
            denied.host_quarantine,
            denied.transaction_active,
            denied.transitions
        ),
        (1, 1, 0)
    );
    assert!(state.allowed.load(Ordering::SeqCst));
    assert!(state.fences.load(Ordering::SeqCst) > 0);
    drop(
        owner
            .try_destroy()
            .expect_err("cannot retire this unknown owner"),
    );
    assert_eq!(state.released.load(Ordering::SeqCst), 0);
}
