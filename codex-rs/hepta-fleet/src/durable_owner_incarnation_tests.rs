use super::index_tests::FixedObserver;
use super::index_tests::ManualClock;
use super::*;
use crate::CapacityObservationError;
use crate::TrustedCapacityObservationV1;
use pretty_assertions::assert_eq;

const FIRST_BOOT: &str = "ffffffff-ffff-ffff-ffff-ffffffffffff";
const SECOND_BOOT: &str = "00000000-0000-0000-0000-000000000001";

#[derive(Debug)]
struct BootObserver(u64);

impl FleetCapacityObserverV1 for BootObserver {
    fn observe(
        &self,
        now_ms: u64,
    ) -> Result<TrustedCapacityObservationV1, CapacityObservationError> {
        let mut observation = FixedObserver.observe(now_ms)?;
        observation.host_generation = self.0;
        Ok(observation)
    }
}

#[test]
fn boot_ids_are_equality_keys_with_durable_monotonic_generations() {
    let directory = tempfile::tempdir().expect("private root");
    let clock = Arc::new(ManualClock::new(2_000));
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), clock.clone())
            .expect("create");
    assert_eq!(
        owner
            .observe_host_incarnation("host-one", "rack-one", FIRST_BOOT)
            .expect("first boot"),
        1
    );
    let first = serde_json::to_value(owner.state()).expect("whole first state");
    assert_eq!(
        owner
            .observe_host_incarnation("host-one", "rack-one", FIRST_BOOT)
            .expect("same boot"),
        1
    );
    assert_eq!(
        serde_json::to_value(owner.state()).expect("idempotent state"),
        first
    );
    drop(owner);
    let mut owner =
        DurableFleetOwner::open_supervisor_state_root(directory.path(), clock).expect("reopen");
    assert_eq!(
        owner
            .observe_host_incarnation("host-one", "rack-one", FIRST_BOOT)
            .expect("same boot after reopen"),
        1
    );
    assert_eq!(
        owner
            .observe_host_incarnation("host-one", "rack-one", SECOND_BOOT)
            .expect("lower lexical boot identity is a newer incarnation"),
        2
    );
    let second = serde_json::to_value(owner.state()).expect("whole second state");
    assert!(matches!(
        owner.observe_host_incarnation("host-one", "rack-one", FIRST_BOOT),
        Err(DurableFleetError::OperationConflict(_))
    ));
    assert!(matches!(
        owner.observe_host_incarnation("host-one", "changed-rack", SECOND_BOOT),
        Err(DurableFleetError::OperationConflict(_))
    ));
    assert_eq!(
        serde_json::to_value(owner.state()).expect("old boot cannot roll back state"),
        second
    );
}

#[cfg(unix)]
#[test]
fn new_boot_atomically_retires_old_allocations_and_capacity() {
    let directory = tempfile::tempdir().expect("private root");
    let root = index_tests::state_root(&directory);
    let clock = Arc::new(ManualClock::new(2_000));
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(&root, clock.clone()).expect("create");
    owner
        .observe_host_incarnation("host-one", "rack-one", FIRST_BOOT)
        .expect("initial host");
    owner
        .refresh_capacity("old-boot-capacity", &BootObserver(1))
        .expect("old capacity");
    let grant = index_tests::grant();
    let authority = index_tests::authority_port(&directory, clock.clone(), &grant);
    let issue = owner
        .issue_with_authority(
            "old-boot-issue",
            &authority,
            "fleet-issue-one",
            1,
            grant.clone(),
        )
        .expect("old grant");
    clock.set(2_100);
    assert_eq!(
        owner
            .observe_host_incarnation("host-one", "rack-one", SECOND_BOOT)
            .expect("new boot"),
        2
    );
    assert!(owner.state().fleet_grants.active_grants.is_empty());
    assert!(owner.state().fleet_hosts.is_empty());
    assert!(owner.state().fleet_capacity_observations.is_empty());
    assert!(owner.state().fleet_resource_totals.is_empty());
    let history = owner
        .state()
        .fleet_grants
        .history
        .back()
        .expect("conserved old grant history");
    assert_eq!(history.grant, grant);
    assert_eq!(
        history.terminal_reason,
        crate::GrantTerminalReason::HostGenerationReplaced
    );
    let fenced = serde_json::to_value(owner.state()).expect("whole boot-fenced state");
    assert!(
        owner
            .refresh_capacity("stale-capacity", &BootObserver(1))
            .is_err()
    );
    assert_eq!(
        serde_json::to_value(owner.state()).expect("stale observation cannot change state"),
        fenced
    );
    owner
        .refresh_capacity("new-boot-capacity", &BootObserver(2))
        .expect("fresh new capacity");
    assert_eq!(owner.state().fleet_hosts["host-one"].generation, 2);
    // A historical receipt is still replayable but does not resurrect a grant.
    assert_eq!(
        owner
            .issue_with_authority("old-boot-issue", &authority, "fleet-issue-one", 1, grant)
            .expect("original receipt"),
        issue
    );
    assert!(owner.state().fleet_grants.active_grants.is_empty());
}

#[test]
fn persisted_time_floor_rejects_regression_without_mutation() {
    let directory = tempfile::tempdir().expect("private root");
    let clock = Arc::new(ManualClock::new(2_000));
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), clock.clone())
            .expect("create");
    let original = owner
        .refresh_capacity("capacity", &FixedObserver)
        .expect("capacity");
    clock.set(3_000);
    owner
        .reconcile_expired("later-time")
        .expect("persist time floor");
    drop(owner);
    clock.set(2_500);
    let mut owner = DurableFleetOwner::open_supervisor_state_root(directory.path(), clock.clone())
        .expect("structural reopen does not rewrite time");
    let before = serde_json::to_value(owner.state()).expect("whole stored state");
    assert_eq!(owner.state().time_floor_ms, 3_000);
    assert!(matches!(
        owner.refresh_capacity("regressed-capacity", &FixedObserver),
        Err(DurableFleetError::ClockRegressed)
    ));
    assert!(matches!(
        owner.reconcile_expired("regressed-expiry"),
        Err(DurableFleetError::ClockRegressed)
    ));
    assert!(matches!(
        owner.metrics(),
        Err(DurableFleetError::ClockRegressed)
    ));
    assert_eq!(
        serde_json::to_value(owner.state()).expect("rejected calls preserve whole state"),
        before
    );
    assert_eq!(
        owner
            .refresh_capacity("capacity", &FixedObserver)
            .expect("historical receipt replay remains available"),
        original
    );
    clock.set(3_100);
    owner
        .refresh_capacity("fresh-capacity", &FixedObserver)
        .expect("actual clock recovered");
    assert_eq!(owner.state().time_floor_ms, 3_100);
}
