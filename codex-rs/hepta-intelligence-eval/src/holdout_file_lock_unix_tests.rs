use std::io::ErrorKind;

use super::Lease;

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
