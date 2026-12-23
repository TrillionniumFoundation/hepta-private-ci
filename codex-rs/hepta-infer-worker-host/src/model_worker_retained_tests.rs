use super::*;
use pretty_assertions::assert_eq;

#[derive(Debug, Default)]
struct Driver {
    fail_terminal: bool,
    indeterminate: bool,
    invalid_handle: bool,
    corrupt_neuron_head: bool,
    fail_unload: bool,
    fail_load: bool,
    load_memory_bytes: Option<u64>,
    loaded: usize,
    feature_vector_ptr: Option<std::sync::Arc<std::sync::atomic::AtomicUsize>>,
}

impl ModelDriver for Driver {
    fn load(&mut self, manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        self.loaded += 1;
        if self.fail_load {
            return Err(Error::DriverFailure("load ACK lost after effect".into()));
        }
        Ok(DriverModelHandle {
            opaque_id: if self.invalid_handle {
                String::new()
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
        if self.indeterminate {
            return Ok(DriverRunObservation {
                terminal_observed: false,
                succeeded: false,
                output_digest: None,
                consumed_tokens: 4,
                observed_memory_bytes: 1_024,
            });
        }
        Ok(DriverRunObservation {
            terminal_observed: true,
            succeeded: !self.fail_terminal,
            output_digest: Some("9".repeat(/*n*/ 64)),
            consumed_tokens: 16,
            observed_memory_bytes: 1_024,
        })
    }

    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), Error> {
        if self.fail_unload {
            return Err(Error::DriverFailure("unload acknowledgment lost".into()));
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
        if let Some(probe) = &self.feature_vector_ptr {
            probe.store(
                request.feature_vector_q24.as_ptr() as usize,
                std::sync::atomic::Ordering::SeqCst,
            );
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
                "f".repeat(/*n*/ 64)
            } else {
                request.head_digest.clone()
            },
            drive_q24: vec![1 << 24; request.expected_output_width],
            prediction_q24: vec![0; request.expected_output_width],
            observed_memory_bytes: 1_024,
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
fn duplicate_model_digest_cannot_create_alias_to_another_live_handle() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.1".to_string(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    let mut alias = manifest();
    alias.model_id = "another-model-id".to_string();
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, alias),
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
    assert_eq!(worker.driver.loaded, 1);
}

#[test]
fn unloaded_model_digest_can_be_reloaded_but_failed_unload_remains_fenced() {
    let digest = Digest32::from_str(&manifest().model_digest).expect("digest");
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.1".to_string(),
        /*generation*/ 3,
        grant(),
        Driver::default(),
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    worker
        .unload_model(/*now_ms*/ 100, "model.1")
        .expect("unload");
    assert!(!worker.model_matches_digest("model.1", digest));
    let mut replacement = manifest();
    replacement.model_id = "model.2".to_owned();
    worker
        .load_model(/*now_ms*/ 100, replacement)
        .expect("new live handle");
    assert!(worker.model_matches_digest("model.2", digest));

    let driver = Driver {
        fail_unload: true,
        ..Driver::default()
    };
    let mut failed = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.2".to_string(),
        /*generation*/ 3,
        grant(),
        driver,
    )
    .expect("worker");
    failed.load_model(/*now_ms*/ 100, manifest()).expect("load");
    assert!(matches!(
        failed.unload_model(/*now_ms*/ 100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    ));
    assert!(!failed.model_matches_digest("model.1", digest));
    assert_eq!(
        failed.run(/*now_ms*/ 100, "model.1", request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(
        failed.unload_model(/*now_ms*/ 100, "model.1"),
        Err(Error::IndeterminateLifecycle)
    );
    let mut alias = manifest();
    alias.model_id = "alias".to_owned();
    assert_eq!(
        failed.load_model(/*now_ms*/ 100, alias),
        Err(Error::IndeterminateLifecycle)
    );
}

#[test]
fn failed_invalid_handle_cleanup_poison_worker() {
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
fn uncertain_model_load_fences_digest_and_respects_capacity_bound() {
    let driver = Driver {
        fail_load: true,
        ..Driver::default()
    };
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.3".to_string(),
        /*generation*/ 3,
        grant(),
        driver,
    )
    .expect("worker");
    assert!(matches!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::DriverFailure(_))
    ));
    let digest = Digest32::from_str(&manifest().model_digest).unwrap();
    assert!(!worker.model_matches_digest("model.1", digest));
    let mut alias = manifest();
    alias.model_id = "alias".to_owned();
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, alias),
        Err(Error::IndeterminateLifecycle)
    );
    // Current owners fence the entire worker after an uncertain load.
    // Neither an alias nor a different model can cause another driver call.
    let mut second = manifest();
    second.model_id = "model.2".to_owned();
    second.model_digest = "a".repeat(/*n*/ 64);
    assert!(matches!(
        worker.load_model(/*now_ms*/ 100, second),
        Err(Error::IndeterminateLifecycle)
    ));
    let mut third = manifest();
    third.model_id = "model.3".to_owned();
    third.model_digest = "b".repeat(/*n*/ 64);
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, third),
        Err(Error::IndeterminateLifecycle)
    );
    assert!(worker.poisoned);
    assert_eq!(worker.driver.loaded, 1);
}

#[test]
fn oversized_load_with_failed_unload_never_frees_unknown_physical_handle() {
    let driver = Driver {
        load_memory_bytes: Some(8_192),
        fail_unload: true,
        ..Driver::default()
    };
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.4".to_string(),
        /*generation*/ 3,
        grant(),
        driver,
    )
    .expect("worker");
    assert!(matches!(
        worker.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::IndeterminateLifecycle)
    ));
    let mut alias = manifest();
    alias.model_id = "another".to_owned();
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, alias),
        Err(Error::IndeterminateLifecycle)
    );

    // A *confirmed* backend cleanup, unlike an unknown ACK, frees the slot.
    let driver = Driver {
        load_memory_bytes: Some(8_192),
        ..Driver::default()
    };
    let mut cleaned = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.5".to_string(),
        /*generation*/ 3,
        grant(),
        driver,
    )
    .expect("worker");
    assert_eq!(
        cleaned.load_model(/*now_ms*/ 100, manifest()),
        Err(Error::ModelCapacity)
    );
    cleaned.driver.load_memory_bytes = Some(1_024);
    let mut alias = manifest();
    alias.model_id = "reloaded".to_owned();
    cleaned
        .load_model(/*now_ms*/ 100, alias)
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
    let observed_ptr = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(/*v*/ 0));
    let driver = Driver {
        feature_vector_ptr: Some(std::sync::Arc::clone(&observed_ptr)),
        ..Driver::default()
    };
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.4".to_string(),
        /*generation*/ 3,
        grant(),
        driver,
    )
    .expect("worker");
    worker.load_model(/*now_ms*/ 100, manifest()).expect("load");
    let request = neuron_feature_request();
    let original_allocation = request.feature_vector_q24.as_ptr() as usize;
    let receipt = worker
        .run_neuron_features_receipt(/*now_ms*/ 100, "model.1", request)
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
