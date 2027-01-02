use super::*;
use pretty_assertions::assert_eq;
use std::rc::Rc;

#[test]
fn phase_pair_population_value_pending_recovery_retains_cost_and_invalidates_old_state() {
    let fixture = Fixture::new();
    let mut run = open_run(&fixture);
    let encoder = MixedEncoder::new();
    let mut transport = MixedTransport::new();
    let head = value_head();
    let first = request("before-pending", START, [2, 2], Goal::Keep);
    checked(run.step(&encoder, &mut transport, first.clone(), || START));
    let old = checked(run.current_phase_pair_value(&first, &head, d("pair-clock"), START));
    let next = request("pending-value", START + 100, [0, 0], Goal::Keep);
    let ready = checked(run.prepare_deferred_step(&encoder, next.clone(), START + 100));
    let CellDeferredPreparationV1::Ready(ready) = ready else {
        panic!("fresh step replayed")
    };
    let pending = checked(run.admit_deferred_step(*ready, START + 101));
    let pending_bytes = retained(&fixture);
    for input in [&first, &next] {
        assert_eq!(
            run.current_phase_pair_value(input, &head, d("pair-clock"), START + 100),
            Err(CellExecutionError::InferencePending)
        );
    }
    assert_eq!(retained(&fixture), pending_bytes);
    let timing = checked(run.sample_deferred_dispatch(&pending, START + 112));
    checked(transport.execute_feature(&pending.feature_request()));
    checked(run.record_deferred_dispatch(&pending, timing));
    let before_reopen = retained(&fixture);
    let before_contacts = transport.contacts(&encoder);
    drop(run);
    let mut run = open_run(&fixture);
    assert_eq!(retained(&fixture), before_reopen);
    assert_eq!(
        run.current_phase_pair_value(&first, &head, d("pair-clock"), START),
        Err(CellExecutionError::InferencePending)
    );
    let receipt = checked(run.recover_step(&encoder, &mut transport, next.clone(), || START + 120));
    assert_eq!(receipt.cost.queue_age_micros, 14);
    assert_eq!(transport.pair.calls, before_contacts.2);
    assert_eq!(transport.pair_reads, before_contacts.4 + 1);
    assert_eq!(
        run.revalidate_current_phase_pair_value(&first, &head, &old, d("pair-clock"), START),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(
        run.revalidate_current_phase_pair_value(&next, &head, &old, d("pair-clock"), START + 100),
        Err(CellExecutionError::StateTransitionRejected)
    );
    let current = checked(run.current_phase_pair_value(&next, &head, d("pair-clock"), START + 100));
    assert_ne!(current.checkpoint_digest, old.checkpoint_digest);
    let after_recovery = retained(&fixture);
    let contacts = transport.contacts(&encoder);
    assert_eq!(
        checked(run.recover_step(&encoder, &mut transport, next, || START + 130)),
        receipt
    );
    assert_eq!(retained(&fixture), after_recovery);
    assert_eq!(transport.contacts(&encoder), contacts);
    save_evidence(
        "population-value-pending-recovery",
        &[("population", &fixture)],
        &format!("old={old:?}\ncurrent={current:?}\nreceipt={receipt:?}\ncontacts={contacts:?}\n"),
    );
}

#[test]
fn phase_pair_population_value_rejects_wrong_identity_head_clock_tampering_and_reset() {
    let fixture = Fixture::new();
    let mut run = open_run(&fixture);
    let encoder = MixedEncoder::new();
    let mut transport = MixedTransport::new();
    let head = value_head();
    let input = request("exact-value-input", START, [2, 2], Goal::Keep);
    checked(run.step(&encoder, &mut transport, input.clone(), || START));
    let original = checked(run.current_phase_pair_value(&input, &head, d("pair-clock"), START));
    let before = retained(&fixture);
    let snapshot = checked(run.snapshot(&input.scope));
    let mut wrong_operation = input.clone();
    wrong_operation.operation_id = id("uncommitted-operation");
    let mut wrong_request = input.clone();
    wrong_request.observation[0] = 0;
    let mut wrong_source = input.clone();
    wrong_source.source_frontier = d("different-source");
    let mut wrong_scope = input.clone();
    wrong_scope.scope.run_id = id("different-run");
    for changed in [
        &wrong_operation,
        &wrong_request,
        &wrong_source,
        &wrong_scope,
    ] {
        assert!(
            run.current_phase_pair_value(changed, &head, d("pair-clock"), START)
                .is_err()
        );
    }
    for (clock, time) in [(d("other-clock"), START), (d("pair-clock"), START + 1)] {
        assert_eq!(
            run.current_phase_pair_value(&input, &head, clock, time),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    let mut law: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    law["rate_bits"][0] = 2.0_f32.to_bits().into();
    let changed = pair_from(&checked(serde_json::to_vec(&law)));
    let other_head = checked(PhasePairGateValueHeadV1::parse_numeric(
        VALUE,
        &changed.native,
    ));
    assert_eq!(
        run.current_phase_pair_value(&input, &other_head, d("pair-clock"), START),
        Err(CellExecutionError::StateTransitionRejected)
    );
    let mut altered = original.clone();
    altered.expected_net_value_bits ^= 1;
    assert_eq!(
        run.revalidate_current_phase_pair_value(&input, &head, &altered, d("pair-clock"), START),
        Err(CellExecutionError::StateTransitionRejected)
    );
    assert_eq!(checked(run.snapshot(&input.scope)), snapshot);
    assert_eq!(retained(&fixture), before);
    assert_eq!(transport.contacts(&encoder), (1, 0, 1, 0, 0, 0));
    checked(run.reset_at_frontier(&input.scope, d("new-frontier"), /*writer_epoch*/ 2));
    let after_reset = retained(&fixture);
    assert!(
        run.current_phase_pair_value(&input, &head, d("pair-clock"), START)
            .is_err()
    );
    assert_eq!(retained(&fixture), after_reset);
    save_evidence(
        "population-value-rejections",
        &[("population", &fixture)],
        &format!("original={original:?}\noriginal_snapshot={snapshot:?}\n"),
    );
}

struct ReadFaultWitness {
    original: FileAnchorWitnessStore,
    mode: Rc<Cell<u8>>,
}

impl AnchorWitnessStore for ReadFaultWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        match self.mode.get() {
            0 => self.original.current(),
            1 => Ok(None),
            _ => Err(WitnessStoreError::Poisoned),
        }
    }

    fn check_append_capacity(&self) -> Result<(), WitnessStoreError> {
        self.original.check_append_capacity()
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.original.compare_and_swap(expected, next)
    }
}

#[test]
fn phase_pair_population_value_checks_current_independent_witness_on_every_read() {
    let fixture = Fixture::new();
    let mode = Rc::new(Cell::new(/*value*/ 0));
    let witness = ReadFaultWitness {
        original: fixture.witness(),
        mode: Rc::clone(&mode),
    };
    let mut run = checked(CellPopulationRunV1::open_with_kernel(
        fixture.file(JOURNAL),
        witness,
        table(),
        /*max_records*/ 64,
    ));
    let encoder = MixedEncoder::new();
    let mut transport = MixedTransport::new();
    let head = value_head();
    let input = request("witnessed-value", START, [2, 2], Goal::Keep);
    checked(run.step(&encoder, &mut transport, input.clone(), || START));
    let original = checked(run.current_phase_pair_value(&input, &head, d("pair-clock"), START));
    let before = retained(&fixture);
    for (fault, expected) in [
        (1, CellExecutionError::CommitUncertain),
        (2, CellExecutionError::OwnerUnavailable),
    ] {
        mode.set(fault);
        assert_eq!(
            run.current_phase_pair_value(&input, &head, d("pair-clock"), START),
            Err(expected)
        );
        assert!(
            run.revalidate_current_phase_pair_value(
                &input,
                &head,
                &original,
                d("pair-clock"),
                START,
            )
            .is_err()
        );
        assert_eq!(retained(&fixture), before);
    }
    mode.set(/*value*/ 0);
    checked(run.revalidate_current_phase_pair_value(
        &input,
        &head,
        &original,
        d("pair-clock"),
        START,
    ));
    assert_eq!(retained(&fixture), before);
    assert_eq!(transport.contacts(&encoder), (1, 0, 1, 0, 0, 0));
}
