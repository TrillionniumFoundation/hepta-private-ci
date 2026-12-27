use super::*;

#[test]
fn unresolved_intent_survives_reopen_and_cannot_be_cleared_by_another_owner() {
    let file = tempfile::NamedTempFile::new().expect("file");
    let scope = Digest32::of_bytes(b"scope");
    let mut owner = Fence::open(file.reopen().expect("open"), scope).expect("fresh fence");
    assert!(matches!(
        Fence::open(file.reopen().expect("second open"), scope),
        Err(E::Unresolved)
    ));
    owner
        .record(Digest32::of_bytes(b"request"), /*pending*/ true)
        .expect("durable intent");
    drop(owner);
    assert!(matches!(
        Fence::open(file.reopen().expect("reopen"), scope),
        Err(E::Unresolved)
    ));
}

#[test]
fn confirmed_completion_reopens_but_changed_scope_and_torn_record_do_not() {
    let file = tempfile::NamedTempFile::new().expect("file");
    let scope = Digest32::of_bytes(b"scope");
    let mut owner = Fence::open(file.reopen().expect("open"), scope).expect("fresh fence");
    let request = Digest32::of_bytes(b"request");
    owner.record(request, /*pending*/ true).expect("intent");
    owner
        .record(request, /*pending*/ false)
        .expect("completion");
    drop(owner);
    let owner = Fence::open(file.reopen().expect("reopen"), scope).expect("completed fence");
    assert!(!owner.pending);
    drop(owner);
    assert!(matches!(
        Fence::open(
            file.reopen().expect("wrong scope"),
            Digest32::of_bytes(b"other")
        ),
        Err(E::Unresolved)
    ));
    let mut bytes = file.reopen().expect("corruption handle");
    bytes.seek(SeekFrom::Start(42)).expect("seek");
    bytes.write_all(&[7]).expect("partial write");
    bytes.sync_all().expect("sync");
    assert!(matches!(
        Fence::open(file.reopen().expect("torn reopen"), scope),
        Err(E::Unresolved)
    ));
}

#[test]
fn changed_pinned_file_and_nonprivate_directory_are_rejected() {
    use std::os::unix::fs::PermissionsExt;
    let directory = tempfile::tempdir().expect("directory");
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private mode");
    private_directory(directory.path()).expect("private directory");
    let path = directory.path().join("pinned");
    new_file(&path, b"before").expect("file");
    let expected = Digest32::of_bytes(b"before");
    assert_eq!(pinned(&path, expected, 32).expect("pinned"), b"before");
    std::fs::write(&path, b"after").expect("changed file");
    assert!(matches!(
        pinned(&path, expected, 32),
        Err(E::Configuration("file digest"))
    ));
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o755))
        .expect("public mode");
    assert!(matches!(
        private_directory(directory.path()),
        Err(E::Configuration("private directory"))
    ));
}

#[test]
fn duplicate_file_description_does_not_create_two_fence_owners() {
    let temporary = tempfile::NamedTempFile::new().expect("file");
    let file = temporary.reopen().expect("open");
    let alias = file.try_clone().expect("duplicate description");
    let scope = Digest32::of_bytes(b"duplicated-description-scope");
    let _owner = Fence::open(file, scope).expect("first fence");
    assert!(matches!(Fence::open(alias, scope), Err(E::Unresolved)));
}
