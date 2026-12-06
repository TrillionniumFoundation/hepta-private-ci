use super::*;

use pretty_assertions::assert_eq;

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
        if self.lose_next_ack.swap(false, Ordering::SeqCst) {
            if self.fail_next_readback.swap(false, Ordering::SeqCst) {
                self.inner.fail_current.store(true, Ordering::SeqCst);
            }
            Err(WitnessStoreError::Indeterminate)
        } else {
            Ok(())
        }
    }
}

fn start_bound(fixture: &Fixture, witness: AckLossWitness) -> NeuronRuntime<AckLossWitness> {
    let native = native_config();
    let binding = checked(crate::NeuronRuntimeBindingV2::new(
        native.clone(),
        runtime_config(&native),
    ));
    checked(NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        binding,
        witness,
    ))
}

#[test]
fn committed_witness_ack_loss_finishes_and_allows_successor() {
    let fixture = Fixture::new();
    let witness = AckLossWitness::default();
    witness.lose_next_ack.store(true, Ordering::SeqCst);
    let mut runtime = start_bound(&fixture, witness.clone());
    let mut model = FakeModel::new();

    let first = checked(runtime.tick(&mut model, input(1, Digest32::ZERO)));
    assert_eq!(model.calls, 1);
    assert!(runtime.pending.is_none());
    assert_eq!(
        checked(witness.current()),
        Some(JournalAnchor {
            sequence: 1,
            checkpoint_digest: first.tick.checkpoint_after,
        }),
    );

    let second = checked(runtime.tick(&mut model, input(2, first.tick.checkpoint_after)));
    assert_eq!(model.calls, 2);
    assert_eq!(
        checked(witness.current()),
        Some(JournalAnchor {
            sequence: 2,
            checkpoint_digest: second.tick.checkpoint_after,
        }),
    );
}

#[test]
fn unavailable_ack_readback_reconciles_pending_without_reexecuting_model() {
    let fixture = Fixture::new();
    let witness = AckLossWitness::default();
    witness.lose_next_ack.store(true, Ordering::SeqCst);
    witness.fail_next_readback.store(true, Ordering::SeqCst);
    let mut runtime = start_bound(&fixture, witness);
    let mut model = FakeModel::new();
    let original_input = input(1, Digest32::ZERO);

    let failure = runtime.tick(&mut model, original_input.clone());
    assert!(matches!(
        failure,
        Err(NeuronRuntimeError::WitnessAfterCommit {
            error: WitnessStoreError::Indeterminate,
            ..
        })
    ));
    let expected = runtime
        .pending
        .as_ref()
        .expect("pending witness")
        .output
        .clone();
    assert_eq!(model.calls, 1);

    let actual = checked(runtime.tick(&mut model, original_input));
    assert_eq!(actual, expected);
    assert_eq!(model.calls, 1);
    assert!(runtime.pending.is_none());
}
