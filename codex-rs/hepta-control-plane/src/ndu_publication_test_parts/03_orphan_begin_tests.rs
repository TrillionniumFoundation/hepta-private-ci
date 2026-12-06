
#[cfg(unix)]
#[test]
fn original_pending_begin_inspector_reads_only_fsynced_wal_after_crash() {
    let dir = private_control_dir();
    let path = dir.path().join("observed-orphan.wal");
    let original = snapshot(3);
    let successor = snapshot(4);
    let migrated = Digest32::of_bytes(b"orphan-migrated-checkpoint");
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("original durable Control owner");
    let effect = owner.publish_cutover_with_external_effect(
        &original,
        Digest32::ZERO,
        successor.clone(),
        migrated,
        || -> Result<((), Vec<u8>), &'static str> {
            Err("CNS effect is ambiguous after durable Begin")
        },
    );
    assert_eq!(effect, Err(NduPublicationErrorV1::Indeterminate));
    assert!(matches!(
        NduPublicationOwnerV1::inspect_original_pending_begin_v1(&path, &original, Digest32::ZERO,),
        Err(NduPublicationErrorV1::WriterUnavailable)
    ));
    drop(owner);
    let wal_before = std::fs::read(&path).expect("immutable original WAL");
    let marker = path.with_file_name("observed-orphan.wal.owner-lock");
    let marker_before = std::fs::read(&marker).expect("original owner marker");
    let observed =
        NduPublicationOwnerV1::inspect_original_pending_begin_v1(&path, &original, Digest32::ZERO)
            .expect("read-only recovery observation of the original pending Begin");
    assert_eq!(
        observed.predecessor_semantic_digest,
        original.semantic_digest().unwrap()
    );
    assert_eq!(
        observed.successor_semantic_digest,
        successor.semantic_digest().unwrap()
    );
    assert_eq!(observed.previous_checkpoint, Digest32::ZERO);
    assert_eq!(observed.migrated_checkpoint, migrated);
    assert_eq!(observed.sequence, 2, "genesis plus fsynced Begin only");
    assert_eq!(observed.wal_bytes, wal_before.len() as u64);
    assert!(!observed.head.is_zero());
    assert_eq!(
        observed,
        NduPublicationOwnerV1::inspect_original_pending_begin_v1(&path, &original, Digest32::ZERO,)
            .expect("second read from exactly the same original history")
    );
    assert_eq!(std::fs::read(&path).unwrap(), wal_before);
    assert_eq!(std::fs::read(&marker).unwrap(), marker_before);
    assert!(
        matches!(
            NduPublicationOwnerV1::open_production(&path, original, Digest32::ZERO),
            Err(NduPublicationErrorV1::Indeterminate)
        ),
        "observation cannot resolve quarantine or mint Control Commit"
    );
}

#[cfg(unix)]
#[test]
fn original_pending_begin_inspector_refuses_non_orphan_or_mutated_prefix() {
    use std::io::Write as _;

    let dir = private_control_dir();
    let path = dir.path().join("pending-probe-denial.wal");
    let original = snapshot(3);
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("original Control WAL genesis");
    drop(owner);
    assert!(matches!(
        NduPublicationOwnerV1::inspect_original_pending_begin_v1(&path, &original, Digest32::ZERO,),
        Err(NduPublicationErrorV1::Stale)
    ));
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("original re-open");
    let _ = owner.publish_cutover_with_external_effect(
        &original,
        Digest32::ZERO,
        snapshot(4),
        Digest32::of_bytes(b"orphan"),
        || -> Result<((), Vec<u8>), &'static str> { Err("missing original CNS receipt") },
    );
    drop(owner);
    assert!(
        matches!(
            NduPublicationOwnerV1::inspect_original_pending_begin_v1(
                &path,
                &snapshot(8),
                Digest32::ZERO,
            ),
            Err(NduPublicationErrorV1::Indeterminate)
        ),
        "wrong frozen predecessor cannot describe a pending Begin"
    );

    // Corrupt the first history row, leaving the actual last Begin in place.
    // A last-hash-only probe would falsely accept this tampered prefix.
    let mut wal = std::fs::read(&path).expect("durable WAL");
    assert!(wal.len() > 300, "genesis and Begin");
    wal[1] ^= 1;
    let mut original_fd = std::fs::OpenOptions::new()
        .write(true)
        .open(&path)
        .expect("test-only original inode tamper");
    original_fd
        .write_all(&wal)
        .expect("overwrite original inode");
    original_fd.sync_all().expect("fsync original tamper");
    assert!(matches!(
        NduPublicationOwnerV1::inspect_original_pending_begin_v1(&path, &original, Digest32::ZERO,),
        Err(NduPublicationErrorV1::Indeterminate)
    ));
}

#[cfg(unix)]
#[test]
fn original_pending_begin_inspector_repeated_cold_reopen_retains_quarantine() {
    // A prior hosted native run intermittently failed the precise orphan-B
    // Indeterminate requirement. Exercise distinct real fsynced WAL inodes,
    // not just repeat a cached observation of one in-memory owner.
    for attempt in 0..32 {
        let dir = private_control_dir();
        let path = dir.path().join("repeated-orphan.wal");
        let marker = dir.path().join("repeated-orphan.wal.owner-lock");
        let predecessor = snapshot(3);
        let successor = snapshot(4);
        let migrated = Digest32::of_bytes(b"repeated-orphan-migration");
        let mut external_calls = 0_usize;
        {
            let owner =
                NduPublicationOwnerV1::open_production(&path, predecessor.clone(), Digest32::ZERO)
                    .expect("fsynced original Control genesis");
            assert_eq!(
                owner.publish_cutover_with_external_effect(
                    &predecessor,
                    Digest32::ZERO,
                    successor.clone(),
                    migrated,
                    || -> Result<((), Vec<u8>), &'static str> {
                        external_calls += 1;
                        Err("original CNS effect outcome unknown")
                    },
                ),
                Err(NduPublicationErrorV1::Indeterminate),
            );
            assert_eq!(owner.current(), Err(NduPublicationErrorV1::Poisoned));
        }
        assert_eq!(external_calls, 1, "attempt {attempt}: one external call");
        let original_wal = std::fs::read(&path).expect("original fsynced WAL");
        let original_marker = std::fs::read(&marker).expect("original owner marker");
        assert_eq!(
            original_wal.iter().filter(|&&byte| byte == b'\n').count(),
            2,
            "attempt {attempt}: one genesis and one original Begin"
        );
        let observed = NduPublicationOwnerV1::inspect_original_pending_begin_v1(
            &path,
            &predecessor,
            Digest32::ZERO,
        )
        .expect("read-only cold orphan inspection");
        assert_eq!(observed.sequence, 2);
        assert_eq!(observed.migrated_checkpoint, migrated);

        for (frozen, checkpoint) in [
            (predecessor.clone(), Digest32::ZERO),
            (successor.clone(), migrated),
        ] {
            let reopened = NduPublicationOwnerV1::open_production(&path, frozen, checkpoint);
            assert_eq!(
                reopened.err(),
                Some(NduPublicationErrorV1::Indeterminate),
                "attempt {attempt}: never adopt an unresolved physical effect"
            );
        }
        assert_eq!(std::fs::read(&path).unwrap(), original_wal);
        assert_eq!(std::fs::read(&marker).unwrap(), original_marker);
    }
}

#[cfg(unix)]
#[test]
fn orphaned_durable_prepare_fences_model_and_cutover_after_restart() {
    let dir = private_control_dir();
    let path = dir.path().join("unknown-physical-effect.wal");
    let original = snapshot(3);
    let mut calls = 0;
    {
        let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
            .expect("Control owner");
        assert!(matches!(
            owner.publish_cutover_with_external_effect(
                &original,
                Digest32::ZERO,
                snapshot(4),
                Digest32::of_bytes(b"unknown-migrated"),
                || -> Result<((), Vec<u8>), &'static str> {
                    calls += 1;
                    Err("runtime already entered but original receipt unavailable")
                },
            ),
            Err(NduPublicationErrorV1::Indeterminate)
        ));
        assert_eq!(owner.current(), Err(NduPublicationErrorV1::Poisoned));
        assert_eq!(
            owner.compare_and_publish_checkpoint(
                &original,
                Digest32::of_bytes(b"signed-read"),
                Digest32::of_bytes(b"tick"),
                Digest32::ZERO,
                Digest32::of_bytes(b"new-checkpoint"),
            ),
            Err(NduPublicationErrorV1::Poisoned)
        );
    }
    let recorded = std::fs::read(&path).expect("durable unresolved history");
    assert_eq!(
        recorded.iter().filter(|&&byte| byte == b'\n').count(),
        2,
        "the original WAL must retain genesis and the fsynced orphan Begin"
    );
    assert_eq!(
        calls, 1,
        "the model/router must never replay an unknown effect"
    );
    // The exact error is part of fail-closed recovery semantics. Include the
    // actual hosted error in the assertion instead of admitting any failure.
    let reopened = NduPublicationOwnerV1::open_production(&path, original, Digest32::ZERO);
    assert_eq!(
        reopened.err(),
        Some(NduPublicationErrorV1::Indeterminate),
        "an orphaned original Begin must not recover or change error class"
    );
    assert_eq!(
        std::fs::read(&path).expect("journal preserved"),
        recorded,
        "no stale-startup write may erase or upgrade an orphan Begin"
    );
}

#[cfg(unix)]
#[test]
fn concurrent_model_checkpoint_and_guarded_runtime_cutover_have_one_winner() {
    use std::sync::Arc;
    use std::sync::Barrier;
    use std::sync::atomic::AtomicUsize;
    use std::sync::atomic::Ordering;
    use std::thread;

    let dir = private_control_dir();
    let path = dir.path().join("guarded-race.wal");
    let old = snapshot(3);
    let model_checkpoint = Digest32::of_bytes(b"model-winner");
    let migrated = Digest32::of_bytes(b"runtime-winner");
    let owner = Arc::new(
        NduPublicationOwnerV1::open_production(&path, old.clone(), Digest32::ZERO)
            .expect("durable Control owner"),
    );
    let physical_calls = Arc::new(AtomicUsize::new(0));
    let barrier = Arc::new(Barrier::new(3));

    let model_owner = Arc::clone(&owner);
    let model_barrier = Arc::clone(&barrier);
    let model_old = old.clone();
    let model = thread::spawn(move || {
        model_barrier.wait();
        model_owner.compare_and_publish_checkpoint(
            &model_old,
            Digest32::of_bytes(b"signed-model-read"),
            Digest32::of_bytes(b"model-tick"),
            Digest32::ZERO,
            model_checkpoint,
        )
    });

    let cns_owner = Arc::clone(&owner);
    let cns_barrier = Arc::clone(&barrier);
    let cns_calls = Arc::clone(&physical_calls);
    let cns_old = old.clone();
    let cns = thread::spawn(move || {
        cns_barrier.wait();
        cns_owner.publish_cutover_with_external_effect(
            &cns_old,
            Digest32::ZERO,
            snapshot(4),
            migrated,
            || -> Result<((), Vec<u8>), &'static str> {
                cns_calls.fetch_add(1, Ordering::SeqCst);
                Ok(((), vec![0x54; 96]))
            },
        )
    });
    barrier.wait();
    let model_ok = model.join().expect("model join").is_ok();
    let cns_ok = cns.join().expect("CNS join").is_ok();
    assert_ne!(model_ok, cns_ok, "one frozen predecessor can commit once");
    assert_eq!(
        physical_calls.load(Ordering::SeqCst),
        usize::from(cns_ok),
        "a stale CNS route must not perform the external effect"
    );
    let (live, checkpoint) = owner.current().expect("single surviving frontier");
    if model_ok {
        assert_eq!((live.clone(), checkpoint), (old, model_checkpoint));
    } else {
        assert_eq!((live.clone(), checkpoint), (snapshot(4), migrated));
    }
    drop(owner);
    let restored = NduPublicationOwnerV1::open_production(&path, live.clone(), checkpoint)
        .expect("winner's exact original WAL must replay");
    assert_eq!(restored.current().unwrap(), (live, checkpoint));
}
