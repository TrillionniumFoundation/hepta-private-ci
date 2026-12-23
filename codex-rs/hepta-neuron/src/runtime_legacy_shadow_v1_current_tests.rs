use super::*;
use crate::NeuronShadowConfigV1;
use crate::legacy_native_shadow_v1::NeuronShadowRuntimeV1 as LegacyShadowRuntime;
use pretty_assertions::assert_eq;

#[test]
fn shadow_rechecks_current_witness_before_model_dispatch() {
    let fixture = Fixture::new();
    let native = native_config();
    let witness = MemoryWitness::default();
    let mut runtime = checked(LegacyShadowRuntime::bootstrap_shadow(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 4,
        NeuronShadowConfigV1::from(&runtime_config(&native)),
        witness.clone(),
    ));
    let before = checked(fs::read(fixture.0.join("journal")));
    let mut model = FakeModel::new();
    witness.fail_current.store(true, Ordering::SeqCst);
    assert_eq!(
        runtime
            .tick_shadow(&mut model, input(1, Digest32::ZERO))
            .err(),
        Some(NeuronRuntimeError::Witness(WitnessStoreError::Unavailable))
    );
    assert_eq!(model.calls, 0);
    *checked(witness.current.lock()) = Some(JournalAnchor {
        sequence: 1,
        checkpoint_digest: Digest32::of_bytes(b"different witness frontier"),
    });
    assert_eq!(
        runtime
            .tick_shadow(&mut model, input(1, Digest32::ZERO))
            .err(),
        Some(NeuronRuntimeError::Witness(WitnessStoreError::Conflict))
    );
    assert_eq!(model.calls, 0);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
    assert_eq!(checked(runtime.current_anchor()), None);
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 0);
}

struct ChangingWitnessModel {
    model: FakeModel,
    witness: MemoryWitness,
}

impl NeuronModelPort for ChangingWitnessModel {
    fn execute(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<NeuronModelOutputV1, NeuronModelError> {
        let output = self.model.execute(request)?;
        *checked(self.witness.current.lock()) = Some(JournalAnchor {
            sequence: 1,
            checkpoint_digest: Digest32::of_bytes(b"witness changed during model"),
        });
        Ok(output)
    }
}

#[test]
fn shadow_witness_change_during_model_does_not_append_a_frame() {
    let fixture = Fixture::new();
    let native = native_config();
    let witness = MemoryWitness::default();
    let mut runtime = checked(LegacyShadowRuntime::bootstrap_shadow(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 4,
        NeuronShadowConfigV1::from(&runtime_config(&native)),
        witness.clone(),
    ));
    let before = checked(fs::read(fixture.0.join("journal")));
    let mut model = ChangingWitnessModel {
        model: FakeModel::new(),
        witness: witness.clone(),
    };
    assert_eq!(
        runtime
            .tick_shadow(&mut model, input(1, Digest32::ZERO))
            .err(),
        Some(NeuronRuntimeError::Witness(WitnessStoreError::Conflict))
    );
    assert_eq!(model.model.calls, 1);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
    assert_eq!(checked(runtime.current_anchor()), None);
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 0);
}

#[test]
fn shadow_checks_registered_scope_and_durable_frontier_before_another_model_call() {
    let fixture = Fixture::new();
    let native = native_config();
    let witness = MemoryWitness::default();
    let mut runtime = checked(LegacyShadowRuntime::bootstrap_shadow(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 2,
        NeuronShadowConfigV1::from(&runtime_config(&native)),
        witness.clone(),
    ));
    let mut model = FakeModel::new();
    let initial = checked(fs::read(fixture.0.join("journal")));
    let mut wrong_subject = input(1, Digest32::ZERO);
    wrong_subject.subject_id = checked(StableId::new("another-subject"));
    assert!(runtime.tick_shadow(&mut model, wrong_subject).is_err());
    let mut wrong_objective = input(1, Digest32::ZERO);
    wrong_objective.objective_digest = Digest32::of_bytes(b"another objective");
    assert!(runtime.tick_shadow(&mut model, wrong_objective).is_err());
    assert_eq!(model.calls, 0);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), initial);
    let first = checked(runtime.tick_shadow(&mut model, input(1, Digest32::ZERO)));
    let before = checked(fs::read(fixture.0.join("journal")));
    let mut stale_clock = input(2, first.checkpoint_after);
    stale_clock.monotonic_time_micros = 1000;
    assert_eq!(
        runtime.tick_shadow(&mut model, stale_clock).err(),
        Some(NeuronRuntimeError::Journal(JournalError::Mechanism(
            SparseError::Clock
        )))
    );
    assert_eq!(
        runtime
            .tick_shadow(&mut model, input(3, first.checkpoint_after))
            .err(),
        Some(NeuronRuntimeError::Journal(JournalError::Mechanism(
            SparseError::Sequence
        )))
    );
    let mut other_body = input(2, first.checkpoint_after);
    other_body.body_generation = Some(2);
    assert_eq!(
        runtime.tick_shadow(&mut model, other_body).err(),
        Some(NeuronRuntimeError::Journal(JournalError::Mechanism(
            SparseError::ScopeDrift
        )))
    );
    assert_eq!(model.calls, 1);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
    let second = checked(runtime.tick_shadow(&mut model, input(2, first.checkpoint_after)));
    let full = checked(fs::read(fixture.0.join("journal")));
    assert_eq!(
        runtime
            .tick_shadow(&mut model, input(3, second.checkpoint_after))
            .err(),
        Some(NeuronRuntimeError::Journal(JournalError::Capacity))
    );
    assert_eq!(model.calls, 2);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), full);
    assert_eq!(
        checked(runtime.current_anchor()),
        checked(witness.current())
    );
}
