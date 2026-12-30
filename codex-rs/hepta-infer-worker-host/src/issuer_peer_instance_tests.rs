use pretty_assertions::assert_eq;

use super::process_start_ticks;
use super::require_same_socket;

#[test]
fn parses_start_time_after_parenthesized_process_name() {
    let fields = std::iter::once("S".to_string())
        .chain((4..=21).map(|_| "0".to_string()))
        .chain(std::iter::once("123456".to_string()))
        .collect::<Vec<_>>()
        .join(" ");
    let bytes = format!("42 (issuer with ) brackets) {fields}");
    assert_eq!(process_start_ticks(bytes.as_bytes()).unwrap(), 123_456);
}

#[test]
fn rejects_truncated_malformed_and_zero_start_time() {
    for bytes in [
        b"missing delimiter".as_slice(),
        b"42 (issuer) S 1",
        b"42 (issuer) S",
    ] {
        assert!(process_start_ticks(bytes).is_err());
    }
    let fields = ["0"; 20].join(" ");
    assert!(process_start_ticks(format!("42 (issuer) {fields}").as_bytes()).is_err());
}

#[test]
fn connected_socket_path_replacement_is_refused() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("issuer.sock");
    let original = std::os::unix::net::UnixListener::bind(&path).unwrap();
    let before = std::fs::symlink_metadata(&path).unwrap();
    require_same_socket(&before, &path).unwrap();

    std::fs::remove_file(&path).unwrap();
    let replacement = std::os::unix::net::UnixListener::bind(&path).unwrap();
    assert!(require_same_socket(&before, &path).is_err());
    drop(replacement);
    drop(original);
}

#[test]
fn socket_mode_drift_and_non_socket_replacement_are_refused() {
    use std::os::unix::fs::PermissionsExt;

    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("issuer.sock");
    let listener = std::os::unix::net::UnixListener::bind(&path).unwrap();
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o600)).unwrap();
    let before = std::fs::symlink_metadata(&path).unwrap();
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o660)).unwrap();
    assert!(require_same_socket(&before, &path).is_err());

    std::fs::remove_file(&path).unwrap();
    std::fs::write(&path, b"not a socket").unwrap();
    assert!(require_same_socket(&before, &path).is_err());
    drop(listener);
}
