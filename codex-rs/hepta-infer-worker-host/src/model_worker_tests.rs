use super::*;
use pretty_assertions::assert_eq;

#[derive(Debug, Default)]
struct Driver {
    fail_terminal: bool,
    failed_terminal_has_logits: bool,
    indeterminate: bool,
    corrupt_neuron_head: bool,
    feature_transient_bytes: Option<u64>,
    load_memory_bytes: Option<u64>,
    feature_vector_ptr: Option<std::sync::Arc<std::sync::atomic::AtomicUsize>>,
    load_error: Option<Error>,
    run_observation: Option<DriverRunObservation>,
    reported_run_memory_bytes: Option<u64>,
    reported_feature_memory_bytes: Option<u64>,
    invalid_handle: bool,
    reuse_loaded_handle: bool,
    fail_unload: bool,
    loaded: usize,
    run_error: Option<Error>,
    load_calls: usize,
    received_memory_budgets: Vec<u64>,
    run_calls: usize,
    neuron_calls: usize,
    unload_calls: usize,
}

impl ModelDriver for Driver {
    fn load_with_budget(
        &mut self,
        manifest: &ModelManifest,
        remaining_memory_bytes: u64,
    ) -> Result<DriverModelHandle, Error> {
        self.received_memory_budgets.push(remaining_memory_bytes);
        self.load(manifest)
    }

    fn load(&mut self, manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        self.load_calls += 1;
        if let Some(error) = &self.load_error {
            return Err(error.clone());
        }
        self.loaded += 1;
        Ok(DriverModelHandle {
            opaque_id: if self.invalid_handle {
                "invalid handle".to_string()
            } else if self.reuse_loaded_handle {
                "handle.shared-alias".to_string()
            } else {
                format!("handle.{}", manifest.model_id)
            },
            observed_memory_bytes: self.load_memory_bytes.unwrap_or(1_024),
        })
    }

    fn run(
        &mut self,
        _handle: &DriverModelHandle,
        _request: &WorkerRequest,
    ) -> Result<DriverRunObservation, Error> {
        self.run_calls += 1;
        if let Some(error) = &self.run_error {
            return Err(error.clone());
        }
        if let Some(observation) = &self.run_observation {
            return Ok(observation.clone());
        }
        if self.indeterminate {
            return Ok(DriverRunObservation {
                terminal_observed: false,
                succeeded: false,
                output_digest: None,
                consumed_tokens: 4,
                observed_memory_bytes: self.reported_run_memory_bytes.unwrap_or(1_024),
            });
        }
        Ok(DriverRunObservation {
            terminal_observed: true,
            succeeded: !self.fail_terminal,
            output_digest: Some("9".repeat(64)),
            consumed_tokens: 16,
            observed_memory_bytes: self.reported_run_memory_bytes.unwrap_or(1_024),
        })
    }

    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), Error> {
        self.unload_calls += 1;
        if self.fail_unload {
            return Err(Error::DriverFailure("unload indeterminate".to_string()));
        }
        self.loaded = self.loaded.saturating_sub(1);
        Ok(())
    }
}

impl NeuronFeatureDriver for Driver {
    fn run_neuron_features(
        &mut self,
        _handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error> {
        self.neuron_calls += 1;
        if let Some(observed_ptr) = &self.feature_vector_ptr {
            observed_ptr.store(
                request.feature_vector_q24.as_ptr() as usize,
                std::sync::atomic::Ordering::SeqCst,
            );
        }
        if let Some(error) = &self.run_error {
            return Err(error.clone());
        }
        if self.indeterminate {
            return Ok(DriverNeuronFeatureObservation {
                terminal_observed: false,
                succeeded: false,
                encoder_digest: request.encoder_digest.clone(),
                head_digest: request.head_digest.clone(),
                drive_q24: Vec::new(),
                prediction_q24: Vec::new(),
                observed_memory_bytes: self.reported_feature_memory_bytes.unwrap_or(1_024),
                transient_allocation_bytes: 2_048,
                queue_age_micros: 11,
                latency_micros: 17,
            });
        }
        Ok(DriverNeuronFeatureObservation {
            terminal_observed: true,
            succeeded: !self.fail_terminal,
            encoder_digest: request.encoder_digest.clone(),
            head_digest: if self.corrupt_neuron_head {
                "f".repeat(64)
            } else {
                request.head_digest.clone()
            },
            drive_q24: if self.fail_terminal && !self.failed_terminal_has_logits {
                Vec::new()
            } else {
                vec![1 << 24; request.expected_output_width]
            },
            prediction_q24: if self.fail_terminal && !self.failed_terminal_has_logits {
                Vec::new()
            } else {
                vec![0; request.expected_output_width]
            },
            observed_memory_bytes: self.reported_feature_memory_bytes.unwrap_or(1_024),
            transient_allocation_bytes: self.feature_transient_bytes.unwrap_or(2_048),
            queue_age_micros: 11,
            latency_micros: 17,
        })
    }
}

fn grant() -> ResourceGrant {
    ResourceGrant {
        grant_id: "grant.1".to_string(),
        authority_epoch: 2,
        generation: 3,
        expires_at_ms: 10_000,
        revoked: false,
        maximum_models: 2,
        maximum_active_requests: 4,
        maximum_memory_bytes: 4_096,
        semantic_digest: "1".repeat(64),
    }
}

fn manifest() -> ModelManifest {
    ModelManifest {
        model_id: "model.1".to_string(),
        model_digest: "2".repeat(64),
        weights_digest: "3".repeat(64),
        tokenizer_digest: "4".repeat(64),
        preprocessor_digest: "5".repeat(64),
        quantization_digest: "6".repeat(64),
        runtime_digest: "7".repeat(64),
        device_digest: "8".repeat(64),
        maximum_tokens: 128,
    }
}

fn request() -> WorkerRequest {
    WorkerRequest {
        request_id: "request.1".to_string(),
        reservation_id: "reservation.1".to_string(),
        model_digest: "2".repeat(64),
        payload_digest: "3".repeat(64),
        maximum_tokens: 64,
        deadline_ms: 9_000,
        lease_payload_digest: "3".repeat(64),
        reservation_model_digest: "2".repeat(64),
        reservation_maximum_tokens: 64,
        cancelled: false,
    }
}

#[test]
fn invalid_loaded_handle_is_cleaned_up_without_leaking_model_owner() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.invalid-handle".into(),
        /*generation*/ 3,
        grant(),
        Driver {
            invalid_handle: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::InvalidIdentity("model handle"))
    );
    assert_eq!(worker.driver.loaded, 0);
    assert!(worker.models.is_empty());
    assert!(!worker.poisoned);
}

#[test]
fn failed_unload_poison_worker_until_owner_reconciliation() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.unload-failure".into(),
        /*generation*/ 3,
        grant(),
        Driver {
            fail_unload: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    assert_eq!(
        worker.unload_model(/*now_ms*/ 100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request()),
        Err(Error::IndeterminateLifecycle)
    );
}

#[test]
fn failed_post_load_cleanup_poison_worker_instead_of_leaking_authority() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.cleanup-failure".into(),
        /*generation*/ 3,
        grant(),
        Driver {
            invalid_handle: true,
            fail_unload: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::IndeterminateLifecycle)
    );
}

#[test]
fn loads_runs_and_unloads_exact_model_tuple() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.1".to_string(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    let loaded = worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    assert!(loaded.terminal_observed);
    let observed = worker
        .run(/*now_ms*/ 100, "model.1", request())
        .expect("run");
    assert_eq!(observed.status, ExecutionStatus::Succeeded);
    assert!(observed.terminal_observed);
    assert!(
        worker
            .unload_model(/*now_ms*/ 100, "model.1")
            .expect("unload")
            .terminal_observed
    );
}

#[test]
fn rejects_changed_tokenizer_model_or_payload_tuple() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.1".to_string(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    let mut changed = request();
    changed.lease_payload_digest = "4".repeat(64);
    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.1", changed),
        Err(Error::PayloadMismatch)
    );
    let mut changed = request();
    changed.reservation_model_digest = "5".repeat(64);
    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.1", changed),
        Err(Error::ModelMismatch)
    );
}

#[test]
fn lost_driver_terminality_is_indeterminate() {
    let driver = Driver {
        indeterminate: true,
        ..Driver::default()
    };
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.1".to_string(),
        /*generation*/ 3,
        grant(),
        driver,
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    let observed = worker
        .run(/*now_ms*/ 100, "model.1", request())
        .expect("run");
    assert_eq!(observed.status, ExecutionStatus::Indeterminate);
    assert!(!observed.terminal_observed);
    assert_eq!(observed.output_digest, None);
}

fn neuron_feature_request() -> NeuronFeatureRequest {
    let mut value = NeuronFeatureRequest {
        authorization: request(),
        encoder_digest: "a".repeat(64),
        head_digest: "b".repeat(64),
        weights_digest: manifest().weights_digest,
        input_digest: "c".repeat(64),
        feature_vector_q24: vec![1 << 22, -(1 << 21)],
        expected_output_width: 5,
    };
    let payload = canonical_neuron_feature_payload_digest(&value);
    value.authorization.payload_digest = payload.clone();
    value.authorization.lease_payload_digest = payload;
    value
}

#[test]
fn executes_authenticated_neuron_feature_tuple_from_loaded_manifest() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.1".to_string(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    let expected_manifest = manifest();
    worker
        .load_model(/*now_ms*/ 100, expected_manifest.clone())
        .expect("load");
    let observed = worker
        .run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request())
        .expect("neuron features");
    assert_eq!(observed.status, ExecutionStatus::Succeeded);
    assert_eq!(observed.manifest, expected_manifest);
    assert_eq!(observed.encoder_digest, "a".repeat(64));
    assert_eq!(observed.head_digest, "b".repeat(64));
    assert_eq!(observed.drive_q24, vec![1 << 24; 5]);
    assert_eq!(observed.prediction_q24, vec![0; 5]);
    assert_eq!(observed.transient_allocation_bytes, 2_048);
    assert!(observed.terminal_observed);
}

#[test]
fn neuron_feature_path_rejects_payload_drift_and_driver_identity_drift() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.1".to_string(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    let mut changed = neuron_feature_request();
    changed.feature_vector_q24[0] += 1;
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", changed),
        Err(Error::PayloadMismatch)
    );
    assert_eq!(worker.driver.neuron_calls, 0);
    let valid = worker
        .run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request())
        .expect("pre-dispatch rejection must leave the model available");
    assert_eq!(valid.status, ExecutionStatus::Succeeded);
    assert_eq!(worker.driver.neuron_calls, 1);

    for fail_terminal in [false, true] {
        let driver = Driver {
            fail_terminal,
            corrupt_neuron_head: true,
            ..Driver::default()
        };
        let mut worker = InferenceWorker::new(
            /*now_ms*/ 100,
            "worker.identity".into(),
            /*generation*/ 3,
            grant(),
            driver,
        )
        .expect("worker");
        worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
        assert_eq!(
            worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request()),
            Err(Error::FeatureOutputMismatch)
        );
        assert_eq!(
            worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request()),
            Err(Error::IndeterminateLifecycle)
        );
        assert_eq!(worker.driver.neuron_calls, 1);
    }
}

#[test]
fn neuron_feature_rejects_token_budget_without_backend_dispatch() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.tokens".to_string(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    let mut oversized = neuron_feature_request();
    oversized.authorization.maximum_tokens = 129;
    oversized.authorization.reservation_maximum_tokens = 129;
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", oversized),
        Err(Error::TokenLimit)
    );
    let mut over_reservation = neuron_feature_request();
    over_reservation.authorization.maximum_tokens = 65;
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", over_reservation),
        Err(Error::TokenLimit)
    );
}

#[test]
fn neuron_feature_never_exposes_failed_driver_logits() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.failure".to_string(),
        /*generation*/ 3,
        grant(),
        Driver {
            fail_terminal: true,
            failed_terminal_has_logits: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request()),
        Err(Error::FeatureOutputMismatch)
    );
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.neuron_calls, 1);
}

#[test]
fn multi_model_resident_memory_cannot_exceed_total_worker_grant() {
    let mut bounded = grant();
    bounded.maximum_memory_bytes = 1024;
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.memory".to_string(),
        /*generation*/ 3,
        bounded,
        Driver::default(),
    )
    .expect("worker");
    worker
        .load_model(/*now_ms*/ 100, manifest())
        .expect("first load");
    let mut second = manifest();
    second.model_id = "model.2".to_string();
    second.model_digest = "9".repeat(64);
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, second),
        Err(Error::ModelCapacity)
    );
    assert_eq!(worker.models.len(), 1);
    assert_eq!(worker.driver.received_memory_budgets, [1024]);
    assert_eq!(worker.driver.load_calls, 1);
    assert_eq!(worker.driver.unload_calls, 0);
    assert_eq!(worker.driver.loaded, 1);
}

#[test]
fn load_passes_aggregate_remaining_budget_and_cleans_up_overreport() {
    let mut bounded = grant();
    bounded.maximum_memory_bytes = 1536;
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.memory".to_string(),
        /*generation*/ 3,
        bounded,
        Driver::default(),
    )
    .expect("worker");
    worker
        .load_model(/*now_ms*/ 100, manifest())
        .expect("first load");
    let mut second = manifest();
    second.model_id = "model.2".to_string();
    second.model_digest = "9".repeat(64);
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, second),
        Err(Error::ModelCapacity)
    );
    assert_eq!(worker.driver.received_memory_budgets, [1536, 512]);
    assert_eq!(worker.driver.load_calls, 2);
    assert_eq!(worker.driver.unload_calls, 1);
    assert_eq!(worker.models.len(), 1);
    assert_eq!(worker.driver.loaded, 1);
}

#[test]
fn single_observations_keep_the_loaded_model_residency() {
    for (reported, expected) in [(512, 1024), (1536, 1536)] {
        let driver = Driver {
            run_observation: Some(DriverRunObservation {
                terminal_observed: true,
                succeeded: true,
                output_digest: Some("9".repeat(64)),
                consumed_tokens: 16,
                observed_memory_bytes: reported,
            }),
            reported_feature_memory_bytes: Some(reported),
            ..Driver::default()
        };
        let mut worker = InferenceWorker::new(
            /*now_ms*/ 100,
            "worker.memory".into(),
            /*generation*/ 3,
            grant(),
            driver,
        )
        .expect("worker");
        worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
        let text = worker
            .run(/*now_ms*/ 100, "model.1", request())
            .expect("run");
        let feature = worker
            .run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request())
            .expect("features");
        assert_eq!(
            [text.observed_memory_bytes, feature.observed_memory_bytes],
            [expected; 2]
        );
    }
}

#[test]
fn neuron_feature_worker_projects_exact_inference_control_receipt() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.3".to_string(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    let selected = manifest();
    worker
        .load_model(/*now_ms*/ 100, selected.clone())
        .expect("load");
    let receipt = worker
        .run_neuron_features_receipt(/*now_ms*/ 100, "model.1", neuron_feature_request())
        .expect("typed feature receipt");
    assert_eq!(
        receipt.runtime_tuple.weights_digest.to_string(),
        selected.weights_digest
    );
    assert_eq!(
        receipt.runtime_tuple.tokenizer_digest.to_string(),
        selected.tokenizer_digest
    );
    assert_eq!(receipt.drive_q24, vec![1 << 24; 5]);
    assert_eq!(
        receipt.status,
        codex_hepta_infer_core::NeuronFeatureTerminalStatusV1::Succeeded
    );
    assert!(!receipt.receipt_digest.is_zero());
    assert!(!receipt.authority.grants_any());
}

#[test]
fn bounded_512d_neuron_request_retains_exact_receipt_semantics_after_move() {
    let mut granted = grant();
    granted.maximum_memory_bytes = 8_192;
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.512".to_string(),
        /*generation*/ 3,
        granted,
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    let mut request = neuron_feature_request();
    request.feature_vector_q24 = vec![1 << 22; 512];
    let expected_payload_digest = canonical_neuron_feature_payload_digest(&request);
    request.authorization.payload_digest = expected_payload_digest.clone();
    request.authorization.lease_payload_digest = expected_payload_digest;

    let receipt = worker
        .run_neuron_features_receipt(/*now_ms*/ 100, "model.1", request)
        .expect("512D typed feature receipt");
    assert_eq!(
        receipt.status,
        codex_hepta_infer_core::NeuronFeatureTerminalStatusV1::Succeeded
    );
    assert_eq!(receipt.drive_q24, vec![1 << 24; 5]);
    assert!(!receipt.request_digest.is_zero());
    assert!(!receipt.receipt_digest.is_zero());
    assert!(!receipt.authority.grants_any());

    let mut tampered = neuron_feature_request();
    tampered.feature_vector_q24 = vec![1 << 22; 512];
    tampered.authorization.payload_digest = canonical_neuron_feature_payload_digest(&tampered);
    tampered.authorization.lease_payload_digest = tampered.authorization.payload_digest.clone();
    tampered.feature_vector_q24[511] += 1;
    assert_eq!(
        worker.run_neuron_features_receipt(/*now_ms*/ 100, "model.1", tampered),
        Err(Error::PayloadMismatch)
    );
}

fn dispatch_single_request(
    worker: &mut InferenceWorker<Driver>,
    neuron: bool,
) -> Result<ExecutionStatus, Error> {
    if neuron {
        worker
            .run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request())
            .map(|observed| observed.status)
    } else {
        worker
            .run(/*now_ms*/ 100, "model.1", request())
            .map(|observed| observed.status)
    }
}

#[test]
fn unknown_single_request_fences_later_physical_calls() {
    for neuron in [false, true] {
        for failure in [
            None,
            Some(Error::DriverFailure(
                "response lost after dispatch".to_string(),
            )),
            Some(Error::IndeterminateLifecycle),
        ] {
            let mut worker = InferenceWorker::new(
                /*now_ms*/ 100,
                "worker.unknown".to_string(),
                /*generation*/ 3,
                grant(),
                Driver {
                    indeterminate: failure.is_none(),
                    run_error: failure.clone(),
                    ..Driver::default()
                },
            )
            .expect("worker");
            worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
            let first = dispatch_single_request(&mut worker, neuron);
            match failure {
                None => assert_eq!(first, Ok(ExecutionStatus::Indeterminate)),
                Some(error) => assert_eq!(first, Err(error)),
            }

            // The in-memory request slots are bookkeeping, not evidence that
            // the backend has stopped using the loaded model.
            let retry = dispatch_single_request(&mut worker, neuron);
            let unload = worker.unload_model(/*now_ms*/ 100, "model.1");
            let mut another = manifest();
            another.model_id = "model.next".to_string();
            let load = worker.load_model(/*now_ms*/ 100, another);
            assert_eq!(worker.driver.run_calls, usize::from(!neuron));
            assert_eq!(worker.driver.neuron_calls, usize::from(neuron));
            assert_eq!(
                worker.driver.unload_calls, 0,
                "unknown execution allowed unload"
            );
            assert_eq!(
                worker.driver.load_calls, 1,
                "unknown execution allowed another load"
            );
            assert_eq!(retry, Err(Error::IndeterminateLifecycle));
            assert_eq!(unload, Err(Error::IndeterminateLifecycle));
            assert_eq!(load, Err(Error::IndeterminateLifecycle));
            assert!(worker.poisoned);
            assert!(worker.active_requests.is_empty());
            assert_eq!(worker.models["model.1"].active_requests, 0);
        }
    }
}

#[test]
fn reported_single_feature_memory_fences_after_exceeding_the_grant() {
    // 4096 grant - 1024 selected resident - 16 retained input.
    for (transient, permitted) in [(3056, true), (3057, false), (u64::MAX, false)] {
        let driver = Driver {
            feature_transient_bytes: Some(transient),
            ..Driver::default()
        };
        let mut worker = InferenceWorker::new(
            /*now_ms*/ 100,
            "worker.memory".into(),
            /*generation*/ 3,
            grant(),
            driver,
        )
        .expect("worker");
        worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
        let result =
            worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request());
        assert!(worker.active_requests.is_empty());
        assert_eq!(worker.models["model.1"].active_requests, 0);
        if permitted {
            assert_eq!(
                result.expect("exact grant").status,
                ExecutionStatus::Succeeded
            );
            assert!(!worker.poisoned);
        } else {
            assert_eq!(result, Err(Error::ModelCapacity));
            assert_eq!(
                worker.run_neuron_features(
                    /*now_ms*/ 100,
                    "model.1",
                    neuron_feature_request()
                ),
                Err(Error::IndeterminateLifecycle)
            );
            assert!(worker.poisoned);
        }
        assert_eq!(worker.driver.neuron_calls, 1);
    }
}

#[test]
fn single_feature_budget_accounts_for_other_loaded_models_before_and_after_dispatch() {
    // Two 1024-byte residents, 16 bytes of input and at least 80 bytes of output.
    for (budget, transient, calls) in [(2143, 80, 0), (2144, 80, 1), (2144, 81, 1)] {
        let mut granted = grant();
        granted.maximum_memory_bytes = budget;
        let driver = Driver {
            feature_transient_bytes: Some(transient),
            ..Driver::default()
        };
        let mut worker = InferenceWorker::new(
            /*now_ms*/ 100,
            "worker.memory".into(),
            /*generation*/ 3,
            granted,
            driver,
        )
        .expect("worker");
        worker
            .load_model(/*now_ms*/ 100, manifest())
            .expect("selected model");
        let mut second = manifest();
        second.model_id = "model.2".to_string();
        second.model_digest = "9".repeat(64);
        worker
            .load_model(/*now_ms*/ 100, second)
            .expect("other resident");

        let result =
            worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request());
        if budget == 2144 && transient == 80 {
            assert_eq!(
                result.expect("exact budget").status,
                ExecutionStatus::Succeeded
            );
        } else {
            assert_eq!(result, Err(Error::ModelCapacity));
        }
        assert_eq!(worker.driver.neuron_calls, calls);
        assert_eq!(worker.poisoned, transient == 81);
        assert!(worker.active_requests.is_empty());
        assert_eq!(worker.models["model.1"].active_requests, 0);
    }
}

#[test]
fn unknown_single_request_fence_preserves_known_safe_rejections_and_terminals() {
    for neuron in [false, true] {
        let mut worker = InferenceWorker::new(
            /*now_ms*/ 100,
            "worker.known".to_string(),
            /*generation*/ 3,
            grant(),
            Driver {
                run_error: Some(Error::ModelMismatch),
                ..Driver::default()
            },
        )
        .expect("worker");
        worker.load_model(/*now_ms*/ 100, manifest()).expect("load");

        // A concrete driver admission rejection does not imply an in-flight
        // effect. Preserve its error and leave the worker available.
        assert_eq!(
            dispatch_single_request(&mut worker, neuron),
            Err(Error::ModelMismatch)
        );
        assert!(!worker.poisoned);
        worker.driver.run_error = None;
        worker.driver.fail_terminal = true;
        assert_eq!(
            dispatch_single_request(&mut worker, neuron),
            Ok(ExecutionStatus::Failed)
        );
        assert!(!worker.poisoned);

        worker.driver.fail_terminal = false;
        assert_eq!(
            dispatch_single_request(&mut worker, neuron),
            Ok(ExecutionStatus::Succeeded)
        );
        worker
            .unload_model(/*now_ms*/ 100, "model.1")
            .expect("known terminal permits unload");
        assert_eq!(worker.driver.run_calls + worker.driver.neuron_calls, 3);
        assert_eq!(worker.driver.unload_calls, 1);
    }
}

#[test]
fn unknown_load_fences_but_known_capacity_rejection_allows_retry() {
    for (first_error, fenced) in [
        (Error::DriverFailure("load result unavailable".into()), true),
        (Error::IndeterminateLifecycle, true),
        (Error::ModelCapacity, false),
    ] {
        let driver = Driver {
            load_error: Some(first_error.clone()),
            ..Driver::default()
        };
        let mut worker = InferenceWorker::new(
            /*now_ms*/ 100,
            "worker.load".into(),
            /*generation*/ 3,
            grant(),
            driver,
        )
        .expect("worker");
        assert_eq!(
            worker.load_model(/*now_ms*/ 100, manifest()),
            Err(first_error)
        );
        assert!(worker.models.is_empty());
        assert!(worker.active_requests.is_empty());
        worker.driver.load_error = None;
        let retry = worker.load_model(/*now_ms*/ 100, manifest());
        if fenced {
            assert_eq!(retry, Err(Error::IndeterminateLifecycle));
            assert_eq!(worker.driver.load_calls, 1);
        } else {
            retry.expect("known admission rejection changed no backend state");
            assert_eq!(worker.driver.load_calls, 2);
        }
    }
}

#[test]
fn invalid_provider_observations_fence_without_reusing_the_backend() {
    let ordinary = DriverRunObservation {
        terminal_observed: true,
        succeeded: true,
        output_digest: Some("9".repeat(64)),
        consumed_tokens: 16,
        observed_memory_bytes: 1_024,
    };
    let cases = [
        (
            DriverRunObservation {
                consumed_tokens: 65,
                ..ordinary.clone()
            },
            Error::TokenLimit,
        ),
        (
            DriverRunObservation {
                observed_memory_bytes: 4_097,
                ..ordinary.clone()
            },
            Error::ModelCapacity,
        ),
        (
            DriverRunObservation {
                output_digest: None,
                ..ordinary.clone()
            },
            Error::MissingTerminalOutput,
        ),
        (
            DriverRunObservation {
                succeeded: false,
                output_digest: Some("invalid".into()),
                ..ordinary
            },
            Error::InvalidDigest("output"),
        ),
    ];
    for (observation, expected) in cases {
        let driver = Driver {
            run_observation: Some(observation),
            ..Driver::default()
        };
        let mut worker = InferenceWorker::new(
            /*now_ms*/ 100,
            "worker.observation".into(),
            /*generation*/ 3,
            grant(),
            driver,
        )
        .expect("worker");
        worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
        assert_eq!(
            worker.run(/*now_ms*/ 100, "model.1", request()),
            Err(expected)
        );
        assert!(worker.active_requests.is_empty());
        assert_eq!(worker.models["model.1"].active_requests, 0);
        assert_eq!(
            worker.run(/*now_ms*/ 100, "model.1", request()),
            Err(Error::IndeterminateLifecycle)
        );
        assert_eq!(
            worker.unload_model(/*now_ms*/ 100, "model.1"),
            Err(Error::IndeterminateLifecycle)
        );
        assert_eq!(worker.driver.run_calls, 1);
        assert_eq!(worker.driver.unload_calls, 0);
    }
}

#[test]
fn lower_driver_memory_claim_cannot_reduce_single_request_resident_receipts() {
    let driver = Driver {
        reported_run_memory_bytes: Some(0),
        reported_feature_memory_bytes: Some(0),
        ..Driver::default()
    };
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.resident-floor".into(),
        /*generation*/ 3,
        grant(),
        driver,
    )
    .expect("worker");
    let load = worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    assert_eq!(load.observed_memory_bytes, 1_024);

    let generic = worker
        .run(/*now_ms*/ 100, "model.1", request())
        .expect("generic run");
    assert_eq!(generic.observed_memory_bytes, 1_024);

    let feature = worker
        .run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request())
        .expect("feature run");
    assert_eq!(feature.observed_memory_bytes, 1_024);
    assert_eq!(worker.driver.run_calls, 1);
    assert_eq!(worker.driver.neuron_calls, 1);
    assert!(!worker.poisoned);
}

#[test]
fn duplicate_physical_handle_quarantines_generation_without_unloading_original() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.alias-handle".into(),
        /*generation*/ 3,
        grant(),
        Driver {
            reuse_loaded_handle: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    worker
        .load_model(/*now_ms*/ 100, manifest())
        .expect("first load");
    let mut second = manifest();
    second.model_id = "model.2".to_string();
    second.model_digest = "a".repeat(/*n*/ 64);
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, second),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert_eq!(worker.models.len(), 1);
    assert!(worker.models.contains_key("model.1"));
    // The driver might own two allocations, or one aliased allocation.
    // Unloading either opaque ID could silently invalidate the original.
    assert_eq!(worker.driver.loaded, 2);
    assert_eq!(
        worker.unload_model(/*now_ms*/ 100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.loaded, 2);
    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.1", request()),
        Err(Error::IndeterminateLifecycle)
    );
}

#[test]
fn generic_run_enforces_generation_wide_resident_peak_after_driver_dispatch() {
    let mut bounded = grant();
    bounded.maximum_memory_bytes = 2_500;
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.generic-total-peak".to_string(),
        /*generation*/ 3,
        bounded,
        Driver {
            reported_run_memory_bytes: Some(1_800),
            ..Driver::default()
        },
    )
    .expect("worker");
    worker
        .load_model(/*now_ms*/ 100, manifest())
        .expect("first model");
    let mut other = manifest();
    other.model_id = "model.2".to_string();
    other.model_digest = "a".repeat(/*n*/ 64);
    worker
        .load_model(/*now_ms*/ 100, other)
        .expect("second model");

    // 1,800 selected-model bytes + 1,024 other resident > 2,500.
    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.1", request()),
        Err(Error::ModelCapacity)
    );
    assert!(worker.poisoned);
    assert!(worker.active_requests.is_empty());
    assert_eq!(worker.driver.run_calls, 1);
    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.1", request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.run_calls, 1);
}

#[test]
fn duplicate_model_digest_cannot_create_alias_to_another_live_handle() {
    let mut worker =
        InferenceWorker::new(100, "worker.1".to_string(), 3, grant(), Driver::default())
            .expect("worker");
    worker.load_model(100, manifest()).expect("load");
    let mut alias = manifest();
    alias.model_id = "another-model-id".to_string();
    assert_eq!(
        worker.load_model(100, alias),
        Err(Error::ModelAlreadyLoaded)
    );
    assert!(worker.model_matches_digest(
        "model.1",
        Digest32::from_str(&manifest().model_digest).unwrap()
    ));
    assert!(!worker.model_matches_digest(
        "another-model-id",
        Digest32::from_str(&manifest().model_digest).unwrap()
    ));
}

#[test]
fn unloaded_model_digest_can_be_reloaded_but_failed_unload_remains_fenced() {
    let digest = Digest32::from_str(&manifest().model_digest).expect("digest");
    let mut worker =
        InferenceWorker::new(100, "worker.1".to_string(), 3, grant(), Driver::default())
            .expect("worker");
    worker.load_model(100, manifest()).expect("load");
    worker.unload_model(100, "model.1").expect("unload");
    assert!(!worker.model_matches_digest("model.1", digest));
    let mut replacement = manifest();
    replacement.model_id = "model.2".to_owned();
    worker
        .load_model(100, replacement)
        .expect("new live handle");
    assert!(worker.model_matches_digest("model.2", digest));

    let driver = Driver {
        fail_unload: true,
        ..Driver::default()
    };
    let mut failed =
        InferenceWorker::new(100, "worker.2".to_string(), 3, grant(), driver).expect("worker");
    failed.load_model(100, manifest()).expect("load");
    assert!(matches!(
        failed.unload_model(100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    ));
    assert!(!failed.model_matches_digest("model.1", digest));
    assert_eq!(
        failed.run(100, "model.1", request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(
        failed.unload_model(100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    );
    let mut alias = manifest();
    alias.model_id = "alias".to_owned();
    assert_eq!(
        failed.load_model(100, alias),
        Err(Error::IndeterminateLifecycle)
    );
}

#[test]
fn oversized_load_with_failed_unload_never_frees_unknown_physical_handle() {
    let driver = Driver {
        load_memory_bytes: Some(8_192),
        fail_unload: true,
        ..Driver::default()
    };
    let mut worker =
        InferenceWorker::new(100, "worker.4".to_string(), 3, grant(), driver).expect("worker");
    assert!(matches!(
        worker.load_model(100, manifest()),
        Err(Error::IndeterminateLifecycle)
    ));
    let mut alias = manifest();
    alias.model_id = "another".to_owned();
    assert_eq!(
        worker.load_model(100, alias),
        Err(Error::IndeterminateLifecycle)
    );

    // A *confirmed* backend cleanup, unlike an unknown ACK, frees the slot.
    let driver = Driver {
        load_memory_bytes: Some(8_192),
        ..Driver::default()
    };
    let mut cleaned =
        InferenceWorker::new(100, "worker.5".to_string(), 3, grant(), driver).expect("worker");
    assert_eq!(
        cleaned.load_model(100, manifest()),
        Err(Error::ModelCapacity)
    );
    cleaned.driver.load_memory_bytes = Some(1_024);
    let mut alias = manifest();
    alias.model_id = "reloaded".to_owned();
    cleaned
        .load_model(100, alias)
        .expect("confirmed cleanup permits retry");
}

#[test]
fn streaming_neuron_feature_digest_preserves_exact_v1_wire_for_multiple_widths() {
    for width in [1_usize, 2, 7, 64, 256, 512] {
        let mut request = neuron_feature_request();
        request.feature_vector_q24 = (0..width)
            .map(|index| {
                let value = i64::try_from(index % 9).expect("bounded feature index") << 20;
                if index % 2 == 0 { value } else { -value }
            })
            .collect();
        request.expected_output_width = 5;

        // Deliberately reconstruct the old contiguous v1 byte stream
        // independently: the new streaming path must be byte-for-byte
        // compatible with already-issued signed payload digests.
        let mut legacy = b"hepta.infer-worker.neuron-feature-request.v1".to_vec();
        legacy.extend_from_slice(request.authorization.model_digest.as_bytes());
        legacy.extend_from_slice(request.encoder_digest.as_bytes());
        legacy.extend_from_slice(request.head_digest.as_bytes());
        legacy.extend_from_slice(request.weights_digest.as_bytes());
        legacy.extend_from_slice(request.input_digest.as_bytes());
        legacy.extend_from_slice(&(width as u64).to_be_bytes());
        for value in &request.feature_vector_q24 {
            legacy.extend_from_slice(&value.to_be_bytes());
        }
        legacy.extend_from_slice(&(request.expected_output_width as u64).to_be_bytes());
        assert_eq!(
            canonical_neuron_feature_payload_digest(&request),
            Digest32::of_bytes(&legacy).to_string(),
            "digest compatibility for feature width {width}",
        );
        let mut detached = request.clone();
        detached.feature_vector_q24.clear();
        assert_eq!(
            canonical_neuron_feature_payload_digest_with_slice(
                &detached,
                &request.feature_vector_q24,
            ),
            Digest32::of_bytes(&legacy).to_string(),
            "immutable borrowed features preserve the signed v1 payload",
        );

        request.feature_vector_q24[0] += 1;
        assert_ne!(
            canonical_neuron_feature_payload_digest(&request),
            Digest32::of_bytes(&legacy).to_string(),
            "one changed Q24 sample must alter the signed payload digest",
        );
    }
}

#[test]
fn typed_receipt_borrows_original_q24_allocation_for_driver_execution() {
    let observed_ptr = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let driver = Driver {
        feature_vector_ptr: Some(std::sync::Arc::clone(&observed_ptr)),
        ..Driver::default()
    };
    let mut worker =
        InferenceWorker::new(100, "worker.4".to_string(), 3, grant(), driver).expect("worker");
    worker.load_model(100, manifest()).expect("load");
    let request = neuron_feature_request();
    let original_allocation = request.feature_vector_q24.as_ptr() as usize;
    let receipt = worker
        .run_neuron_features_receipt(100, "model.1", request)
        .expect("typed feature receipt");
    assert_eq!(
        observed_ptr.load(std::sync::atomic::Ordering::SeqCst),
        original_allocation
    );
    assert_eq!(
        receipt.status,
        codex_hepta_infer_core::NeuronFeatureTerminalStatusV1::Succeeded
    );
}
