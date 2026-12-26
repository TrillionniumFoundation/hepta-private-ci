//! Historical typed-execution oracles on the current durable control/Worker path.
//! The backend reports observations; only the existing host builds receipts.

use super::*;
use codex_hepta_neuron::NeuronRecordedExecutionV1;
use pretty_assertions::assert_eq;

struct ExecutionBackend {
    response: Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1>,
    seen: Vec<(NeuronFeatureRequestV1, NeuronModelRuntimeTupleV1)>,
}

impl NeuronFeatureBackendV2 for ExecutionBackend {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        self.seen.push((request.clone(), selected_runtime.clone()));
        self.response.clone()
    }
}

fn observed(
    plan: &NeuronFeaturePlanV2,
    status: NeuronFeatureTerminalStatusV1,
) -> NeuronFeatureObservedV2 {
    let request = plan.request();
    let (drive_q24, prediction_q24) = if status == NeuronFeatureTerminalStatusV1::Succeeded {
        (
            request
                .feature_vector_q24
                .iter()
                .map(|value| value * 2)
                .collect(),
            vec![0; request.expected_output_width],
        )
    } else {
        (Vec::new(), Vec::new())
    };
    NeuronFeatureObservedV2 {
        runtime: plan.runtime().clone(),
        observation: NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            drive_q24,
            prediction_q24,
            observed_memory_bytes: 4096,
            transient_allocation_bytes: 64,
            queue_age_micros: 3,
            latency_micros: 17,
            status,
        },
    }
}

#[test]
fn typed_feature_execution_retains_complete_receipt_and_never_replays_after_reopen() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let original_owner = control.get("request").cloned();
    let observation = observed(&fixture.plan, NeuronFeatureTerminalStatusV1::Succeeded);
    let receipt = build_neuron_feature_receipt_v1(
        fixture.plan.request(),
        observation.runtime.clone(),
        observation.observation.clone(),
    )
    .expect("bounded complete expected receipt");
    let signed = fixture.signed(fixture.plan.final_use_binding());
    let mut backend = ExecutionBackend {
        response: Ok(observation),
        seen: Vec::new(),
    };
    let mut worker = fixture.worker(&authority);
    let result = fixture
        .run(&mut control, &mut worker, &mut backend, &signed)
        .expect("authorized V2 feature");
    assert_eq!(
        backend.seen,
        vec![(
            fixture.plan.request().clone(),
            fixture.plan.runtime().clone()
        )]
    );
    assert_eq!(result, receipt);
    let output = NeuronBatchHeadResultV1 {
        request_id: fixture.plan.request().request_id.clone(),
        head_digest: fixture.plan.request().head_digest,
        drive_q24: vec![2 * Q, -Q],
        prediction_q24: vec![0; 2],
        elapsed_micros: 17,
    };
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert!(!receipt.authority.grants_any());
    assert_eq!(
        worker
            .metrics
            .recorded_execution(fixture.plan.digest())
            .expect("completion"),
        Some(NeuronRecordedExecutionV1 {
            execution_digest: execution_digest(fixture.plan.digest(), &[output]),
            after_dispatch_intent: true,
        })
    );
    assert_eq!(
        control
            .neuron_feature_record(fixture.plan.request())
            .expect("record")
            .expect("intent")
            .receipt
            .clone(),
        Some(receipt.clone())
    );
    assert_eq!(control.get("request").cloned(), original_owner);
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut backend, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    drop(worker);
    drop(control);
    drop(authority);
    let authority = fixture.authority();
    let mut reopened = fixture.worker(&authority);
    let mut control = fixture.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &reopened, &fixture.plan).expect("qualified readback"),
        Some(receipt)
    );
    assert_eq!(
        fixture.run(&mut control, &mut reopened, &mut backend, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(backend.seen.len(), 1);
    assert_eq!(reopened.metrics.recorded_sequence(), 2);
}

#[test]
fn typed_feature_execution_rejects_v1_and_changed_v2_grants_before_backend() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let legacy = NeuronMicrobatchPlanV1::freeze(
        id("worker"),
        fixture.plan.plan.snapshot.clone(),
        fixture.now + 60_000,
        fixture.plan.plan.heads.clone(),
    )
    .expect("same-shaped legacy plan");
    let mut changed_runtime = fixture.plan.runtime().clone();
    changed_runtime.device_digest = d("other-device");
    let changed = NeuronFeaturePlanV2::freeze(
        id("worker"),
        fixture.plan.plan.snapshot.clone(),
        fixture.now + 60_000,
        id("reservation"),
        fixture.plan.request().clone(),
        changed_runtime,
    )
    .expect("another complete runtime");
    let mut backend = ExecutionBackend {
        response: Ok(observed(
            &fixture.plan,
            NeuronFeatureTerminalStatusV1::Succeeded,
        )),
        seen: Vec::new(),
    };
    for binding in [legacy.final_use_binding(), changed.final_use_binding()] {
        assert!(matches!(
            fixture.run(
                &mut control,
                &mut worker,
                &mut backend,
                &fixture.signed(binding),
            ),
            Err(NeuronFeatureControlErrorV2::Worker(
                NeuronMicrobatchErrorV1::FinalUse(_)
            ))
        ));
    }
    assert!(backend.seen.is_empty());
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert!(worker.attempted.is_empty());
    assert!(!worker.poisoned);
    assert_eq!(
        control
            .neuron_feature_record(fixture.plan.request())
            .expect("no unauthorized intent"),
        None
    );
    fixture
        .run(
            &mut control,
            &mut worker,
            &mut backend,
            &fixture.signed(fixture.plan.final_use_binding()),
        )
        .expect("rejected bindings did not consume the valid claim");
    assert_eq!(backend.seen.len(), 1);
}

#[test]
fn typed_feature_invalid_runtime_or_output_leaves_only_intent() {
    enum Fault {
        Runtime,
        ObservationIdentity,
        OutputWidth,
    }
    for fault in [
        Fault::Runtime,
        Fault::ObservationIdentity,
        Fault::OutputWidth,
    ] {
        let fixture = Fixture::new();
        let authority = fixture.authority();
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let mut response = observed(&fixture.plan, NeuronFeatureTerminalStatusV1::Succeeded);
        match fault {
            Fault::Runtime => response.runtime.preprocessor_digest = d("other-preprocessor"),
            // The current API cannot accept an externally forged receipt digest.
            // Its observed identity is checked before the host builds a receipt.
            Fault::ObservationIdentity => response.observation.encoder_digest = d("other-encoder"),
            Fault::OutputWidth => response.observation.prediction_q24.push(/*value*/ 0),
        }
        let mut backend = ExecutionBackend {
            response: Ok(response),
            seen: Vec::new(),
        };
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::Worker(
                NeuronMicrobatchErrorV1::BackendOutputMismatch
            ))
        );
        assert_eq!(backend.seen.len(), 1);
        assert!(worker.poisoned);
        assert_eq!(worker.metrics.recorded_sequence(), 1);
        assert_eq!(worker.metrics.completed_execution_count(), 0);
        assert!(
            control
                .neuron_feature_record(fixture.plan.request())
                .expect("pending record")
                .expect("intent")
                .receipt
                .is_none()
        );
        drop(worker);
        drop(control);
        let mut reopened = fixture.worker(&authority);
        let mut control = fixture.control();
        assert!(
            reopened
                .metrics
                .contains_recorded_plan(fixture.plan.digest())
        );
        assert_eq!(
            reopened
                .metrics
                .recorded_execution(fixture.plan.digest())
                .expect("intent only"),
            None
        );
        assert_eq!(
            recover_neuron_feature_v2(&control, &reopened, &fixture.plan).expect("unresolved"),
            None
        );
        assert_eq!(
            fixture.run(&mut control, &mut reopened, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::ReconcileOnly)
        );
        assert_eq!(backend.seen.len(), 1);
        assert_eq!(reopened.metrics.recorded_sequence(), 1);
    }
}

#[test]
fn typed_feature_non_success_or_unknown_backend_never_acknowledges_or_replays() {
    enum Reply {
        Failed,
        Cancelled,
        Indeterminate,
        Error,
    }
    for reply in [
        Reply::Failed,
        Reply::Cancelled,
        Reply::Indeterminate,
        Reply::Error,
    ] {
        let fixture = Fixture::new();
        let authority = fixture.authority();
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let response = match reply {
            Reply::Failed => Ok(observed(
                &fixture.plan,
                NeuronFeatureTerminalStatusV1::Failed,
            )),
            Reply::Cancelled => Ok(observed(
                &fixture.plan,
                NeuronFeatureTerminalStatusV1::Cancelled,
            )),
            Reply::Indeterminate => Ok(observed(
                &fixture.plan,
                NeuronFeatureTerminalStatusV1::Indeterminate,
            )),
            Reply::Error => Err(NeuronMicrobatchErrorV1::BackendRejected),
        };
        let mut backend = ExecutionBackend {
            response,
            seen: Vec::new(),
        };
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::Worker(
                NeuronMicrobatchErrorV1::BackendRejected
            ))
        );
        assert!(worker.poisoned);
        assert_eq!(worker.metrics.recorded_sequence(), 1);
        assert_eq!(worker.metrics.completed_execution_count(), 0);
        assert!(
            control
                .neuron_feature_record(fixture.plan.request())
                .expect("pending record")
                .expect("intent")
                .receipt
                .is_none()
        );
        drop(worker);
        drop(control);
        let mut reopened = fixture.worker(&authority);
        let mut control = fixture.control();
        assert_eq!(
            recover_neuron_feature_v2(&control, &reopened, &fixture.plan).expect("unresolved"),
            None
        );
        assert_eq!(
            fixture.run(&mut control, &mut reopened, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::ReconcileOnly)
        );
        assert_eq!(backend.seen.len(), 1);
        assert_eq!(reopened.metrics.recorded_sequence(), 1);
    }
}

#[test]
fn typed_feature_missing_authority_and_expired_plan_do_not_dispatch_or_record() {
    #[derive(Clone, Copy)]
    enum Admission {
        MissingAuthority,
        ExpiredPlan,
    }
    for admission in [Admission::MissingAuthority, Admission::ExpiredPlan] {
        let mut fixture = Fixture::new();
        if matches!(admission, Admission::ExpiredPlan) {
            fixture.plan = NeuronFeaturePlanV2::freeze(
                id("worker"),
                fixture.plan.plan.snapshot.clone(),
                fixture.now,
                id("reservation"),
                fixture.plan.request().clone(),
                fixture.plan.runtime().clone(),
            )
            .expect("already expired plan");
        }
        let authority = fixture.authority();
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let mut worker = match admission {
            Admission::MissingAuthority => NeuronMicrobatchWorkerV1::new(
                id("worker"),
                generation(),
                d("scope"),
                NeuronMetricsGroupCommitWriterV1::open(
                    fixture.metrics_file(),
                    d("scope"),
                    generation(),
                )
                .expect("metrics"),
            )
            .expect("worker without authority"),
            Admission::ExpiredPlan => fixture.worker(&authority),
        };
        let expected = match admission {
            Admission::MissingAuthority => NeuronMicrobatchErrorV1::MissingAuthority,
            Admission::ExpiredPlan => NeuronMicrobatchErrorV1::DeadlineExpired,
        };
        let mut backend = ExecutionBackend {
            response: Ok(observed(
                &fixture.plan,
                NeuronFeatureTerminalStatusV1::Succeeded,
            )),
            seen: Vec::new(),
        };
        assert_eq!(
            fixture.run(
                &mut control,
                &mut worker,
                &mut backend,
                &fixture.signed(fixture.plan.final_use_binding()),
            ),
            Err(NeuronFeatureControlErrorV2::Worker(expected))
        );
        assert!(backend.seen.is_empty());
        assert_eq!(worker.metrics.recorded_sequence(), 0);
        assert!(worker.attempted.is_empty());
        assert!(!worker.poisoned);
        assert_eq!(
            control
                .neuron_feature_record(fixture.plan.request())
                .expect("no intent"),
            None
        );
    }
}
