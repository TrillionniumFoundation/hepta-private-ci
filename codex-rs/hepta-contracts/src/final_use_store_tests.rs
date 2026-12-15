use super::*;
use pretty_assertions::assert_eq;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

#[allow(clippy::unwrap_used)]
fn private_tempdir() -> tempfile::TempDir {
    let directory = tempfile::tempdir().unwrap();
    #[cfg(unix)]
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    directory
}

#[test]
fn legacy_single_key_and_key_ring_snapshots_preserve_nonce_claims() {
    for trust in [
        StoreTrust::SingleKey([47; 32]),
        StoreTrust::IssuerKeyRing([91; 32]),
    ] {
        let directory = private_tempdir();
        let head = FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        };
        let state = State {
            head: head.clone(),
            used_nonces: BTreeSet::from([[5; 32], [6; 32]]),
            failed: false,
        };
        let (owner, _) = Store::open_inner(
            directory.path(),
            "owner",
            trust,
            head.clone(),
            /*allow_startup_head_advance*/ false,
        )
        .unwrap();
        drop(owner);
        let legacy = match trust {
            StoreTrust::SingleKey(key) => serde_json::json!({
                "schema": 1, "signer_id": "owner", "verifying_key": key, "state": state,
            }),
            StoreTrust::IssuerKeyRing(digest) => serde_json::json!({
                "schema": 2, "signer_id": "owner", "issuer_trust_sha256": digest, "state": state,
            }),
            StoreTrust::ControlledProfileV1(_) => {
                unreachable!("the two legacy fixtures have no controlled-profile schema")
            }
        };
        std::fs::write(
            directory.path().join("authority.json"),
            serde_json::to_vec(&legacy).unwrap(),
        )
        .unwrap();
        std::fs::remove_file(directory.path().join("authority.claims")).unwrap();
        let (owner, migrated) = Store::open_inner(
            directory.path(),
            "owner",
            trust,
            head.clone(),
            /*allow_startup_head_advance*/ false,
        )
        .unwrap();
        assert_eq!(migrated.head, state.head);
        assert_eq!(migrated.used_nonces, state.used_nonces);
        owner.append_claim(/*authority_epoch*/ 9, [7; 32]).unwrap();
        drop(owner);
        let (_, reopened) = Store::open_inner(
            directory.path(),
            "owner",
            trust,
            head,
            /*allow_startup_head_advance*/ false,
        )
        .unwrap();
        assert_eq!(
            reopened.used_nonces,
            BTreeSet::from([[5; 32], [6; 32], [7; 32]])
        );
    }
}

#[test]
fn legacy_journal_keeps_trust_binding_and_exact_head_checks() {
    let directory = private_tempdir();
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let (owner, _) = Store::open(directory.path(), "owner", [47; 32], head.clone()).unwrap();
    owner.append_claim(/*authority_epoch*/ 9, [5; 32]).unwrap();
    drop(owner);
    let legacy = serde_json::json!({
        "schema": 2, "signer_id": "owner", "verifying_key": ([47; 32]), "head": head,
    });
    std::fs::write(
        directory.path().join("authority.json"),
        serde_json::to_vec(&legacy).unwrap(),
    )
    .unwrap();
    assert!(matches!(
        Store::open(directory.path(), "owner", [48; 32], head.clone()),
        Err(FinalUseError::InvalidTrust)
    ));
    let (owner, migrated) =
        Store::open_exact(directory.path(), "owner", [47; 32], head.clone()).unwrap();
    assert_eq!(migrated.used_nonces, BTreeSet::from([[5; 32]]));
    drop(owner);
    let newer = FinalUseRevocations {
        revision: 2,
        ..head
    };
    assert!(matches!(
        Store::open_exact(directory.path(), "owner", [47; 32], newer),
        Err(FinalUseError::InvalidTrust)
    ));
}

#[test]
fn journal_length_observation_tracks_normal_append_and_reopen() {
    let directory = private_tempdir();
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let frame_bytes = u64::try_from(CLAIM_FRAME_BYTES).expect("fixed claim frame fits u64");
    let (owner, initial) =
        Store::open_exact(directory.path(), "owner", [47; 32], head.clone()).unwrap();
    assert!(initial.used_nonces.is_empty());
    assert_eq!(owner.claim_journal_bytes.load(Ordering::Relaxed), 0);
    owner.append_claim(/*authority_epoch*/ 9, [5; 32]).unwrap();
    owner.append_claim(/*authority_epoch*/ 9, [6; 32]).unwrap();
    assert_eq!(
        owner.claim_journal_bytes.load(Ordering::Relaxed),
        2 * frame_bytes
    );
    drop(owner);

    let (reopened, state) = Store::open_exact(directory.path(), "owner", [47; 32], head).unwrap();
    assert_eq!(state.used_nonces, BTreeSet::from([[5; 32], [6; 32]]));
    assert_eq!(
        reopened.claim_journal_bytes.load(Ordering::Relaxed),
        2 * frame_bytes
    );
    reopened
        .append_claim(/*authority_epoch*/ 9, [7; 32])
        .unwrap();
    assert_eq!(
        reopened.claim_journal_bytes.load(Ordering::Relaxed),
        3 * frame_bytes
    );
}

#[test]
fn journal_length_observation_tracks_physical_frames_and_compaction() {
    let directory = private_tempdir();
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let frame_bytes = u64::try_from(CLAIM_FRAME_BYTES).expect("fixed claim frame fits u64");
    let (owner, _) = Store::open_exact(directory.path(), "owner", [47; 32], head).unwrap();
    owner.append_claim(/*authority_epoch*/ 9, [5; 32]).unwrap();

    // Reading a later epoch filters the logical set, but retains the observed
    // physical bytes so the next append uses the complete journal length.
    assert!(
        owner
            .read_claims(/*authority_epoch*/ 10)
            .unwrap()
            .is_empty()
    );
    assert_eq!(
        owner.claim_journal_bytes.load(Ordering::Relaxed),
        frame_bytes
    );
    let next = State {
        head: FinalUseRevocations {
            authority_epoch: 10,
            revision: 2,
            revoked_grant_ids: BTreeSet::new(),
        },
        used_nonces: BTreeSet::new(),
        failed: false,
    };
    owner.persist(&next).unwrap();
    assert_eq!(owner.claim_journal_bytes.load(Ordering::Relaxed), 0);
    owner.append_claim(/*authority_epoch*/ 10, [6; 32]).unwrap();
    assert_eq!(
        owner.claim_journal_bytes.load(Ordering::Relaxed),
        frame_bytes
    );
    drop(owner);

    let (reopened, state) =
        Store::open_exact(directory.path(), "owner", [47; 32], next.head).unwrap();
    assert_eq!(state.used_nonces, BTreeSet::from([[6; 32]]));
    assert_eq!(
        reopened.claim_journal_bytes.load(Ordering::Relaxed),
        frame_bytes
    );
}

#[test]
fn journal_length_observation_mismatch_refuses_append_without_writing() {
    let directory = private_tempdir();
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let (owner, _) = Store::open_exact(directory.path(), "owner", [47; 32], head).unwrap();
    let frame_bytes = u64::try_from(CLAIM_FRAME_BYTES).expect("fixed claim frame fits u64");
    // Exercise the private observation contract without modifying journal
    // files, owner permissions, paths, or production authority state.
    owner
        .claim_journal_bytes
        .store(frame_bytes, Ordering::Relaxed);
    assert!(matches!(
        owner.append_claim(/*authority_epoch*/ 9, [5; 32]),
        Err(FinalUseError::InvalidTrust)
    ));
    assert!(
        read_bounded(&owner.root, "authority.claims", CLAIM_FRAME_BYTES)
            .unwrap()
            .is_empty()
    );
    assert_eq!(
        owner.claim_journal_bytes.load(Ordering::Relaxed),
        frame_bytes
    );
}

#[cfg(target_os = "linux")]
#[test]
fn read_admission_rejects_fifo_without_waiting_for_a_writer() {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::sync::mpsc;
    use std::sync::mpsc::RecvTimeoutError;
    use std::thread;
    use std::time::Duration;

    let directory = private_tempdir();
    let root = prepare_directory(directory.path()).expect("private state directory");
    let leaf = "read-admission.fifo";
    rustix::fs::mkfifoat(&root, leaf, Mode::RUSR | Mode::WUSR)
        .expect("create private FIFO fixture");
    let reader_root = root.try_clone().expect("clone private directory handle");
    let (sender, receiver) = mpsc::sync_channel(/*bound*/ 1);
    let reader = thread::spawn(move || {
        let result = open_private(&reader_root, leaf, Access::Read).map(|_| ());
        sender.send(result).expect("report read admission");
    });

    let result = receiver.recv_timeout(Duration::from_secs(/*secs*/ 2));
    // Keep a peer open until the reader is joined if admission regresses.
    // Cleanup must not leave a thread blocked on the fixture after the timeout.
    let cleanup_peer = if matches!(&result, Err(RecvTimeoutError::Timeout)) {
        Some(
            rustix::fs::openat(
                &root,
                leaf,
                OFlags::RDWR | OFlags::NONBLOCK | OFlags::NOFOLLOW | OFlags::CLOEXEC,
                Mode::empty(),
            )
            .expect("unblock a timed-out FIFO reader"),
        )
    } else {
        None
    };
    reader.join().expect("read admission thread");
    drop(cleanup_peer);

    assert!(matches!(
        result.expect("read admission waited for a FIFO peer"),
        Err(FinalUseError::UnsafeStateDirectory)
    ));
}
