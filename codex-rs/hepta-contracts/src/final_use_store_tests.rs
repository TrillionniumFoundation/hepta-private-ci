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
    owner.append_claim(9, [5; 32]).unwrap();
    owner.append_claim(9, [6; 32]).unwrap();
    assert_eq!(
        owner.claim_journal_bytes.load(Ordering::Relaxed),
        2 * frame_bytes
    );
    drop(owner);

    let (reopened, state) =
        Store::open_exact(directory.path(), "owner", [47; 32], head.clone()).unwrap();
    assert_eq!(state.used_nonces, BTreeSet::from([[5; 32], [6; 32]]));
    assert_eq!(
        reopened.claim_journal_bytes.load(Ordering::Relaxed),
        2 * frame_bytes
    );
    reopened.append_claim(9, [7; 32]).unwrap();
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
    owner.append_claim(9, [5; 32]).unwrap();

    // Reading a later epoch filters the logical set, but retains the observed
    // physical bytes so the next append uses the complete journal length.
    assert!(owner.read_claims(10).unwrap().is_empty());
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
    owner.append_claim(10, [6; 32]).unwrap();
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
        owner.append_claim(9, [5; 32]),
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
