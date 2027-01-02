use super::*;

#[test]
fn complete_control_fact_without_terminal_worker_metric_never_recovers_as_success() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let metrics_file = fixture.metrics_file();
    let tail_file = metrics_file
        .try_clone()
        .fixture_value("fixture metrics handle");
    let mut worker = fixture.worker_from_file(&authority, metrics_file);
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let signed = fixture.signed(fixture.plan.final_use_binding());
    let mut backend = MatrixBackend {
        calls: 0,
        fault: Fault::MetricsTail(tail_file),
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
            .neuron_feature_request_record(fixture.plan.request())
            .fixture_value("record")
            .fixture_value("intent")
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
    let control_bytes =
        fs::read(fixture.root.path().join("control")).fixture_value("complete control");
    let metrics_file = fixture.metrics_file();
    let metrics_observer = metrics_file
        .try_clone()
        .fixture_value("fixture metrics handle");
    let mut worker = fixture.worker_from_file(&authority, metrics_file);
    let mut control = fixture.control();
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    let metrics_bytes =
        fixture_file_bytes(&metrics_observer).fixture_value("fixture metrics bytes");
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan).fixture_value("unresolved"),
        None
    );
    let mut after = MatrixBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut after, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(after.calls, 0);
    drop(metrics_observer);
    drop(worker);
    drop(control);
    assert_eq!(
        fs::read(fixture.root.path().join("metrics")).fixture_value("metrics"),
        metrics_bytes
    );
    assert_eq!(
        fs::read(fixture.root.path().join("control")).fixture_value("control"),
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
        .fixture_value("original actual result");
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(fixture.root.path().join("other-metrics"))
        .fixture_value("distinct owner file");
    let metrics_observer = file.try_clone().fixture_value("fixture metrics handle");
    let mut metrics = NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation())
        .fixture_value("other writer");
    metrics
        .record_dispatch_intent(fixture.plan.digest(), /*request_count*/ 1)
        .fixture_value("intent");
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
        .fixture_value("different numerical fact");
    drop(metrics_observer);
    drop(metrics);
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(fixture.root.path().join("other-metrics"))
        .fixture_value("retained distinct owner file");
    let metrics_observer = file.try_clone().fixture_value("fixture metrics handle");
    let metrics = NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation())
        .fixture_value("recovered other writer");
    let other = NeuronMicrobatchWorkerV1::new_authorized(
        id("worker"),
        generation(),
        d("scope"),
        metrics,
        authority,
    )
    .fixture_value("other worker");
    let before = fixture_file_bytes(&metrics_observer).fixture_value("fixture metrics bytes");
    assert_eq!(
        recover_neuron_feature_v2(&control, &other, &fixture.plan),
        Err(NeuronFeatureControlErrorV2::BindingMismatch)
    );
    assert_eq!(
        fixture_file_bytes(&metrics_observer).fixture_value("fixture metrics bytes"),
        before
    );
    drop(metrics_observer);
    drop(other);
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
    .fixture_value("legacy plan");
    let mut backend = MatrixBackend::default();
    drop(control);
    let bytes = fs::read(fixture.root.path().join("control")).fixture_value("bytes");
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
        .fixture_value("revoke");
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
            .neuron_feature_request_record(fixture.plan.request())
            .fixture_value("lookup"),
        None
    );
    drop(control);
    assert_eq!(
        fs::read(fixture.root.path().join("control")).fixture_value("bytes"),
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
            .fixture_value("source"),
        ),
        fixture.now + 60_000,
        id("reservation"),
        fixture.plan.request().clone(),
        runtime(),
    )
    .fixture_value("changed plan");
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
    let revision = control.get("request").fixture_value("owner").revision;
    control
        .cancel("request", revision)
        .fixture_value("cancel intent");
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
            recover_neuron_feature_v2(&control, &worker, &fixture.plan).fixture_value("pending"),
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
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600))
        .fixture_value("restore private fixture");
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan).fixture_value("unresolved"),
        None
    );
    let mut after = MatrixBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut after, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(after.calls, 0);
}

#[test]
fn changed_feature_grants_fail_before_intent_without_consuming_the_valid_claim() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let original = control.get("request").cloned();
    let mut worker = fixture.worker(&authority);
    let legacy = NeuronMicrobatchPlanV1::freeze(
        id("worker"),
        fixture.plan.plan.snapshot.clone(),
        fixture.now + 60_000,
        fixture.plan.plan.heads.clone(),
    )
    .fixture_value("legacy plan");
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
    .fixture_value("different complete runtime");
    let mut backend = MatrixBackend::default();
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
        assert_eq!(backend.calls, 0);
        assert_eq!(worker.metrics.recorded_sequence(), 0);
        assert!(worker.attempted.is_empty());
        assert!(!worker.poisoned);
        assert_eq!(control.get("request").cloned(), original);
        assert_eq!(
            control
                .neuron_feature_request_record(fixture.plan.request())
                .fixture_value("no feature intent"),
            None
        );
    }
    let receipt = fixture
        .run(
            &mut control,
            &mut worker,
            &mut backend,
            &fixture.signed(fixture.plan.final_use_binding()),
        )
        .fixture_value("same nonce remains available for the correctly bound grant");
    assert_eq!(backend.calls, 1);
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert_eq!(control.get("request").cloned(), original);
    assert!(!receipt.authority.grants_any());
}

#[test]
fn oversized_feature_observation_stays_pending_without_replay_after_reopen() {
    #[derive(Default)]
    struct OversizedBackend {
        inner: MatrixBackend,
    }

    impl NeuronFeatureBackendV2 for OversizedBackend {
        fn execute_feature(
            &mut self,
            request: &NeuronFeatureRequestV1,
            runtime: &NeuronModelRuntimeTupleV1,
        ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
            let mut observed = self.inner.execute_feature(request, runtime)?;
            observed.observation.prediction_q24.push(0);
            Ok(observed)
        }
    }

    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let original = control.get("request").cloned();
    let mut worker = fixture.worker(&authority);
    let signed = fixture.signed(fixture.plan.final_use_binding());
    let mut backend = OversizedBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut backend, &signed),
        Err(NeuronFeatureControlErrorV2::Worker(
            NeuronMicrobatchErrorV1::BackendOutputMismatch
        ))
    );
    assert_eq!(backend.inner.calls, 1);
    assert!(worker.poisoned);
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert_eq!(worker.metrics.completed_execution_count(), 0);
    assert_eq!(control.get("request").cloned(), original);
    assert!(
        control
            .neuron_feature_request_record(fixture.plan.request())
            .fixture_value("feature record")
            .fixture_value("durable intent")
            .receipt
            .is_none()
    );
    drop(worker);
    drop(control);
    let control_bytes =
        fs::read(fixture.root.path().join("control")).fixture_value("closed control");
    let metrics_bytes =
        fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics");
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan)
            .fixture_value("pending readback"),
        None
    );
    let mut after = MatrixBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut after, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(after.calls, 0);
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert_eq!(control.get("request").cloned(), original);
    drop(worker);
    drop(control);
    assert_eq!(
        fs::read(fixture.root.path().join("control")).fixture_value("closed control"),
        control_bytes
    );
    assert_eq!(
        fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics"),
        metrics_bytes
    );
}

#[test]
fn non_success_and_unknown_feature_outcomes_remain_reconciliation_only() {
    struct OutcomeBackend {
        inner: MatrixBackend,
        status: Option<NeuronFeatureTerminalStatusV1>,
    }

    impl NeuronFeatureBackendV2 for OutcomeBackend {
        fn execute_feature(
            &mut self,
            request: &NeuronFeatureRequestV1,
            runtime: &NeuronModelRuntimeTupleV1,
        ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
            let mut observed = self.inner.execute_feature(request, runtime)?;
            let Some(status) = &self.status else {
                return Err(NeuronMicrobatchErrorV1::BackendRejected);
            };
            observed.observation.status = *status;
            observed.observation.drive_q24.clear();
            observed.observation.prediction_q24.clear();
            Ok(observed)
        }
    }

    for status in [
        Some(NeuronFeatureTerminalStatusV1::Failed),
        Some(NeuronFeatureTerminalStatusV1::Cancelled),
        Some(NeuronFeatureTerminalStatusV1::Indeterminate),
        None,
    ] {
        let fixture = Fixture::new();
        let authority = fixture.authority();
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let original = control.get("request").cloned();
        let mut worker = fixture.worker(&authority);
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let mut backend = OutcomeBackend {
            inner: MatrixBackend::default(),
            status,
        };
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::Worker(
                NeuronMicrobatchErrorV1::BackendRejected
            ))
        );
        assert_eq!(backend.inner.calls, 1);
        assert!(worker.poisoned);
        assert_eq!(worker.metrics.recorded_sequence(), 1);
        assert_eq!(worker.metrics.completed_execution_count(), 0);
        assert_eq!(control.get("request").cloned(), original);
        assert!(
            control
                .neuron_feature_request_record(fixture.plan.request())
                .fixture_value("feature record")
                .fixture_value("durable intent")
                .receipt
                .is_none()
        );
        drop(worker);
        drop(control);
        let control_bytes =
            fs::read(fixture.root.path().join("control")).fixture_value("closed control");
        let metrics_bytes =
            fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics");
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        assert_eq!(
            recover_neuron_feature_v2(&control, &worker, &fixture.plan)
                .fixture_value("pending readback"),
            None
        );
        let mut after = MatrixBackend::default();
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut after, &signed),
            Err(NeuronFeatureControlErrorV2::ReconcileOnly)
        );
        assert_eq!(after.calls, 0);
        assert_eq!(worker.metrics.recorded_sequence(), 1);
        assert_eq!(control.get("request").cloned(), original);
        drop(worker);
        drop(control);
        assert_eq!(
            fs::read(fixture.root.path().join("control")).fixture_value("closed control"),
            control_bytes
        );
        assert_eq!(
            fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics"),
            metrics_bytes
        );
    }
}

#[test]
fn missing_authority_and_expired_feature_plan_leave_both_journals_unchanged() {
    for missing_authority in [true, false] {
        let mut fixture = Fixture::new();
        if !missing_authority {
            fixture.plan = NeuronFeaturePlanV2::freeze(
                id("worker"),
                fixture.plan.plan.snapshot.clone(),
                fixture.now,
                id("reservation"),
                fixture.plan.request().clone(),
                fixture.plan.runtime().clone(),
            )
            .fixture_value("expired but structurally valid plan");
        }
        let authority = fixture.authority();
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let original = control.get("request").cloned();
        let worker = fixture.worker(&authority);
        drop(worker);
        drop(control);
        let control_bytes =
            fs::read(fixture.root.path().join("control")).fixture_value("closed control");
        let metrics_bytes =
            fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics");
        let mut control = fixture.control();
        let mut worker = if missing_authority {
            let file = OpenOptions::new()
                .read(true)
                .write(true)
                .open(fixture.root.path().join("metrics"))
                .fixture_value("existing metrics file");
            let metrics = NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation())
                .fixture_value("metrics owner");
            NeuronMicrobatchWorkerV1::new(id("worker"), generation(), d("scope"), metrics)
                .fixture_value("worker without authority")
        } else {
            fixture.worker(&authority)
        };
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let mut backend = MatrixBackend::default();
        let error = if missing_authority {
            NeuronMicrobatchErrorV1::MissingAuthority
        } else {
            NeuronMicrobatchErrorV1::DeadlineExpired
        };
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::Worker(error))
        );
        assert_eq!(backend.calls, 0);
        assert_eq!(worker.metrics.recorded_sequence(), 0);
        assert!(worker.attempted.is_empty());
        assert!(!worker.poisoned);
        assert_eq!(control.get("request").cloned(), original);
        assert_eq!(
            control
                .neuron_feature_request_record(fixture.plan.request())
                .fixture_value("no feature intent"),
            None
        );
        drop(worker);
        drop(control);
        assert_eq!(
            fs::read(fixture.root.path().join("control")).fixture_value("closed control"),
            control_bytes
        );
        assert_eq!(
            fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics"),
            metrics_bytes
        );
    }
}
