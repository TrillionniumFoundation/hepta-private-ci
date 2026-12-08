use super::index_tests::FixedObserver;
use super::index_tests::ManualClock;
use super::index_tests::authority_port;
use super::index_tests::grant;
use super::index_tests::state_root;
use super::*;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[test]
fn unconfigured_effect_holds_the_owner_until_the_actual_callback_returns() {
    let directory = tempfile::tempdir().expect("fixture directory");
    let root = state_root(&directory);
    let clock = Arc::new(ManualClock::new(2_000));
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(&root, clock.clone()).expect("new owner");
    let mut contender =
        DurableFleetOwner::open_supervisor_state_root(&root, clock).expect("independent owner");
    let result = owner
        .dispatch_unconfigured_effect(|| {
            assert!(matches!(
                contender.try_lock_and_recover(),
                Err(DurableFleetError::OwnerBusy)
            ));
            "actual callback result"
        })
        .expect("never-allocated legacy state");
    assert_eq!(result, "actual callback result");
    assert!(
        contender.try_lock_and_recover().is_ok(),
        "the owner releases only after the effect returned"
    );
}

#[test]
fn revoke_expiry_or_boot_retirement_cannot_reenable_unconfigured_effects() {
    for terminal in ["revoke", "expiry", "boot"] {
        let directory = tempfile::tempdir().expect("fixture directory");
        let root = state_root(&directory);
        let clock = Arc::new(ManualClock::new(2_000));
        let mut owner =
            DurableFleetOwner::create_supervisor_state_root(&root, clock.clone()).expect("owner");
        owner
            .refresh_capacity("capacity", &FixedObserver)
            .expect("capacity");
        let allocation = grant();
        let port = authority_port(&directory, clock.clone(), &allocation);
        owner
            .issue_with_authority("issued", &port, "fleet-issue-one", 1, allocation.clone())
            .expect("actual guarded issue");
        match terminal {
            "revoke" => {
                owner
                    .renew_or_revoke(
                        "revoke",
                        &allocation.allocation_id,
                        1,
                        7,
                        &allocation.semantic_digest,
                        LeaseDisposition::Revoke,
                    )
                    .expect("actual revoke");
            }
            "expiry" => {
                clock.set(10_000);
                owner.reconcile_expired("expire").expect("actual expiry");
            }
            "boot" => {
                owner
                    .observe_host_incarnation(
                        "host-one",
                        "rack-one",
                        "00000000-0000-0000-0000-000000000001",
                    )
                    .expect("actual durable retirement");
            }
            _ => unreachable!(),
        }
        assert!(owner.state().fleet_grants.active_grants.is_empty());
        drop(owner);
        let mut reopened =
            DurableFleetOwner::open_supervisor_state_root(&root, clock).expect("strict reopen");
        let before = serde_json::to_vec(reopened.state()).expect("complete before state");
        let effects = AtomicU64::new(0);
        assert!(
            matches!(
                reopened.dispatch_unconfigured_effect(|| effects.fetch_add(1, Ordering::SeqCst)),
                Err(DurableFleetError::FinalUseConfigurationRequired)
            ),
            "{terminal}"
        );
        assert_eq!(effects.load(Ordering::SeqCst), 0);
        assert_eq!(
            serde_json::to_vec(reopened.state()).expect("complete after state"),
            before
        );
    }
}
