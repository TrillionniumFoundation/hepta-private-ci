//! Original cold-result controls adapted to the explicit post-journal profile.
//! Additional controls distinguish real post-J write failure from witness ACK.

use super::*;
use crate::NeuronRuntimeBindingV2;
use crate::NeuronTerminalStoreErrorV1;
use crate::terminal_store::NeuronTerminalStore;
use crate::terminal_store::TerminalOpenMode;
use pretty_assertions::assert_eq;

fn binding() -> NeuronRuntimeBindingV2 {
    let native = native_config();
    checked(NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ))
}

fn start(fixture: &Fixture, witness: MemoryWitness, limit: usize) -> NeuronRuntime<MemoryWitness> {
    checked(NeuronRuntime::bootstrap_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        limit,
        binding(),
        witness,
    ))
}

fn recover(
    fixture: &Fixture,
    witness: MemoryWitness,
    anchor: JournalAnchor,
) -> Result<NeuronRuntime<MemoryWitness>, NeuronRuntimeError> {
    NeuronRuntime::recover_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        /*max_records*/ 16,
        binding(),
        anchor,
        witness,
    )
}

#[test]
fn cold_successful_retry_returns_the_exact_complete_result() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let mut model = FakeModel::new();
    let (first, second, second_input) = {
        let mut runtime = start(&fixture, witness.clone(), /*limit*/ 16);
        let first = checked(runtime.tick(&mut model, first_input.clone()));
        let second_input = input(/*sequence*/ 2, first.tick.checkpoint_after);
        let second = checked(runtime.tick(&mut model, second_input.clone()));
        (first, second, second_input)
    };
    assert_eq!(model.calls, 2);
    let anchor = checked(witness.current()).expect("independent witness");
    let mut recovered = checked(recover(&fixture, witness, anchor));
    assert_eq!(
        checked(
            recovered.query_terminal_result(
                &first_input.tick_id,
                checked(first_input.semantic_digest()),
            )
        )
        .expect("complete first result"),
        first
    );
    assert_eq!(
        checked(recovered.query_terminal_result(
            &second_input.tick_id,
            checked(second_input.semantic_digest()),
        ))
        .expect("complete second result"),
        second
    );
    assert_eq!(model.calls, 2);
}

#[test]
fn cold_first_publication_retry_uses_independent_anchor_without_reexecution() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let mut model = FakeModel::new();
    let expected_first = {
        let mut runtime = start(&fixture, witness.clone(), /*limit*/ 16);
        witness.fail_next_compare_and_swap();
        let error = runtime
            .tick(&mut model, first_input.clone())
            .expect_err("publication interrupted");
        let NeuronRuntimeError::WitnessAfterCommit { anchor, .. } = error else {
            panic!("expected committed checkpoint, got {error:?}");
        };
        assert_eq!(checked(witness.current()), None);
        anchor
    };
    // Retained from the real live failure, never derived from J or T.
    let mut recovered = checked(NeuronRuntime::recover_terminal_bound_bootstrap_anchored_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        /*max_records*/ 16,
        binding(),
        expected_first,
        witness.clone(),
    ));
    let output = checked(
        recovered
            .query_terminal_result(&first_input.tick_id, checked(first_input.semantic_digest())),
    )
    .expect("independently acknowledged first result");
    assert_eq!(
        output.tick.checkpoint_after,
        expected_first.checkpoint_digest
    );
    assert_eq!(checked(witness.current()), Some(expected_first));
    assert_eq!(model.calls, 1);
}

#[test]
fn terminal_capacity_and_exclusive_lock_precede_model_execution() {
    let fixture = Fixture::new();
    let mut runtime = start(&fixture, MemoryWitness::default(), /*limit*/ 1);
    let locked = NeuronTerminalStore::open(
        fixture.named_file("terminals"),
        scope(),
        runtime.config.generation,
        binding().tuple_digest(),
        /*max_records*/ 1,
        TerminalOpenMode::Bootstrap,
    );
    assert_eq!(locked.err(), Some(NeuronTerminalStoreErrorV1::Busy));
    let mut model = FakeModel::new();
    let first_input = input(/*sequence*/ 1, Digest32::ZERO);
    let first = checked(runtime.tick(&mut model, first_input.clone()));
    let before = checked(runtime.journal.snapshot_bytes());
    assert_eq!(
        runtime.tick(
            &mut model,
            input(/*sequence*/ 2, first.tick.checkpoint_after)
        ),
        Err(NeuronRuntimeError::Terminal(
            NeuronTerminalStoreErrorV1::Capacity
        ))
    );
    assert_eq!(model.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
    assert_eq!(
        checked(
            runtime.query_terminal_result(
                &first_input.tick_id,
                checked(first_input.semantic_digest()),
            )
        ),
        Some(first)
    );
    assert_eq!(model.calls, 1);
}

#[test]
fn terminal_write_failure_after_commit_retains_no_successful_result() {
    let seed = Fixture::new();
    let mut seed_owner = start(&seed, MemoryWitness::default(), /*limit*/ 16);
    let header = checked(
        seed_owner
            .terminals
            .as_mut()
            .expect("terminal owner")
            .snapshot_bytes(),
    );
    drop(seed_owner);
    let fixture = Fixture::new();
    checked(fs::write(fixture.0.join("terminals"), &header));
    let witness = MemoryWitness::default();
    let mut runtime = checked(NeuronRuntime::bootstrap_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        checked(File::open(fixture.0.join("terminals"))),
        scope(),
        /*max_records*/ 16,
        binding(),
        witness.clone(),
    ));
    let mut model = FakeModel::new();
    let request = input(/*sequence*/ 1, Digest32::ZERO);
    let error = runtime
        .tick(&mut model, request.clone())
        .expect_err("actual read-only terminal");
    let NeuronRuntimeError::TerminalAfterCommit { anchor, error } = error else {
        panic!("expected a committed journal with terminal failure, got {error:?}");
    };
    assert_eq!(error, NeuronTerminalStoreErrorV1::Indeterminate);
    assert_eq!(checked(runtime.current_anchor()), Some(anchor));
    assert_eq!(checked(witness.current()), None);
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        runtime.query_terminal_result(&request.tick_id, checked(request.semantic_digest())),
        Err(NeuronRuntimeError::Terminal(
            NeuronTerminalStoreErrorV1::Poisoned
        ))
    );
    assert_eq!(
        runtime.tick(&mut model, request.clone()),
        Err(NeuronRuntimeError::Terminal(
            NeuronTerminalStoreErrorV1::Poisoned
        ))
    );
    assert_eq!(model.calls, 1);
    drop(runtime);
    let before_j = checked(fs::read(fixture.0.join("journal")));
    let before_t = checked(fs::read(fixture.0.join("terminals")));
    let retry = NeuronRuntime::recover_terminal_bound_bootstrap_anchored_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        /*max_records*/ 16,
        binding(),
        anchor,
        witness,
    );
    assert_eq!(
        retry.err(),
        Some(NeuronRuntimeError::CommittedResultUnavailable { anchor })
    );
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before_j);
    assert_eq!(checked(fs::read(fixture.0.join("terminals"))), before_t);
    assert_eq!(model.calls, 1);
}

#[test]
fn missing_acknowledged_terminal_record_never_rebuilds_a_result() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut model = FakeModel::new();
    let header = {
        let mut runtime = start(&fixture, witness.clone(), /*limit*/ 16);
        let header = checked(
            runtime
                .terminals
                .as_mut()
                .expect("terminal owner")
                .snapshot_bytes(),
        );
        checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
        header
    };
    let anchor = checked(witness.current()).expect("real independent acknowledgement");
    checked(fs::write(fixture.0.join("terminals"), &header));
    let journal = checked(fs::read(fixture.0.join("journal")));
    let result = recover(&fixture, witness, anchor);
    assert_eq!(
        result.err(),
        Some(NeuronRuntimeError::CommittedResultUnavailable { anchor })
    );
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), journal);
    assert_eq!(checked(fs::read(fixture.0.join("terminals"))), header);
    assert_eq!(model.calls, 1);
}

#[test]
fn incomplete_terminal_tail_is_rejected_without_repair() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut model = FakeModel::new();
    {
        let mut runtime = start(&fixture, witness.clone(), /*limit*/ 16);
        checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
    }
    let anchor = checked(witness.current()).expect("independent witness");
    let mut file = fixture.named_file("terminals");
    checked(file.seek(SeekFrom::End(/*offset*/ 0)));
    checked(file.write_all(&[0_u8, 0, 0]));
    checked(file.sync_all());
    drop(file);
    let terminal = checked(fs::read(fixture.0.join("terminals")));
    let journal = checked(fs::read(fixture.0.join("journal")));
    let result = recover(&fixture, witness, anchor);
    assert_eq!(
        result.err(),
        Some(NeuronRuntimeError::Terminal(
            NeuronTerminalStoreErrorV1::IncompleteResult
        ))
    );
    assert_eq!(checked(fs::read(fixture.0.join("terminals"))), terminal);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), journal);
    assert_eq!(model.calls, 1);
}

// Original ACK-loss witness; only literal parameter comments are added.
#[derive(Clone, Default)]
struct AckLossWitness {
    inner: MemoryWitness,
    lose_next_ack: Arc<AtomicBool>,
    fail_next_readback: Arc<AtomicBool>,
}

impl AnchorWitnessStore for AckLossWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(expected, next)?;
        if self.lose_next_ack.swap(/*val*/ false, Ordering::SeqCst) {
            if self
                .fail_next_readback
                .swap(/*val*/ false, Ordering::SeqCst)
            {
                self.inner
                    .fail_current
                    .store(/*val*/ true, Ordering::SeqCst);
            }
            Err(WitnessStoreError::Indeterminate)
        } else {
            Ok(())
        }
    }
}

#[test]
fn terminal_witness_ack_loss_stays_failed_until_authenticated_cold_reopen() {
    let fixture = Fixture::new();
    let witness = AckLossWitness::default();
    witness.lose_next_ack.store(/*val*/ true, Ordering::SeqCst);
    let request = input(/*sequence*/ 1, Digest32::ZERO);
    let mut model = FakeModel::new();
    let mut runtime = checked(NeuronRuntime::bootstrap_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        /*max_records*/ 16,
        binding(),
        witness.clone(),
    ));
    let failure = runtime.tick(&mut model, request.clone());
    let Err(NeuronRuntimeError::WitnessAfterCommit {
        anchor,
        error: WitnessStoreError::Indeterminate,
    }) = failure
    else {
        panic!("a failed real CAS must remain a failed live attempt");
    };
    let exact_output = runtime
        .pending
        .as_ref()
        .expect("retained exact result")
        .output
        .clone();
    assert_eq!(model.calls, 1);
    assert_eq!(
        runtime.query_terminal_result(&request.tick_id, checked(request.semantic_digest())),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    // The original CAS really advanced W. A live retry still performs the
    // original CAS and rejects expected=old; it cannot read back into success.
    assert_eq!(
        runtime.tick(&mut model, request.clone()),
        Err(NeuronRuntimeError::WitnessAfterCommit {
            anchor,
            error: WitnessStoreError::Conflict,
        })
    );
    assert!(runtime.pending.is_some());
    assert_eq!(model.calls, 1);
    assert_eq!(witness.inner.cas_calls.load(Ordering::SeqCst), 2);
    assert_eq!(checked(witness.current()), Some(anchor));
    drop(runtime);

    // A new owner authenticates the independently retained W, complete J and
    // complete T. This historical query does not change the failed live call.
    let mut recovered = checked(NeuronRuntime::recover_terminal_bound_v3(
        fixture.file(),
        fixture.named_file("binding"),
        fixture.named_file("terminals"),
        scope(),
        /*max_records*/ 16,
        binding(),
        anchor,
        witness.clone(),
    ));
    assert_eq!(
        checked(
            recovered.query_terminal_result(&request.tick_id, checked(request.semantic_digest()),)
        ),
        Some(exact_output)
    );
    assert_eq!(witness.inner.cas_calls.load(Ordering::SeqCst), 2);
    assert_eq!(model.calls, 1);
}
