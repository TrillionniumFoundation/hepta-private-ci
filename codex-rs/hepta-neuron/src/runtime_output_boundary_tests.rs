//! Exercise the original public inference-control route and real journal/witness.
//! FeatureControl is a protocol fixture, not a deployed worker.
use pretty_assertions::assert_eq;

use super::*;
use crate::runtime::output::native::tests::Fault;
use crate::runtime::output::native::tests::calls;
use crate::runtime::output::native::tests::with_fault;

#[test]
fn rejected_or_corrupt_plan_never_publishes_and_original_retry_and_recovery_still_work() {
    for fault in [
        Fault::Reject,
        Fault::Length,
        Fault::Schema,
        Fault::Echo,
        Fault::Reserved,
        Fault::Tail,
        Fault::UnknownStatus,
        Fault::Division,
        Fault::Journal,
        Fault::Amplification,
        Fault::Abstain,
        Fault::Count,
        Fault::Index,
        Fault::Duplicate,
        Fault::Arithmetic,
    ] {
        let fixture = Fixture::new();
        let witness = MemoryWitness::default();
        let mut runtime = start(&fixture, witness.clone());
        let before = checked(runtime.journal.snapshot_bytes());
        let before_calls = calls();
        let mut control = FeatureControl::default();
        let tick = input(/*sequence*/ 1, Digest32::ZERO);
        let result = with_fault(fault, || {
            runtime.tick_with_inference_control(
                &mut InferenceControlModelPort::new(&mut control),
                tick.clone(),
            )
        });
        let error = if matches!(fault, Fault::Arithmetic) {
            NeuronRuntimeError::Arithmetic
        } else {
            NeuronRuntimeError::Journal(JournalError::Mechanism(SparseError::NativeBoundary))
        };
        assert_eq!(result, Err(error), "fault={fault:?}");
        assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
        assert_eq!(checked(runtime.current_anchor()), None);
        assert_eq!(checked(witness.current()), None);
        assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 0);
        assert!(runtime.pending.is_none());
        assert_eq!(control.calls, 1);
        assert_eq!(
            calls() - before_calls,
            usize::from(!matches!(fault, Fault::Reject))
        );

        let output =
            checked(runtime.tick_with_inference_control(
                &mut InferenceControlModelPort::new(&mut control),
                tick,
            ));
        let anchor = JournalAnchor {
            sequence: 1,
            checkpoint_digest: output.tick.checkpoint_after,
        };
        assert_eq!(checked(runtime.current_anchor()), Some(anchor));
        assert_eq!(checked(witness.current()), Some(anchor));
        assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 1);
        assert_eq!(control.calls, 2);
        assert_ne!(checked(runtime.journal.snapshot_bytes()), before);
        drop(runtime);

        let native = native_config();
        let mut recovered = checked(NeuronRuntime::recover(
            fixture.file(),
            native.clone(),
            scope(),
            /*max_records*/ 16,
            runtime_config(&native),
            anchor,
            witness.clone(),
        ));
        let next = checked(recovered.tick_with_inference_control(
            &mut InferenceControlModelPort::new(&mut control),
            input(/*sequence*/ 2, anchor.checkpoint_digest),
        ));
        assert_eq!(control.calls, 3);
        assert_eq!(
            checked(witness.current()),
            Some(JournalAnchor {
                sequence: 2,
                checkpoint_digest: next.tick.checkpoint_after,
            })
        );
    }
}

#[test]
fn resource_abstention_keeps_original_journal_commit_and_activity_receipt() {
    for checkpoint_limit in [false, true] {
        let fixture = Fixture::new();
        let witness = MemoryWitness::default();
        let native = native_config();
        let mut config = runtime_config(&native);
        if checkpoint_limit {
            config.resource_envelope.checkpoint_bytes = 447;
        } else {
            config.resource_envelope.transient_allocation_bytes = 2047;
        }
        let mut runtime = checked(NeuronRuntime::bootstrap(
            fixture.file(),
            native,
            scope(),
            /*max_records*/ 16,
            config,
            witness.clone(),
        ));
        let mut control = FeatureControl::default();
        let output = checked(runtime.tick_with_inference_control(
            &mut InferenceControlModelPort::new(&mut control),
            input(/*sequence*/ 1, Digest32::ZERO),
        ));
        assert!(output.tick.abstain && output.signal.abstain);
        assert_eq!(output.tick.active_indices, vec![0]);
        assert_eq!(output.tick.resource_receipt.checkpoint_bytes, 448);
        assert_eq!(output.tick.resource_receipt.journal_bytes_written, 384);
        assert_eq!(
            output.tick.resource_receipt.write_amplification_ppm,
            857_143
        );
        assert_eq!(
            checked(runtime.current_anchor()),
            checked(witness.current())
        );
        assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 1);
        assert_eq!(control.calls, 1);
        assert!(!output.signal.authority.grants_any());
    }
}

#[test]
fn preflight_and_model_rejection_still_precede_output_native_contact() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let before = checked(runtime.journal.snapshot_bytes());
    let native_before = calls();
    let mut control = FeatureControl::default();
    let mut tick = input(/*sequence*/ 1, Digest32::ZERO);
    tick.logical_sequence = 0;
    let result = with_fault(Fault::Reject, || {
        runtime.tick_with_inference_control(&mut InferenceControlModelPort::new(&mut control), tick)
    });
    assert_eq!(result, Err(NeuronRuntimeError::InvalidInput));
    assert_eq!(control.calls, 0);
    control.corrupt = true;
    let result = with_fault(Fault::Reject, || {
        runtime.tick_with_inference_control(
            &mut InferenceControlModelPort::new(&mut control),
            input(/*sequence*/ 1, Digest32::ZERO),
        )
    });
    assert_eq!(
        result,
        Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
    );
    assert_eq!(control.calls, 1);
    assert_eq!(calls(), native_before);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
    assert_eq!(checked(runtime.current_anchor()), None);
    assert_eq!(checked(witness.current()), None);
    assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 0);
}
