use super::index_tests::FixedObserver;
use super::index_tests::ManualClock;
use super::*;
use crate::CapacityObservationError;
use crate::TrustedCapacityObservationV1;
use pretty_assertions::assert_eq;
use std::sync::atomic::Ordering;

thread_local! {
    static FAIL_AFTER_ALLOCATION: std::cell::RefCell<Option<String>> = const {
        std::cell::RefCell::new(None)
    };
}

pub(super) fn fail_after_allocation_index(operation_id: &str) -> std::io::Result<()> {
    let triggered = FAIL_AFTER_ALLOCATION.with(|failpoint| {
        let mut requested = failpoint.borrow_mut();
        if requested.as_deref() == Some(operation_id) {
            *requested = None;
            true
        } else {
            false
        }
    });
    if triggered {
        Err(std::io::Error::other(
            "injected stop after permanent allocation identity",
        ))
    } else {
        Ok(())
    }
}

#[derive(Debug)]
struct UnavailableObserver;

impl FleetCapacityObserverV1 for UnavailableObserver {
    fn observe(
        &self,
        _now_ms: u64,
    ) -> Result<TrustedCapacityObservationV1, CapacityObservationError> {
        Err(CapacityObservationError::InvalidObservation)
    }
}

#[derive(Debug)]
struct ReplayClock(std::sync::atomic::AtomicBool);

impl FleetClock for ReplayClock {
    fn now_unix_ms(&self) -> Result<u64, crate::FleetClockError> {
        if self.0.load(Ordering::SeqCst) {
            Ok(2_000)
        } else {
            Err(crate::FleetClockError::Unavailable)
        }
    }
}

#[test]
fn strict_open_never_initializes_or_resets_missing_generations() {
    let directory = tempfile::tempdir().expect("state root");
    let root = directory.path();
    let clock = Arc::new(ManualClock::new(2_000));
    assert!(DurableFleetOwner::open_supervisor_state_root(root, clock.clone()).is_err());
    assert_eq!(std::fs::read_dir(root).expect("read root").count(), 0);

    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(root, clock.clone()).expect("create");
    owner
        .refresh_capacity("capacity", &FixedObserver)
        .expect("capacity");
    drop(owner);
    let core_root = root.join(CORE_STATE_DIRECTORY);
    for entry in std::fs::read_dir(&core_root).expect("generations") {
        let entry = entry.expect("generation entry");
        if entry
            .file_name()
            .to_string_lossy()
            .starts_with("generation-")
        {
            std::fs::remove_file(entry.path()).expect("simulate missing durable generations");
        }
    }
    assert!(matches!(
        DurableFleetOwner::open_supervisor_state_root(root, clock.clone()),
        Err(DurableFleetError::MissingState)
    ));
    assert!(DurableFleetOwner::create_supervisor_state_root(root, clock).is_err());
    assert_eq!(
        std::fs::read_dir(core_root).expect("core remains").count(),
        2
    );
    assert!(index_path(&root.join(OPERATION_INDEX_DIRECTORY), "capacity").is_file());
}

#[test]
fn strict_open_rejects_a_missing_index_directory_without_recreating_it() {
    let directory = tempfile::tempdir().expect("state root");
    let root = directory.path();
    let clock = Arc::new(ManualClock::new(2_000));
    let owner =
        DurableFleetOwner::create_supervisor_state_root(root, clock.clone()).expect("create");
    let original = owner.state().content_sha256.clone();
    drop(owner);
    std::fs::remove_dir(root.join(OPERATION_INDEX_DIRECTORY)).expect("remove empty index");
    assert!(DurableFleetOwner::open_supervisor_state_root(root, clock.clone()).is_err());
    assert!(DurableFleetOwner::create_supervisor_state_root(root, clock).is_err());
    assert!(!root.join(OPERATION_INDEX_DIRECTORY).exists());
    let state: DurableFleetStateV1 = serde_json::from_slice(
        &std::fs::read(
            root.join(CORE_STATE_DIRECTORY)
                .join("generation-00000000000000000000.json"),
        )
        .expect("read unchanged state"),
    )
    .expect("state");
    assert_eq!(state.content_sha256, original);
}

#[test]
fn durable_head_rejects_fallback_to_an_older_remaining_generation() {
    let directory = tempfile::tempdir().expect("state root");
    let root = directory.path();
    let clock = Arc::new(ManualClock::new(2_000));
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(root, clock.clone()).expect("create");
    owner
        .refresh_capacity("acknowledged", &FixedObserver)
        .expect("acknowledged commit");
    drop(owner);
    let core_root = root.join(CORE_STATE_DIRECTORY);
    let head_before = std::fs::read(core_root.join("head-v2.json")).expect("durable head");
    std::fs::remove_file(core_root.join("generation-00000000000000000001.json"))
        .expect("simulate missing acknowledged generation");
    assert!(
        core_root
            .join("generation-00000000000000000000.json")
            .exists()
    );
    assert!(matches!(
        DurableFleetOwner::open_supervisor_state_root(root, clock),
        Err(DurableFleetError::CorruptState)
    ));
    assert_eq!(
        std::fs::read(core_root.join("head-v2.json")).expect("head unchanged"),
        head_before
    );
}

#[test]
fn stale_handle_replays_before_observing_a_changed_clock_or_host() {
    let directory = tempfile::tempdir().expect("state root");
    let clock = Arc::new(ManualClock::new(2_000));
    let mut first =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), clock.clone())
            .expect("create");
    let mut stale = DurableFleetOwner::open_supervisor_state_root(directory.path(), clock.clone())
        .expect("second handle");
    let receipt = first
        .refresh_capacity("capacity-once", &FixedObserver)
        .expect("commit once");
    clock.set(3_000);
    let replay = stale
        .refresh_capacity("capacity-once", &UnavailableObserver)
        .expect("permanent replay");
    assert_eq!(replay, receipt);
    assert_eq!(stale.state().generation, 1);
}

#[test]
fn permanent_replay_does_not_require_a_new_clock_observation() {
    let directory = tempfile::tempdir().expect("state root");
    let clock = Arc::new(ReplayClock(std::sync::atomic::AtomicBool::new(true)));
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), clock.clone())
            .expect("create");
    let original = owner
        .refresh_capacity("capacity-once", &FixedObserver)
        .expect("commit once");
    clock.0.store(false, Ordering::SeqCst);
    drop(owner);
    let mut reopened = DurableFleetOwner::open_supervisor_state_root(directory.path(), clock)
        .expect("reopen without time-dependent mutation");
    let replay = reopened
        .refresh_capacity("capacity-once", &UnavailableObserver)
        .expect("permanent replay");
    assert_eq!(replay, original);
}

#[test]
fn nonblocking_owner_entry_refuses_an_existing_owner_guard() {
    let directory = tempfile::tempdir().expect("state root");
    let clock = Arc::new(ManualClock::new(2_000));
    let mut first =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), clock.clone())
            .expect("create");
    let mut second = DurableFleetOwner::open_supervisor_state_root(directory.path(), clock)
        .expect("second handle");
    let guard = first.inner.lock_and_reload().expect("owner held");
    assert!(matches!(
        second.try_lock_and_recover(),
        Err(DurableFleetError::OwnerBusy)
    ));
    drop(guard);
    let guard = second.try_lock_and_recover().expect("owner released");
    assert_eq!(second.state().generation, 0);
    drop(guard);
}

#[cfg(unix)]
#[test]
fn allocation_index_cut_recovers_before_later_generations_can_be_pruned() {
    let directory = tempfile::tempdir().expect("state root");
    let root = index_tests::state_root(&directory);
    let clock = Arc::new(ManualClock::new(2_000));
    let grant = index_tests::grant();
    let authority = index_tests::authority_port(&directory, clock.clone(), &grant);
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(&root, clock.clone()).expect("create");
    owner
        .refresh_capacity("capacity", &FixedObserver)
        .expect("capacity");
    FAIL_AFTER_ALLOCATION.with(|failpoint| *failpoint.borrow_mut() = Some("issue-cut".into()));
    assert!(matches!(
        owner.issue_with_authority("issue-cut", &authority, "fleet-issue-one", 1, grant.clone()),
        Err(DurableFleetError::IndeterminateCommit { generation: 2, .. })
    ));
    assert!(index_path(&root.join(ALLOCATION_INDEX_DIRECTORY), &grant.allocation_id).is_file());
    assert!(!index_path(&root.join(OPERATION_INDEX_DIRECTORY), "issue-cut").exists());
    drop(owner);

    let mut reopened = DurableFleetOwner::open_supervisor_state_root(&root, clock.clone())
        .expect("recover newest operation");
    let receipt = reopened
        .issue_with_authority("issue-cut", &authority, "fleet-issue-one", 1, grant.clone())
        .expect("replay");
    for sequence in 0..20 {
        clock.set(2_100 + sequence);
        reopened
            .reconcile_expired(&format!("later-{sequence}"))
            .expect("later operation");
    }
    assert!(
        !root
            .join(CORE_STATE_DIRECTORY)
            .join("generation-00000000000000000002.json")
            .exists()
    );
    let replay = reopened
        .issue_with_authority("issue-cut", &authority, "fleet-issue-one", 1, grant.clone())
        .expect("receipt survives generation compaction");
    assert_eq!(replay, receipt);
    assert_eq!(reopened.state().generation, 22);
    assert!(matches!(
        reopened.issue_with_authority("reused-allocation", &authority, "fleet-issue-one", 1, grant),
        Err(DurableFleetError::OperationConflict(identity)) if identity == "allocation-one"
    ));
}
