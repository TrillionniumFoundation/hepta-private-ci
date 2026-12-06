
#[cfg(unix)]
#[test]
fn deleted_control_wal_cannot_bootstrap_a_fresh_history() {
    let dir = private_control_dir();
    let path = dir.path().join("lost-control.wal");
    let original = snapshot(3);
    {
        let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
            .expect("first durable Control owner");
        assert_eq!(owner.current().unwrap(), (original.clone(), Digest32::ZERO));
    }
    let mut marker = path.as_os_str().to_os_string();
    marker.push(".owner-lock");
    let marker_path = PathBuf::from(marker);
    assert!(
        marker_path.exists(),
        "writer history must survive owner exit"
    );
    let frozen_marker = std::fs::read(&marker_path).expect("pinned original inode");
    std::fs::remove_file(&path).expect("simulate lost canonical WAL");
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&path, original, Digest32::ZERO),
        Err(NduPublicationErrorV1::Indeterminate)
    ));
    assert!(
        !path.exists(),
        "reopening cannot silently recreate an empty WAL"
    );
    assert_eq!(std::fs::read(&marker_path).unwrap(), frozen_marker);
}

#[cfg(unix)]
#[test]
fn lost_writer_marker_or_replaced_wal_cannot_adopt_old_signed_state() {
    let dir = private_control_dir();
    let path = dir.path().join("pinned-control.wal");
    let original = snapshot(3);
    {
        let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
            .expect("first durable owner");
        assert!(owner.current().is_ok());
    }
    let mut marker = path.as_os_str().to_os_string();
    marker.push(".owner-lock");
    let marker_path = PathBuf::from(marker);
    let genuine = std::fs::read(&path).expect("original WAL bytes");
    std::fs::remove_file(&marker_path).expect("simulate deleted owner lock");
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO),
        Err(NduPublicationErrorV1::Indeterminate)
    ));
    assert_eq!(std::fs::read(&path).unwrap(), genuine);

    // A fresh isolated fixture can demonstrate atomic rename/substitution
    // while the original Unix file lock remains held by the first owner.
    let other = dir.path().join("replaced-control.wal");
    let owner = NduPublicationOwnerV1::open_production(&other, original.clone(), Digest32::ZERO)
        .expect("active original Control writer");
    let former_path = dir.path().join("former-control.wal");
    std::fs::rename(&other, &former_path).expect("unlink original journal name");
    std::fs::copy(&former_path, &other).expect("replacement with valid bytes");
    assert_eq!(
        owner.current(),
        Err(NduPublicationErrorV1::Indeterminate),
        "valid-looking replacement must not become live owner state"
    );
    // An independently valid-looking WAL inode cannot clear the same-process
    // poison latch on a later read or on the read-only CNS receipt join.
    assert_eq!(
        owner.current(),
        Err(NduPublicationErrorV1::Poisoned),
        "original Control WAL read remains permanently fenced"
    );
    assert_eq!(
        owner.last_cns_original_receipt_binding(),
        Err(NduPublicationErrorV1::Poisoned)
    );
    assert_eq!(
        owner.verify_original_cns_receipt_binding(&[7_u8; 128]),
        Err(NduPublicationErrorV1::Poisoned)
    );
    assert!(matches!(
        owner.compare_and_publish_checkpoint(
            &original,
            Digest32::of_bytes(b"fresh-read"),
            Digest32::of_bytes(b"fresh-tick"),
            Digest32::ZERO,
            Digest32::of_bytes(b"forbidden-success"),
        ),
        Err(NduPublicationErrorV1::Poisoned)
    ));
    drop(owner);
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&other, original, Digest32::ZERO),
        Err(NduPublicationErrorV1::Indeterminate)
    ));
    assert!(std::fs::read(&other).is_ok());
}

#[cfg(unix)]
#[test]
fn inplace_wal_truncate_and_equal_length_tail_rewrite_fence_live_observer() {
    use std::os::unix::fs::MetadataExt as _;

    for fault in ["truncate", "same_length_rewrite"] {
        let root = private_control_dir();
        let path = root.path().join("owner.wal");
        let previous = snapshot(3);
        let migrated = Digest32::of_bytes(b"migrated-checkpoint");
        let owner = NduPublicationOwnerV1::open_production(&path, previous.clone(), Digest32::ZERO)
            .expect("durable owner");
        owner
            .publish_cutover_with_external_effect(
                &previous,
                Digest32::ZERO,
                snapshot(4),
                migrated,
                || -> Result<((), Vec<u8>), &'static str> { Ok(((), vec![0x64; 96])) },
            )
            .expect("fixture original bytes bound by Control Commit");
        assert_eq!(
            owner.verify_original_cns_receipt_binding(&[0x64; 96]),
            Ok(())
        );
        let bytes = std::fs::read(&path).expect("durable control WAL");
        let inode = std::fs::metadata(&path).expect("original inode").ino();
        match fault {
            "truncate" => {
                let file = OpenOptions::new()
                    .write(true)
                    .open(&path)
                    .expect("original WAL inode");
                file.set_len(0).expect("truncate original file");
                file.sync_all().expect("durably corrupt original file");
            }
            "same_length_rewrite" => {
                let mut damaged = bytes.clone();
                let pos = damaged.len() - 2;
                damaged[pos] = if damaged[pos] == b'0' { b'1' } else { b'0' };
                std::fs::write(&path, damaged).expect("same inode rewritten");
                assert_eq!(
                    std::fs::metadata(&path).expect("same length").len(),
                    bytes.len() as u64
                );
            }
            _ => unreachable!("fixed fault cases"),
        }
        assert_eq!(
            std::fs::metadata(&path)
                .expect("still original inode")
                .ino(),
            inode
        );
        assert_eq!(
            owner.last_cns_original_receipt_binding(),
            Err(NduPublicationErrorV1::Indeterminate),
            "corrupt original WAL cannot provide the cached positive evidence"
        );
        assert_eq!(
            owner.verify_original_cns_receipt_binding(&[0x64; 96]),
            Err(NduPublicationErrorV1::Poisoned)
        );
        assert_eq!(
            owner.compare_and_publish_checkpoint(
                &previous,
                Digest32::of_bytes(b"read"),
                Digest32::of_bytes(b"tick"),
                Digest32::ZERO,
                Digest32::of_bytes(b"forbidden-checkpoint"),
            ),
            Err(NduPublicationErrorV1::Poisoned)
        );
        drop(owner);
        assert!(matches!(
            NduPublicationOwnerV1::open_production(&path, snapshot(4), migrated),
            Err(NduPublicationErrorV1::Corrupt) | Err(NduPublicationErrorV1::Indeterminate)
        ));
    }
}

#[cfg(unix)]
#[test]
fn truncated_journal_is_rejected_without_mutating_history() {
    let dir = private_control_dir();
    let path = dir.path().join("frontier.wal");
    {
        let owner = NduPublicationOwnerV1::open_production(&path, snapshot(3), Digest32::ZERO)
            .expect("opened");
        assert_eq!(owner.current().unwrap().1, Digest32::ZERO);
    }
    let previous = std::fs::read(&path).expect("history");
    let mut file = OpenOptions::new().append(true).open(&path).expect("open");
    file.write_all(b"torn-without-newline")
        .expect("inject torn suffix");
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&path, snapshot(3), Digest32::ZERO),
        Err(NduPublicationErrorV1::Corrupt)
    ));
    assert!(
        std::fs::read(&path)
            .expect("unchanged")
            .starts_with(&previous)
    );
}

#[cfg(unix)]
#[test]
fn symlink_and_world_accessible_directory_cannot_own_frontier() {
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::fs::symlink;
    let dir = private_control_dir();
    let path = dir.path().join("frontier.wal");
    {
        let _owner = NduPublicationOwnerV1::open_production(&path, snapshot(3), Digest32::ZERO)
            .expect("first owner");
    }
    let alias = dir.path().join("alias.wal");
    symlink(&path, &alias).expect("symlink");
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&alias, snapshot(3), Digest32::ZERO),
        Err(NduPublicationErrorV1::UnsafePath)
    ));
    let open_dir = dir.path().join("world");
    std::fs::create_dir(&open_dir).expect("directory");
    std::fs::set_permissions(&open_dir, std::fs::Permissions::from_mode(0o777))
        .expect("permissions");
    assert!(matches!(
        NduPublicationOwnerV1::open_production(
            &open_dir.join("frontier.wal"),
            snapshot(3),
            Digest32::ZERO,
        ),
        Err(NduPublicationErrorV1::UnsafePath)
    ));
}

#[cfg(unix)]
#[test]
fn original_control_actor_replays_fsynced_history_without_moving_writer_offset() {
    use std::io::Seek as _;
    use std::os::unix::fs::MetadataExt as _;

    let dir = private_control_dir();
    let path = dir.path().join("original-actor.wal");
    let original = snapshot(3);
    let first = Digest32::of_bytes(b"actor-checkpoint-1");
    let second = Digest32::of_bytes(b"actor-checkpoint-2");
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("original Control writer");
    let first_head = owner
        .compare_and_publish_checkpoint(
            &original,
            Digest32::of_bytes(b"actor-read-1"),
            Digest32::of_bytes(b"actor-tick-1"),
            Digest32::ZERO,
            first,
        )
        .expect("first original fsync");
    let second_head = owner
        .compare_and_publish_checkpoint(
            &original,
            Digest32::of_bytes(b"actor-read-2"),
            Digest32::of_bytes(b"actor-tick-2"),
            first,
            second,
        )
        .expect("second original fsync");
    assert_ne!(first_head, second_head);
    let original_bytes = std::fs::read(&path).expect("original WAL bytes");
    let before_offset = {
        let mut state = owner.state.lock().expect("original writer lock");
        state.file.stream_position().expect("append cursor")
    };
    let observed = owner
        .read_original_local_frontier_v1()
        .expect("real original-inode, full-history readback");
    let after_offset = {
        let mut state = owner.state.lock().expect("original writer lock");
        state
            .file
            .stream_position()
            .expect("unchanged append cursor")
    };
    assert_eq!(
        before_offset, after_offset,
        "Observer must use positional reads"
    );
    assert_eq!(std::fs::read(&path).unwrap(), original_bytes);
    assert_eq!(observed.snapshot, original);
    assert_eq!(observed.checkpoint, second);
    assert_eq!(observed.sequence, 3, "G and two persisted P records");
    assert_eq!(observed.head, second_head);
    assert_eq!(observed.wal_bytes, original_bytes.len() as u64);
    assert_eq!(observed.original_cns_receipt_binding, None);
    assert_eq!(observed.wal_inode, std::fs::metadata(&path).unwrap().ino());
    let marker = PathBuf::from(format!("{}.owner-lock", path.display()));
    assert_eq!(
        observed.marker_inode,
        std::fs::metadata(&marker).unwrap().ino()
    );
    assert_ne!(observed.wal_inode, observed.marker_inode);
}
