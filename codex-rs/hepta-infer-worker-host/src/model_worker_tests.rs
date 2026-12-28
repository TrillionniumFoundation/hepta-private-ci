use super::*;
use pretty_assertions::assert_eq;

#[derive(Debug, Default)]
struct Driver {
    fail_terminal: bool,
    failed_terminal_has_logits: bool,
    indeterminate: bool,
    corrupt_neuron_head: bool,
    feature_transient_bytes: Option<u64>,
    feature_resident_bytes: Option<u64>,
    load_error: Option<Error>,
    run_observation: Option<DriverRunObservation>,
    reported_run_memory_bytes: Option<u64>,
    invalid_handle: bool,
    fail_unload: bool,
    loaded: usize,
    run_error: Option<Error>,
    load_calls: usize,
    received_memory_budgets: Vec<u64>,
    run_calls: usize,
    neuron_calls: usize,
    unload_calls: usize,
    unload_handles: Vec<DriverModelHandle>,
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
            } else {
                format!("handle.{}", manifest.model_id)
            },
            observed_memory_bytes: 1_024,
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

    fn unload(&mut self, handle: DriverModelHandle) -> Result<(), Error> {
        self.unload_calls += 1;
        self.unload_handles.push(handle);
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
                observed_memory_bytes: 1_024,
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
            observed_memory_bytes: self.feature_resident_bytes.unwrap_or(1_024),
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
        100,
        "worker.invalid-handle".into(),
        3,
        grant(),
        Driver {
            invalid_handle: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    assert_eq!(
        worker.load_model(100, manifest()),
        Err(Error::InvalidIdentity("model handle"))
    );
    assert_eq!(worker.driver.loaded, 0);
    assert!(worker.models.is_empty());
    assert!(!worker.poisoned);
}

#[test]
fn failed_unload_poison_worker_until_owner_reconciliation() {
    let mut worker = InferenceWorker::new(
        100,
        "worker.unload-failure".into(),
        3,
        grant(),
        Driver {
            fail_unload: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    worker.load_model(100, manifest()).expect("load");
    assert_eq!(
        worker.unload_model(100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert_eq!(
        worker.load_model(100, manifest()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(
        worker.run_neuron_features(100, "model.1", neuron_feature_request()),
        Err(Error::IndeterminateLifecycle)
    );
}

#[test]
fn failed_post_load_cleanup_poison_worker_instead_of_leaking_authority() {
    let mut worker = InferenceWorker::new(
        100,
        "worker.cleanup-failure".into(),
        3,
        grant(),
        Driver {
            invalid_handle: true,
            fail_unload: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    assert_eq!(
        worker.load_model(100, manifest()),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert_eq!(
        worker.load_model(100, manifest()),
        Err(Error::IndeterminateLifecycle)
    );
}

#[test]
fn loads_runs_and_unloads_exact_model_tuple() {
    let mut worker =
        InferenceWorker::new(100, "worker.1".to_string(), 3, grant(), Driver::default())
            .expect("worker");
    let loaded = worker.load_model(100, manifest()).expect("load");
    assert!(loaded.terminal_observed);
    let observed = worker.run(100, "model.1", request()).expect("run");
    assert_eq!(observed.status, ExecutionStatus::Succeeded);
    assert!(observed.terminal_observed);
    assert!(
        worker
            .unload_model(100, "model.1")
            .expect("unload")
            .terminal_observed
    );
}

#[test]
fn rejects_changed_tokenizer_model_or_payload_tuple() {
    let mut worker =
        InferenceWorker::new(100, "worker.1".to_string(), 3, grant(), Driver::default())
            .expect("worker");
    worker.load_model(100, manifest()).expect("load");
    let mut changed = request();
    changed.lease_payload_digest = "4".repeat(64);
    assert_eq!(
        worker.run(100, "model.1", changed),
        Err(Error::PayloadMismatch)
    );
    let mut changed = request();
    changed.reservation_model_digest = "5".repeat(64);
    assert_eq!(
        worker.run(100, "model.1", changed),
        Err(Error::ModelMismatch)
    );
}

#[test]
fn lost_driver_terminality_is_indeterminate() {
    let driver = Driver {
        indeterminate: true,
        ..Driver::default()
    };
    let mut worker =
        InferenceWorker::new(100, "worker.1".to_string(), 3, grant(), driver).expect("worker");
    worker.load_model(100, manifest()).expect("load");
    let observed = worker.run(100, "model.1", request()).expect("run");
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
    let mut worker =
        InferenceWorker::new(100, "worker.1".to_string(), 3, grant(), Driver::default())
            .expect("worker");
    let expected_manifest = manifest();
    worker
        .load_model(100, expected_manifest.clone())
        .expect("load");
    let observed = worker
        .run_neuron_features(100, "model.1", neuron_feature_request())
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
    let mut worker =
        InferenceWorker::new(100, "worker.1".to_string(), 3, grant(), Driver::default())
            .expect("worker");
    worker.load_model(100, manifest()).expect("load");
    let mut changed = neuron_feature_request();
    changed.feature_vector_q24[0] += 1;
    assert_eq!(
        worker.run_neuron_features(100, "model.1", changed),
        Err(Error::PayloadMismatch)
    );
    assert_eq!(worker.driver.neuron_calls, 0);
    let valid = worker
        .run_neuron_features(100, "model.1", neuron_feature_request())
        .expect("pre-dispatch rejection must leave the model available");
    assert_eq!(valid.status, ExecutionStatus::Succeeded);
    assert_eq!(worker.driver.neuron_calls, 1);

    for fail_terminal in [false, true] {
        let driver = Driver {
            fail_terminal,
            corrupt_neuron_head: true,
            ..Driver::default()
        };
        let mut worker = InferenceWorker::new(100, "worker.identity".into(), 3, grant(), driver)
            .expect("worker");
        worker.load_model(100, manifest()).expect("load");
        assert_eq!(
            worker.run_neuron_features(100, "model.1", neuron_feature_request()),
            Err(Error::FeatureOutputMismatch)
        );
        assert_eq!(
            worker.run_neuron_features(100, "model.1", neuron_feature_request()),
            Err(Error::IndeterminateLifecycle)
        );
        assert_eq!(worker.driver.neuron_calls, 1);
    }
}

#[test]
fn neuron_feature_rejects_token_budget_without_backend_dispatch() {
    let mut worker = InferenceWorker::new(
        100,
        "worker.tokens".to_string(),
        3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(100, manifest()).expect("load");
    let mut oversized = neuron_feature_request();
    oversized.authorization.maximum_tokens = 129;
    oversized.authorization.reservation_maximum_tokens = 129;
    assert_eq!(
        worker.run_neuron_features(100, "model.1", oversized),
        Err(Error::TokenLimit)
    );
    let mut over_reservation = neuron_feature_request();
    over_reservation.authorization.maximum_tokens = 65;
    assert_eq!(
        worker.run_neuron_features(100, "model.1", over_reservation),
        Err(Error::TokenLimit)
    );
}

#[test]
fn neuron_feature_never_exposes_failed_driver_logits() {
    let mut worker = InferenceWorker::new(
        100,
        "worker.failure".to_string(),
        3,
        grant(),
        Driver {
            fail_terminal: true,
            failed_terminal_has_logits: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    worker.load_model(100, manifest()).expect("load");
    assert_eq!(
        worker.run_neuron_features(100, "model.1", neuron_feature_request()),
        Err(Error::FeatureOutputMismatch)
    );
    assert_eq!(
        worker.run_neuron_features(100, "model.1", neuron_feature_request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.neuron_calls, 1);
}

#[test]
fn multi_model_resident_memory_cannot_exceed_total_worker_grant() {
    let mut bounded = grant();
    bounded.maximum_memory_bytes = 1024;
    let mut worker = InferenceWorker::new(
        100,
        "worker.memory".to_string(),
        3,
        bounded,
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(100, manifest()).expect("first load");
    let mut second = manifest();
    second.model_id = "model.2".to_string();
    second.model_digest = "9".repeat(64);
    assert_eq!(worker.load_model(100, second), Err(Error::ModelCapacity));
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
        100,
        "worker.memory".to_string(),
        3,
        bounded,
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(100, manifest()).expect("first load");
    let mut second = manifest();
    second.model_id = "model.2".to_string();
    second.model_digest = "9".repeat(64);
    assert_eq!(worker.load_model(100, second), Err(Error::ModelCapacity));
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
            feature_resident_bytes: Some(reported),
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
    let mut worker =
        InferenceWorker::new(100, "worker.3".to_string(), 3, grant(), Driver::default())
            .expect("worker");
    let selected = manifest();
    worker.load_model(100, selected.clone()).expect("load");
    let receipt = worker
        .run_neuron_features_receipt(100, "model.1", neuron_feature_request())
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
    let mut worker =
        InferenceWorker::new(100, "worker.512".to_string(), 3, granted, Driver::default())
            .expect("worker");
    worker.load_model(100, manifest()).expect("load");
    let mut request = neuron_feature_request();
    request.feature_vector_q24 = vec![1 << 22; 512];
    let expected_payload_digest = canonical_neuron_feature_payload_digest(&request);
    request.authorization.payload_digest = expected_payload_digest.clone();
    request.authorization.lease_payload_digest = expected_payload_digest;

    let receipt = worker
        .run_neuron_features_receipt(100, "model.1", request)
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
        worker.run_neuron_features_receipt(100, "model.1", tampered),
        Err(Error::PayloadMismatch)
    );
}

fn dispatch_single_request(
    worker: &mut InferenceWorker<Driver>,
    neuron: bool,
) -> Result<ExecutionStatus, Error> {
    if neuron {
        worker
            .run_neuron_features(100, "model.1", neuron_feature_request())
            .map(|observed| observed.status)
    } else {
        worker
            .run(100, "model.1", request())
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
                100,
                "worker.unknown".to_string(),
                3,
                grant(),
                Driver {
                    indeterminate: failure.is_none(),
                    run_error: failure.clone(),
                    ..Driver::default()
                },
            )
            .expect("worker");
            worker.load_model(100, manifest()).expect("load");
            let first = dispatch_single_request(&mut worker, neuron);
            match failure {
                None => assert_eq!(first, Ok(ExecutionStatus::Indeterminate)),
                Some(error) => assert_eq!(first, Err(error)),
            }

            // The in-memory request slots are bookkeeping, not evidence that
            // the backend has stopped using the loaded model.
            let retry = dispatch_single_request(&mut worker, neuron);
            let unload = worker.unload_model(100, "model.1");
            let mut another = manifest();
            another.model_id = "model.next".to_string();
            let load = worker.load_model(100, another);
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
        let mut worker =
            InferenceWorker::new(100, "worker.memory".into(), 3, grant(), driver).expect("worker");
        worker.load_model(100, manifest()).expect("load");
        let result = worker.run_neuron_features(100, "model.1", neuron_feature_request());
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
                worker.run_neuron_features(100, "model.1", neuron_feature_request()),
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
        let mut worker =
            InferenceWorker::new(100, "worker.memory".into(), 3, granted, driver).expect("worker");
        worker.load_model(100, manifest()).expect("selected model");
        let mut second = manifest();
        second.model_id = "model.2".to_string();
        second.model_digest = "9".repeat(64);
        worker.load_model(100, second).expect("other resident");

        let result = worker.run_neuron_features(100, "model.1", neuron_feature_request());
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
            100,
            "worker.known".to_string(),
            3,
            grant(),
            Driver {
                run_error: Some(Error::ModelMismatch),
                ..Driver::default()
            },
        )
        .expect("worker");
        worker.load_model(100, manifest()).expect("load");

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
            .unload_model(100, "model.1")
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
        let mut worker =
            InferenceWorker::new(100, "worker.load".into(), 3, grant(), driver).expect("worker");
        assert_eq!(worker.load_model(100, manifest()), Err(first_error));
        assert!(worker.models.is_empty());
        assert!(worker.active_requests.is_empty());
        worker.driver.load_error = None;
        let retry = worker.load_model(100, manifest());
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
        let mut worker = InferenceWorker::new(100, "worker.observation".into(), 3, grant(), driver)
            .expect("worker");
        worker.load_model(100, manifest()).expect("load");
        assert_eq!(worker.run(100, "model.1", request()), Err(expected));
        assert!(worker.active_requests.is_empty());
        assert_eq!(worker.models["model.1"].active_requests, 0);
        assert_eq!(
            worker.run(100, "model.1", request()),
            Err(Error::IndeterminateLifecycle)
        );
        assert_eq!(
            worker.unload_model(100, "model.1"),
            Err(Error::IndeterminateLifecycle)
        );
        assert_eq!(worker.driver.run_calls, 1);
        assert_eq!(worker.driver.unload_calls, 0);
    }
}

#[test]
fn uncertain_unload_fences_both_run_routes_and_all_later_driver_calls() -> Result<(), Error> {
    use pretty_assertions::assert_eq;

    let mut resource = grant();
    resource.maximum_models = 1;
    let driver = Driver {
        fail_unload: true,
        ..Driver::default()
    };
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.cleanup".to_owned(),
        /*generation*/ 3,
        resource,
        driver,
    )?;
    let loaded = worker.load_model(/*now_ms*/ 100, manifest())?;
    let original_handle = worker.models["model.1"].handle.clone();

    assert_eq!(
        worker.unload_model(/*now_ms*/ 100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert_eq!(worker.driver.loaded, 1);
    assert_eq!(worker.driver.unload_handles, vec![original_handle.clone()]);
    assert_eq!(original_handle.opaque_id, loaded.handle_id);

    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.1", request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::IndeterminateLifecycle)
    );
    let mut other = manifest();
    other.model_id = "model.2".to_owned();
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, other),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(
        worker.unload_model(/*now_ms*/ 10_000, "model.1"),
        Err(Error::IndeterminateLifecycle)
    );

    // Changing the fixture's future response does not reconcile the owner.
    // The fenced worker still refuses another physical call before dispatch.
    worker.driver.fail_unload = false;
    assert_eq!(
        worker.unload_model(/*now_ms*/ 100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.load_calls, 1);
    assert_eq!(worker.driver.run_calls, 0);
    assert_eq!(worker.driver.neuron_calls, 0);
    assert_eq!(worker.driver.unload_calls, 1);
    assert_eq!(worker.driver.unload_handles, vec![original_handle]);
    assert_eq!(worker.driver.loaded, 1);
    Ok(())
}

#[test]
fn run_preflight_is_read_only_and_execution_revalidates_authority() -> Result<(), Error> {
    use pretty_assertions::assert_eq;

    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.preflight".into(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )?;
    worker.load_model(/*now_ms*/ 100, manifest())?;
    for _ in 0..2 {
        worker.validate_run_request(/*now_ms*/ 100, "model.1", &request())?;
    }
    assert!(worker.active_requests.is_empty());
    assert_eq!(worker.models["model.1"].active_requests, 0);
    assert_eq!(worker.driver.run_calls, 0);

    // A successful preflight is not a retained permission to execute later.
    worker.grant.revoked = true;
    let mut cancelled = request();
    cancelled.cancelled = true;
    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.1", cancelled.clone()),
        Err(Error::GrantRevoked)
    );
    assert_eq!(worker.driver.run_calls, 0);
    assert!(worker.active_requests.is_empty());

    worker.grant.revoked = false;
    worker.validate_run_request(/*now_ms*/ 100, "model.1", &cancelled)?;
    let stopped = worker.run(/*now_ms*/ 100, "model.1", cancelled)?;
    assert_eq!(stopped.status, ExecutionStatus::Cancelled);
    assert_eq!(stopped.consumed_tokens, 0);
    assert!(stopped.terminal_observed);
    assert_eq!(worker.driver.run_calls, 0);

    let completed = worker.run(/*now_ms*/ 100, "model.1", request())?;
    assert_eq!(completed.status, ExecutionStatus::Succeeded);
    assert_eq!(worker.driver.run_calls, 1);
    assert!(worker.active_requests.is_empty());
    assert_eq!(worker.models["model.1"].active_requests, 0);
    Ok(())
}

#[test]
fn run_preflight_preserves_existing_rejection_precedence() -> Result<(), Error> {
    use pretty_assertions::assert_eq;

    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.preflight-order".into(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )?;
    worker.load_model(/*now_ms*/ 100, manifest())?;
    let mut invalid = request();
    invalid.model_digest = "a".repeat(64);
    invalid.maximum_tokens = 65;
    invalid.lease_payload_digest = "b".repeat(64);
    worker.poisoned = true;
    worker.grant.revoked = true;
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 100, "invalid model", &invalid),
        Err(Error::IndeterminateLifecycle)
    );
    worker.poisoned = false;
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 100, "invalid model", &invalid),
        Err(Error::GrantRevoked)
    );
    worker.grant.revoked = false;
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 100, "invalid model", &invalid),
        Err(Error::InvalidIdentity("model"))
    );
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 9_000, "model.1", &invalid),
        Err(Error::DeadlineExpired)
    );
    worker
        .active_requests
        .insert(invalid.request_id.clone(), "model.1".into());
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 100, "missing-model", &invalid),
        Err(Error::RequestCapacity)
    );
    assert_eq!(worker.active_requests.len(), 1);
    worker.active_requests.clear();
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 100, "missing-model", &invalid),
        Err(Error::ModelNotLoaded)
    );
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 100, "model.1", &invalid),
        Err(Error::ModelMismatch)
    );
    invalid.model_digest = manifest().model_digest;
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 100, "model.1", &invalid),
        Err(Error::TokenLimit)
    );
    invalid.maximum_tokens = 64;
    assert_eq!(
        worker.validate_run_request(/*now_ms*/ 100, "model.1", &invalid),
        Err(Error::PayloadMismatch)
    );
    invalid.lease_payload_digest = invalid.payload_digest.clone();
    worker.validate_run_request(/*now_ms*/ 100, "model.1", &invalid)?;
    assert!(worker.active_requests.is_empty());
    assert_eq!(worker.models["model.1"].active_requests, 0);
    assert_eq!(worker.driver.run_calls, 0);
    assert_eq!(worker.driver.unload_calls, 0);
    assert_eq!(worker.driver.loaded, 1);
    Ok(())
}

#[test]
fn lower_driver_memory_claim_cannot_reduce_single_request_resident_receipts() {
    let driver = Driver {
        reported_run_memory_bytes: Some(0),
        feature_resident_bytes: Some(0),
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
