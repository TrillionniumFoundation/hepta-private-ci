use super::*;
use pretty_assertions::assert_eq;

type AuxiliaryDefinition = CellDefinitionV1<CellAuxiliaryKernelV1<SparseConfig>>;

fn declared() -> CellDeclaredAuxiliaryV1 {
    const Q: i64 = 1 << 32;
    CellDeclaredAuxiliaryV1 {
        continuation_policy_digest: d("fixed-continuation"),
        payoff_contract_digest: d("declared-terminal-units-and-costs"),
        center_q32: 0,
        rate_q32: 1 << 29,
        values: [("a", -3 * Q), ("b", -2 * Q), ("abstain", -4 * Q)]
            .into_iter()
            .map(|(name, value)| CellAuxiliaryValueV1 {
                candidate_id: id(name),
                lower_q32: value,
                upper_q32: value,
            })
            .collect(),
    }
}

fn bound(input: &CellStepInputV1, table: CellDeclaredAuxiliaryV1) -> AuxiliaryDefinition {
    checked(definition().bind_declared_auxiliary(input, Digest32::ZERO, table))
}

fn auxiliary_specs(
    definition: &AuxiliaryDefinition,
) -> Vec<CellJournalPartitionV1<CellAuxiliaryKernelV1<SparseConfig>>> {
    vec![CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: definition.clone(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }]
}

fn open_auxiliary(
    fixture: &Fixture,
    definition: &AuxiliaryDefinition,
) -> CellOwnerJournalV1<FileAnchorWitnessStore, CellAuxiliaryKernelV1<SparseConfig>> {
    checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        fixture.witness(),
        auxiliary_specs(definition),
        /*max_records*/ 64,
    ))
}

#[test]
fn auxiliary_values_change_owned_selection_and_survive_cold_replay() {
    let mut legacy = owner(&["run1"]);
    let legacy_proposal = proposal(&mut legacy, input("run1"));
    let legacy_receipt = checked(commit_cell_step(&mut legacy, legacy_proposal, /*now_micros*/ 13));
    assert_eq!(legacy_receipt.selected_candidate, id("a"));

    let fixture = Fixture::new();
    let request = input("run1");
    let definition = bound(&request, declared());
    let mut journal = open_auxiliary(&fixture, &definition);
    let mut control = RecordedControl::new();
    let prepared = checked(prepare_cell_step(
        &definition, &journal, &CellAuxiliaryEncoderV1(&Encoder), request.clone(), /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(prepared, &mut journal, &mut control, /*now_micros*/ 11));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 12));
    assert_eq!(proposed.receipt.selected_candidate, id("b"));
    assert_eq!(proposed.receipt.representation, legacy_receipt.representation);
    assert_eq!(proposed.receipt.cost, legacy_receipt.cost);

    let mut wrong_receipt = proposed.receipt.clone();
    wrong_receipt.selected_candidate = id("a");
    for entry in &mut wrong_receipt.policy {
        entry.probability_ppm = if entry.candidate_id == id("a") { 1_000_000 } else { 0 };
    }
    let forged = CellStateProposalV1 {
        snapshot: proposed.snapshot.clone(),
        checkpoint: proposed.checkpoint.clone(),
        receipt: wrong_receipt,
        deadline_micros: proposed.deadline_micros,
        tick: proposed.tick.clone(),
        abstain_candidate: proposed.abstain_candidate.clone(),
        decided_at_micros: proposed.decided_at_micros,
        settled_at_micros: proposed.settled_at_micros,
    };
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
        checked(journal.pending_inference(&scope("run1"))),
    );
    assert_eq!(
        commit_cell_step(&mut journal, forged, /*now_micros*/ 13),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current()),
            checked(journal.pending_inference(&scope("run1"))),
        ),
        before
    );
    let committed = checked(commit_cell_step(&mut journal, proposed, /*now_micros*/ 13));
    assert!(!committed.authority.grants_any());
    let checkpoint = checked(journal.snapshot(&scope("run1")));
    drop(journal);

    let journal = open_auxiliary(&fixture, &definition);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), checkpoint);
    match checked(enter_cell_step(
        &definition, &journal, &CellAuxiliaryEncoderV1(&Encoder), request.clone(), /*now_micros*/ 14,
    )) {
        CellStepEntryV1::Replayed(receipt) => assert_eq!(*receipt, committed),
        CellStepEntryV1::Ready(_) => panic!("committed auxiliary request must replay"),
    }
    assert_eq!((control.executions, control.reads), (1, 0));
    drop(journal);

    let mut changed = declared();
    changed.values[1].upper_q32 += 1;
    let changed = bound(&request, changed);
    assert_ne!(
        checked(changed.semantic_digest()),
        checked(definition.semantic_digest())
    );
    assert!(matches!(
        CellOwnerJournalV1::open(
            fixture.file("journal"), fixture.witness(), auxiliary_specs(&changed), /*max_records*/ 64,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
}

struct NoEncoding;

impl CellInputEncoderV1<CellAuxiliaryKernelV1<SparseConfig>> for NoEncoding {
    fn encode(
        &self,
        _: &CellEncodingRequestV1<'_, CellAuxiliaryKernelV1<SparseConfig>>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        panic!("a different context must be rejected before encoding")
    }
}

#[test]
fn auxiliary_context_and_complete_signed_table_are_bound_before_inference() {
    let request = input("run1");
    let definition = bound(&request, declared());
    let mut state = checked(CellPartitionOwnerV1::new(/*max_partitions*/ 1, /*max_receipts_per_partition*/ 8));
    checked(state.admit(scope("run1"), &definition, d("frontier"), /*writer_epoch*/ 1));
    let mut changed = request.clone();
    changed.observation.push(/*value*/ 0);
    assert!(matches!(
        prepare_cell_step(&definition, &state, &NoEncoding, changed, /*now_micros*/ 10),
        Err(CellExecutionError::OperationConflict)
    ));
    let mut changed = request.clone();
    changed.candidates[1].allowed = false;
    assert!(matches!(
        prepare_cell_step(&definition, &state, &NoEncoding, changed, /*now_micros*/ 10),
        Err(CellExecutionError::OperationConflict)
    ));
    let wrong_checkpoint = checked(crate::cell_test_support::definition()
        .bind_declared_auxiliary(&request, d("different-checkpoint"), declared()));
    let mut state = checked(CellPartitionOwnerV1::new(/*max_partitions*/ 1, /*max_receipts_per_partition*/ 8));
    checked(state.admit(scope("run1"), &wrong_checkpoint, d("frontier"), /*writer_epoch*/ 1));
    assert!(matches!(
        prepare_cell_step(&wrong_checkpoint, &state, &NoEncoding, request.clone(), /*now_micros*/ 10),
        Err(CellExecutionError::OperationConflict)
    ));
    let mut incomplete = declared();
    incomplete.values.truncate(/*len*/ 2);
    assert!(matches!(
        crate::cell_test_support::definition()
            .bind_declared_auxiliary(&request, Digest32::ZERO, incomplete),
        Err(CellExecutionError::IncompleteCandidates)
    ));
    let mut reversed = declared();
    reversed.values[0].lower_q32 = reversed.values[0].upper_q32 + 1;
    assert!(matches!(
        crate::cell_test_support::definition()
            .bind_declared_auxiliary(&request, Digest32::ZERO, reversed),
        Err(CellExecutionError::IncompleteCandidates)
    ));
    let mut no_rate = declared();
    no_rate.rate_q32 = 0;
    assert!(matches!(
        crate::cell_test_support::definition()
            .bind_declared_auxiliary(&request, Digest32::ZERO, no_rate),
        Err(CellExecutionError::InvalidDefinition)
    ));
    assert!(matches!(
        definition.clone().bind_declared_auxiliary(&request, Digest32::ZERO, declared()),
        Err(CellExecutionError::InvalidDefinition)
    ));
    let mut mutated = definition;
    mutated.max_queue_age_micros += 1;
    assert_eq!(mutated.semantic_digest(), Err(CellExecutionError::IncompatibleBundle));
}

#[test]
fn auxiliary_values_use_the_frozen_mask_canonical_ties_and_real_abstain_value() {
    for (masked, abstain_best, expected) in [
        (false, false, "a"),
        (true, false, "b"),
        (false, true, "abstain"),
    ] {
        let mut request = input("run1");
        request.candidates[0].allowed = !masked;
        let mut table = declared();
        table.values[0].lower_q32 = table.values[1].lower_q32;
        table.values[0].upper_q32 = table.values[1].upper_q32;
        if abstain_best {
            table.values[2].lower_q32 = -(1_i64 << 32);
            table.values[2].upper_q32 = -(1_i64 << 32);
        }
        let definition = bound(&request, table);
        let mut state = checked(CellPartitionOwnerV1::new(/*max_partitions*/ 1, /*max_receipts_per_partition*/ 8));
        checked(state.admit(scope("run1"), &definition, d("frontier"), /*writer_epoch*/ 1));
        let prepared = checked(prepare_cell_step(
            &definition, &state, &CellAuxiliaryEncoderV1(&Encoder), request, /*now_micros*/ 10,
        ));
        let mut control = RecordedControl::new();
        let inferred = checked(infer_cell(prepared, &mut state, &mut control, /*now_micros*/ 11));
        let proposed = checked(decide_cell(inferred, /*now_micros*/ 12));
        let receipt = checked(commit_cell_step(&mut state, proposed, /*now_micros*/ 13));
        assert_eq!(receipt.selected_candidate, id(expected));
        assert_eq!((control.executions, control.reads), (1, 0));
    }
}

#[test]
fn auxiliary_late_readback_preserves_cost_and_forces_abstention_without_redispatch() {
    let fixture = Fixture::new();
    let request = input("run1");
    let definition = bound(&request, declared());
    let mut journal = open_auxiliary(&fixture, &definition);
    let mut control = RecordedControl::new();
    let prepared = checked(prepare_cell_step(
        &definition, &journal, &CellAuxiliaryEncoderV1(&Encoder), request.clone(), /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(prepared, &mut journal, &mut control, /*now_micros*/ 11));
    let timely = checked(decide_cell(inferred, /*now_micros*/ 12));
    let cost = timely.receipt.cost.clone();
    assert_eq!(timely.receipt.selected_candidate, id("b"));
    drop(timely);
    drop(journal);

    let mut journal = open_auxiliary(&fixture, &definition);
    let inferred = checked(recover_cell_inference(
        &definition, &journal, &CellAuxiliaryEncoderV1(&Encoder), request,
        &mut control, /*now_micros*/ 101,
    ));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 102));
    let committed = checked(commit_cell_step(&mut journal, proposed, /*now_micros*/ 103));
    assert_eq!(committed.selected_candidate, id("abstain"));
    assert_eq!(committed.cost, cost);
    assert!(committed.deadline_exceeded);
    assert_eq!((control.executions, control.reads), (1, 1));
    drop(journal);
    let journal = open_auxiliary(&fixture, &definition);
    assert_eq!(
        checked(journal.lookup(
            &committed.scope, &committed.operation_id, committed.semantic_request_digest,
        )),
        Some(committed)
    );
}

#[test]
fn auxiliary_role_binding_keeps_committed_observer_evidence() {
    let request = input("run1");
    let base = definition();
    let (role, profile) = super::roles::describe(&base, codex_hepta_types::CellRoleV1::Decision);
    let role = checked(base.bind_role(CellFamilyV1::Control, &scope("run1"), role, profile));
    let definition = checked(role.bind_declared_auxiliary(
        &request, Digest32::ZERO, declared(),
    ));
    let fixture = Fixture::new();
    let specs = vec![CellJournalPartitionV1 {
        scope: scope("run1"), definition: definition.clone(),
        source_frontier: d("frontier"), writer_epoch: 1,
    }];
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"), fixture.witness(), specs.clone(), /*max_records*/ 64,
    ));
    let role_encoder = CellRoleEncoderV1(&Encoder);
    let encoder = CellAuxiliaryEncoderV1(&role_encoder);
    let prepared = checked(prepare_cell_step(
        &definition, &journal, &encoder, request.clone(), /*now_micros*/ 10,
    ));
    let mut control = RecordedControl::new();
    let inferred = checked(infer_cell(prepared, &mut journal, &mut control, /*now_micros*/ 11));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 12));
    assert!(definition.role_evidence_digest(&journal, &request, d("observation")).is_err());
    let committed = checked(commit_cell_step(&mut journal, proposed, /*now_micros*/ 13));
    assert_eq!(committed.selected_candidate, id("b"));
    let evidence = checked(definition.role_evidence_digest(&journal, &request, d("observation")));
    drop(journal);
    let journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"), fixture.witness(), specs, /*max_records*/ 64,
    ));
    assert_eq!(
        checked(definition.role_evidence_digest(&journal, &request, d("observation"))),
        evidence
    );
    assert_eq!((control.executions, control.reads), (1, 0));
}
