use super::*;
use pretty_assertions::assert_eq;
#[cfg(unix)]
use pretty_assertions::assert_ne;

#[test]
fn oversized_physical_snapshot_is_refused_without_repair() {
    let root = crate::test_support::artifact_test_dir();
    let path = root.path().join("oversized.snapshot");
    let file = File::create(&path).expect("snapshot file");
    file.set_len(MAX_BYTES as u64 + 1)
        .expect("physical bound violation");
    drop(file);
    assert!(matches!(
        DurableStateOwnerV1::load(&path),
        Err(DurableStateError::TooLarge)
    ));
    assert!(matches!(
        DurableStateOwnerV1::snapshot_digest(&path),
        Err(DurableStateError::TooLarge)
    ));
    assert!(matches!(
        DurableStateOwnerV1::reopen(
            &path,
            StableId::new("owner.oversized").expect("owner"),
            SigningKey::from_bytes(&[75; 32]),
        ),
        Err(DurableStateError::TooLarge)
    ));
    assert_eq!(
        std::fs::metadata(&path)
            .expect("unchanged physical file")
            .len(),
        MAX_BYTES as u64 + 1
    );
}

#[test]
fn oversized_state_field_is_rejected_before_owner_root_creation() {
    let mut owner = StateCheckpointOwnerV1::new(
        StableId::new("owner.field-bound").expect("owner"),
        SigningKey::from_bytes(&[76; 32]),
    )
    .expect("state owner");
    owner
        .commit(
            StableId::new("operation.field-bound").expect("operation"),
            StableId::new("cell.field-bound").expect("cell"),
            Generation::new(/*value*/ 1).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::ZERO,
            b"valid original state".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("signed original state");
    let mut snapshot = owner.snapshot();
    snapshot.entries[0].1.resize(MAX_FIELD + 1, /*value*/ 0);
    let fixture = crate::test_support::artifact_test_dir();
    let root = fixture.path().join("uncreated-owner");
    assert!(matches!(
        DurableStateOwnerV1::persist(root.join("state.snapshot"), &snapshot),
        Err(DurableStateError::TooLarge)
    ));
    assert!(!root.exists());
}

#[test]
fn deterministic_temporary_equal_to_final_is_refused_before_any_file_creation() {
    let owner = StateCheckpointOwnerV1::new(
        StableId::new("owner.temporary-alias").expect("owner"),
        SigningKey::from_bytes(&[77; 32]),
    )
    .expect("state owner");
    let snapshot = owner.snapshot();
    let digest = Digest32::of_bytes(&encode(&snapshot).expect("bounded snapshot"));
    let fixture = crate::test_support::artifact_test_dir();
    let path = fixture
        .path()
        .join(format!("state.tmp-{}-{digest}", std::process::id()));
    assert_eq!(
        path.with_extension(format!("tmp-{}-{digest}", std::process::id())),
        path
    );
    assert!(matches!(
        DurableStateOwnerV1::persist(&path, &snapshot),
        Err(DurableStateError::Durability(
            crate::HostDurabilityError::InvalidPath
        ))
    ));
    assert!(!path.exists());
    assert_eq!(
        std::fs::read_dir(fixture.path())
            .expect("unchanged owner directory")
            .count(),
        0
    );
}

#[cfg(unix)]
#[test]
fn unix_final_parent_symlink_is_refused_by_each_actual_sync_entry() {
    let actual = crate::test_support::artifact_test_dir();
    let fixture = crate::test_support::artifact_test_dir();
    let alias = fixture.path().join("parent-alias");
    std::os::unix::fs::symlink(actual.path(), &alias).expect("actual parent symlink");
    crate::snapshot_directory::sync_directory(actual.path()).expect("real directory sync");
    assert_eq!(
        crate::snapshot_directory::sync_directory(&alias)
            .expect_err("do not follow the final parent component")
            .kind(),
        io::ErrorKind::NotADirectory
    );
    assert_eq!(
        crate::snapshot_directory::sync_parent(&alias.join("state.snapshot"))
            .expect_err("post-publication and recovery parent sync must also refuse")
            .kind(),
        io::ErrorKind::NotADirectory
    );
    let owner = StateCheckpointOwnerV1::new(
        StableId::new("owner.parent-alias").expect("owner"),
        SigningKey::from_bytes(&[78; 32]),
    )
    .expect("state owner");
    assert!(matches!(
        DurableStateOwnerV1::persist(alias.join("state.snapshot"), &owner.snapshot()),
        Err(DurableStateError::Durability(
            crate::HostDurabilityError::InvalidPath
        ))
    ));
    assert_eq!(
        std::fs::read_dir(actual.path())
            .expect("unchanged real parent")
            .count(),
        0
    );
    assert!(
        std::fs::symlink_metadata(&alias)
            .expect("original symlink remains")
            .file_type()
            .is_symlink()
    );
}

#[cfg(unix)]
#[test]
fn hardlinked_final_entry_is_replaced_without_rewriting_the_existing_alias() {
    use std::os::unix::fs::MetadataExt;

    let fixture = crate::test_support::artifact_test_dir();
    let path = fixture.path().join("state.snapshot");
    let alias = fixture.path().join("previous-control-link");
    let original = b"original control inode bytes";
    std::fs::write(&path, original).expect("original regular control file");
    std::fs::hard_link(&path, &alias).expect("second link to the original inode");
    let before = std::fs::metadata(&path).expect("original inode");
    assert_eq!(before.nlink(), 2);
    let owner = StateCheckpointOwnerV1::new(
        StableId::new("owner.hardlink-replace").expect("owner"),
        SigningKey::from_bytes(&[79; 32]),
    )
    .expect("state owner");
    let snapshot = owner.snapshot();
    DurableStateOwnerV1::persist(&path, &snapshot).expect("replace only the final directory entry");
    assert_eq!(
        std::fs::read(&alias).expect("retained original inode"),
        original
    );
    assert_eq!(
        std::fs::metadata(&alias).expect("original alias").ino(),
        before.ino()
    );
    assert_ne!(
        std::fs::metadata(&path).expect("new snapshot inode").ino(),
        before.ino()
    );
    assert_eq!(
        DurableStateOwnerV1::load(&path).expect("actual published snapshot"),
        snapshot
    );
}
