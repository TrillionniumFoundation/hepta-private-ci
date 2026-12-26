use super::*;

#[test]
fn image_rejects_revision_commits_reordered_with_consistent_global_frontiers() {
    let mut store = store();
    for (operation, content) in [("intent:ordered:1", "v1"), ("intent:ordered:2", "v2")] {
        let value = candidate("memory:ordered", content, MemoryAdmissionKind::Observation);
        let write = intent(&store, operation, &value);
        store
            .append_admitted(&Verifier, value, write)
            .expect("append revision");
    }
    let mut image = store.export_image().expect("export image");
    let earlier = image.journal[0].receipt.snapshot_key.clone();
    let later = image.journal[1].receipt.snapshot_key.clone();
    image.journal[0].receipt.committed_frontier = later.vector.memory_ledger_frontier;
    image.journal[0].receipt.snapshot_key = later;
    image.journal[1].receipt.committed_frontier = earlier.vector.memory_ledger_frontier;
    image.journal[1].receipt.snapshot_key = earlier;
    image.image_digest = image.compute_image_digest();

    assert_eq!(
        image.validate(),
        Err(CognitiveStoreV2Error::ImageReceiptCoverageMismatch)
    );
}

#[test]
fn unchanged_image_receipt_must_name_the_live_head_at_its_exact_cut() {
    let mut store = store();
    let value = candidate("memory:retry-cut", "v1", MemoryAdmissionKind::Observation);
    for operation in ["intent:retry-cut:insert", "intent:retry-cut:unchanged"] {
        let write = intent(&store, operation, &value);
        store
            .append_admitted(&Verifier, value.clone(), write)
            .expect("append or unchanged");
    }
    let corrected = candidate("memory:retry-cut", "v2", MemoryAdmissionKind::Observation);
    let write = intent(&store, "intent:retry-cut:correct", &corrected);
    let correction = store
        .append_admitted(&Verifier, corrected, write)
        .expect("correct");
    let image = store.export_image().expect("export image");

    let mut future_revision = image.clone();
    let unchanged = future_revision
        .journal
        .iter_mut()
        .find(|entry| entry.receipt.disposition == MemoryWriteDisposition::Unchanged)
        .expect("unchanged receipt");
    unchanged.receipt.record_digest = correction.record_digest;
    future_revision.image_digest = future_revision.compute_image_digest();
    assert!(matches!(
        future_revision.validate(),
        Err(CognitiveStoreV2Error::JournalSnapshotMismatch(_))
    ));

    let mut superseded_revision = image;
    let unchanged = superseded_revision
        .journal
        .iter_mut()
        .find(|entry| entry.receipt.disposition == MemoryWriteDisposition::Unchanged)
        .expect("unchanged receipt");
    unchanged.receipt.committed_frontier = correction.committed_frontier;
    unchanged.receipt.snapshot_key = correction.snapshot_key;
    superseded_revision.image_digest = superseded_revision.compute_image_digest();
    assert!(matches!(
        superseded_revision.validate(),
        Err(CognitiveStoreV2Error::JournalSnapshotMismatch(_))
    ));
}

#[test]
fn unchanged_image_receipt_cannot_claim_a_tombstone_as_unchanged_admission() {
    let mut store = store();
    let value = candidate(
        "memory:retry-delete",
        "v1",
        MemoryAdmissionKind::Observation,
    );
    for operation in [
        "intent:retry-delete:insert",
        "intent:retry-delete:unchanged",
    ] {
        let write = intent(&store, operation, &value);
        store
            .append_admitted(&Verifier, value.clone(), write)
            .expect("append or unchanged");
    }
    let forgotten = store
        .forget(
            &Verifier,
            ForgetIntentV2 {
                intent_id: id("forget:retry-delete"),
                record_id: value.candidate_id,
                expected_snapshot: store.snapshot_key().clone(),
                writer_fence_digest: digest("writer-fence"),
                authorization_digest: digest("authorization"),
                reason_digest: digest("delete"),
            },
        )
        .expect("forget");
    let mut image = store.export_image().expect("export image");
    let unchanged = image
        .journal
        .iter_mut()
        .find(|entry| entry.receipt.disposition == MemoryWriteDisposition::Unchanged)
        .expect("unchanged receipt");
    unchanged.receipt.record_digest = forgotten.record_digest;
    unchanged.receipt.committed_frontier = forgotten.committed_frontier;
    unchanged.receipt.snapshot_key = forgotten.snapshot_key;
    image.image_digest = image.compute_image_digest();

    assert!(matches!(
        image.validate(),
        Err(CognitiveStoreV2Error::JournalSnapshotMismatch(_))
    ));
}

#[test]
fn reopen_capacity_reduction_preserves_the_tombstone_revision_and_journal_reserve() {
    let mut store = AdmittedCognitiveStoreV2::new(
        snapshot_key(),
        digest("writer-fence"),
        /*maximum_record_revisions*/ 2,
    )
    .expect("store with two ordinary revisions");
    for (record, operation) in [
        ("memory:reserve:1", "intent:reserve:1"),
        ("memory:reserve:2", "intent:reserve:2"),
    ] {
        let value = candidate(record, "v1", MemoryAdmissionKind::Observation);
        let write = intent(&store, operation, &value);
        store
            .append_admitted(&Verifier, value, write)
            .expect("append");
    }
    let image = store.export_image().expect("export image");
    assert_eq!(
        AdmittedCognitiveStoreV2::reopen(image, /*maximum_record_revisions*/ 1),
        Err(CognitiveStoreV2Error::InvalidCapacity)
    );

    let mut store = AdmittedCognitiveStoreV2::new(
        snapshot_key(),
        digest("writer-fence"),
        /*maximum_record_revisions*/ 2,
    )
    .expect("store with larger journal");
    let value = candidate(
        "memory:reserve:journal",
        "v1",
        MemoryAdmissionKind::Observation,
    );
    for operation in [
        "intent:reserve:journal:1",
        "intent:reserve:journal:2",
        "intent:reserve:journal:3",
        "intent:reserve:journal:4",
    ] {
        let write = intent(&store, operation, &value);
        store
            .append_admitted(&Verifier, value.clone(), write)
            .expect("append or unchanged");
    }
    let image = store.export_image().expect("export image");
    assert_eq!(
        AdmittedCognitiveStoreV2::reopen(image, /*maximum_record_revisions*/ 1),
        Err(CognitiveStoreV2Error::InvalidCapacity)
    );
}

#[test]
fn full_snapshot_rejects_rebinding_a_valid_record_set_to_an_unrelated_cut() {
    let mut store = store();
    let value = candidate(
        "memory:snapshot-cut",
        "v1",
        MemoryAdmissionKind::Observation,
    );
    let write = intent(&store, "intent:snapshot-cut", &value);
    store
        .append_admitted(&Verifier, value, write)
        .expect("append");
    let snapshot = store
        .open_snapshot(
            /*now_unix_ms*/ 10,
            SnapshotOpenRequestV2 {
                request_id: id("snapshot:cut"),
                scope_id: id("scope:store"),
                purpose_id: id("purpose:memory"),
                minimum_memory_frontier: 1,
                minimum_tombstone_frontier: 1,
                authority_epoch: 1,
                deadline_unix_ms: 100,
                lease_duration_ms: 10,
            },
        )
        .expect("open snapshot");

    let mut wrong_generation = snapshot.clone();
    let mut vector = wrong_generation.snapshot_key.vector.clone();
    vector.memory_ledger_frontier += 1;
    wrong_generation.snapshot_key = CognitiveSnapshotKeyV1::new(vector).expect("valid key");
    wrong_generation.receipt_digest = wrong_generation.compute_receipt_digest();
    assert_eq!(
        wrong_generation.validate(/*now_unix_ms*/ 10),
        Err(CognitiveStoreV2Error::SnapshotConflict)
    );

    let mut wrong_sequence = snapshot;
    wrong_sequence.sequence = LogicalSequence::new(/*value*/ 3).expect("valid sequence");
    wrong_sequence.receipt_digest = wrong_sequence.compute_receipt_digest();
    assert_eq!(
        wrong_sequence.validate(/*now_unix_ms*/ 10),
        Err(CognitiveStoreV2Error::ImageSequenceMismatch)
    );
}

#[test]
fn snapshot_envelopes_reject_future_opening_times_and_excessive_leases() {
    let store = store();
    let page = store
        .open_snapshot_page(
            /*now_unix_ms*/ 10,
            page_request(
                &store,
                "page:lease",
                /*after*/ None,
                /*maximum_records*/ 1,
            ),
        )
        .expect("open page");
    assert_eq!(
        page.validate(/*now_unix_ms*/ 9),
        Err(CognitiveStoreV2Error::SnapshotLeaseExpired)
    );
    let mut extended = page;
    extended.lease_expires_unix_ms = extended.opened_at_unix_ms + MAX_V2_SNAPSHOT_LEASE_MS + 1;
    extended.page_digest = extended.compute_page_digest();
    assert_eq!(
        extended.validate(/*now_unix_ms*/ 10),
        Err(CognitiveStoreV2Error::SnapshotLeaseExpired)
    );
}

#[test]
fn full_and_paged_snapshots_reject_a_successor_after_a_terminal_tombstone() {
    let mut store = store();
    let value = candidate(
        "memory:terminal-snapshot",
        "v1",
        MemoryAdmissionKind::Observation,
    );
    let write = intent(&store, "intent:terminal-snapshot", &value);
    store
        .append_admitted(&Verifier, value, write)
        .expect("append");
    store
        .forget(
            &Verifier,
            ForgetIntentV2 {
                intent_id: id("forget:terminal-snapshot"),
                record_id: id("memory:terminal-snapshot"),
                expected_snapshot: store.snapshot_key().clone(),
                writer_fence_digest: digest("writer-fence"),
                authorization_digest: digest("authorization"),
                reason_digest: digest("delete"),
            },
        )
        .expect("forget");
    let mut page = store
        .open_snapshot_page(
            /*now_unix_ms*/ 10,
            page_request(
                &store,
                "page:terminal-snapshot",
                /*after*/ None,
                /*maximum_records*/ 8,
            ),
        )
        .expect("open page");
    let tombstone = page.records.last().expect("terminal tombstone");
    let mut successor = tombstone.clone();
    successor.revision = revision(/*value*/ 3);
    successor.predecessor_digest = Some(tombstone.record_digest());
    successor.content_digest = digest("changed tombstone");
    page.records.push(successor.clone());
    page.sequence = LogicalSequence::new(/*value*/ 4).expect("valid sequence");
    let mut page_vector = page.snapshot_key.vector.clone();
    page_vector.memory_ledger_frontier += 1;
    page_vector.tombstone_frontier += 1;
    page.snapshot_key = CognitiveSnapshotKeyV1::new(page_vector).expect("valid page key");
    page.page_digest = page.compute_page_digest();
    assert_eq!(
        page.validate(/*now_unix_ms*/ 10),
        Err(CognitiveStoreV2Error::SnapshotPageAncestryMismatch)
    );

    let mut snapshot = store
        .open_snapshot(
            /*now_unix_ms*/ 10,
            SnapshotOpenRequestV2 {
                request_id: id("snapshot:terminal"),
                scope_id: id("scope:store"),
                purpose_id: id("purpose:memory"),
                minimum_memory_frontier: 1,
                minimum_tombstone_frontier: 1,
                authority_epoch: 1,
                deadline_unix_ms: 100,
                lease_duration_ms: 10,
            },
        )
        .expect("open snapshot");
    let mut vector = snapshot.snapshot_key.vector.clone();
    vector.memory_ledger_frontier += 1;
    vector.tombstone_frontier += 1;
    snapshot.snapshot_key = CognitiveSnapshotKeyV1::new(vector).expect("valid key");
    snapshot.sequence = LogicalSequence::new(/*value*/ 4).expect("valid sequence");
    snapshot.snapshot.records.push(successor);
    snapshot.snapshot = build_snapshot(
        generation(snapshot.snapshot_key.vector.memory_ledger_frontier),
        snapshot.snapshot.records,
    )
    .expect("individually valid records");
    snapshot.receipt_digest = snapshot.compute_receipt_digest();
    assert_eq!(
        snapshot.validate(/*now_unix_ms*/ 10),
        Err(CognitiveStoreV2Error::ResurrectionDenied(
            id("memory:terminal-snapshot").to_string()
        ))
    );
}

#[test]
fn page_rejects_impossible_sequence_frontiers_and_initial_tombstone() {
    let mut store = store();
    let value = candidate("memory:page-bounds", "v1", MemoryAdmissionKind::Inference);
    let write = intent(&store, "intent:page-bounds", &value);
    store
        .append_admitted(&Verifier, value, write)
        .expect("append fact");
    let page = store
        .open_snapshot_page(
            /*now_unix_ms*/ 10,
            page_request(
                &store,
                "page:bounds",
                /*after*/ None,
                /*maximum_records*/ 8,
            ),
        )
        .expect("open page");

    let mut wrong_sequence = page.clone();
    wrong_sequence.sequence = LogicalSequence::new(/*value*/ 1).expect("valid sequence");
    wrong_sequence.page_digest = wrong_sequence.compute_page_digest();
    assert_eq!(
        wrong_sequence.validate(/*now_unix_ms*/ 10),
        Err(CognitiveStoreV2Error::ImageSequenceMismatch)
    );

    let mut missing_fact_frontier = page.clone();
    let mut vector = missing_fact_frontier.snapshot_key.vector.clone();
    vector.knowledge_fact_frontier = 0;
    missing_fact_frontier.snapshot_key = CognitiveSnapshotKeyV1::new(vector).expect("valid key");
    missing_fact_frontier.page_digest = missing_fact_frontier.compute_page_digest();
    assert_eq!(
        missing_fact_frontier.validate(/*now_unix_ms*/ 10),
        Err(CognitiveStoreV2Error::ImageFrontierMismatch(
            "knowledge_fact"
        ))
    );

    let mut initial_tombstone = page;
    initial_tombstone.records[0].state = RecordState::Tombstone;
    initial_tombstone.page_digest = initial_tombstone.compute_page_digest();
    assert_eq!(
        initial_tombstone.validate(/*now_unix_ms*/ 10),
        Err(CognitiveStoreV2Error::SnapshotPageAncestryMismatch)
    );
}

#[test]
fn continuation_validation_retains_the_previous_tombstone_state_across_pages() {
    let mut store = store();
    let value = candidate(
        "memory:cross-page:a",
        "v1",
        MemoryAdmissionKind::Observation,
    );
    let write = intent(&store, "intent:cross-page:a", &value);
    store
        .append_admitted(&Verifier, value, write)
        .expect("append first memory");
    store
        .forget(
            &Verifier,
            ForgetIntentV2 {
                intent_id: id("forget:cross-page:a"),
                record_id: id("memory:cross-page:a"),
                expected_snapshot: store.snapshot_key().clone(),
                writer_fence_digest: digest("writer-fence"),
                authorization_digest: digest("authorization"),
                reason_digest: digest("delete"),
            },
        )
        .expect("forget first memory");
    let unrelated = candidate(
        "memory:cross-page:z",
        "v1",
        MemoryAdmissionKind::Observation,
    );
    let write = intent(&store, "intent:cross-page:z", &unrelated);
    store
        .append_admitted(&Verifier, unrelated, write)
        .expect("append next memory");

    let first = store
        .open_snapshot_page(
            /*now_unix_ms*/ 10,
            page_request(
                &store,
                "page:cross-page:1",
                /*after*/ None,
                /*maximum_records*/ 2,
            ),
        )
        .expect("page ending at the tombstone");
    let next = store
        .open_snapshot_page(
            /*now_unix_ms*/ 10,
            page_request(
                &store,
                "page:cross-page:2",
                /*after*/ first.next.clone(),
                /*maximum_records*/ 1,
            ),
        )
        .expect("legitimate next memory");
    assert_eq!(
        next.validate_continuation(/*now_unix_ms*/ 10, &first),
        Ok(())
    );

    let mut empty_continuation = next.clone();
    empty_continuation.records.clear();
    empty_continuation.page_digest = empty_continuation.compute_page_digest();
    assert_eq!(
        empty_continuation.validate_continuation(/*now_unix_ms*/ 10, &first),
        Err(CognitiveStoreV2Error::SnapshotCursorMismatch),
    );

    let mut forged = next;
    let tombstone = first.records.last().expect("terminal record");
    let mut successor = tombstone.clone();
    successor.revision = revision(/*value*/ 3);
    successor.predecessor_digest = Some(tombstone.record_digest());
    successor.state = RecordState::Live;
    successor.content_digest = digest("resurrected-content");
    forged.records = vec![successor];
    forged.page_digest = forged.compute_page_digest();
    // The standalone cursor cannot disclose whether its bound predecessor was
    // tombstoned; retaining the preceding page supplies that missing evidence.
    assert_eq!(forged.validate(/*now_unix_ms*/ 10), Ok(()));
    assert_eq!(
        forged.validate_continuation(/*now_unix_ms*/ 10, &first),
        Err(CognitiveStoreV2Error::SnapshotPageAncestryMismatch),
    );
}
