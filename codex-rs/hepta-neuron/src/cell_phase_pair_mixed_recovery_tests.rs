//! Retained Pair compatibility, pending recovery and atomic rejection.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn phase_pair_mixed_single_partition_retained_wire_is_typed_compatible_both_directions() {
    let typed_fixture = Fixture::new();
    let mixed_fixture = Fixture::new();
    let typed_definition = pair();
    let mixed_definition = typed_definition.clone().into_mixed();
    let typed_encoder = Encoder(Cell::new(/*value*/ 0));
    let mixed_encoder = MixedEncoder::new();
    let mut typed_transport = Transport::default();
    let mut mixed_transport = MixedTransport::new();
    let mut typed = open_single(&typed_fixture, typed_definition.clone(), scope("run1"));
    let mut mixed = open_single(&mixed_fixture, mixed_definition.clone(), scope("run1"));
    for query in [
        request("first", START, [2, 0], Goal::Fast),
        request("second", START + 400_000, [1, 2], Goal::Slow),
    ] {
        assert_eq!(
            commit_traced(
                &mut typed,
                &typed_definition,
                &typed_encoder,
                &mut typed_transport,
                query.clone()
            ),
            commit_traced(
                &mut mixed,
                &mixed_definition,
                &mixed_encoder,
                &mut mixed_transport,
                query
            )
        );
    }
    let typed_saved = checked(typed.snapshot(&scope("run1")));
    let mixed_saved = checked(mixed.snapshot(&scope("run1")));
    assert_eq!(
        mixed_saved,
        wrap_snapshot(typed_saved.clone(), |state| {
            CellMixedCheckpointV1::PhasePairProgram(Box::new(state))
        })
    );
    drop(typed);
    drop(mixed);
    let before = retained(&typed_fixture);
    assert_eq!(retained(&mixed_fixture), before);
    let mut mixed_from_typed = open_single(&typed_fixture, mixed_definition.clone(), scope("run1"));
    let mut typed_from_mixed = open_single(&mixed_fixture, typed_definition.clone(), scope("run1"));
    assert_eq!(
        checked(mixed_from_typed.snapshot(&scope("run1"))),
        mixed_saved
    );
    assert_eq!(
        checked(typed_from_mixed.snapshot(&scope("run1"))),
        typed_saved
    );
    assert_eq!(retained(&typed_fixture), before);
    assert_eq!(retained(&mixed_fixture), before);
    let query = request("third", START + 900_000, [0, 1], Goal::Keep);
    assert_eq!(
        commit_traced(
            &mut typed_from_mixed,
            &typed_definition,
            &typed_encoder,
            &mut typed_transport,
            query.clone()
        ),
        commit_traced(
            &mut mixed_from_typed,
            &mixed_definition,
            &mixed_encoder,
            &mut mixed_transport,
            query
        )
    );
    assert_eq!(retained(&typed_fixture), retained(&mixed_fixture));
    assert_eq!((typed_encoder.0.get(), typed_transport.calls), (3, 3));
    assert_eq!(mixed_transport.contacts(&mixed_encoder), (3, 0, 3, 0, 0, 0));
    save_evidence(
        "mixed-typed-wire",
        &[
            ("typed-then-mixed", &typed_fixture),
            ("mixed-then-typed", &mixed_fixture),
        ],
        &format!("original_typed={typed_saved:?}\noriginal_mixed={mixed_saved:?}\n"),
    );
}

#[test]
fn phase_pair_mixed_pending_recovery_preserves_original_state_age_and_deadline() {
    let fixture = Fixture::new();
    let reference_fixture = Fixture::new();
    let definition = pair().into_mixed();
    let typed_definition = pair();
    let encoder = MixedEncoder::new();
    let typed_encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = MixedTransport::new();
    let mut typed_transport = Transport::default();
    let mut mixed = checked(open_mixed(&fixture, table()));
    let mut reference = open_single(&reference_fixture, typed_definition.clone(), scope("run1"));
    let first = request("first", START, [2, 0], Goal::Fast);
    assert_eq!(
        commit_traced(
            &mut mixed,
            &definition,
            &encoder,
            &mut transport,
            first.clone()
        ),
        commit_traced(
            &mut reference,
            &typed_definition,
            &typed_encoder,
            &mut typed_transport,
            first
        )
    );
    let pending = request("pending", START + 400_000, [1, 2], Goal::Slow);
    let prepared = checked(prepare_cell_step(
        &definition,
        &mixed,
        &encoder,
        pending.clone(),
        pending.monotonic_micros,
    ));
    drop(checked(infer_cell(
        prepared,
        &mut mixed,
        &mut transport,
        pending.monotonic_micros + 1,
    )));
    let saved = checked(mixed.snapshot(&pending.scope));
    let admission = checked(mixed.pending_inference(&pending.scope));
    assert!(admission.is_some());
    assert_eq!(pair_state(&saved).monotonic_micros(), START);
    let contacts = transport.contacts(&encoder);
    drop(mixed);
    let before = retained(&fixture);
    let mut mixed = checked(open_mixed(&fixture, table()));
    assert_eq!(checked(mixed.snapshot(&pending.scope)), saved);
    assert_eq!(checked(mixed.pending_inference(&pending.scope)), admission);
    assert_eq!(transport.contacts(&encoder), contacts);
    assert_eq!(retained(&fixture), before);
    let recover_at = pending.deadline_micros + 10;
    let mut extended = pending.clone();
    extended.deadline_micros += 1;
    assert!(matches!(
        recover_cell_inference(
            &definition,
            &mixed,
            &encoder,
            extended,
            &mut transport,
            recover_at
        ),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!(retained(&fixture), before);
    assert_eq!(transport.contacts(&encoder), contacts);
    let inferred = checked(recover_cell_inference(
        &definition,
        &mixed,
        &encoder,
        pending.clone(),
        &mut transport,
        recover_at,
    ));
    let proposal = checked(decide_cell(inferred, recover_at + 1));
    let receipt = checked(commit_cell_step(&mut mixed, proposal, recover_at + 2));
    let prepared = checked(prepare_cell_step(
        &typed_definition,
        &reference,
        &typed_encoder,
        pending.clone(),
        pending.monotonic_micros,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut reference,
        &mut typed_transport,
        pending.monotonic_micros + 1,
    ));
    let proposal = checked(decide_cell(inferred, recover_at + 1));
    assert_eq!(
        receipt,
        checked(commit_cell_step(&mut reference, proposal, recover_at + 2))
    );
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    let restored = checked(mixed.snapshot(&pending.scope));
    let state = pair_state(&restored);
    assert_eq!(state.sequence(), 2);
    assert_eq!(state.monotonic_micros(), pending.monotonic_micros);
    assert_eq!(state.program_state_bits(), &[1]);
    assert_eq!(
        restored,
        wrap_snapshot(checked(reference.snapshot(&pending.scope)), |state| {
            CellMixedCheckpointV1::PhasePairProgram(Box::new(state))
        })
    );
    assert!(checked(mixed.pending_inference(&pending.scope)).is_none());
    // Explicit recovery re-encodes the original request once, reads its retained
    // inference result once, and does not execute the model a third time.
    assert_eq!(transport.contacts(&encoder), (3, 0, 2, 0, 1, 0));
    save_evidence(
        "mixed-pending",
        &[("mixed", &fixture)],
        &format!("before={saved:?}\nafter={restored:?}\nreceipt={receipt:?}\n"),
    );
    drop(mixed);
    assert_eq!(
        checked(checked(open_mixed(&fixture, table())).snapshot(&pending.scope)),
        restored
    );
}

#[test]
fn phase_pair_mixed_changed_table_and_invalid_clock_leave_retained_state_unchanged() {
    let fixture = Fixture::new();
    let definition = pair().into_mixed();
    let encoder = MixedEncoder::new();
    let mut transport = MixedTransport::new();
    let mut mixed = checked(open_mixed(&fixture, table()));
    commit_traced(
        &mut mixed,
        &definition,
        &encoder,
        &mut transport,
        request("first", START, [2, 0], Goal::Fast),
    );
    let saved = checked(mixed.snapshot(&scope("run1")));
    let before = retained(&fixture);
    for time in [START, START + 64_000_001] {
        assert!(
            prepare_cell_step(
                &definition,
                &mixed,
                &encoder,
                request("invalid-clock", time, [1, 1], Goal::Keep),
                time
            )
            .is_err()
        );
        assert_eq!(checked(mixed.snapshot(&scope("run1"))), saved);
        assert_eq!(retained(&fixture), before);
    }
    drop(mixed);
    let mut value: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    value["rate_bits"][0] = 2.0_f32.to_bits().into();
    let edited = pair_from(&checked(serde_json::to_vec(&value))).into_mixed();
    checked(edited.semantic_digest());
    let mut changed_law = table();
    changed_law[0].definition = edited;
    let mut changed_kind = table();
    changed_kind[0].definition = crate::cell_test_support::definition().into_mixed();
    for changed in [changed_law, changed_kind] {
        assert!(matches!(
            open_mixed(&fixture, changed),
            Err(CellExecutionError::JournalCorrupt)
        ));
        assert_eq!(retained(&fixture), before);
    }
    assert_eq!(
        checked(checked(open_mixed(&fixture, table())).snapshot(&scope("run1"))),
        saved
    );
    assert_eq!(transport.pair.calls, 1);
    save_evidence(
        "mixed-rejections",
        &[("mixed", &fixture)],
        &format!("snapshot={saved:?}\n"),
    );
}

#[test]
fn phase_pair_mixed_rejected_checkpoint_substitution_keeps_pending_commit_atomic() {
    let fixture = Fixture::new();
    let definition = pair().into_mixed();
    let sparse_definition = peer().into_mixed();
    let encoder = MixedEncoder::new();
    let mut transport = MixedTransport::new();
    let mut mixed = checked(open_mixed(&fixture, table()));
    commit_traced(
        &mut mixed,
        &definition,
        &encoder,
        &mut transport,
        request("first", START, [2, 0], Goal::Fast),
    );
    commit_traced(
        &mut mixed,
        &sparse_definition,
        &encoder,
        &mut transport,
        peer_request("peer", START),
    );
    let pending = request("pending", START + 400_000, [1, 2], Goal::Slow);
    let prepared = checked(prepare_cell_step(
        &definition,
        &mixed,
        &encoder,
        pending.clone(),
        pending.monotonic_micros,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut mixed,
        &mut transport,
        pending.monotonic_micros + 1,
    ));
    let mut proposal = checked(decide_cell(inferred, pending.monotonic_micros + 2));
    let saved = checked(mixed.snapshot(&pending.scope));
    let peer_saved = checked(mixed.snapshot(&peer_scope()));
    let admission = checked(mixed.pending_inference(&pending.scope));
    let before = retained(&fixture);
    proposal.checkpoint = peer_saved
        .checkpoint
        .clone()
        .unwrap_or_else(|| panic!("missing peer state"));
    assert!(matches!(
        commit_cell_step(&mut mixed, proposal, pending.monotonic_micros + 3),
        Err(CellExecutionError::InvalidInput)
    ));
    assert_eq!(checked(mixed.snapshot(&pending.scope)), saved);
    assert_eq!(checked(mixed.snapshot(&peer_scope())), peer_saved);
    assert_eq!(checked(mixed.pending_inference(&pending.scope)), admission);
    assert_eq!(retained(&fixture), before);
    assert_eq!(transport.contacts(&encoder), (2, 1, 2, 1, 0, 0));
    let inferred = checked(recover_cell_inference(
        &definition,
        &mixed,
        &encoder,
        pending.clone(),
        &mut transport,
        pending.monotonic_micros + 4,
    ));
    let proposal = checked(decide_cell(inferred, pending.monotonic_micros + 5));
    let receipt = checked(commit_cell_step(
        &mut mixed,
        proposal,
        pending.monotonic_micros + 6,
    ));
    let final_state = checked(mixed.snapshot(&pending.scope));
    assert_eq!(pair_state(&final_state).sequence(), 2);
    assert_eq!(pair_state(&final_state).program_state_bits(), &[1]);
    assert_eq!(checked(mixed.snapshot(&peer_scope())), peer_saved);
    assert!(checked(mixed.pending_inference(&pending.scope)).is_none());
    assert_eq!(transport.contacts(&encoder), (3, 1, 2, 1, 1, 0));
    save_evidence(
        "mixed-atomic-rejection",
        &[("mixed", &fixture)],
        &format!("before={saved:?}\nafter={final_state:?}\nreceipt={receipt:?}\n"),
    );
    drop(mixed);
    assert_eq!(
        checked(checked(open_mixed(&fixture, table())).snapshot(&pending.scope)),
        final_state
    );
}
