use std::io::ErrorKind;

use super::Identity;
use super::Lease;
use super::check;

#[test]
fn only_the_recorded_process_owns_a_lease() {
    let current = Lease {
        identity: Identity(/* dev */ 0, /* ino */ 0),
        nonce: 0,
        pid: std::process::id(),
    };
    assert!(check(current).is_ok());

    let different = Lease { pid: 0, ..current };
    assert!(matches!(
        check(different),
        Err(error) if error.kind() == ErrorKind::Unsupported
    ));
}

// Keep the nonce/registry regressions under the same existing test namespace.
include!("holdout_file_lock_registry_tests.rs");
