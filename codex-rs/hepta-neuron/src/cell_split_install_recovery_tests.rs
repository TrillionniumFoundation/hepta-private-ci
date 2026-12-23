use super::*;
use pretty_assertions::assert_eq;

#[test]
fn complete_install_with_lost_witness_ack_requires_original_recovery() {
    let fixture = Fixture::new();
    let specs = catalog();
    let fail = Arc::new(AtomicBool::new(false));
    let mut journal = checked(CellOwnerJournalV1::open_sparse_split_profile(
        fixture.file("journal"),
        FailOnce {
            inner: fixture.witness(),
            fail: Arc::clone(&fail),
        },
        specs.clone(),
        descriptor(&specs),
        /*max_records*/ 64,
    ));
    let mut control = Control::default();
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "parent", 10),
        &mut control,
    ));
    let install = split_request(&parent);
    let prepared = checked(journal.prepare_sparse_split(install.clone()));
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        journal.commit_sparse_split(prepared),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.snapshot(&specs[0].scope),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.lookup_sparse_split(&install.operation_id, checked(install.digest())),
        Err(CellExecutionError::CommitUncertain)
    );
    checked(journal.recover());
    let receipt = checked(
        checked(journal.lookup_sparse_split(&install.operation_id, checked(install.digest())))
            .ok_or("missing install"),
    );
    assert_eq!(
        journal.snapshot(&specs[0].scope),
        Err(CellExecutionError::PartitionRetired)
    );
    for child in receipt.installed_children() {
        assert_eq!(checked(journal.snapshot(&child.scope)), *child);
    }
    let bytes = journal_bytes(&mut journal);
    drop(journal);
    let mut reopened = open(&fixture);
    assert_eq!(
        checked(reopened.lookup_sparse_split(&install.operation_id, checked(install.digest()))),
        Some(receipt)
    );
    assert_eq!(journal_bytes(&mut reopened), bytes);
    assert_eq!((control.calls, control.reads), (1, 0));
}

#[test]
fn every_install_frame_byte_prefix_preserves_the_original_witness_boundary() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    let mut control = Control::default();
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "parent", 10),
        &mut control,
    ));
    let old_snapshot = checked(journal.snapshot(&specs[0].scope));
    let old_bytes = journal_bytes(&mut journal);
    let old_witness = checked(fs::read(fixture.0.join("witness")));
    let install = split_request(&parent);
    let prepared = checked(journal.prepare_sparse_split(install.clone()));
    let receipt = checked(journal.commit_sparse_split(prepared));
    let full = journal_bytes(&mut journal);
    let acknowledged = checked(fs::read(fixture.0.join("witness")));
    drop(journal);
    let frame_bytes = full.len() - old_bytes.len();
    assert!(old_bytes.len() <= 16_384);
    assert!(old_witness.len() <= 4096 && acknowledged.len() <= 4096);
    assert_ne!(old_witness, acknowledged);
    assert!(frame_bytes <= 8192 + 36);
    let started = std::time::Instant::now();
    let prefix_deadline = std::time::Duration::from_secs(600);
    let mut checked_prefixes = 0;
    eprintln!(
        "CJ05 frame {frame_bytes} bytes; at most {} recovery cases",
        2 * (frame_bytes + 1)
    );
    for (window, retained_witness) in [&old_witness, &acknowledged].into_iter().enumerate() {
        for cut in 0..=frame_bytes {
            // Cooperative test deadline: no further case starts after it.
            // An individual blocking filesystem call still must return.
            assert!(
                started.elapsed() < prefix_deadline,
                "prefix deadline: window {window}, cut {cut}, completed {checked_prefixes}"
            );
            if cut % 256 == 0 {
                eprintln!(
                    "CJ05 prefix progress: window {window}, cut {cut}, completed {checked_prefixes}"
                );
            }
            let prefix = &full[..old_bytes.len() + cut];
            checked(fs::write(fixture.0.join("journal"), prefix));
            // Both retained witness images came from actual earlier durable
            // acknowledgements; neither is reconstructed from the damaged log.
            checked(fs::write(fixture.0.join("witness"), retained_witness));
            let result = CellOwnerJournalV1::open_sparse_split_profile(
                fixture.file("journal"),
                fixture.witness(),
                specs.clone(),
                descriptor(&specs),
                /*max_records*/ 64,
            );
            if retained_witness == &acknowledged && cut != frame_bytes {
                assert!(
                    matches!(result, Err(CellExecutionError::AcknowledgedHistoryMissing)),
                    "cut {cut}"
                );
                assert_eq!(checked(fs::read(fixture.0.join("journal"))), prefix);
                assert_eq!(checked(fs::read(fixture.0.join("witness"))), acknowledged);
            } else {
                let mut recovered = match result {
                    Ok(recovered) => recovered,
                    Err(error) => {
                        panic!("prefix recovery failed: window {window}, cut {cut}: {error:?}")
                    }
                };
                if cut == frame_bytes {
                    assert_eq!(
                        recovered.snapshot(&specs[0].scope),
                        Err(CellExecutionError::PartitionRetired)
                    );
                    for child in receipt.installed_children() {
                        assert_eq!(checked(recovered.snapshot(&child.scope)), *child);
                    }
                    assert_eq!(
                        checked(
                            recovered.lookup_sparse_split(
                                &install.operation_id,
                                checked(install.digest())
                            )
                        ),
                        Some(receipt.clone())
                    );
                    assert_eq!(journal_bytes(&mut recovered), full);
                    assert_eq!(checked(fs::read(fixture.0.join("witness"))), acknowledged);
                } else {
                    assert_eq!(checked(recovered.snapshot(&specs[0].scope)), old_snapshot);
                    assert_eq!(
                        recovered.snapshot(&specs[1].scope),
                        Err(CellExecutionError::PartitionDormant)
                    );
                    assert_eq!(
                        recovered.snapshot(&specs[2].scope),
                        Err(CellExecutionError::PartitionDormant)
                    );
                    assert_eq!(journal_bytes(&mut recovered), old_bytes);
                    assert_eq!(checked(fs::read(fixture.0.join("witness"))), old_witness);
                }
            }
            checked_prefixes += 1;
        }
    }
    eprintln!(
        "CJ05 migration frame {frame_bytes} bytes; checked {checked_prefixes} exact byte-prefix/witness pairs"
    );
    assert_eq!(checked_prefixes, 2 * (frame_bytes + 1));
    assert!(
        started.elapsed() < prefix_deadline,
        "prefix completion exceeded cooperative deadline"
    );
    assert_eq!((control.calls, control.reads), (1, 0));
}

#[test]
fn install_keeps_all_spectator_pending_reservations_in_live_and_cold_paths() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = checked(CellOwnerJournalV1::open_sparse_split_profile(
        fixture.file("journal"),
        fixture.witness(),
        specs.clone(),
        descriptor(&specs),
        /*max_records*/ 6,
    ));
    let mut control = Control::default();
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "parent", 10),
        &mut control,
    ));
    let parent_anchor = checked(journal.head.ok_or("missing parent anchor"));
    let spectator = checked(prepare_cell_step(
        &specs[3].definition,
        &journal,
        &Encoder,
        request(&specs[3], "queued-spectator", 20),
        /*now_micros*/ 20,
    ));
    let mut admission = checked(crate::cell_inference::admission_for_step(
        &spectator, /*now_micros*/ 21,
    ));
    admission.host_queue_age_micros = None;
    checked(journal.admit_inference(admission));
    assert_eq!(journal.pending_record_reservations(), 2);
    let before = journal_bytes(&mut journal);
    assert!(matches!(
        journal.prepare_sparse_split(split_request(&parent)),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(journal_bytes(&mut journal), before);
    let pending = checked(journal.pending_inference(&specs[3].scope));
    drop(journal);
    let mut journal = checked(CellOwnerJournalV1::open_sparse_split_profile(
        fixture.file("journal"),
        fixture.witness(),
        specs.clone(),
        descriptor(&specs),
        /*max_records*/ 7,
    ));
    assert_eq!(checked(journal.pending_inference(&specs[3].scope)), pending);
    let prepared = checked(journal.prepare_sparse_split(split_request(&parent)));
    checked(journal.commit_sparse_split(prepared));
    assert_eq!(checked(journal.pending_inference(&specs[3].scope)), pending);
    journal.max_records = 6;
    assert!(matches!(
        journal.witnessed_history(&[CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: parent_anchor,
            scope: parent.scope.clone(),
            operation_id: parent.operation_id.clone(),
            semantic_request_digest: parent.semantic_request_digest,
        }]),
        Err(CellExecutionError::CapacityExceeded)
    ));
    let after = journal_bytes(&mut journal);
    drop(journal);
    assert!(matches!(
        CellOwnerJournalV1::open_sparse_split_profile(
            fixture.file("journal"),
            fixture.witness(),
            specs.clone(),
            descriptor(&specs),
            /*max_records*/ 6,
        ),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), after);
    assert_eq!(control.calls, 1);
}

#[test]
fn canonical_complete_record_with_wrong_full_context_cannot_be_recovered_or_repaired() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    let mut control = Control::default();
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "parent", 10),
        &mut control,
    ));
    let prepared = checked(journal.prepare_sparse_split(split_request(&parent)));
    let mut text = checked(String::from_utf8(prepared.payload[1..].to_vec()));
    let start = checked(text.find("\"parent_context\":[").ok_or("missing context"))
        + "\"parent_context\":".len();
    let end = start + checked(text[start..].find(']').ok_or("missing array end")) + 1;
    text.replace_range(start..end, &format!("[{}]", vec!["0"; 32].join(",")));
    let mut payload = vec![INSTALL_TAG];
    payload.extend_from_slice(text.as_bytes());
    let anchor = checked(crate::cell_journal::next_anchor(
        &journal.header,
        journal.head,
        &payload,
    ));
    let mut bytes = journal_bytes(&mut journal);
    bytes.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&payload);
    bytes.extend_from_slice(anchor.checkpoint_digest.as_array());
    let witness = checked(fs::read(fixture.0.join("witness")));
    drop(journal);
    checked(fs::write(fixture.0.join("journal"), &bytes));
    assert!(matches!(
        CellOwnerJournalV1::open_sparse_split_profile(
            fixture.file("journal"),
            fixture.witness(),
            specs.clone(),
            descriptor(&specs),
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
}

#[test]
fn changed_independent_witness_never_rebinds_a_prepared_install() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    let mut control = Control::default();
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "parent", 10),
        &mut control,
    ));
    let install = split_request(&parent);
    let prepared = checked(journal.prepare_sparse_split(install.clone()));
    let bytes = journal_bytes(&mut journal);
    let head = checked(journal.head.ok_or("missing anchor"));
    checked(journal.witness.compare_and_swap(
        Some(head),
        JournalAnchor {
            sequence: head.sequence + 1,
            checkpoint_digest: d("different-owner-history"),
        },
    ));
    assert_eq!(
        journal.commit_sparse_split(prepared),
        Err(CellExecutionError::CommitUncertain)
    );
    assert!(matches!(
        journal.prepare_sparse_split(install.clone()),
        Err(CellExecutionError::CommitUncertain)
    ));
    assert_eq!(
        journal.lookup_sparse_split(&install.operation_id, checked(install.digest())),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(journal_bytes(&mut journal), bytes);
}
