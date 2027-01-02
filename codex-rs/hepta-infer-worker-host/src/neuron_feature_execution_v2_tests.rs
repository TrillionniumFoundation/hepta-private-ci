//! Original typed-execution regressions adapted to the durable V2 owner.

use super::*;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use codex_hepta_neuron::NeuronRecordedExecutionV1;

fn feature_fixture() -> Fixture {
    let mut fixture = Fixture::new();
    let snapshot = Arc::new(
        NeuronFrozenFeatureV1::freeze(
            fixture.plan.plan.snapshot.identity().clone(),
            vec![11, 22, 33],
        )
        .expect("original three-value feature snapshot"),
    );
    let mut request = fixture.plan.request().clone();
    request.feature_vector_q24 = snapshot.features_q24().to_vec();
    request.expected_output_width = 3;
    fixture.plan = NeuronFeaturePlanV2::freeze(
        id("worker"),
        snapshot,
        fixture.now + 60_000,
        id("reservation"),
        request,
        runtime(),
    )
    .expect("complete feature plan");
    fixture
}

fn feature_observed(
    fixture: &Fixture,
    status: NeuronFeatureTerminalStatusV1,
) -> NeuronFeatureObservedV2 {
    let request = fixture.plan.request();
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
        runtime: fixture.plan.runtime().clone(),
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

struct FeatureBackend {
    response: Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1>,
    seen: Vec<(NeuronFeatureRequestV1, NeuronModelRuntimeTupleV1)>,
}

impl NeuronFeatureBackendV2 for FeatureBackend {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        self.seen.push((request.clone(), selected_runtime.clone()));
        self.response.clone()
    }
}

#[test]
fn typed_feature_execution_retains_complete_receipt_and_never_replays_after_reopen() {
    let fixture = feature_fixture();
    let authority = fixture.authority();
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let original_owner = control.get("request").cloned();
    let observed = feature_observed(&fixture, NeuronFeatureTerminalStatusV1::Succeeded);
    let expected = build_neuron_feature_receipt_v1(
        fixture.plan.request(),
        observed.runtime.clone(),
        observed.observation.clone(),
    )
    .expect("complete original numerical receipt");
    let mut backend = FeatureBackend {
        response: Ok(observed),
        seen: Vec::new(),
    };
    let signed = fixture.signed(fixture.plan.final_use_binding());
    let mut worker = fixture.worker(&authority);
    let receipt = fixture
        .run(&mut control, &mut worker, &mut backend, &signed)
        .expect("authorized V2 feature");
    assert_eq!(
        backend.seen,
        vec![(
            fixture.plan.request().clone(),
            fixture.plan.runtime().clone()
        )]
    );
    assert_eq!(receipt, expected);
    verify_neuron_feature_receipt_v1(fixture.plan.request(), &receipt)
        .expect("complete returned receipt");
    assert_eq!(receipt.drive_q24, vec![22, 44, 66]);
    assert_eq!(receipt.prediction_q24, vec![0; 3]);
    assert_eq!(receipt.latency_micros, 17);
    assert!(!receipt.authority.grants_any());
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    let output = NeuronBatchHeadResultV1 {
        request_id: fixture.plan.request().request_id.clone(),
        head_digest: fixture.plan.request().head_digest,
        drive_q24: vec![22, 44, 66],
        prediction_q24: vec![0; 3],
        elapsed_micros: 17,
    };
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
            .neuron_feature_request_record(fixture.plan.request())
            .expect("complete feature journal")
            .expect("feature intent")
            .receipt,
        Some(receipt.clone())
    );
    assert_eq!(control.get("request").cloned(), original_owner);
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut backend, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    drop(worker);
    drop(control);
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan).expect("both durable journals"),
        Some(receipt)
    );
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut backend, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(backend.seen.len(), 1);
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert_eq!(control.get("request").cloned(), original_owner);
}

#[test]
fn typed_feature_execution_rejects_v1_and_changed_v2_grants_before_backend() {
    let fixture = feature_fixture();
    let authority = fixture.authority();
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let before = control
        .qualification_file_bytes(MAX_FIXTURE_JOURNAL_BYTES)
        .expect("control");
    let legacy = NeuronMicrobatchPlanV1::freeze(
        id("worker"),
        fixture.plan.plan.snapshot.clone(),
        fixture.now + 60_000,
        fixture.plan.plan.heads.clone(),
    )
    .expect("same-shaped legacy plan");
    let mut changed = fixture.plan.runtime().clone();
    changed.device_digest = d("other-device");
    let changed = NeuronFeaturePlanV2::freeze(
        id("worker"),
        fixture.plan.plan.snapshot.clone(),
        fixture.now + 60_000,
        id("reservation"),
        fixture.plan.request().clone(),
        changed,
    )
    .expect("another complete runtime");
    let mut backend = FeatureBackend {
        response: Ok(feature_observed(
            &fixture,
            NeuronFeatureTerminalStatusV1::Succeeded,
        )),
        seen: Vec::new(),
    };
    let mut worker = fixture.worker(&authority);
    for binding in [legacy.final_use_binding(), changed.final_use_binding()] {
        assert!(matches!(
            fixture.run(
                &mut control,
                &mut worker,
                &mut backend,
                &fixture.signed(binding)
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
            .neuron_feature_request_record(fixture.plan.request())
            .expect("no feature intent"),
        None
    );
    assert_eq!(
        control
            .qualification_file_bytes(MAX_FIXTURE_JOURNAL_BYTES)
            .expect("control"),
        before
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
    for fault in 0..3 {
        let fixture = feature_fixture();
        let authority = fixture.authority();
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let mut observed = feature_observed(&fixture, NeuronFeatureTerminalStatusV1::Succeeded);
        match fault {
            0 => observed.runtime.preprocessor_digest = d("other-preprocessor"),
            // The current owner constructs the receipt from observations, so a
            // caller-supplied corrupted receipt digest is no longer an input.
            // Check invalid numeric data at this stronger construction boundary.
            1 => observed.observation.drive_q24[0] = i64::MAX,
            2 => observed.observation.prediction_q24.push(0),
            _ => unreachable!("three fixed fixture faults"),
        }
        let mut backend = FeatureBackend {
            response: Ok(observed),
            seen: Vec::new(),
        };
        let mut worker = fixture.worker(&authority);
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
                .neuron_feature_request_record(fixture.plan.request())
                .expect("feature record")
                .expect("durable intent")
                .receipt
                .is_none()
        );
        drop(worker);
        drop(control);
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        assert!(worker.metrics.contains_recorded_plan(fixture.plan.digest()));
        assert_eq!(
            worker
                .metrics
                .recorded_execution(fixture.plan.digest())
                .expect("intent"),
            None
        );
        assert_eq!(
            recover_neuron_feature_v2(&control, &worker, &fixture.plan).expect("unresolved"),
            None
        );
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::ReconcileOnly)
        );
        assert_eq!(backend.seen.len(), 1);
    }
}

#[test]
fn typed_feature_non_success_or_unknown_backend_never_acknowledges_or_replays() {
    for status in [
        Some(NeuronFeatureTerminalStatusV1::Failed),
        Some(NeuronFeatureTerminalStatusV1::Cancelled),
        Some(NeuronFeatureTerminalStatusV1::Indeterminate),
        None,
    ] {
        let fixture = feature_fixture();
        let authority = fixture.authority();
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let response = status.map_or(Err(NeuronMicrobatchErrorV1::BackendRejected), |value| {
            Ok(feature_observed(&fixture, value))
        });
        let mut backend = FeatureBackend {
            response,
            seen: Vec::new(),
        };
        let mut worker = fixture.worker(&authority);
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
                .neuron_feature_request_record(fixture.plan.request())
                .expect("feature record")
                .expect("durable intent")
                .receipt
                .is_none()
        );
        drop(worker);
        drop(control);
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        assert_eq!(
            recover_neuron_feature_v2(&control, &worker, &fixture.plan).expect("unresolved"),
            None
        );
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::ReconcileOnly)
        );
        assert_eq!(backend.seen.len(), 1);
    }
}

#[test]
fn typed_feature_missing_authority_and_expired_plan_do_not_dispatch_or_record() {
    for missing_authority in [true, false] {
        let mut fixture = feature_fixture();
        if !missing_authority {
            fixture.plan = NeuronFeaturePlanV2::freeze(
                id("worker"),
                fixture.plan.plan.snapshot.clone(),
                fixture.now,
                id("reservation"),
                fixture.plan.request().clone(),
                fixture.plan.runtime().clone(),
            )
            .expect("expired plan preserves its complete binding");
        }
        let authority = fixture.authority();
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let before = control
            .qualification_file_bytes(MAX_FIXTURE_JOURNAL_BYTES)
            .expect("control");
        let mut worker = if missing_authority {
            let file = OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(fixture.root.path().join("metrics"))
                .expect("metrics file");
            NeuronMicrobatchWorkerV1::new(
                id("worker"),
                generation(),
                d("scope"),
                NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation())
                    .expect("metrics"),
            )
            .expect("worker without authority")
        } else {
            fixture.worker(&authority)
        };
        let mut backend = FeatureBackend {
            response: Ok(feature_observed(
                &fixture,
                NeuronFeatureTerminalStatusV1::Succeeded,
            )),
            seen: Vec::new(),
        };
        let expected = if missing_authority {
            NeuronMicrobatchErrorV1::MissingAuthority
        } else {
            NeuronMicrobatchErrorV1::DeadlineExpired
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
                .neuron_feature_request_record(fixture.plan.request())
                .expect("no feature intent"),
            None
        );
        assert_eq!(
            control
                .qualification_file_bytes(MAX_FIXTURE_JOURNAL_BYTES)
                .expect("control"),
            before
        );
    }
}
