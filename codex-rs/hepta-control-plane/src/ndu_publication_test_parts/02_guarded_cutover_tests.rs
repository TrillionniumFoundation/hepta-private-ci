
#[cfg(unix)]
#[test]
fn guarded_cutover_commits_real_callback_once_and_replays_original_wal() {
    let dir = private_control_dir();
    let path = dir.path().join("guarded-cutover.wal");
    let current = snapshot(3);
    let successor = snapshot(4);
    let migrated = Digest32::of_bytes(b"real-migrated-checkpoint");
    let mut physical_calls = 0;
    {
        let owner = NduPublicationOwnerV1::open_production(&path, current.clone(), Digest32::ZERO)
            .expect("Control owner");
        let (real_receipt, commit) = owner
            .publish_cutover_with_external_effect(
                &current,
                Digest32::ZERO,
                successor.clone(),
                migrated,
                || -> Result<_, &'static str> {
                    physical_calls += 1;
                    assert_eq!(
                        owner.current(),
                        Err(NduPublicationErrorV1::Indeterminate),
                        "the runtime callback must not see a publishable NDU frontier"
                    );
                    assert_eq!(
                        owner.read_original_local_frontier_v1(),
                        Err(NduPublicationErrorV1::Indeterminate),
                        "original Control Observer must not accept unresolved durable Begin"
                    );
                    assert_eq!(
                        owner.verify_original_cns_receipt_binding(&[0x53; 96]),
                        Err(NduPublicationErrorV1::Indeterminate),
                        "durable Begin must fence original CNS receipt joins until Commit"
                    );
                    assert_eq!(
                        owner.compare_and_publish_checkpoint(
                            &current,
                            Digest32::of_bytes(b"signed-read"),
                            Digest32::of_bytes(b"late-model"),
                            Digest32::ZERO,
                            Digest32::of_bytes(b"forbidden-checkpoint"),
                        ),
                        Err(NduPublicationErrorV1::Indeterminate),
                        "a callback must not reenter the Control lane to publish a tick"
                    );
                    Ok(("original-fsynced-runtime-receipt", vec![0x53; 96]))
                },
            )
            .expect("durable Prepare, external original receipt, Commit");
        assert_eq!(real_receipt, "original-fsynced-runtime-receipt");
        assert!(!commit.is_zero());
        assert_eq!(owner.current().unwrap(), (successor.clone(), migrated));
    }
    assert_eq!(physical_calls, 1, "the external effect is not replayable");
    // The fsynced Control C record must commit to the exact original-owner
    // receipt bytes returned from the callback, not merely the next route
    // digest, a bool success or a no-data OK. This fixture is not signed.
    let mut receipt_binding = b"hepta.control.ndu-publication.cns-original-receipt.v1\0".to_vec();
    receipt_binding.extend_from_slice(&(96_u64).to_be_bytes());
    receipt_binding.extend_from_slice(&[0x53; 96]);
    let expected_receipt_digest = Digest32::of_bytes(&receipt_binding).to_string();
    let journal = std::fs::read_to_string(&path).expect("original Control WAL");
    let commit_row = journal
        .lines()
        .find(|line| line.split('|').nth(4) == Some("C"))
        .expect("new guarded cutover must fsync a C event");
    assert_eq!(
        commit_row.split('|').nth(8),
        Some(expected_receipt_digest.as_str())
    );
    let expected_binding = Digest32::of_bytes(&receipt_binding);
    let reopened = NduPublicationOwnerV1::open_production(&path, successor.clone(), migrated)
        .expect("both durable journal phases replay");
    assert_eq!(reopened.current().unwrap(), (successor, migrated));
    assert_eq!(
        reopened.last_cns_original_receipt_binding().unwrap(),
        Some(expected_binding),
        "recovery must retain the exact committed original owner bytes digest"
    );
    assert_eq!(
        reopened.verify_original_cns_receipt_binding(&[0x53; 96]),
        Ok(()),
        "independent original-owner bytes must match the durable Control WAL"
    );
    assert_eq!(
        reopened.verify_original_cns_receipt_binding(&[0x54; 96]),
        Err(NduPublicationErrorV1::Stale),
        "a different externally signed receipt must not match this cutover"
    );
    assert_eq!(
        reopened.verify_original_cns_receipt_binding(&[]),
        Err(NduPublicationErrorV1::Invalid),
        "a missing original receipt cannot satisfy the observer join"
    );
}

#[cfg(unix)]
#[test]
fn missing_or_unbounded_original_cns_receipt_never_commits_control_handoff() {
    for receipt_bytes in [0_usize, 63, 32 * 1024 + 1] {
        let root = private_control_dir();
        let path = root.path().join("ambiguous-original-receipt.wal");
        let original = snapshot(3);
        let mut calls = 0_usize;
        let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
            .expect("original Control owner");
        let result = owner.publish_cutover_with_external_effect(
            &original,
            Digest32::ZERO,
            snapshot(4),
            Digest32::of_bytes(b"migrated-child-state"),
            || -> Result<((), Vec<u8>), &'static str> {
                calls += 1;
                Ok(((), vec![0x55; receipt_bytes]))
            },
        );
        assert_eq!(result, Err(NduPublicationErrorV1::Indeterminate));
        assert_eq!(calls, 1, "unknown external effect cannot be retried");
        assert_eq!(owner.current(), Err(NduPublicationErrorV1::Poisoned));
        assert_eq!(
            owner.last_cns_original_receipt_binding(),
            Err(NduPublicationErrorV1::Poisoned)
        );
        drop(owner);

        let durable = std::fs::read_to_string(&path).expect("durable prepared WAL");
        assert!(
            durable
                .lines()
                .any(|line| line.split('|').nth(4) == Some("B")),
            "original Begin must remain for independent recovery"
        );
        assert!(
            !durable
                .lines()
                .any(|line| line.split('|').nth(4) == Some("C")),
            "a fake original-owner acknowledgement cannot issue Control Commit"
        );
        assert_eq!(
            NduPublicationOwnerV1::open_production(&path, original, Digest32::ZERO)
                .expect_err("orphan Begin must quarantine restart"),
            NduPublicationErrorV1::Indeterminate
        );
    }
}

#[cfg(unix)]
#[test]
fn unsigned_ndu_owner_or_policy_change_is_denied_before_durable_begin() {
    let dir = private_control_dir();
    let path = dir.path().join("untrusted-handoff.wal");
    let original = snapshot(3);
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("owner");
    let original_bytes = std::fs::read(&path).expect("recorded frontier");

    let mut different_owner = snapshot(4);
    different_owner.owner_id = StableId::new("different-ndu-issuer").unwrap();
    let mut different_policy = snapshot(4);
    different_policy.policy_digest = Digest32::of_bytes(b"unsigned-new-policy");
    for successor in [different_owner, different_policy] {
        let mut effects = 0;
        assert!(matches!(
            owner.publish_cutover_with_external_effect(
                &original,
                Digest32::ZERO,
                successor,
                Digest32::of_bytes(b"migrated"),
                || -> Result<((), Vec<u8>), &'static str> {
                    effects += 1;
                    Ok(((), vec![0x54; 96]))
                },
            ),
            Err(NduPublicationErrorV1::Stale)
        ));
        assert_eq!(effects, 0, "no unchecked trust-root effect may run");
    }
    assert_eq!(owner.current().unwrap(), (original, Digest32::ZERO));
    assert_eq!(std::fs::read(&path).unwrap(), original_bytes);
}

#[cfg(unix)]
#[test]
fn insufficient_space_for_commit_denies_before_durable_begin_or_model() {
    let dir = private_control_dir();
    let path = dir.path().join("bounded-control.wal");
    let original = snapshot(3);
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("Control owner");
    // The capacity fixture deliberately changes an in-memory length but
    // does NOT append that many bytes to the real fsynced original WAL.
    // Restore this test-only override before using a live public readback:
    // production correctly refuses a fabricated length as Indeterminate.
    let authentic_bytes = {
        let mut state = owner.state.lock().expect("fixture owner");
        let actual = state.bytes;
        state.bytes = MAX_BYTES - MAX_ROW as u64;
        actual
    };
    let before = std::fs::read(&path).expect("authentic Control history");
    assert_eq!(authentic_bytes, before.len() as u64);
    let mut external_calls = 0;
    assert!(matches!(
        owner.publish_cutover_with_external_effect(
            &original,
            Digest32::ZERO,
            snapshot(4),
            Digest32::of_bytes(b"successor-state"),
            || -> Result<((), Vec<u8>), &'static str> {
                external_calls += 1;
                Ok(((), vec![0x55; 96]))
            },
        ),
        Err(NduPublicationErrorV1::Capacity)
    ));
    assert_eq!(external_calls, 0, "do not enter the external effect");
    assert_eq!(std::fs::read(&path).unwrap(), before);
    {
        let mut state = owner.state.lock().expect("fixture owner");
        assert_eq!(state.bytes, MAX_BYTES - MAX_ROW as u64);
        assert!(
            !state.pending_cutover,
            "capacity denial may not stage Begin"
        );
        assert!(
            !state.poisoned,
            "no disk IO or ambiguous effect has occurred"
        );
        // Restore the original physical length, not a fabricated success.
        state.bytes = authentic_bytes;
    }
    assert_eq!(owner.current().unwrap(), (original, Digest32::ZERO));
}

#[cfg(unix)]
#[test]
fn fabricated_control_wal_length_poisoned_by_real_owner_readback() {
    let dir = private_control_dir();
    let path = dir.path().join("mismatched-original-length.wal");
    let original = snapshot(3);
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("original fsynced Control WAL");
    let authentic = std::fs::read(&path).expect("original Control data");
    {
        let mut state = owner.state.lock().expect("fault injection only");
        state.bytes = state.bytes.checked_add(1).expect("small fixture WAL");
    }
    assert_eq!(
        owner.current(),
        Err(NduPublicationErrorV1::Indeterminate),
        "fabricated in-memory length is not a valid original WAL frontier",
    );
    assert_eq!(
        owner.current(),
        Err(NduPublicationErrorV1::Poisoned),
        "an integrity mismatch is sticky within the serving owner",
    );
    assert_eq!(std::fs::read(&path).unwrap(), authentic);
    drop(owner);
    let recovered = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("cold replay may revalidate the untouched original WAL");
    assert_eq!(recovered.current().unwrap(), (original, Digest32::ZERO));
}

#[cfg(unix)]
#[test]
fn lost_wal_during_real_callback_never_publishes_success_or_recreates_history() {
    let dir = private_control_dir();
    let path = dir.path().join("lost-mid-effect.wal");
    let original = snapshot(3);
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("Control owner");
    let mut external_calls = 0;
    assert!(matches!(
        owner.publish_cutover_with_external_effect(
            &original,
            Digest32::ZERO,
            snapshot(4),
            Digest32::of_bytes(b"successor-state"),
            || -> Result<((), Vec<u8>), &'static str> {
                external_calls += 1;
                std::fs::remove_file(&path).expect("simulate physical WAL loss");
                Ok(((), vec![0x55; 96]))
            },
        ),
        Err(NduPublicationErrorV1::Indeterminate)
    ));
    assert_eq!(external_calls, 1, "an uncertain effect cannot be replayed");
    assert_eq!(owner.current(), Err(NduPublicationErrorV1::Poisoned));
    drop(owner);
    assert!(!path.exists(), "no silent replacement of original WAL");
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&path, original, Digest32::ZERO),
        Err(NduPublicationErrorV1::Indeterminate)
    ));
    assert!(
        !path.exists(),
        "recovery does not invent replacement history"
    );
}
