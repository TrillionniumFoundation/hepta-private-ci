//! Request/owner isolation tests; actual worker arithmetic is qualified in the
//! worker-host bridge tests. FeatureControl here remains a protocol fixture.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn publication_revalidation_checks_exact_prepared_owner_and_current_witness() {
    // FeatureControl and the mutable MemoryWitness are protocol fixtures here;
    // the Agentd integration exercises real worker/FileAnchorWitnessStore IO.
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = bound(&fixture, witness.clone());
    let input = input(1, Digest32::ZERO);
    let expected = checked(runtime.prepare_feature_request(input.clone()));
    let execution = checked(runtime.prepare_feature_request(input.clone()));
    let mut control = FeatureControl::default();
    let published = checked(runtime.tick_prepared_feature_with_context(
        &mut InferenceControlModelPort::new(&mut control),
        execution,
        (),
    ));
    assert_eq!(
        runtime.validate_feature_publication_request(&published, &expected),
        Ok(())
    );
    let other = Fixture::new();
    let foreign = bound(&other, MemoryWitness::default());
    let foreign_request = checked(foreign.prepare_feature_request(input));
    assert_eq!(
        runtime.validate_feature_publication_request(&published, &foreign_request),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(
        foreign.validate_feature_publication(&published),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    let before = checked(runtime.journal.snapshot_bytes());
    witness.fail_current.store(true, Ordering::SeqCst);
    assert_eq!(
        runtime.validate_feature_publication(&published),
        Err(NeuronRuntimeError::Witness(WitnessStoreError::Unavailable))
    );
    assert_eq!(control.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
}

fn bound(fixture: &Fixture, witness: MemoryWitness) -> NeuronRuntime<MemoryWitness> {
    let native = native_config();
    checked(NeuronRuntime::bootstrap_bound_v2(
        fixture.file(),
        fixture.named_file("binding"),
        scope(),
        /*max_records*/ 16,
        checked(crate::NeuronRuntimeBindingV2::new(
            native.clone(),
            runtime_config(&native),
        )),
        witness,
    ))
}

#[test]
fn feature_request_preflight_binds_live_owner_and_is_consumed_once() {
    let first = Fixture::new();
    let second = Fixture::new();
    let mut runtime = bound(&first, MemoryWitness::default());
    let foreign = bound(&second, MemoryWitness::default());
    let tick = input(1, Digest32::ZERO);
    let before = checked(runtime.journal.snapshot_bytes());
    let prepared = checked(runtime.prepare_feature_request(tick.clone()));
    assert_eq!(prepared.input(), &tick);
    assert_eq!(prepared.request(), &checked(runtime.model_request(&tick)));
    assert_eq!(prepared.scope(), scope());
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
    assert_eq!(
        foreign.validate_feature_request(&prepared),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    let stale = checked(runtime.prepare_feature_request(tick.clone()));
    let mut control = FeatureControl::default();
    let output = checked(
        runtime.tick_prepared_feature(&mut InferenceControlModelPort::new(&mut control), prepared),
    );
    assert!(output.tick.resource_receipt.execution_micros >= output.model_runtime.latency_micros);
    let after = checked(runtime.journal.snapshot_bytes());
    assert_eq!(
        runtime.tick_prepared_feature(&mut InferenceControlModelPort::new(&mut control), stale),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(control.calls, 1);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), after);
    let legacy = Fixture::new();
    let legacy = start(&legacy, MemoryWitness::default());
    assert!(matches!(
        legacy.prepare_feature_request(tick),
        Err(NeuronRuntimeError::Binding(
            crate::NeuronRuntimeBindingErrorV2::Missing
        ))
    ));
}

#[test]
fn changed_witness_prevents_deferred_receipt_contact_and_no_request_survives_reopen() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let runtime = bound(&fixture, witness.clone());
    let prepared = checked(runtime.prepare_feature_request(input(1, Digest32::ZERO)));
    witness.fail_current.store(true, Ordering::SeqCst);
    assert_eq!(
        runtime.validate_feature_request(&prepared),
        Err(NeuronRuntimeError::Witness(WitnessStoreError::Unavailable))
    );
    witness.fail_current.store(false, Ordering::SeqCst);
    drop(runtime);
    // Even a matching fresh runtime at a different file cannot consume a token
    // from the dropped owner. Its original Weak incarnation is never renewed.
    let other = Fixture::new();
    let mut reopened = bound(&other, witness);
    let mut control = FeatureControl::default();
    assert_eq!(
        reopened.tick_prepared_feature(&mut InferenceControlModelPort::new(&mut control), prepared),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(control.calls, 0);
    assert_eq!(checked(reopened.current_anchor()), None);
}
