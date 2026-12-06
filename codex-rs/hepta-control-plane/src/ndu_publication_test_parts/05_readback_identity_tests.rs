
#[cfg(unix)]
#[test]
fn original_control_cns_join_poisoned_by_earlier_same_inode_wal_corruption() {
    use std::os::unix::fs::MetadataExt as _;

    let dir = private_control_dir();
    let path = dir.path().join("control-prefix.wal");
    let original = snapshot(3);
    let successor = snapshot(4);
    let migrated = Digest32::of_bytes(b"control-prefix-migrated");
    let after = Digest32::of_bytes(b"control-prefix-model");
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("original Control owner");
    owner
        .publish_cutover_with_external_effect(
            &original,
            Digest32::ZERO,
            successor.clone(),
            migrated,
            || -> Result<((), Vec<u8>), &'static str> { Ok(((), vec![0x68; 96])) },
        )
        .expect("fsynced original B, reference effect and C");
    owner
        .compare_and_publish_checkpoint(
            &successor,
            Digest32::of_bytes(b"prefix-read"),
            Digest32::of_bytes(b"prefix-tick"),
            migrated,
            after,
        )
        .expect("later original checkpoint");
    assert!(owner.read_original_local_frontier_v1().is_ok());
    assert_eq!(
        owner.verify_original_cns_receipt_binding(&[0x68; 96]),
        Ok(())
    );

    let mut bytes = std::fs::read(&path).expect("original WAL");
    let inode = std::fs::metadata(&path).unwrap().ino();
    let first_end = bytes.iter().position(|&byte| byte == b'\n').unwrap();
    let changed = first_end - 2;
    bytes[changed] = if bytes[changed] == b'0' { b'1' } else { b'0' };
    let final_row = bytes.rsplit(|&byte| byte == b'\n').nth(1).unwrap().to_vec();
    std::fs::write(&path, &bytes).expect("same original inode, earlier prefix changed");
    assert_eq!(std::fs::metadata(&path).unwrap().ino(), inode);
    assert_eq!(std::fs::metadata(&path).unwrap().len(), bytes.len() as u64);
    let persisted = std::fs::read(&path).unwrap();
    assert_eq!(
        persisted.rsplit(|&byte| byte == b'\n').nth(1).unwrap(),
        final_row.as_slice(),
        "terminal row is intact; digest-only/tail-only verification is insufficient"
    );
    assert_eq!(
        owner.verify_original_cns_receipt_binding(&[0x68; 96]),
        Err(NduPublicationErrorV1::Indeterminate),
        "original CNS Control join must replay the entire actual WAL prefix"
    );
    assert_eq!(
        owner.read_original_local_frontier_v1(),
        Err(NduPublicationErrorV1::Poisoned)
    );
    assert_eq!(owner.current(), Err(NduPublicationErrorV1::Poisoned));
    assert_eq!(
        std::fs::read(&path).unwrap(),
        bytes,
        "Observer does not rewrite WAL"
    );
    drop(owner);
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&path, successor, after),
        Err(NduPublicationErrorV1::Corrupt) | Err(NduPublicationErrorV1::Indeterminate)
    ));
}

#[cfg(unix)]
#[test]
fn signed_original_receipt_binding_does_not_mask_a_later_checkpoint_frontier() {
    let dir = private_control_dir();
    let path = dir.path().join("control-cns-checkpoint-race.wal");
    let predecessor = snapshot(3);
    let successor = snapshot(4);
    let migrated = Digest32::of_bytes(b"checkpoint-race-migrated");
    let next_checkpoint = Digest32::of_bytes(b"checkpoint-race-next");
    let owner = NduPublicationOwnerV1::open_production(&path, predecessor.clone(), Digest32::ZERO)
        .expect("original signed Control owner");
    owner
        .publish_cutover_with_external_effect(
            &predecessor,
            Digest32::ZERO,
            successor.clone(),
            migrated,
            || -> Result<((), Vec<u8>), &'static str> { Ok(((), vec![0x6a; 96])) },
        )
        .expect("test-only original receipt, durable B and C");
    let before = owner
        .verify_original_cns_receipt_frontier_v1(&[0x6a; 96])
        .expect("full Control replay at signed readback start");
    assert_eq!(before.sequence, 3);
    owner
        .compare_and_publish_checkpoint(
            &successor,
            Digest32::of_bytes(b"checkpoint-race-read"),
            Digest32::of_bytes(b"checkpoint-race-tick"),
            migrated,
            next_checkpoint,
        )
        .expect("Neuron CAS can advance independently between Observer reads");
    let after = owner
        .verify_original_cns_receipt_frontier_v1(&[0x6a; 96])
        .expect("identical original CNS bytes but a different Control revision");
    assert_eq!(
        before.original_cns_receipt_binding, after.original_cns_receipt_binding,
        "digest-only original CNS receipt binding cannot detect intervening P"
    );
    assert_eq!(after.sequence, before.sequence + 1);
    assert_ne!(before.head, after.head);
    assert_ne!(before.checkpoint, after.checkpoint);
    assert_ne!(
        before, after,
        "Runtime Observer must refuse a cross-revision signed CNS/Control join"
    );
    assert_eq!(owner.current().unwrap(), (successor, next_checkpoint));
}

#[cfg(unix)]
#[test]
fn symlink_in_ancestor_cannot_alias_or_bootstrap_original_control_owner() {
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::fs::symlink;

    let dir = private_control_dir();
    let actual_ancestor = dir.path().join("actual");
    let actual_parent = actual_ancestor.join("private");
    std::fs::create_dir_all(&actual_parent).expect("real private Control directory");
    std::fs::set_permissions(&actual_ancestor, std::fs::Permissions::from_mode(0o700))
        .expect("private ancestor");
    std::fs::set_permissions(&actual_parent, std::fs::Permissions::from_mode(0o700))
        .expect("private original owner directory");

    let canonical_path = actual_parent.join("control.wal");
    let canonical_lock = actual_parent.join("control.wal.owner-lock");
    let frozen = snapshot(3);
    {
        let owner =
            NduPublicationOwnerV1::open_production(&canonical_path, frozen.clone(), Digest32::ZERO)
                .expect("canonical owner must open");
        assert!(owner.current().is_ok());
    }
    let journal_before = std::fs::read(&canonical_path).expect("canonical WAL");
    let marker_before = std::fs::read(&canonical_lock).expect("original owner lock marker");

    // Only the ancestor is a symlink. The immediate parent itself is a
    // genuine private directory, so checking symlink_metadata(parent) alone
    // would have incorrectly accepted this second spelling of the SAME WAL.
    let alias_ancestor = dir.path().join("alias");
    symlink(&actual_ancestor, &alias_ancestor).expect("private alias");
    let alias_path = alias_ancestor.join("private").join("control.wal");
    assert!(
        std::fs::symlink_metadata(alias_path.parent().expect("parent"))
            .expect("actual final parent")
            .is_dir()
    );
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&alias_path, frozen.clone(), Digest32::ZERO),
        Err(NduPublicationErrorV1::UnsafePath)
    ));

    // An alias cannot initialize a different durable transaction either.
    let new_alias = alias_ancestor.join("private").join("new.wal");
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&new_alias, frozen.clone(), Digest32::ZERO),
        Err(NduPublicationErrorV1::UnsafePath)
    ));
    assert!(!actual_parent.join("new.wal").exists());
    assert!(!actual_parent.join("new.wal.owner-lock").exists());
    assert_eq!(std::fs::read(&canonical_path).unwrap(), journal_before);
    assert_eq!(std::fs::read(&canonical_lock).unwrap(), marker_before);

    let reopened = NduPublicationOwnerV1::open_production(&canonical_path, frozen, Digest32::ZERO)
        .expect("real owner stays readable under the canonical path");
    assert!(reopened.current().is_ok());
}

#[cfg(unix)]
#[test]
fn pinned_dirfd_keeps_original_wal_bootstrap_out_of_rebound_directory() {
    use std::os::unix::fs::PermissionsExt;

    let dir = private_control_dir();
    let parent = dir.path().join("original");
    let moved = dir.path().join("detached-original");
    std::fs::create_dir(&parent).expect("private original parent");
    std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(0o700))
        .expect("private parent permissions");
    let journal = parent.join("ndu.wal");
    let marker = parent.join("ndu.wal.owner-lock");

    // Deterministic rebind AFTER the private canonical directory FD is
    // verified but BEFORE either journal or owner-lock is opened. An old
    // path-based OpenOptions would create both files in the substitute.
    let result = NduPublicationOwnerV1::open_production_with_directory_hook(
        &journal,
        snapshot(3),
        Digest32::ZERO,
        || {
            std::fs::rename(&parent, &moved).expect("detach original dir");
            std::fs::create_dir(&parent).expect("install empty substitute");
            std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(0o700))
                .expect("private substitute");
        },
    );
    assert!(
        matches!(
            result,
            Err(NduPublicationErrorV1::Indeterminate) | Err(NduPublicationErrorV1::UnsafePath)
        ),
        "path rebind must never be interpreted as a committed Control owner"
    );
    assert!(!journal.exists(), "substitute must not receive a WAL");
    assert!(
        !marker.exists(),
        "substitute must not receive an owner marker"
    );
    assert!(
        moved.join("ndu.wal.owner-lock").exists(),
        "new reservation, if created, must remain in the pinned original directory"
    );
    assert!(
        !moved.join("ndu.wal").exists(),
        "bootstrap must fail before the original WAL is created"
    );

    // An interrupted reservation remains a durable ambiguity after the
    // original directory is put back. No automatic fresh genesis or reuse.
    std::fs::remove_dir(&parent).expect("empty substitute");
    std::fs::rename(&moved, &parent).expect("restore original name");
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&journal, snapshot(3), Digest32::ZERO),
        Err(NduPublicationErrorV1::Indeterminate)
    ));
}

#[cfg(unix)]
#[test]
fn live_control_owner_rejects_same_bytes_rebound_marker_after_identity_check() {
    use std::io::Seek as _;
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::PermissionsExt;

    let dir = private_control_dir();
    let wal = dir.path().join("original-live.wal");
    let marker = dir.path().join("original-live.wal.owner-lock");
    let detached_marker = dir.path().join("detached-original.owner-lock");
    let frozen = snapshot(3);
    let checkpoint = Digest32::of_bytes(b"marker-race-checkpoint");
    let owner = NduPublicationOwnerV1::open_production(&wal, frozen.clone(), Digest32::ZERO)
        .expect("original writer");
    owner
        .compare_and_publish_checkpoint(
            &frozen,
            Digest32::of_bytes(b"original-read"),
            Digest32::of_bytes(b"original-tick"),
            Digest32::ZERO,
            checkpoint,
        )
        .expect("original fsynced WAL checkpoint");

    let original_frontier = owner
        .read_original_local_frontier_v1()
        .expect("original full-prefix Observer readback");
    let original_wal_bytes = std::fs::read(&wal).expect("original WAL bytes");
    let original_marker_bytes = std::fs::read(&marker).expect("original marker");
    let original_inode = std::fs::metadata(&marker).unwrap().ino();

    // One deterministic attack occurs AFTER the initial real marker and
    // WAL inode check but BEFORE marker content is read. A copied marker
    // has exactly the original contents yet is not the original locked inode.
    // The source must read through the pinned original FD, then revalidate
    // both original names before publishing any success or append.
    {
        let mut state = owner.state.lock().expect("original Control owner");
        let old_cursor = state.owner_lock.stream_position().expect("marker offset");
        let result = state.verify_original_paths_with_identity_hook(
            state.bytes,
            state.sequence,
            state.head,
            || {
                std::fs::rename(&marker, &detached_marker)
                    .expect("detach only original locked marker name");
                std::fs::write(&marker, &original_marker_bytes)
                    .expect("same-content impostor marker");
                std::fs::set_permissions(&marker, std::fs::Permissions::from_mode(0o600))
                    .expect("private impostor");
            },
        );
        assert_eq!(result, Err(NduPublicationErrorV1::Indeterminate));
        assert_eq!(
            state.owner_lock.stream_position().unwrap(),
            old_cursor,
            "positional original marker read cannot move shared descriptor offset"
        );
    }
    assert_ne!(
        std::fs::metadata(&marker).unwrap().ino(),
        original_inode,
        "same bytes are never proof of original owner inode identity"
    );
    assert_eq!(std::fs::read(&marker).unwrap(), original_marker_bytes);
    assert_eq!(std::fs::read(&wal).unwrap(), original_wal_bytes);
    assert_eq!(owner.current(), Err(NduPublicationErrorV1::Indeterminate));
    assert_eq!(owner.current(), Err(NduPublicationErrorV1::Poisoned));
    assert_eq!(
        owner.compare_and_publish_checkpoint(
            &frozen,
            Digest32::of_bytes(b"forbidden-read"),
            Digest32::of_bytes(b"forbidden-tick"),
            checkpoint,
            Digest32::of_bytes(b"forbidden-checkpoint"),
        ),
        Err(NduPublicationErrorV1::Poisoned)
    );
    drop(owner);
    std::fs::remove_file(&marker).expect("remove impostor marker only");
    std::fs::rename(&detached_marker, &marker).expect("restore original locked name");

    // Restoring the exact same original inode and fsynced bytes does not
    // create a second genesis or a new rollback frontier.
    let reopened = NduPublicationOwnerV1::open_production(&wal, frozen, checkpoint)
        .expect("reopen exact original Control state");
    assert_eq!(
        reopened.read_original_local_frontier_v1().unwrap(),
        original_frontier
    );
    assert_eq!(std::fs::read(&wal).unwrap(), original_wal_bytes);
    assert_eq!(std::fs::read(&marker).unwrap(), original_marker_bytes);
}
