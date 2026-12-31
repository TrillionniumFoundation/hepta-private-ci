use std::num::NonZeroU64;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use super::Cancellation;
use super::Cell;
use super::Outcome;
use super::ProfileError;
use super::ProfileField;
use super::ResourceGuard;
use super::Session;
use super::Snapshot;

struct Guard(Arc<AtomicBool>);

impl ResourceGuard for Guard {
    fn commit_allowed(&self) -> bool {
        self.0.load(Ordering::SeqCst)
    }

    fn fence_unknown(&self) {
        self.0.store(/*val*/ false, Ordering::SeqCst);
    }
}

fn open(name: &str, seed: &str) -> Session<Guard> {
    let root = PathBuf::from(std::env::var_os("HSO7_BOUNDARY_FIXTURES").expect("fixture root"));
    let directory = root.join(format!("profile-{name}-{}", std::process::id()));
    std::fs::DirBuilder::new()
        .mode(0o700)
        .create(&directory)
        .expect("private directory");
    let path = directory.join("state.sqlite");
    assert!(!path.exists());
    std::fs::copy(root.join(format!("{seed}.sqlite")), &path).expect("closed seed");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600)).expect("private file");
    let mut session = Session::create_bound_guarded(
        &path,
        [11, 12],
        [21, 22],
        Guard(Arc::new(AtomicBool::new(/*v*/ true))),
    )
    .expect("actual bound owner");
    let opened = snapshot(session.open().expect("open"));
    assert_eq!(opened.sqlite_rc, 0);
    assert_eq!(opened.connection_live, 1);
    session
}

fn snapshot(outcome: Outcome) -> Snapshot {
    assert_eq!(outcome.status, 0);
    let result = outcome
        .effect
        .expect("detached effect")
        .snapshot()
        .expect("snapshot");
    assert_eq!(result.status, 0);
    result
}

fn close(mut session: Session<Guard>) {
    assert_eq!(snapshot(session.close().expect("close")).connection_live, 0);
    drop(session.try_destroy().expect("physical release"));
}

#[test]
fn actual_bound_profile_rows_survive_owner_destruction() {
    let mut session = open("detached-profile", "success_delivery");
    let observed = session.read_profile();
    assert_eq!(observed.require_wal_full(), Ok(()));
    close(session);
    assert_eq!(observed.require_wal_full(), Ok(()));
    let journal = observed.journal_mode.expect("journal effect");
    let row = journal.row.expect("journal row");
    assert_eq!(row.cell(/*index*/ 0).expect("mode"), Cell::Text(b"wal"));
    let synchronous = observed
        .synchronous
        .expect("second call")
        .expect("sync effect");
    assert_eq!(
        synchronous
            .row
            .expect("sync row")
            .cell(/*index*/ 0)
            .expect("sync"),
        Cell::Integer(2)
    );
}

#[test]
fn currentness_keeps_deferred_ack_and_original_detached_chain_types() {
    let mut session = open("currentness", "detached_storage_classes");
    assert_eq!(session.read_profile().require_wal_full(), Ok(()));
    let cancel = Cancellation::new().expect("cancel");
    let begun = session
        .begin_currentness(NonZeroU64::new(1).expect("id"), &cancel)
        .expect("begin");
    let effect = begun.effect.as_ref().expect("begin effect");
    assert_eq!(
        effect.transition(/*index*/ 0).expect("actual begin").action,
        2
    );
    assert_eq!(
        effect
            .snapshot()
            .expect("begin snapshot")
            .transaction_active,
        1
    );
    assert_eq!(
        snapshot(session.prepare_current_lease_chain(b"L").expect("chain")).sqlite_rc,
        0
    );
    let row = session.step().expect("row").row.expect("actual chain row");
    assert_eq!(row.columns(), 10);
    assert_eq!(row.cell(/*index*/ 0).expect("sequence"), Cell::Integer(1));
    assert_eq!(
        row.cell(/*index*/ 2).expect("generation"),
        Cell::Integer(i64::MAX)
    );
    assert_eq!(row.cell(/*index*/ 5).expect("authority epoch"), Cell::Null);
    assert_eq!(
        row.cell(/*index*/ 6).expect("owner epoch"),
        Cell::RealBits(1.5_f64.to_bits())
    );
    assert_eq!(snapshot(session.step().expect("done")).sqlite_rc, 101);
    assert_eq!(
        snapshot(session.finalize().expect("finalize")).finalize_rc,
        0
    );
    // The original fixture deliberately has invalid domain storage classes.
    // The caller retains that rejection; resource cleanup cannot make it valid.
    let rejected = session
        .finish(/*error_kind*/ 3, /*error_code*/ 44)
        .expect("rollback");
    let effect = rejected.effect.as_ref().expect("rollback effect");
    assert_eq!(
        effect
            .transition(/*index*/ 0)
            .expect("actual rollback")
            .action,
        5
    );
    assert_eq!(
        effect.snapshot().expect("rollback state").policy[12..14],
        [3, 44]
    );
    assert_eq!(
        snapshot(session.acknowledge_recipient().expect("actual recipient")).policy[18],
        1
    );
    close(session);
    assert_eq!(
        row.cell(/*index*/ 2).expect("retained generation"),
        Cell::Integer(i64::MAX)
    );
}

#[test]
fn profile_cannot_cross_active_transaction_or_unacknowledged_result() {
    let mut session = open("phase-admission", "success_delivery");
    assert_eq!(session.read_profile().require_wal_full(), Ok(()));
    let cancel = Cancellation::new().expect("cancel");
    assert_eq!(
        snapshot(
            session
                .begin_currentness(NonZeroU64::new(1).expect("id"), &cancel)
                .expect("begin")
        )
        .transaction_active,
        1
    );
    let active = session.read_profile();
    assert_eq!(
        active.require_wal_full(),
        Err(ProfileError::Native(ProfileField::JournalMode, -5))
    );
    assert!(active.synchronous.is_none());
    assert_eq!(
        snapshot(
            session
                .finish(/*error_kind*/ 0, /*error_code*/ 0)
                .expect("commit")
        )
        .policy[11],
        1
    );
    let pending = session.read_profile();
    assert_eq!(
        pending.require_wal_full(),
        Err(ProfileError::Native(ProfileField::JournalMode, -5))
    );
    assert!(pending.synchronous.is_none());
    assert_eq!(
        snapshot(session.acknowledge_recipient().expect("recipient")).policy[18],
        1
    );
    assert_eq!(session.read_profile().require_wal_full(), Ok(()));
    close(session);
}
