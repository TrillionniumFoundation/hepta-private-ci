use super::*;
use crate::cell_fence::ParentFenceRecordV1;
use pretty_assertions::assert_eq;

fn append_frame(bytes: &mut Vec<u8>, header: &[u8], head: JournalAnchor, payload: &[u8]) {
    let anchor = checked(next_anchor(header, Some(head), payload));
    bytes.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    bytes.extend_from_slice(payload);
    bytes.extend_from_slice(anchor.checkpoint_digest.as_array());
}

#[test]
fn rehashed_fence_with_wrong_source_binding_is_rejected_without_repair() {
    type Change = fn(&mut ParentFenceRecordV1);
    let changes: &[(&str, Change)] = &[
        ("header", |r| r.source_header_digest = d("different-header")),
        ("observed anchor", |r| {
            r.source_observed_anchor.checkpoint_digest = d("different-head")
        }),
        ("scope", |r| r.scope_digest = d("different-scope")),
        ("definition", |r| {
            r.definition_digest = d("different-definition")
        }),
        ("frontier", |r| r.source_frontier = d("different-frontier")),
        ("writer", |r| r.writer_epoch += 1),
        ("revision", |r| r.revision += 1),
        ("checkpoint", |r| {
            r.checkpoint_digest = d("different-checkpoint")
        }),
        ("source operation", |r| {
            r.source_operation_id = id("missing-operation")
        }),
        ("source request", |r| {
            r.source_request_digest = d("different-request")
        }),
        ("empty genesis", |r| r.genesis_digest = Digest32::ZERO),
    ];
    for (name, change) in changes {
        let mut source = Source::new();
        let request = freeze_request(&source);
        let mut bytes = checked(crate::journal_lock::snapshot_bytes(
            &mut source.journal.file,
        ));
        let header = source.journal.header.clone();
        let pre_anchor = checked(source.journal.head.ok_or("source head"));
        drop(source.journal);
        let witness = LostAcknowledgement {
            inner: source.fixture.witness(),
            fail: true,
            apply_before_failure: false,
        };
        let mut journal = checked(CellOwnerJournalV1::open(
            source.fixture.file("source"),
            witness,
            vec![source.spec.clone()],
            /*max_records*/ 64,
        ));
        assert_eq!(
            journal.fence_split_genesis(request.clone()),
            Err(CellExecutionError::CommitUncertain)
        );
        let replayed = checked(crate::cell_journal::replay_journal(
            &mut journal.file,
            &journal.header,
            &journal.specs,
            journal.max_records,
            Some(pre_anchor),
            journal.genesis.as_ref(),
        ));
        let mut record = checked(replayed.owner.retained_parent_fence(&source.spec.scope))
            .unwrap_or_else(|| panic!("missing fence"))
            .record
            .clone();
        // Keep the original independent witness at the valid prefix. The
        // complete new frame has a valid chain hash but invalid source facts.
        assert_eq!(checked(journal.witness.current()), Some(pre_anchor));
        let witness_bytes = checked(journal.witness.inner.snapshot_bytes());
        drop(journal);
        let witness_path = source.fixture.0.join("witness");
        change(&mut record);
        let payload = checked(crate::cell_journal::fence_codec::encode(
            /*index*/ 0, &record,
        ));
        append_frame(&mut bytes, &header, pre_anchor, &payload);
        checked(fs::write(source.fixture.0.join("source"), &bytes));
        assert!(
            TraceJournal::open(
                source.fixture.file("source"),
                source.fixture.witness(),
                vec![source.spec],
                /*max_records*/ 64,
            )
            .is_err(),
            "{name}"
        );
        assert_eq!(
            checked(fs::read(source.fixture.0.join("source"))),
            bytes,
            "{name}"
        );
        assert_eq!(checked(fs::read(witness_path)), witness_bytes, "{name}");
    }
}

#[test]
fn complete_rehashed_suffix_cannot_reset_admit_or_repeat_a_fenced_partition() {
    for suffix in ["reset", "admission", "duplicate fence"] {
        let mut source = Source::new();
        let request = freeze_request(&source);
        let input = raw_input(
            &source.spec,
            "before-fence-token",
            /*time*/ 13,
            &[1; 4],
        );
        let prepared = checked(prepare_cell_step(
            &source.spec.definition,
            &source.journal,
            &source.encoder,
            input,
            /*now_micros*/ 13,
        ));
        let admission = checked(crate::cell_inference::admission_for_step(
            &prepared, /*now_micros*/ 13,
        ));
        let frozen = checked(source.journal.fence_split_genesis(request));
        let mut record = checked(
            source
                .journal
                .owner
                .retained_parent_fence(&source.spec.scope),
        )
        .unwrap_or_else(|| panic!("missing fence"))
        .record
        .clone();
        record.source_observed_anchor = frozen.1.fence_frame_anchor;
        let payload = match suffix {
            "reset" => crate::cell_journal_codec::encode_reset(
                /*index*/ 0,
                d("new-frontier"),
                /*writer_epoch*/ 99,
            ),
            "admission" => {
                crate::cell_journal_codec::encode_admission(/*index*/ 0, &admission)
            }
            "duplicate fence" => checked(crate::cell_journal::fence_codec::encode(
                /*index*/ 0, &record,
            )),
            _ => panic!("unknown suffix"),
        };
        let mut bytes = checked(crate::journal_lock::snapshot_bytes(
            &mut source.journal.file,
        ));
        let witness_bytes = checked(source.journal.witness.snapshot_bytes());
        append_frame(
            &mut bytes,
            &source.journal.header,
            frozen.1.fence_frame_anchor,
            &payload,
        );
        drop(source.journal);
        checked(fs::write(source.fixture.0.join("source"), &bytes));
        assert!(
            TraceJournal::open(
                source.fixture.file("source"),
                source.fixture.witness(),
                vec![source.spec],
                /*max_records*/ 64,
            )
            .is_err(),
            "{suffix}"
        );
        assert_eq!(
            checked(fs::read(source.fixture.0.join("source"))),
            bytes,
            "{suffix}"
        );
        assert_eq!(
            checked(fs::read(source.fixture.0.join("witness"))),
            witness_bytes,
            "{suffix}"
        );
    }
}
