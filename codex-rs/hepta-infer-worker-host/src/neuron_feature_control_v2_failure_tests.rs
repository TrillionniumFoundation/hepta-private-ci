use super::*;

#[test]
fn complete_control_fact_without_terminal_worker_metric_never_recovers_as_success() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let metrics_file = fixture.metrics_file();
    let fault_file = metrics_file
        .try_clone()
        .expect("same-description fault handle");
    let mut worker = fixture.worker_from_metrics_file(&authority, metrics_file);
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let signed = fixture.signed(fixture.plan.final_use_binding());
    let mut backend = MatrixBackend {
        calls: 0,
        fault: Fault::MetricsTail(fault_file),
    };
    assert!(matches!(
        fixture.run(&mut control, &mut worker, &mut backend, &signed),
        Err(NeuronFeatureControlErrorV2::Worker(
            NeuronMicrobatchErrorV1::Metrics(_)
        ))
    ));
    assert_eq!(backend.calls, 1);
    assert!(
        control
            .neuron_feature_record(fixture.plan.request())
            .expect("record")
            .expect("intent")
            .receipt
            .is_some()
    );
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan),
        Err(NeuronFeatureControlErrorV2::Worker(
            NeuronMicrobatchErrorV1::Poisoned
        ))
    );
    drop(backend);
    // Closing the fixture's duplicate must not release the live owner's lock.
    assert!(matches!(
        NeuronMetricsGroupCommitWriterV1::open(fixture.metrics_file(), d("scope"), generation()),
        Err(codex_hepta_neuron::NeuronMetricsErrorV1::Busy)
    ));
    drop(worker);
    drop(control);
    let worker = fixture.worker(&authority);
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    drop(worker);
    let metrics_bytes = fs::read(fixture.root.path().join("metrics")).expect("recovered metrics");
    let control_bytes = fs::read(fixture.root.path().join("control")).expect("complete control");
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan).expect("unresolved"),
        None
    );
    let mut after = MatrixBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut after, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(after.calls, 0);
    drop(worker);
    drop(control);
    assert_eq!(
        fs::read(fixture.root.path().join("metrics")).expect("metrics"),
        metrics_bytes
    );
    assert_eq!(
        fs::read(fixture.root.path().join("control")).expect("control"),
        control_bytes
    );
}

#[test]
fn worker_completion_with_different_numeric_digest_cannot_qualify_a_control_receipt() {
    use codex_hepta_neuron::NeuronBatchMetricV1;
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    fixture.assign(&mut control);
    fixture
        .run(
            &mut control,
            &mut worker,
            &mut MatrixBackend::default(),
            &fixture.signed(fixture.plan.final_use_binding()),
        )
        .expect("original actual result");
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(fixture.root.path().join("other-metrics"))
        .expect("distinct owner file");
    let mut metrics = NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation())
        .expect("other writer");
    metrics
        .record_dispatch_intent(fixture.plan.digest(), /*request_count*/ 1)
        .expect("intent");
    metrics
        .append_group(&[NeuronBatchMetricV1 {
            plan_digest: fixture.plan.digest(),
            execution_digest: d("different-output"),
            request_count: 1,
            elapsed_micros: 0,
            observed_cpu_micros: 0,
            observed_rss_bytes: 0,
            p95_micros: 0,
            p99_micros: 0,
            lock_wait_micros: 0,
            measurements_mask: 0,
        }])
        .expect("different numerical fact");
    drop(metrics);
    let before = fs::read(fixture.root.path().join("other-metrics")).expect("bytes");
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(fixture.root.path().join("other-metrics"))
        .expect("retained distinct owner file");
    let metrics = NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation())
        .expect("recovered other writer");
    let other = NeuronMicrobatchWorkerV1::new_authorized(
        id("worker"),
        generation(),
        d("scope"),
        metrics,
        authority,
    )
    .expect("other worker");
    assert_eq!(
        recover_neuron_feature_v2(&control, &other, &fixture.plan),
        Err(NeuronFeatureControlErrorV2::BindingMismatch)
    );
    drop(other);
    assert_eq!(
        fs::read(fixture.root.path().join("other-metrics")).expect("bytes"),
        before
    );
}

#[test]
fn legacy_grant_and_current_revocation_fail_before_intent_or_computation() {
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
    .expect("legacy plan");
    let mut backend = MatrixBackend::default();
    drop(control);
    let bytes = fs::read(fixture.root.path().join("control")).expect("bytes");
    let mut control = fixture.control();
    assert!(
        fixture
            .run(
                &mut control,
                &mut worker,
                &mut backend,
                &fixture.signed(legacy.final_use_binding())
            )
            .is_err()
    );
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 1,
            revision: 2,
            revoked_grant_ids: BTreeSet::from(["test.grant".into()]),
        })
        .expect("revoke");
    assert!(
        fixture
            .run(
                &mut control,
                &mut worker,
                &mut backend,
                &fixture.signed(fixture.plan.final_use_binding())
            )
            .is_err()
    );
    assert_eq!(backend.calls, 0);
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert_eq!(
        control
            .neuron_feature_record(fixture.plan.request())
            .expect("lookup"),
        None
    );
    drop(control);
    assert_eq!(
        fs::read(fixture.root.path().join("control")).expect("bytes"),
        bytes
    );
}

#[test]
fn changed_source_or_cancelled_owner_cannot_enter_the_worker_or_reuse_a_receipt() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let mut identity = fixture.plan.plan.snapshot.identity().clone();
    identity.source_digest = d("new-source");
    let changed = NeuronFeaturePlanV2::freeze(
        id("worker"),
        Arc::new(
            NeuronFrozenFeatureV1::freeze(
                identity,
                fixture.plan.request().feature_vector_q24.clone(),
            )
            .expect("source"),
        ),
        fixture.now + 60_000,
        id("reservation"),
        fixture.plan.request().clone(),
        runtime(),
    )
    .expect("changed plan");
    let signed = fixture.signed(changed.final_use_binding());
    let mut backend = MatrixBackend::default();
    assert_eq!(
        worker.run_authorized_feature_v2(
            NeuronFeatureDispatchV2 {
                control: &mut control,
                plan: &changed,
                signed: &signed
            },
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronFeatureControlErrorV2::BindingMismatch)
    );
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &changed),
        Err(NeuronFeatureControlErrorV2::BindingMismatch)
    );
    let revision = control.get("request").expect("owner").revision;
    control.cancel("request", revision).expect("cancel intent");
    assert_eq!(
        fixture.run(
            &mut control,
            &mut worker,
            &mut backend,
            &fixture.signed(fixture.plan.final_use_binding())
        ),
        Err(NeuronFeatureControlErrorV2::BindingMismatch)
    );
    assert_eq!(backend.calls, 0);
    assert_eq!(worker.metrics.recorded_sequence(), 0);
}

#[test]
fn actual_runtime_or_numeric_mismatch_stays_pending_and_cannot_redispatch_after_reopen() {
    for fault in [Fault::Runtime, Fault::Numeric] {
        let fixture = Fixture::new();
        let authority = fixture.authority();
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let mut backend = MatrixBackend { calls: 0, fault };
        assert!(matches!(
            fixture.run(&mut control, &mut worker, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::Worker(
                NeuronMicrobatchErrorV1::BackendOutputMismatch
            ))
        ));
        assert_eq!(backend.calls, 1);
        assert_eq!(worker.metrics.recorded_sequence(), 1);
        drop(worker);
        drop(control);
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        assert_eq!(
            recover_neuron_feature_v2(&control, &worker, &fixture.plan).expect("pending"),
            None
        );
        let mut after = MatrixBackend::default();
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut after, &signed),
            Err(NeuronFeatureControlErrorV2::ReconcileOnly)
        );
        assert_eq!(after.calls, 0);
    }
}

#[cfg(unix)]
#[test]
fn late_result_journal_failure_leaves_reconcile_only_without_repeating_completed_physical_work() {
    use std::os::unix::fs::PermissionsExt;
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let signed = fixture.signed(fixture.plan.final_use_binding());
    let path = fixture.root.path().join("control");
    let mut backend = MatrixBackend {
        calls: 0,
        fault: Fault::ReceiptPermission(path.clone()),
    };
    assert!(matches!(
        fixture.run(&mut control, &mut worker, &mut backend, &signed),
        Err(NeuronFeatureControlErrorV2::Control(
            ControlError::InvalidIdentity(_)
        ))
    ));
    assert_eq!(backend.calls, 1);
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    drop(worker);
    drop(control);
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).expect("restore private fixture");
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan).expect("unresolved"),
        None
    );
    let mut after = MatrixBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut after, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(after.calls, 0);
}
