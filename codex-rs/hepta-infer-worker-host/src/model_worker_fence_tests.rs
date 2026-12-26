use super::*;
use std::sync::Arc;

use codex_hepta_infer_core::shared_feature_v2::ImmutableFeatureSnapshotV2;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureCacheV2;
use pretty_assertions::assert_eq;

#[derive(Debug, Default)]
struct Driver {
    fail_terminal: bool,
    indeterminate: bool,
    corrupt_neuron_head: bool,
    invalid_handle: bool,
    reuse_loaded_handle: bool,
    fail_unload: bool,
    fail_load_after_allocation: bool,
    fail_run_after_execution: bool,
    fail_feature_after_execution: bool,
    fail_shared_after_execution: bool,
    reported_run_memory_bytes: Option<u64>,
    reported_feature_memory_bytes: Option<u64>,
    loaded: usize,
    run_calls: usize,
    feature_calls: usize,
    batch_calls: usize,
}

impl ModelDriver for Driver {
    fn load(&mut self, manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        self.loaded += 1;
        if self.fail_load_after_allocation {
            return Err(Error::DriverFailure("load may have allocated".to_string()));
        }
        Ok(DriverModelHandle {
            opaque_id: if self.invalid_handle {
                "invalid handle".to_string()
            } else if self.reuse_loaded_handle {
                "handle.shared-alias".to_string()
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
        if self.fail_run_after_execution {
            return Err(Error::DriverFailure("run may have executed".to_string()));
        }
        if self.indeterminate {
            return Ok(DriverRunObservation {
                terminal_observed: false,
                succeeded: false,
                output_digest: None,
                consumed_tokens: 4,
                observed_memory_bytes: self
                    .reported_run_memory_bytes
                    .unwrap_or(/*default*/ 1_024),
            });
        }
        Ok(DriverRunObservation {
            terminal_observed: true,
            succeeded: !self.fail_terminal,
            output_digest: Some("9".repeat(/*n*/ 64)),
            consumed_tokens: 16,
            observed_memory_bytes: self.reported_run_memory_bytes.unwrap_or(/*default*/ 1_024),
        })
    }

    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), Error> {
        if self.fail_unload {
            return Err(Error::DriverFailure("unload indeterminate".to_string()));
        }
        self.loaded = self.loaded.saturating_sub(/*rhs*/ 1);
        Ok(())
    }
}

impl NeuronFeatureDriver for Driver {
    fn run_neuron_features(
        &mut self,
        _handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error> {
        self.feature_calls += 1;
        if self.fail_feature_after_execution {
            return Err(Error::DriverFailure(
                "feature may have executed".to_string(),
            ));
        }
        if self.indeterminate {
            return Ok(DriverNeuronFeatureObservation {
                terminal_observed: false,
                succeeded: false,
                encoder_digest: request.encoder_digest.clone(),
                head_digest: if self.corrupt_neuron_head {
                    "f".repeat(/*n*/ 64)
                } else {
                    request.head_digest.clone()
                },
                drive_q24: Vec::new(),
                prediction_q24: Vec::new(),
                observed_memory_bytes: self
                    .reported_feature_memory_bytes
                    .unwrap_or(/*default*/ 1_024),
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
                "f".repeat(/*n*/ 64)
            } else {
                request.head_digest.clone()
            },
            drive_q24: vec![1 << 24; request.expected_output_width],
            prediction_q24: vec![0; request.expected_output_width],
            observed_memory_bytes: self
                .reported_feature_memory_bytes
                .unwrap_or(/*default*/ 1_024),
            transient_allocation_bytes: 2_048,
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
        semantic_digest: "1".repeat(/*n*/ 64),
    }
}

fn manifest() -> ModelManifest {
    ModelManifest {
        model_id: "model.1".to_string(),
        model_digest: "2".repeat(/*n*/ 64),
        weights_digest: "3".repeat(/*n*/ 64),
        tokenizer_digest: "4".repeat(/*n*/ 64),
        preprocessor_digest: "5".repeat(/*n*/ 64),
        quantization_digest: "6".repeat(/*n*/ 64),
        runtime_digest: "7".repeat(/*n*/ 64),
        device_digest: "8".repeat(/*n*/ 64),
        maximum_tokens: 128,
    }
}

fn request() -> WorkerRequest {
    WorkerRequest {
        request_id: "request.1".to_string(),
        reservation_id: "reservation.1".to_string(),
        model_digest: "2".repeat(/*n*/ 64),
        payload_digest: "3".repeat(/*n*/ 64),
        maximum_tokens: 64,
        deadline_ms: 9_000,
        lease_payload_digest: "3".repeat(/*n*/ 64),
        reservation_model_digest: "2".repeat(/*n*/ 64),
        reservation_maximum_tokens: 64,
        cancelled: false,
    }
}

fn neuron_feature_request() -> NeuronFeatureRequest {
    let mut value = NeuronFeatureRequest {
        authorization: request(),
        encoder_digest: "a".repeat(/*n*/ 64),
        head_digest: "b".repeat(/*n*/ 64),
        weights_digest: manifest().weights_digest,
        input_digest: "c".repeat(/*n*/ 64),
        feature_vector_q24: vec![1 << 22, -(1 << 21)],
        expected_output_width: 5,
    };
    let payload = canonical_neuron_feature_payload_digest(&value);
    value.authorization.payload_digest = payload.clone();
    value.authorization.lease_payload_digest = payload;
    value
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
fn indeterminate_feature_with_wrong_head_poison_generation_without_publishing() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.indeterminate-head".to_string(),
        /*generation*/ 3,
        grant(),
        Driver {
            indeterminate: true,
            corrupt_neuron_head: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request()),
        Err(Error::FeatureOutputMismatch)
    );
    assert!(worker.poisoned);
    assert_eq!(worker.driver.feature_calls, 1);
    assert_eq!(
        worker.run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.feature_calls, 1);
}

#[test]
fn ambiguous_driver_load_quarantines_all_handles_until_fresh_generation() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.ambiguous-load".to_string(),
        /*generation*/ 3,
        grant(),
        Driver {
            fail_load_after_allocation: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::DriverFailure("load may have allocated".to_string()))
    );
    assert!(worker.poisoned);
    assert_eq!(worker.driver.loaded, 1, "driver might still own memory");
    assert!(worker.models.is_empty());
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.loaded, 1, "must not retry unknown load");
}

impl NeuronFeatureBatchDriver for Driver {
    fn run_neuron_features_batch(
        &mut self,
        _handle: &DriverModelHandle,
        requests: &[NeuronFeatureRequest],
    ) -> Result<Vec<NeuronFeatureBatchItemObservationV2>, Error> {
        self.batch_calls += 1;
        let mut rows: Vec<_> = requests
            .iter()
            .map(|request| NeuronFeatureBatchItemObservationV2 {
                request_id: request.authorization.request_id.clone(),
                payload_digest: request.authorization.payload_digest.clone(),
                feature: DriverNeuronFeatureObservation {
                    terminal_observed: true,
                    succeeded: true,
                    encoder_digest: request.encoder_digest.clone(),
                    head_digest: request.head_digest.clone(),
                    drive_q24: vec![0; request.expected_output_width],
                    prediction_q24: vec![0; request.expected_output_width],
                    observed_memory_bytes: 1_024,
                    transient_allocation_bytes: 128,
                    queue_age_micros: 0,
                    latency_micros: 0,
                },
            })
            .collect();
        if let Some(last) = rows.last_mut() {
            last.feature.terminal_observed = false;
            last.feature.drive_q24.clear();
            last.feature.prediction_q24.clear();
        }
        Ok(rows)
    }
}

#[test]
fn nonterminal_row_never_publishes_earlier_success_or_allows_retry() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.nonterminal".into(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    let first = neuron_feature_request();
    let mut second = first.clone();
    second.authorization.request_id = "request.2".into();
    second.authorization.reservation_id = "reservation.2".into();
    let digest = canonical_neuron_feature_payload_digest(&second);
    second.authorization.payload_digest = digest.clone();
    second.authorization.lease_payload_digest = digest;
    let requests = vec![first, second];
    assert_eq!(
        worker.run_neuron_features_batch(/*now_ms*/ 100, "model.1", requests.clone()),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert!(worker.active_requests.is_empty());
    assert_eq!(worker.models["model.1"].active_requests, 0);
    assert_eq!(worker.driver.batch_calls, 1);
    assert_eq!(
        worker.run_neuron_features_batch(/*now_ms*/ 100, "model.1", requests),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.batch_calls, 1);
    assert_eq!(worker.driver.run_calls, 0);
    assert_eq!(worker.driver.feature_calls, 0);
}

fn id(value: &str) -> StableId {
    StableId::new(value.to_string()).expect("id")
}

fn frame(epoch: u64) -> Arc<ImmutableFeatureSnapshotV2> {
    let current_generation = 3;
    let identity = codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2 {
        principal_id: id("principal.a"),
        purpose_id: id("purpose.prediction"),
        scope_id: id("scope.feature"),
        generation: Generation::new(current_generation).expect("generation"),
        authority_epoch: epoch,
        encoder_digest: Digest32::of_bytes(b"encoder"),
        tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
        normalizer_digest: Digest32::of_bytes(b"normalizer"),
        quantization_digest: Digest32::of_bytes(b"quantization"),
        source_frontier_digest: Digest32::of_bytes(b"frontier"),
        input_digest: Digest32::of_bytes(b"full question, options and state"),
    };
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 8, /*maximum_bytes*/ 4096).expect("cache");
    cache
        .insert(
            /*now_ms*/ 1,
            identity,
            /*expires_at_ms*/ 1000,
            Arc::from([1_i64 << 23, -(1_i64 << 22)]),
        )
        .expect("frame")
}

fn req(
    cell: &str,
    token: &str,
    snapshot: Arc<ImmutableFeatureSnapshotV2>,
) -> SharedNeuronFeatureRequestV2 {
    let mut value = SharedNeuronFeatureRequestV2 {
        authorization: WorkerRequest {
            request_id: token.to_string(),
            reservation_id: format!("reservation.{token}"),
            model_digest: "b".repeat(/*n*/ 64),
            payload_digest: "c".repeat(/*n*/ 64),
            maximum_tokens: 16,
            deadline_ms: 9_000,
            lease_payload_digest: "c".repeat(/*n*/ 64),
            reservation_model_digest: "b".repeat(/*n*/ 64),
            reservation_maximum_tokens: 32,
            cancelled: false,
        },
        principal_id: id("principal.a"),
        purpose_id: id("purpose.prediction"),
        scope_id: id("scope.feature"),
        cell_id: id(cell),
        snapshot,
        head_digest: "d".repeat(/*n*/ 64),
        weights_digest: "e".repeat(/*n*/ 64),
        expected_output_width: 2,
    };
    let digest = canonical_shared_neuron_payload_digest_v3(&value).expect("payload");
    value.authorization.payload_digest = digest.clone();
    value.authorization.lease_payload_digest = digest;
    value
}

impl NeuronSharedFeatureBatchDriverV2 for Driver {
    fn run_shared_neuron_features_batch_v2(
        &mut self,
        _handle: &DriverModelHandle,
        requests: &[SharedNeuronFeatureRequestV2],
    ) -> Result<Vec<NeuronFeatureBatchItemObservationV2>, Error> {
        self.batch_calls += 1;
        if self.fail_shared_after_execution {
            return Err(Error::DriverFailure(
                "physical V2 batch may have executed".into(),
            ));
        }
        let mut rows: Vec<_> = requests
            .iter()
            .map(|request| NeuronFeatureBatchItemObservationV2 {
                request_id: request.authorization.request_id.clone(),
                payload_digest: request.authorization.payload_digest.clone(),
                feature: DriverNeuronFeatureObservation {
                    terminal_observed: true,
                    succeeded: true,
                    encoder_digest: request.snapshot.identity.encoder_digest.to_string(),
                    head_digest: request.head_digest.clone(),
                    drive_q24: vec![0; request.expected_output_width],
                    prediction_q24: vec![0; request.expected_output_width],
                    observed_memory_bytes: 1_024,
                    transient_allocation_bytes: 128,
                    queue_age_micros: 0,
                    latency_micros: 0,
                },
            })
            .collect();
        if let Some(last) = rows.last_mut() {
            last.feature.terminal_observed = false;
            last.feature.drive_q24.clear();
            last.feature.prediction_q24.clear();
        }
        Ok(rows)
    }
}

#[test]
fn nonterminal_shared_batch_never_publishes_earlier_success_or_allows_retry() {
    let snapshot = frame(/*epoch*/ 2);
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.nonterminal-v2".into(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    let manifest = ModelManifest {
        model_id: "model.shared-v2".into(),
        model_digest: "b".repeat(/*n*/ 64),
        weights_digest: "e".repeat(/*n*/ 64),
        tokenizer_digest: snapshot.identity.tokenizer_digest.to_string(),
        preprocessor_digest: snapshot.identity.preprocessor_digest.to_string(),
        quantization_digest: snapshot.identity.quantization_digest.to_string(),
        runtime_digest: "1".repeat(/*n*/ 64),
        device_digest: "2".repeat(/*n*/ 64),
        maximum_tokens: 64,
    };
    worker
        .load_model_for_batch(
            /*now_ms*/ 100,
            manifest,
            snapshot.identity.normalizer_digest,
        )
        .expect("loaded");
    let requests = vec![
        req("cell.a", "request.a", Arc::clone(&snapshot)),
        req("cell.b", "request.b", Arc::clone(&snapshot)),
    ];
    assert_eq!(
        worker.run_shared_neuron_features_batch_v2(
            /*now_ms*/ 100,
            "model.shared-v2",
            requests.clone(),
        ),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert!(worker.active_requests.is_empty());
    assert_eq!(worker.models["model.shared-v2"].active_requests, 0);
    assert_eq!(worker.driver.batch_calls, 1);
    assert_eq!(
        worker.run_shared_neuron_features_batch_v2(
            /*now_ms*/ 100,
            "model.shared-v2",
            requests
        ),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.batch_calls, 1);
    assert_eq!(worker.driver.run_calls, 0);
    assert_eq!(worker.driver.feature_calls, 0);
}

#[test]
fn ambiguous_zero_copy_physical_batch_seals_generation_before_any_retry() {
    let snapshot = frame(2);
    let grant = ResourceGrant {
        grant_id: "grant.shared-v2".into(),
        authority_epoch: 2,
        generation: 3,
        expires_at_ms: 10_000,
        revoked: false,
        maximum_models: 1,
        maximum_active_requests: 4,
        maximum_memory_bytes: 4096,
        semantic_digest: "1".repeat(64),
    };
    let mut worker = InferenceWorker::new(
        100,
        "worker.shared-v2".into(),
        3,
        grant,
        Driver {
            fail_shared_after_execution: true,
            ..Driver::default()
        },
    )
    .expect("worker");
    let manifest = ModelManifest {
        model_id: "model.shared-v2".into(),
        model_digest: "b".repeat(64),
        weights_digest: "e".repeat(64),
        tokenizer_digest: snapshot.identity.tokenizer_digest.to_string(),
        preprocessor_digest: snapshot.identity.preprocessor_digest.to_string(),
        quantization_digest: snapshot.identity.quantization_digest.to_string(),
        runtime_digest: "1".repeat(64),
        device_digest: "2".repeat(64),
        maximum_tokens: 64,
    };
    worker
        .load_model_for_batch(100, manifest, snapshot.identity.normalizer_digest)
        .expect("loaded");
    let requests = vec![
        req("cell.a", "request.a", Arc::clone(&snapshot)),
        req("cell.b", "request.b", Arc::clone(&snapshot)),
    ];
    assert_eq!(
        worker.run_shared_neuron_features_batch_v2(100, "model.shared-v2", requests.clone()),
        Err(Error::DriverFailure(
            "physical V2 batch may have executed".into(),
        ))
    );
    assert!(worker.poisoned);
    assert!(worker.active_requests.is_empty());
    assert_eq!(worker.models["model.shared-v2"].active_requests, 0);
    assert_eq!(worker.driver.batch_calls, 1);
    assert_eq!(
        worker.run_shared_neuron_features_batch_v2(100, "model.shared-v2", requests),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.batch_calls, 1);
    assert_eq!(
        worker.unload_model(100, "model.shared-v2"),
        Err(Error::IndeterminateLifecycle)
    );
}
