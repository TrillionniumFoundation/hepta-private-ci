#[cfg(unix)]
#[test]
fn missing_original_migration_writer_lock_never_creates_second_writer() {
    let root = private_root();
    let (migration, anchor) = prepared();
    let authority = ObservedAuthority::new(anchor);
    let _original = owner(root.path(), migration.clone(), authority.clone());
    let lock = root.path().join(crate::durable::SIDECAR_LOCK_FILE);
    fs::remove_file(&lock).expect("unlink original writer lock");
    assert!(matches!(
        CellSplitChildStateCasOwnerV1::open(root.path(), execution_plan(), migration, authority,),
        Err(CellSplitChildStateCasErrorV1::Durable(_))
    ));
    assert!(!lock.exists(), "must not mint a replacement writer lock");
    assert!(root.path().join(FROZEN).exists());
}

#[test]
fn missing_frozen_migration_manifest_never_reinitializes_an_existing_owner() {
    for committed in [false, true] {
        for lose_input in [false, true] {
            let root = private_root();
            let (migration, anchor) = prepared();
            let authority = ObservedAuthority::new(anchor);
            let request = operation(&execution_plan());
            let mut original = owner(root.path(), migration.clone(), authority.clone());
            if committed {
                original
                    .commit_once(&request)
                    .expect("persist original child batch");
                assert!(original.read_committed(&request).unwrap().is_some());
            }
            drop(original);

            let missing = root.path().join(if lose_input {
                "migration-frozen-input.json"
            } else {
                "migration-frozen-plan.json"
            });
            fs::remove_file(&missing).expect("simulate manifest loss");
            assert!(matches!(
                CellSplitChildStateCasOwnerV1::open(
                    root.path(),
                    execution_plan(),
                    migration.clone(),
                    authority.clone(),
                ),
                Err(CellSplitChildStateCasErrorV1::Ambiguous)
            ));
            assert!(!missing.exists(), "lost manifest must not be regenerated");
        }
    }
}

#[test]
fn real_q24_children_commit_atomically_and_reopen_from_original_bytes() {
    let root = private_root();
    let (migration, anchor) = prepared();
    let auth = ObservedAuthority::new(anchor);
    let intent = operation(&execution_plan());
    {
        let mut batch = owner(root.path(), migration.clone(), auth.clone());
        assert!(batch.read_committed(&intent).expect("empty").is_none());
        assert_eq!(
            batch
                .current_sequence_for_intent(&intent)
                .expect("pre-commit revision"),
            migration.parent_anchor().sequence
        );
        batch.commit_once(&intent).expect("real typed child CAS");
        let committed = batch
            .read_committed(&intent)
            .expect("readback")
            .expect("marker");
        assert!(
            batch
                .verify_current(&intent, &committed)
                .expect("live readback")
        );
        assert_eq!(
            committed.owner_sequence,
            migration.parent_anchor().sequence + 1
        );
        assert_eq!(
            batch
                .current_sequence_for_intent(&intent)
                .expect("post-commit revision"),
            committed.owner_sequence
        );
        for (index, child) in migration.children().iter().enumerate() {
            let path = batch.child_path(
                index,
                &intent,
                CellStateMigrationV1::child_payload_digest(child),
            );
            assert_eq!(
                fs::read(path).expect("Q24 payload"),
                encode_cell_state_v1(child)
            );
        }
        assert!(owner_try_reopen(root.path(), migration.clone(), auth.clone()).is_err());
    }
    let mut reopened = owner(root.path(), migration.clone(), auth.clone());
    let signed = reopened
        .read_committed(&intent)
        .unwrap()
        .expect("reopened marker");
    assert!(reopened.verify_current(&intent, &signed).unwrap());
    assert_eq!(
        reopened
            .current_sequence_for_intent(&intent)
            .expect("recovered revision"),
        signed.owner_sequence
    );
    assert!(matches!(
        reopened.commit_once(&intent),
        Err(CellSplitChildStateCasErrorV1::Ambiguous)
    ));
    let path = reopened.child_path(
        0,
        &intent,
        CellStateMigrationV1::child_payload_digest(&migration.children()[0]),
    );
    fs::write(path, b"tampered child Q24").expect("external corruption");
    assert!(reopened.read_committed(&intent).is_err());
    assert!(reopened.verify_current(&intent, &signed).is_err());
}

#[test]
fn abandoned_partial_child_and_stale_authority_never_publish_a_batch_marker() {
    let root = private_root();
    let (migration, anchor) = prepared();
    let auth = ObservedAuthority::new(anchor);
    let intent = operation(&execution_plan());
    let mut batch = owner(root.path(), migration.clone(), auth.clone());
    auth.final_use_good.store(false, Ordering::Release);
    assert!(batch.commit_once(&intent).is_err());
    assert!(batch.read_committed(&intent).unwrap().is_none());
    auth.final_use_good.store(true, Ordering::Release);
    let child = &migration.children()[0];
    let path = batch.child_path(
        0,
        &intent,
        CellStateMigrationV1::child_payload_digest(child),
    );
    fs::write(&path, b"partial first child").expect("simulate power loss");
    assert!(matches!(
        batch.commit_once(&intent),
        Err(CellSplitChildStateCasErrorV1::Ambiguous)
    ));
    assert!(batch.read_committed(&intent).unwrap().is_none());
    assert_eq!(
        batch
            .current_sequence_for_intent(&intent)
            .expect("partial child is not a committed batch"),
        batch.migration.parent_anchor().sequence
    );
    drop(batch);
    let mut recovered = owner(root.path(), migration, auth);
    assert!(matches!(
        recovered.commit_once(&intent),
        Err(CellSplitChildStateCasErrorV1::Ambiguous)
    ));
    assert!(recovered.read_committed(&intent).unwrap().is_none());
}

#[test]
fn independent_cas_or_parent_anchor_revocation_fences_existing_batch() {
    let root = private_root();
    let (migration, anchor) = prepared();
    let auth = ObservedAuthority::new(anchor);
    let intent = operation(&execution_plan());
    let mut batch = owner(root.path(), migration, auth.clone());
    batch.commit_once(&intent).expect("committed");
    let receipt = batch.read_committed(&intent).unwrap().expect("committed");
    auth.cas_good.store(false, Ordering::Release);
    assert!(batch.verify_current(&intent, &receipt).is_err());
    auth.cas_good.store(true, Ordering::Release);
    auth.final_use_good.store(false, Ordering::Release);
    assert!(batch.verify_current(&intent, &receipt).is_err());
    auth.final_use_good.store(true, Ordering::Release);
    *auth.live.lock().expect("anchor") = JournalAnchor {
        sequence: anchor.sequence + 1,
        checkpoint_digest: digest("different parent checkpoint"),
    };
    assert!(batch.verify_current(&intent, &receipt).is_err());
}

#[test]
fn frozen_projected_input_tamper_is_denied_without_publishing_children() {
    let root = private_root();
    let (migration, anchor) = prepared();
    let auth = ObservedAuthority::new(anchor);
    let request = operation(&execution_plan());
    let mut batch = owner(root.path(), migration.clone(), auth.clone());
    let path = root.path().join("migration-frozen-input.json");
    let original = fs::read(&path).expect("frozen original projection");
    assert!(!original.is_empty());
    fs::write(&path, b"alternate state substituted").expect("out-of-band change");
    assert!(batch.authorize_execute(&request).is_err());
    assert!(batch.read_committed(&request).is_err());
    assert!(!batch.commit_path(&request).exists());
    drop(batch);
    assert!(owner_try_reopen(root.path(), migration, auth).is_err());
}
