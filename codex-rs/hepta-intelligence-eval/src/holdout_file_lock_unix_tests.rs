use std::cell::Cell;
use std::collections::BTreeSet;
use std::io;
use std::io::ErrorKind;
use std::os::unix::fs::MetadataExt;
use std::sync::Mutex;
use std::sync::atomic::AtomicU32;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::super::tests::Fixture;
use super::super::tests::must;
use super::Lease;
use super::check_origin;
use super::release_registered;
use super::release_reservation;

#[test]
fn only_the_recorded_process_owns_a_lease() {
    let current = Lease {
        identity: (0, 0),
        process_id: std::process::id(),
    };
    assert!(current.check_process().is_ok());

    let different = Lease {
        process_id: 0,
        ..current
    };
    assert!(matches!(
        different.check_process(),
        Err(error) if error.kind() == ErrorKind::Unsupported
    ));
}

#[test]
fn origin_gate_is_local_and_rejects_inherited_process_before_registry() {
    // Never mutate the process-wide origin in parallel tests.
    let origin = AtomicU32::new(/*v*/ 0);
    assert!(check_origin(&origin, /*process_id*/ 101).is_ok());
    assert!(check_origin(&origin, /*process_id*/ 101).is_ok());
    assert!(matches!(
        check_origin(&origin, /*process_id*/ 202),
        Err(error) if error.kind() == ErrorKind::Unsupported
    ));
    assert_eq!(origin.load(Ordering::Relaxed), 101);
}

#[test]
fn unlock_failure_quarantines_and_absent_reservation_never_unlocks() {
    let identity = (1, 2);
    let mut held = BTreeSet::from([identity]);
    release_reservation(&mut held, identity, || {
        Err(io::Error::other("injected unlock failure"))
    });
    assert_eq!(held, BTreeSet::from([identity]));
    assert!(!held.insert(identity));
    release_reservation(&mut held, identity, || Ok(()));
    assert!(held.is_empty());
    let called = Cell::new(/*value*/ false);
    release_reservation(&mut held, identity, || {
        called.set(/*val*/ true);
        Ok(())
    });
    assert!(!called.get());
    assert!(held.is_empty());
}

#[test]
fn child_cleanup_and_poisoned_registry_do_not_unlock_live_lock() {
    // Local PID and registry simulation never mutates either global static.
    let fixture = Fixture::new();
    let file = fixture.open();
    must(file.try_lock());
    let metadata = must(file.metadata());
    let identity = (metadata.dev(), metadata.ino());
    let held = Mutex::new(BTreeSet::from([identity]));
    let lease = Lease {
        identity,
        process_id: std::process::id(),
    };
    let child = Lease {
        identity,
        process_id: lease.process_id ^ u32::MAX,
    };
    // Keeping the local mutex locked also proves child cleanup never takes it.
    let guard = must(held.lock());
    release_registered(&held, &file, &child);
    fixture.assert_busy();
    assert_eq!(*guard, BTreeSet::from([identity]));
    drop(guard);
    let poisoned = std::panic::catch_unwind(|| {
        let _guard = must(held.lock());
        panic!("poison local test registry");
    });
    assert!(poisoned.is_err());
    release_registered(&held, &file, &lease);
    fixture.assert_busy();
    must(file.unlock());
}
