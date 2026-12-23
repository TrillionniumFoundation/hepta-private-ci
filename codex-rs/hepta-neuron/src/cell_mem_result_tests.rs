use super::*;
use crate::CellMemResultMaterialV1;
use crate::MAX_CELL_MEM_RESULT_BYTES_V1;
use pretty_assertions::assert_eq;

#[test]
fn retained_result_rejects_other_tables_and_legacy_owner_without_writing() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let proposal = native_proposal(&mut journal);
    let material = checked(journal.seal_mem_result(&proposal));
    for changed in 0..7 {
        let target = Fixture::new();
        let mut table = mixed_specs();
        if changed == 0 {
            table.swap(0, 1);
        } else if changed == 5 {
            table[2] = CellJournalPartitionV2::Sparse(CellJournalPartitionV1 {
                scope: scope("mem"),
                definition: definition(),
                source_frontier: d("mem-frontier"),
                writer_epoch: 1,
            });
        } else {
            let CellJournalPartitionV2::MemPair(p) = &mut table[2] else {
                panic!("MEM fixture");
            };
            match changed {
                1 => p.definition.library_digest = d("other-library"),
                2 => p.definition.generations[0] += 1,
                3 => p.source_frontier = d("other-frontier"),
                4 => p.writer_epoch += 1,
                6 => p.scope.principal_digest = d("other-principal"),
                _ => unreachable!(),
            }
        }
        let mut other = checked(CellOwnerJournalV1::open_heterogeneous(
            target.file("journal"),
            target.witness(),
            table,
            /*max_records*/ 64,
        ));
        let before = observed(&mut other, &target);
        assert_eq!(
            other.commit_mem_readback(&material),
            Err(CellExecutionError::JournalCorrupt)
        );
        assert_eq!(observed(&mut other, &target), before);
    }
    let legacy = Fixture::new();
    let mut old = legacy.open();
    let before = observed(&mut old, &legacy);
    assert_eq!(
        old.commit_mem_readback(&material),
        Err(CellExecutionError::JournalCorrupt)
    );
    assert_eq!(observed(&mut old, &legacy), before);
}

#[test]
fn maximum_length_scope_and_operation_ids_round_trip_through_retained_result() {
    let fixture = Fixture::new();
    let scope = CellScopeV1 {
        agent_id: id(&"a".repeat(128)),
        cell_id: id(&"c".repeat(128)),
        run_id: id(&"r".repeat(128)),
        principal_digest: d("principal"),
    };
    let mut definition = mem_definition();
    definition.cell_id = scope.cell_id.clone();
    let spec = CellMemJournalPartitionV1 {
        scope: scope.clone(),
        definition,
        source_frontier: d("source"),
        writer_epoch: 1,
    };
    let mut journal = checked(CellOwnerJournalV1::open_heterogeneous(
        fixture.file("journal"),
        fixture.witness(),
        vec![CellJournalPartitionV2::MemPair(spec)],
        /*max_records*/ 2,
    ));
    let input = CellMemStepInputV1 {
        operation_id: id(&"o".repeat(128)),
        snapshot: checked(journal.mem_snapshot(&scope)),
        macro_sequence: 1,
        action: CellMemActionV1::Write(0),
    };
    let ready = prepared(&journal, input);
    let admitted = checked(journal.admit_mem(ready));
    let proposed = checked(run_cell_mem(admitted, &mut LiteralPort::default()));
    let material = checked(journal.seal_mem_result(&proposed));
    assert!(material.as_bytes().len() <= MAX_CELL_MEM_RESULT_BYTES_V1);
    let decoded = checked(CellMemResultMaterialV1::decode(material.as_bytes()));
    assert_eq!(
        checked(journal.commit_mem_readback(&decoded)),
        checked(journal.commit_mem(proposed))
    );
}

#[test]
fn fully_reencoded_wrong_input_or_return_cannot_bypass_the_pending_binding() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let proposed = native_proposal(&mut journal);
    let material = checked(journal.seal_mem_result(&proposed));
    let before = observed(&mut journal, &fixture);
    for changed in 0..18 {
        let mut invalid = copy_proposal(&proposed);
        let input = &mut invalid.prepared.input;
        let mut index = 0;
        match changed {
            0 => input.snapshot.scope.agent_id = id("different-agent"),
            1 => input.snapshot.scope.cell_id = id("different-cell"),
            2 => input.snapshot.scope.run_id = id("different-run"),
            3 => input.snapshot.scope.principal_digest = d("different-principal"),
            4 => input.snapshot.definition_digest = d("different-definition"),
            5 => input.snapshot.source_frontier = d("different-frontier"),
            6 => input.snapshot.writer_epoch += 1,
            7 => input.snapshot.revision += 1,
            8 => input.operation_id = id("different-operation"),
            9 => input.macro_sequence += 1,
            10 => input.action = CellMemActionV1::Write(1),
            11 => input.action = CellMemActionV1::Hold,
            12 => invalid.returns[0].status = 0,
            13 => invalid.returns[4].output[87] ^= 1,
            14 => {
                invalid.returns.pop();
            }
            15 => input.snapshot.checkpoint.macro_revision += 1,
            16 => index = 1,
            17 => input.snapshot.writer_epoch = 0,
            _ => unreachable!(),
        }
        let result = CellMemResultMaterialV1::seal(&journal.header, index, &invalid)
            .and_then(|bytes| journal.commit_mem_readback(&bytes));
        assert!(result.is_err(), "case {changed}");
        assert_eq!(observed(&mut journal, &fixture), before);
    }
    checked(journal.commit_mem_readback(&material));
}

#[test]
fn completed_result_keeps_original_cost_and_can_replay_across_a_source_reset() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let proposed = native_proposal(&mut journal);
    let material = checked(journal.seal_mem_result(&proposed));
    let mut changed_cost = copy_proposal(&proposed);
    changed_cost.dispatch_wall_nanos += 1;
    let changed = checked(CellMemResultMaterialV1::seal(
        &journal.header,
        /*index*/ 0,
        &changed_cost,
    ));
    let expected = checked(journal.commit_mem(proposed));
    let before = observed(&mut journal, &fixture);
    assert_eq!(
        journal.commit_mem_readback(&changed),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(observed(&mut journal, &fixture), before);
    checked(journal.reset_mem_at_frontier(&scope("mem"), d("later-source"), /*epoch*/ 2));
    let after_reset = observed(&mut journal, &fixture);
    drop(journal);
    let mut cold = mixed(&fixture, /*capacity*/ 64);
    assert_eq!(checked(cold.commit_mem_readback(&material)), expected);
    assert_eq!(observed(&mut cold, &fixture), after_reset);
}

#[test]
fn seal_and_readback_reject_a_changed_witness_without_any_further_write() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let proposed = native_proposal(&mut journal);
    let material = checked(journal.seal_mem_result(&proposed));
    let head = checked(journal.head.ok_or("pending head"));
    checked(journal.witness.compare_and_swap(
        Some(head),
        JournalAnchor {
            sequence: head.sequence + 1,
            checkpoint_digest: d("externally-advanced-witness"),
        },
    ));
    let before = observed(&mut journal, &fixture);
    assert_eq!(
        journal.seal_mem_result(&proposed),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.commit_mem_readback(&material),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(observed(&mut journal, &fixture), before);
}

#[test]
fn malformed_material_is_bounded_canonical_and_never_changes_owner_bytes() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let proposed = native_proposal(&mut journal);
    let material = checked(journal.seal_mem_result(&proposed));
    let bytes = material.as_bytes();
    let before = observed(&mut journal, &fixture);
    let mut cases: Vec<Vec<u8>> = [0, 7, 8, 39, 79, 87, 88, bytes.len() - 1]
        .into_iter()
        .map(|end| bytes[..end].to_vec())
        .collect();
    cases.push(vec![0; MAX_CELL_MEM_RESULT_BYTES_V1 + 1]);
    let mut tail = bytes.to_vec();
    tail.push(0);
    cases.push(tail);
    for offset in [7, 15, 48, bytes.len() - 1] {
        let mut changed = bytes.to_vec();
        changed[offset] ^= 1;
        cases.push(changed);
    }
    for offset in [80, 84] {
        let mut changed = bytes.to_vec();
        changed[offset..offset + 4].copy_from_slice(&u32::MAX.to_be_bytes());
        cases.push(changed);
    }
    let (input, commit) = body(&material);
    let mut unknown = input[..input.len() - 1].to_vec();
    unknown.extend_from_slice(b",\"unknown\":0}");
    cases.push(changed_body(&material, &unknown, &commit));
    let pretty = checked(serde_json::to_vec_pretty(&checked(
        serde_json::from_slice::<serde_json::Value>(&input),
    )));
    cases.push(changed_body(&material, &pretty, &commit));
    let bad_kind = checked(String::from_utf8(commit.clone())).replace("commit_v1", "commit_v2");
    cases.push(changed_body(&material, &input, bad_kind.as_bytes()));
    let mut wrong_tag = commit.clone();
    wrong_tag[0] = 4;
    cases.push(changed_body(&material, &input, &wrong_tag));
    cases.push(changed_body(&material, &vec![b' '; 4097], &commit));
    for (index, bytes) in cases.into_iter().enumerate() {
        assert!(
            CellMemResultMaterialV1::decode(&bytes).is_err(),
            "case {index}"
        );
        assert_eq!(observed(&mut journal, &fixture), before);
    }
    assert_eq!(
        checked(journal.commit_mem_readback(&material)),
        checked(journal.commit_mem(proposed))
    );
}

#[derive(Debug, Eq, PartialEq)]
struct Observed {
    journal: Vec<u8>,
    witness: Vec<u8>,
    memory: Vec<CellMemSnapshotV1>,
    pending: Vec<Option<CellMemStepInputV1>>,
    sparse: Vec<CellOwnerSnapshotV1>,
    head: Option<JournalAnchor>,
    reservations: usize,
}

fn observed<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
    fixture: &Fixture,
) -> Observed {
    Observed {
        journal: journal_bytes(journal),
        witness: checked(fs::read(fixture.0.join("witness"))),
        memory: journal
            .mem_specs
            .iter()
            .map(|p| checked(journal.mem_snapshot(&p.scope)))
            .collect(),
        pending: journal
            .mem_specs
            .iter()
            .map(|p| checked(journal.pending_mem(&p.scope)))
            .collect(),
        sparse: journal
            .specs
            .iter()
            .map(|p| checked(journal.snapshot(&p.scope)))
            .collect(),
        head: journal.head,
        reservations: journal.pending_record_reservations(),
    }
}

fn native_proposal<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
) -> CellMemProposalV1 {
    let ready = prepared(
        journal,
        request(journal, "retained-write", CellMemActionV1::Write(0)),
    );
    let admitted = checked(journal.admit_mem(ready));
    checked(run_cell_mem(admitted, &mut LiteralPort::default()))
}

fn copy_proposal(source: &CellMemProposalV1) -> CellMemProposalV1 {
    CellMemProposalV1 {
        prepared: CellMemPreparedV1 {
            definition: source.prepared.definition.clone(),
            input: source.prepared.input.clone(),
        },
        returns: source.returns.clone(),
        checkpoint: source.checkpoint.clone(),
        dispatch_wall_nanos: source.dispatch_wall_nanos,
    }
}

fn body(material: &CellMemResultMaterialV1) -> (Vec<u8>, Vec<u8>) {
    let bytes = material.as_bytes();
    let size = u32::from_be_bytes(checked(bytes[80..84].try_into())) as usize;
    (
        bytes[88..88 + size].to_vec(),
        bytes[88 + size..bytes.len() - 32].to_vec(),
    )
}

fn changed_body(material: &CellMemResultMaterialV1, input: &[u8], commit: &[u8]) -> Vec<u8> {
    let mut bytes = material.as_bytes()[..80].to_vec();
    bytes.extend_from_slice(&(input.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&(commit.len() as u32).to_be_bytes());
    bytes.extend_from_slice(input);
    bytes.extend_from_slice(commit);
    let digest = Digest32::of_bytes(&bytes);
    bytes.extend_from_slice(digest.as_array());
    bytes
}

#[test]
fn retained_result_cold_commits_and_repeats_at_exact_reserved_capacity() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 4);
    let sparse = proposal(&mut journal, input("run1"));
    checked(commit_cell_step(
        &mut journal,
        sparse,
        /*now_micros*/ 13,
    ));
    let proposal = native_proposal(&mut journal);
    let before = observed(&mut journal, &fixture);
    let material = checked(journal.seal_mem_result(&proposal));
    assert_eq!(observed(&mut journal, &fixture), before);
    let original = proposal.prepared.input.clone();
    let mut after = original.snapshot.clone();
    after.revision += 1;
    after.checkpoint = proposal.checkpoint.clone();
    let expected = CellMemReceiptV1 {
        operation_id: original.operation_id.clone(),
        operation_digest: original.digest(),
        before: original.snapshot,
        after,
        native_calls: proposal.returns.len(),
        dispatch_wall_nanos: proposal.dispatch_wall_nanos,
    };
    drop(proposal);
    drop(journal);
    let decoded = checked(CellMemResultMaterialV1::decode(material.as_bytes()));
    let mut cold = mixed(&fixture, /*capacity*/ 4);
    assert_eq!(checked(cold.commit_mem_readback(&decoded)), expected);
    assert_eq!(cold.pending_record_reservations(), 0);
    drop(cold);
    let mut duplicate = mixed(&fixture, /*capacity*/ 4);
    let before = observed(&mut duplicate, &fixture);
    assert_eq!(checked(duplicate.commit_mem_readback(&decoded)), expected);
    assert_eq!(observed(&mut duplicate, &fixture), before);
}

#[test]
fn old_result_keeps_new_pending_and_every_current_owner_byte_after_cold_reopen() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let proposed = native_proposal(&mut journal);
    let material = checked(journal.seal_mem_result(&proposed));
    let expected = checked(journal.commit_mem(proposed));
    let sparse = proposal(&mut journal, input("run2"));
    checked(commit_cell_step(
        &mut journal,
        sparse,
        /*now_micros*/ 13,
    ));
    let next = prepared(
        &journal,
        request(&journal, "new-pending", CellMemActionV1::Hold),
    );
    let _never_dispatched = checked(journal.admit_mem(next));
    let before = observed(&mut journal, &fixture);
    drop(journal);
    let mut cold = mixed(&fixture, /*capacity*/ 64);
    assert_eq!(observed(&mut cold, &fixture), before);
    assert_eq!(checked(cold.commit_mem_readback(&material)), expected);
    assert_eq!(observed(&mut cold, &fixture), before);
}

#[test]
fn sealing_requires_current_pending_full_native_result_and_no_completed_receipt() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let proposed = native_proposal(&mut journal);
    let material = checked(journal.seal_mem_result(&proposed));
    let other = Fixture::new();
    let mut unadmitted = mixed(&other, /*capacity*/ 64);
    let before = observed(&mut unadmitted, &other);
    assert_eq!(
        unadmitted.seal_mem_result(&proposed),
        Err(CellExecutionError::InferenceNotAdmitted)
    );
    assert_eq!(observed(&mut unadmitted, &other), before);
    for changed in 0..2 {
        let mut invalid = copy_proposal(&proposed);
        match changed {
            0 => invalid.returns[4].output[87] ^= 1,
            1 => invalid.checkpoint = invalid.prepared.input.snapshot.checkpoint.clone(),
            _ => unreachable!(),
        }
        let before = observed(&mut journal, &fixture);
        assert_eq!(
            journal.seal_mem_result(&invalid),
            Err(CellExecutionError::StateTransitionRejected)
        );
        assert_eq!(observed(&mut journal, &fixture), before);
    }
    checked(journal.commit_mem(proposed));
    let completed = checked(material.proposal(&journal.header, &journal.mem_specs));
    let before = observed(&mut journal, &fixture);
    assert_eq!(
        journal.seal_mem_result(&completed),
        Err(CellExecutionError::OperationAlreadyCommitted)
    );
    assert_eq!(observed(&mut journal, &fixture), before);
}
