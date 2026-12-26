use super::*;
use crate::model_worker::DriverModelHandle;
use crate::model_worker::DriverNeuronFeatureObservation;
use crate::model_worker::DriverRunObservation;
use crate::model_worker::Error;
use crate::model_worker::ModelManifest;
use crate::model_worker::ResourceGrant;
use crate::model_worker::WorkerRequest;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_types::Generation;
use codex_hepta_types::PhaseMetricSinkErrorV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[derive(Debug, Default)]
struct RecordedSink(std::sync::Mutex<Vec<PhaseMetricEventV1>>);

impl PhaseMetricSinkV1 for RecordedSink {
    fn record(&self, event: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        self.0
            .lock()
            .map_err(|_| PhaseMetricSinkErrorV1::Unavailable)?
            .push(event);
        Ok(())
    }

    fn healthy(&self) -> bool {
        self.0.lock().is_ok()
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        if self.healthy() {
            Ok(())
        } else {
            Err(PhaseMetricSinkErrorV1::Unavailable)
        }
    }
}

struct Driver;

impl ModelDriver for Driver {
    fn load(&mut self, _manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        Ok(DriverModelHandle {
            opaque_id: "loaded".into(),
            observed_memory_bytes: 1024,
        })
    }
    fn run(
        &mut self,
        _handle: &DriverModelHandle,
        _request: &WorkerRequest,
    ) -> Result<DriverRunObservation, Error> {
        Err(Error::DriverFailure("generic path not admitted".into()))
    }
    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), Error> {
        Ok(())
    }
}

impl NeuronFeatureDriver for Driver {
    fn run_neuron_features(
        &mut self,
        _handle: &DriverModelHandle,
        req: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error> {
        Ok(DriverNeuronFeatureObservation {
            terminal_observed: true,
            succeeded: true,
            encoder_digest: req.encoder_digest.clone(),
            head_digest: req.head_digest.clone(),
            drive_q24: vec![1 << 24; req.expected_output_width],
            prediction_q24: vec![0; req.expected_output_width],
            observed_memory_bytes: 1024,
            transient_allocation_bytes: 2048,
            queue_age_micros: 8,
            latency_micros: 13,
        })
    }
}

fn digest(label: &[u8]) -> Digest32 {
    Digest32::of_bytes(label)
}

fn fixture_request() -> (ModelManifest, NeuronFeatureRequest, MicrobatchKeyV1) {
    let model = ModelManifest {
        model_id: "model".into(),
        model_digest: digest(b"model").to_string(),
        weights_digest: digest(b"weights").to_string(),
        tokenizer_digest: digest(b"tokenizer").to_string(),
        preprocessor_digest: digest(b"preprocessor").to_string(),
        quantization_digest: digest(b"quantization").to_string(),
        runtime_digest: digest(b"runtime").to_string(),
        device_digest: digest(b"device").to_string(),
        maximum_tokens: 128,
    };
    let mut request = NeuronFeatureRequest {
        authorization: WorkerRequest {
            request_id: "req-one".into(),
            reservation_id: "reservation-one".into(),
            model_digest: model.model_digest.clone(),
            payload_digest: String::new(),
            maximum_tokens: 8,
            deadline_ms: 9000,
            lease_payload_digest: String::new(),
            reservation_model_digest: model.model_digest.clone(),
            reservation_maximum_tokens: 8,
            cancelled: false,
        },
        encoder_digest: digest(b"encoder").to_string(),
        head_digest: digest(b"head").to_string(),
        weights_digest: model.weights_digest.clone(),
        input_digest: digest(b"input").to_string(),
        feature_vector_q24: vec![0, 1 << 24],
        expected_output_width: 3,
    };
    let payload = canonical_neuron_feature_payload_digest(&request);
    request.authorization.payload_digest = payload.clone();
    request.authorization.lease_payload_digest = payload;
    let key = MicrobatchKeyV1 {
        scope_id: StableId::new("scope").unwrap(),
        model_digest: Digest32::from_str(&model.model_digest).unwrap(),
        generation: Generation::new(/*value*/ 3).unwrap(),
        route_fence: 2,
        authority_epoch: 9,
    };
    (model, request, key)
}

fn runner(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
) -> AuthenticatedNeuronMicrobatchWorkerV1<Driver> {
    runner_with_batch_size(signing_key, directory, model, /*batch_size*/ 1)
}

fn runner_with_batch_size(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
    batch_size: usize,
) -> AuthenticatedNeuronMicrobatchWorkerV1<Driver> {
    let mut execution = runner_with_batch_size_unbound(signing_key, directory, model, batch_size);
    let (_, _, key) = fixture_request();
    assert!(
        execution
            .fence_scope(
                &key.scope_id,
                key.generation,
                key.route_fence,
                key.authority_epoch
            )
            .unwrap()
            .is_empty()
    );
    execution
}

#[cfg(unix)]
fn prepare_private_authority_directory(directory: &std::path::Path) {
    use std::os::unix::fs::PermissionsExt as _;

    // The real FinalUse store requires a private directory owned by this test.
    // Keep the production owner checks intact under every test process umask.
    std::fs::set_permissions(directory, std::fs::Permissions::from_mode(/*mode*/ 0o700)).unwrap();
}

fn runner_with_batch_size_unbound(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
    batch_size: usize,
) -> AuthenticatedNeuronMicrobatchWorkerV1<Driver> {
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    #[cfg(unix)]
    prepare_private_authority_directory(directory);
    // Let the real owner create the leaf with private Windows ownership and ACLs.
    let authority = FinalUseAuthority::open_state_dir(
        &directory.join("final-use-state"),
        "security-owner".into(),
        signing_key.verifying_key().to_bytes(),
        head,
    )
    .unwrap();
    let grant = ResourceGrant {
        grant_id: "resource".into(),
        authority_epoch: 9,
        generation: 3,
        expires_at_ms: 10_000,
        revoked: false,
        maximum_models: 2,
        maximum_active_requests: 4,
        maximum_memory_bytes: 4096,
        semantic_digest: digest(b"resource-grant").to_string(),
    };
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker-one".into(),
        /*generation*/ 3,
        grant,
        Driver,
    )
    .unwrap();
    worker.load_model(/*now_ms*/ 100, model).unwrap();
    AuthenticatedNeuronMicrobatchWorkerV1::new(
        worker,
        authority,
        MicrobatchLimitsV1 {
            max_pending: 10,
            max_batch_size: batch_size,
            max_lanes_per_poll: 4,
            max_wait_ms: 5,
        },
    )
    .unwrap()
}

fn signed(signing_key: &SigningKey, binding: FinalUseBinding) -> SignedFinalUseGrant {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "security-owner".into(),
        authority_epoch: 9,
        grant_id: "feature-one".into(),
        nonce: [9; 32],
        binding,
        not_before_unix_ms: now.saturating_sub(/*rhs*/ 1000),
        expires_at_unix_ms: now + 30_000,
    };
    let signature = signing_key
        .sign(&grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    SignedFinalUseGrant { grant, signature }
}

#[test]
fn signed_batch_executes_driver_once_then_rejects_duplicate() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[17; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let metrics = std::sync::Arc::new(RecordedSink::default());
    let mut execution = runner(&signer, dir.path(), model).with_metric_sink(metrics.clone());
    execution
        .enqueue(
            /*now_ms*/ 100,
            "model".into(),
            request.clone(),
            key.clone(),
            signed(&signer, binding),
        )
        .unwrap();
    let completed = execution.poll_and_execute(/*now_ms*/ 101).unwrap();
    assert_eq!(completed.outcomes.len(), 1);
    let receipt = completed.outcomes[0].result.as_ref().unwrap();
    assert_eq!(receipt.status, NeuronFeatureTerminalStatusV1::Succeeded);
    assert_eq!(execution.pending(), 0);
    assert_eq!(
        execution.enqueue(
            /*now_ms*/ 102,
            "model".into(),
            request,
            key,
            completed_signed_dummy(&signer)
        ),
        Err(BatchWorkerErrorV1::Duplicate)
    );
    let samples = metrics.0.lock().unwrap();
    assert_eq!(
        samples
            .iter()
            .map(|sample| (sample.phase, sample.succeeded))
            .collect::<Vec<_>>(),
        vec![
            (PhaseMetricKindV1::Admission, true),
            (PhaseMetricKindV1::Microbatch, true),
            (PhaseMetricKindV1::NeuronFeature, true),
            (PhaseMetricKindV1::Admission, false),
        ]
    );
}

fn completed_signed_dummy(signer: &SigningKey) -> SignedFinalUseGrant {
    let (_, request, key) = fixture_request();
    signed(
        signer,
        neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap(),
    )
}

#[test]
fn corrupt_signed_grant_cannot_invoke_driver() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[19; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let mut grant = signed(&signer, binding);
    grant.signature[0] ^= 0x80;
    let mut execution = runner(&signer, dir.path(), model);
    execution
        .enqueue(/*now_ms*/ 100, "model".into(), request, key, grant)
        .unwrap();
    let completed = execution.poll_and_execute(/*now_ms*/ 101).unwrap();
    assert_eq!(completed.outcomes.len(), 1);
    assert!(matches!(
        &completed.outcomes[0].result,
        Err(BatchWorkerErrorV1::Authority)
    ));
}

#[test]
fn revoked_scope_drops_queued_intent_without_driver_effect() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[21; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let mut execution = runner(&signer, dir.path(), model);
    execution
        .enqueue(
            /*now_ms*/ 100,
            "model".into(),
            request,
            key.clone(),
            signed(&signer, binding),
        )
        .unwrap();
    let removed = execution
        .fence_scope(
            &key.scope_id,
            key.generation,
            /*fence*/ 3,
            key.authority_epoch,
        )
        .unwrap();
    assert_eq!(removed, vec![StableId::new("req-one").unwrap()]);
    let outcome = execution.poll_and_execute(/*now_ms*/ 101).unwrap();
    assert!(outcome.outcomes.is_empty());
    assert_eq!(execution.pending(), 0);
}

#[test]
fn same_lane_three_item_group_preserves_independent_final_use_nonces() {
    // Scheduling a three-item group must not accidentally reuse one signed
    // grant or bypass the native one-request-at-a-time model driver.
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[23; 32]);
    let (model, fixture, key) = fixture_request();
    let mut execution = runner_with_batch_size(&signer, dir.path(), model, /*batch_size*/ 3);
    for i in 0_u8..3 {
        let mut request = fixture.clone();
        request.authorization.request_id = format!("req-{i}");
        request.authorization.reservation_id = format!("reservation-{i}");
        let payload = canonical_neuron_feature_payload_digest(&request);
        request.authorization.payload_digest = payload.clone();
        request.authorization.lease_payload_digest = payload;
        let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
        let mut grant = signed(&signer, binding);
        grant.grant.grant_id = format!("neuron-feature-{i}");
        grant.grant.nonce = [i + 1; 32];
        grant.signature = signer
            .sign(&grant.grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec();
        execution
            .enqueue(
                /*now_ms*/ 100,
                "model".to_owned(),
                request,
                key.clone(),
                grant,
            )
            .unwrap();
    }
    assert_eq!(execution.pending(), 3);
    let completed = execution.poll_and_execute(/*now_ms*/ 101).unwrap();
    assert_eq!(completed.outcomes.len(), 3);
    assert_eq!(completed.pending, 0);
    assert_eq!(
        completed
            .outcomes
            .iter()
            .map(|o| o.request_id.clone())
            .collect::<BTreeSet<_>>()
            .len(),
        3
    );
    assert!(completed.outcomes.iter().all(|outcome| {
        matches!(
            outcome.result,
            Ok(ref receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
        )
    }));
    // This verifies admission grouping, not physical backend batching.
}

#[derive(Debug)]
struct UnavailableMetricSink;

impl PhaseMetricSinkV1 for UnavailableMetricSink {
    fn record(&self, _event: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        Err(PhaseMetricSinkErrorV1::Unavailable)
    }

    fn healthy(&self) -> bool {
        true
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        Err(PhaseMetricSinkErrorV1::Unavailable)
    }
}

#[test]
fn worker_metrics_failures_latch_not_ready_without_retrying_authorized_effect() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[27; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let mut execution = runner(&signer, dir.path(), model);
    assert!(!execution.production_metrics_ready());
    assert!(!execution.flush_production_metrics());
    execution = execution.with_metric_sink(Arc::new(UnavailableMetricSink));
    assert!(execution.production_metrics_ready());
    // Admission succeeds even though non-authorizing telemetry fails.
    execution
        .enqueue(
            /*now_ms*/ 100,
            "model".to_string(),
            request,
            key,
            signed(&signer, binding),
        )
        .unwrap();
    assert!(!execution.production_metrics_ready());
    assert!(!execution.flush_production_metrics());
    let completed = execution.poll_and_execute(/*now_ms*/ 101).unwrap();
    assert_eq!(completed.outcomes.len(), 1);
    assert!(matches!(
        &completed.outcomes[0].result,
        Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
    ));
    assert_eq!(execution.pending(), 0);
    assert!(!execution.production_metrics_ready());
    assert!(execution.poll_and_execute(102).unwrap().outcomes.is_empty());
}

#[test]
fn terminal_replay_capacity_is_independent_of_active_microbatch_capacity() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[29; 32]);
    let (model, fixture, key) = fixture_request();
    // The test worker allows only ten simultaneous pending requests. Twelve
    // successive terminal requests must not exhaust the pending budget.
    let mut execution = runner(&signer, dir.path(), model);
    for i in 0_u8..12 {
        let mut request = fixture.clone();
        request.authorization.request_id = format!("req-{i}");
        request.authorization.reservation_id = format!("reservation-{i}");
        let payload = canonical_neuron_feature_payload_digest(&request);
        request.authorization.payload_digest = payload.clone();
        request.authorization.lease_payload_digest = payload;
        let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
        let mut grant = signed(&signer, binding);
        grant.grant.grant_id = format!("one-shot-{i}");
        grant.grant.nonce = [i + 1; 32];
        grant.signature = signer
            .sign(&grant.grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec();
        execution
            .enqueue(
                100 + u64::from(i),
                "model".to_string(),
                request,
                key.clone(),
                grant,
            )
            .unwrap();
        let completed = execution.poll_and_execute(101 + u64::from(i)).unwrap();
        assert_eq!(completed.outcomes.len(), 1);
        assert!(matches!(
            &completed.outcomes[0].result,
            Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
        ));
        assert_eq!(execution.pending(), 0);
    }
    assert_eq!(execution.retired.len(), 12);
    let mut replay = fixture;
    replay.authorization.request_id = "req-0".to_string();
    replay.authorization.reservation_id = "reservation-0".to_string();
    let payload = canonical_neuron_feature_payload_digest(&replay);
    replay.authorization.payload_digest = payload.clone();
    replay.authorization.lease_payload_digest = payload;
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &replay).unwrap();
    assert_eq!(
        execution.enqueue(
            /*now_ms*/ 120,
            "model".to_string(),
            replay,
            key,
            signed(&signer, binding)
        ),
        Err(BatchWorkerErrorV1::Duplicate)
    );
}

#[test]
fn a_signed_grant_cannot_bootstrap_an_unbound_scope() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[31; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let mut execution =
        runner_with_batch_size_unbound(&signer, dir.path(), model, /*batch_size*/ 1);
    assert_eq!(
        execution.enqueue(
            /*now_ms*/ 100,
            "model".into(),
            request,
            key,
            signed(&signer, binding)
        ),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
    assert_eq!(execution.pending(), 0);
    assert!(
        execution
            .poll_and_execute(/*now_ms*/ 101)
            .unwrap()
            .outcomes
            .is_empty()
    );
}

#[test]
fn stale_fence_cannot_admit_a_fresh_signed_request_after_cutover() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[32; 32]);
    let (model, mut request, key) = fixture_request();
    let mut execution = runner(&signer, dir.path(), model);
    assert!(
        execution
            .fence_scope(
                &key.scope_id,
                key.generation,
                /*fence*/ 3,
                key.authority_epoch
            )
            .unwrap()
            .is_empty()
    );
    assert_eq!(
        execution.fence_scope(
            &key.scope_id,
            key.generation,
            /*fence*/ 2,
            key.authority_epoch
        ),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
    // A new request ID plus a valid signature on the retired route must not
    // resurrect the old generation/fence or consume its one-shot nonce.
    request.authorization.request_id = "request-after-cutover".into();
    request.authorization.reservation_id = "reservation-after-cutover".into();
    let stale_binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    assert_eq!(
        execution.enqueue(
            /*now_ms*/ 100,
            "model".into(),
            request.clone(),
            key.clone(),
            signed(&signer, stale_binding)
        ),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
    let mut current_key = key;
    current_key.route_fence = 3;
    let current_binding =
        neuron_batch_final_use_binding_v1("worker-one", &current_key, &request).unwrap();
    execution
        .enqueue(
            /*now_ms*/ 100,
            "model".into(),
            request,
            current_key,
            signed(&signer, current_binding),
        )
        .unwrap();
    let completed = execution.poll_and_execute(/*now_ms*/ 101).unwrap();
    assert_eq!(completed.outcomes.len(), 1);
    assert!(matches!(
        &completed.outcomes[0].result,
        Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
    ));
}

#[test]
fn future_generation_cutover_quarantines_current_worker_and_denies_regression() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[33; 32]);
    let (model, request, key) = fixture_request();
    let mut execution = runner(&signer, dir.path(), model);
    let future = codex_hepta_types::Generation::new(key.generation.get() + 1).unwrap();
    execution
        .fence_scope(&key.scope_id, future, /*fence*/ 1, key.authority_epoch)
        .unwrap();
    assert_eq!(
        execution.fence_scope(
            &key.scope_id,
            key.generation,
            /*fence*/ 99,
            key.authority_epoch
        ),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
    assert_eq!(
        execution.fence_scope(&key.scope_id, future, /*fence*/ 0, key.authority_epoch),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    assert_eq!(
        execution.enqueue(
            /*now_ms*/ 100,
            "model".into(),
            request,
            key,
            signed(&signer, binding)
        ),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
}

#[test]
fn signed_batch_binds_both_execution_token_ceilings() {
    let directory = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[34; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let grant = signed(&signer, binding);
    let mut execution = runner(&signer, directory.path(), model);

    let mut changed = request.clone();
    changed.authorization.maximum_tokens += 1;
    assert_eq!(
        execution.enqueue(
            /*now_ms*/ 100,
            "model".into(),
            changed,
            key.clone(),
            grant.clone()
        ),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
    let mut changed = request.clone();
    changed.authorization.reservation_maximum_tokens += 1;
    assert_eq!(
        execution.enqueue(
            /*now_ms*/ 100,
            "model".into(),
            changed,
            key.clone(),
            grant.clone()
        ),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
    assert_eq!(execution.pending(), 0);
    assert_eq!(execution.authority.capacity().unwrap().used_nonces, 0);
    execution
        .enqueue(/*now_ms*/ 100, "model".into(), request, key, grant)
        .unwrap();
    let completed = execution.poll_and_execute(/*now_ms*/ 101).unwrap();
    assert_eq!(completed.outcomes.len(), 1);
    assert_eq!(
        completed.outcomes[0].result.as_ref().unwrap().status,
        NeuronFeatureTerminalStatusV1::Succeeded
    );
}

struct CountedFeatureDriver(Arc<AtomicU64>);

impl ModelDriver for CountedFeatureDriver {
    fn load(&mut self, manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        Driver.load(manifest)
    }

    fn run(
        &mut self,
        handle: &DriverModelHandle,
        request: &WorkerRequest,
    ) -> Result<DriverRunObservation, Error> {
        Driver.run(handle, request)
    }

    fn unload(&mut self, handle: DriverModelHandle) -> Result<(), Error> {
        Driver.unload(handle)
    }
}

impl NeuronFeatureDriver for CountedFeatureDriver {
    fn run_neuron_features(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error> {
        self.0.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Driver.run_neuron_features(handle, request)
    }
}

#[derive(Debug)]
struct SlowPlanningMetricSink;

impl PhaseMetricSinkV1 for SlowPlanningMetricSink {
    fn record(&self, event: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        if event.phase == PhaseMetricKindV1::Microbatch {
            std::thread::sleep(Duration::from_millis(/*millis*/ 40));
        }
        Ok(())
    }

    fn healthy(&self) -> bool {
        true
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        Ok(())
    }
}

#[test]
fn elapsed_planning_and_claim_time_cannot_dispatch_an_expired_request() {
    let directory = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[35; 32]);
    let (model, mut request, key) = fixture_request();
    request.authorization.deadline_ms = 110;
    #[cfg(unix)]
    prepare_private_authority_directory(directory.path());
    // Match the shared fixture: the real owner creates the private state leaf.
    let authority = FinalUseAuthority::open_state_dir(
        &directory.path().join("final-use-state"),
        "security-owner".into(),
        signer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .unwrap();
    let calls = Arc::new(AtomicU64::new(/*v*/ 0));
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker-one".into(),
        /*generation*/ 3,
        ResourceGrant {
            grant_id: "resource".into(),
            authority_epoch: 9,
            generation: 3,
            expires_at_ms: 10_000,
            revoked: false,
            maximum_models: 2,
            maximum_active_requests: 4,
            maximum_memory_bytes: 4096,
            semantic_digest: digest(b"resource-grant").to_string(),
        },
        CountedFeatureDriver(Arc::clone(&calls)),
    )
    .unwrap();
    worker.load_model(/*now_ms*/ 100, model).unwrap();
    let mut execution = AuthenticatedNeuronMicrobatchWorkerV1::new(
        worker,
        authority,
        MicrobatchLimitsV1 {
            max_pending: 10,
            max_batch_size: 1,
            max_lanes_per_poll: 4,
            max_wait_ms: 5,
        },
    )
    .unwrap()
    .with_metric_sink(Arc::new(SlowPlanningMetricSink));
    execution
        .fence_scope(
            &key.scope_id,
            key.generation,
            key.route_fence,
            key.authority_epoch,
        )
        .unwrap();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    execution
        .enqueue(
            /*now_ms*/ 100,
            "model".into(),
            request,
            key,
            signed(&signer, binding),
        )
        .unwrap();
    let completed = execution.poll_and_execute(/*now_ms*/ 101).unwrap();
    assert_eq!(completed.outcomes.len(), 1);
    assert!(matches!(
        &completed.outcomes[0].result,
        Err(BatchWorkerErrorV1::Worker)
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(execution.pending(), 0);
    // FinalUse was already claimed before the Worker deadline refusal.
    // No retry or quota refund is inferred from the absence of a driver call.
    assert_eq!(execution.authority.capacity().unwrap().used_nonces, 1);
    assert!(
        execution
            .poll_and_execute(/*now_ms*/ 200)
            .unwrap()
            .outcomes
            .is_empty()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

fn runner_with_driver<D: ModelDriver + NeuronFeatureDriver>(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
    batch_size: usize,
    driver: D,
) -> ProductionNeuronMicrobatchWorkerV1<D> {
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    #[cfg(unix)]
    prepare_private_authority_directory(directory);
    let authority = FinalUseAuthority::open_state_dir(
        &directory.join("final-use-state"),
        "security-owner".into(),
        signing_key.verifying_key().to_bytes(),
        head,
    )
    .unwrap();
    let grant = ResourceGrant {
        grant_id: "resource".into(),
        authority_epoch: 9,
        generation: 3,
        expires_at_ms: 10_000,
        revoked: false,
        maximum_models: 2,
        maximum_active_requests: 4,
        maximum_memory_bytes: 4096,
        semantic_digest: digest(b"resource-grant").to_string(),
    };
    let mut worker = InferenceWorker::new(100, "worker-one".into(), 3, grant, driver).unwrap();
    worker.load_model(100, model).unwrap();
    let (_, _, key) = fixture_request();
    let mut execution = ProductionNeuronMicrobatchWorkerV1::new(
        worker,
        authority,
        MicrobatchLimitsV1 {
            max_pending: 10,
            max_batch_size: batch_size,
            max_lanes_per_poll: 4,
            max_wait_ms: 5,
        },
        Arc::new(RecordedSink::default()),
        Arc::new(MutableScopeFrontier::new(&key)),
    )
    .unwrap();
    assert!(
        execution
            .fence_scope(
                &key.scope_id,
                key.generation,
                key.route_fence,
                key.authority_epoch,
            )
            .unwrap()
            .is_empty()
    );
    execution
}

struct SlowFirstDriver {
    calls: Arc<AtomicU64>,
}

impl ModelDriver for SlowFirstDriver {
    fn load(&mut self, manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        let mut driver = Driver;
        driver.load(manifest)
    }

    fn run(
        &mut self,
        handle: &DriverModelHandle,
        request: &WorkerRequest,
    ) -> Result<DriverRunObservation, Error> {
        let mut driver = Driver;
        driver.run(handle, request)
    }

    fn unload(&mut self, handle: DriverModelHandle) -> Result<(), Error> {
        let mut driver = Driver;
        driver.unload(handle)
    }
}

impl NeuronFeatureDriver for SlowFirstDriver {
    fn run_neuron_features(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error> {
        if self.calls.fetch_add(1, Ordering::SeqCst) == 0 {
            std::thread::sleep(Duration::from_millis(30));
        }
        let mut driver = Driver;
        driver.run_neuron_features(handle, request)
    }
}

#[test]
fn slow_first_item_cannot_execute_expired_second_item_using_stale_poll_time() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[31; 32]);
    let calls = Arc::new(AtomicU64::new(0));
    let (model, fixture, key) = fixture_request();
    let mut execution = runner_with_driver(
        &signer,
        dir.path(),
        model,
        2,
        SlowFirstDriver {
            calls: Arc::clone(&calls),
        },
    );
    for (index, deadline_ms) in [(0_u8, 9_000_u64), (1_u8, 108_u64)] {
        let mut request = fixture.clone();
        request.authorization.request_id = format!("deadline-request-{index}");
        request.authorization.reservation_id = format!("deadline-reservation-{index}");
        request.authorization.deadline_ms = deadline_ms;
        let payload = canonical_neuron_feature_payload_digest(&request);
        request.authorization.payload_digest = payload.clone();
        request.authorization.lease_payload_digest = payload;
        let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
        let mut grant = signed(&signer, binding);
        grant.grant.grant_id = format!("deadline-grant-{index}");
        grant.grant.nonce = [index + 1; 32];
        grant.signature = signer
            .sign(&grant.grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec();
        execution
            .enqueue(100, "model".to_string(), request, key.clone(), grant)
            .unwrap();
    }

    let completed = execution.poll_and_execute(101).unwrap().poll;
    assert_eq!(completed.outcomes.len(), 2);
    assert!(matches!(
        &completed.outcomes[0].result,
        Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
    ));
    assert!(matches!(
        &completed.outcomes[1].result,
        Err(BatchWorkerErrorV1::DeadlineExpired)
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(execution.pending(), 0);
}

#[derive(Debug)]
struct MutableScopeFrontier {
    scope: StableId,
    cut: std::sync::Mutex<LiveNeuronScopeBindingV1>,
}

impl MutableScopeFrontier {
    fn new(key: &MicrobatchKeyV1) -> Self {
        Self {
            scope: key.scope_id.clone(),
            cut: std::sync::Mutex::new(LiveNeuronScopeBindingV1 {
                model_digest: key.model_digest,
                generation: key.generation,
                route_fence: key.route_fence,
                authority_epoch: key.authority_epoch,
            }),
        }
    }
}

impl LiveNeuronScopeFrontierV1 for MutableScopeFrontier {
    fn latest(&self, scope: &StableId) -> Result<LiveNeuronScopeBindingV1, BatchWorkerErrorV1> {
        if *scope != self.scope {
            return Err(BatchWorkerErrorV1::ScopeFenced);
        }
        self.cut
            .lock()
            .map(|cut| cut.clone())
            .map_err(|_| BatchWorkerErrorV1::ScopeFenced)
    }
}

fn production_runner(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
    metrics: Arc<dyn PhaseMetricSinkV1>,
) -> Result<ProductionNeuronMicrobatchWorkerV1<Driver>, BatchWorkerErrorV1> {
    let (_, _, key) = fixture_request();
    production_runner_with_frontier(
        signing_key,
        directory,
        model,
        metrics,
        Arc::new(MutableScopeFrontier::new(&key)),
    )
}

fn production_runner_with_frontier(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
    metrics: Arc<dyn PhaseMetricSinkV1>,
    frontier: Arc<dyn LiveNeuronScopeFrontierV1>,
) -> Result<ProductionNeuronMicrobatchWorkerV1<Driver>, BatchWorkerErrorV1> {
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    #[cfg(unix)]
    prepare_private_authority_directory(directory);
    let authority = FinalUseAuthority::open_state_dir(
        &directory.join("final-use-state"),
        "security-owner".into(),
        signing_key.verifying_key().to_bytes(),
        head,
    )
    .unwrap();
    let grant = ResourceGrant {
        grant_id: "resource".into(),
        authority_epoch: 9,
        generation: 3,
        expires_at_ms: 10_000,
        revoked: false,
        maximum_models: 2,
        maximum_active_requests: 4,
        maximum_memory_bytes: 4096,
        semantic_digest: digest(b"resource-grant").to_string(),
    };
    let mut worker = InferenceWorker::new(100, "worker-one".into(), 3, grant, Driver).unwrap();
    worker.load_model(100, model).unwrap();
    let mut execution = ProductionNeuronMicrobatchWorkerV1::new(
        worker,
        authority,
        MicrobatchLimitsV1 {
            max_pending: 10,
            max_batch_size: 1,
            max_lanes_per_poll: 4,
            max_wait_ms: 5,
        },
        metrics,
        frontier,
    )?;
    let (_, _, key) = fixture_request();
    assert!(
        execution
            .fence_scope(
                &key.scope_id,
                key.generation,
                key.route_fence,
                key.authority_epoch,
            )?
            .is_empty()
    );
    Ok(execution)
}

#[test]
fn production_microbatch_returns_effect_outcome_only_after_metrics_flush() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[33; 32]);
    let (model, request, key) = fixture_request();
    let sink = Arc::new(RecordedSink::default());
    let mut worker = production_runner(&signer, dir.path(), model, sink.clone()).unwrap();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    worker
        .enqueue(100, "model".into(), request, key, signed(&signer, binding))
        .unwrap();
    let result = worker.poll_and_execute(101).unwrap();
    assert!(result.metrics_flush_acknowledged);
    assert!(matches!(
        &result.poll.outcomes[0].result,
        Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
    ));
    assert!(worker.production_metrics_ready());
    assert_eq!(worker.pending(), 0);
    assert_eq!(sink.0.lock().unwrap().len(), 3);
}

#[test]
fn unavailable_production_metric_sink_blocks_dispatch_but_allows_fence_cutover() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[35; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let metrics: Arc<dyn PhaseMetricSinkV1> = Arc::new(UnavailableMetricSink);
    let mut worker = production_runner(&signer, dir.path(), model, metrics).unwrap();
    // The admission operation is harmless, but its lost observation latches
    // production-not-ready before any physical model effect.
    worker
        .enqueue(
            100,
            "model".into(),
            request,
            key.clone(),
            signed(&signer, binding),
        )
        .unwrap();
    assert!(!worker.production_metrics_ready());
    assert!(matches!(
        worker.poll_and_execute(101),
        Err(BatchWorkerErrorV1::MetricsUnavailable)
    ));
    assert_eq!(worker.pending(), 1);
    assert_eq!(
        worker
            .fence_scope(&key.scope_id, key.generation, 3, key.authority_epoch)
            .unwrap(),
        vec![StableId::new("req-one").unwrap()]
    );
    assert_eq!(worker.pending(), 0);
}

#[derive(Debug)]
struct FailingFlushSink;

impl PhaseMetricSinkV1 for FailingFlushSink {
    fn record(&self, _event: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        Ok(())
    }

    fn healthy(&self) -> bool {
        true
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        Err(PhaseMetricSinkErrorV1::Unavailable)
    }
}

#[test]
fn failed_flush_does_not_erase_completed_final_use_outcome_or_trigger_retry() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[37; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let metrics: Arc<dyn PhaseMetricSinkV1> = Arc::new(FailingFlushSink);
    let mut worker = production_runner(&signer, dir.path(), model, metrics).unwrap();
    worker
        .enqueue(100, "model".into(), request, key, signed(&signer, binding))
        .unwrap();
    let result = worker.poll_and_execute(101).unwrap();
    assert!(!result.metrics_flush_acknowledged);
    assert!(matches!(
        &result.poll.outcomes[0].result,
        Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
    ));
    assert_eq!(worker.pending(), 0);
    assert!(!worker.production_metrics_ready());
    assert!(matches!(
        worker.poll_and_execute(102),
        Err(BatchWorkerErrorV1::MetricsUnavailable)
    ));
}

#[test]
fn cutover_without_explicit_queue_invalidation_is_denied_before_model_effect() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[39; 32]);
    let (model, request, key) = fixture_request();
    let frontier = Arc::new(MutableScopeFrontier::new(&key));
    let mut worker = production_runner_with_frontier(
        &signer,
        dir.path(),
        model,
        Arc::new(RecordedSink::default()),
        frontier.clone(),
    )
    .unwrap();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    worker
        .enqueue(100, "model".into(), request, key, signed(&signer, binding))
        .unwrap();

    frontier.cut.lock().unwrap().route_fence += 1;
    let polled = worker.poll_and_execute(101).unwrap();
    assert_eq!(polled.poll.outcomes.len(), 1);
    assert!(matches!(
        &polled.poll.outcomes[0].result,
        Err(BatchWorkerErrorV1::ScopeFenced)
    ));
    assert!(polled.metrics_flush_acknowledged);
    assert_eq!(worker.pending(), 0);
}

#[test]
fn stale_scope_is_rejected_on_production_enqueue() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[41; 32]);
    let (model, request, key) = fixture_request();
    let frontier = Arc::new(MutableScopeFrontier::new(&key));
    frontier.cut.lock().unwrap().route_fence += 1;
    let mut worker = production_runner_with_frontier(
        &signer,
        dir.path(),
        model,
        Arc::new(RecordedSink::default()),
        frontier,
    )
    .unwrap();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    assert_eq!(
        worker.enqueue(100, "model".into(), request, key, signed(&signer, binding)),
        Err(BatchWorkerErrorV1::ScopeFenced)
    );
    assert_eq!(worker.pending(), 0);
}

#[test]
fn wrong_loaded_model_id_fails_before_consuming_valid_signed_nonce() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[69; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let grant = signed(&signer, binding);
    let mut worker = runner(&signer, dir.path(), model);
    assert_eq!(
        worker.enqueue(
            100,
            "wrong-model-id".into(),
            request.clone(),
            key.clone(),
            grant.clone(),
        ),
        Err(BatchWorkerErrorV1::InvalidBinding)
    );
    assert_eq!(worker.pending(), 0);
    worker
        .enqueue(100, "model".into(), request, key, grant)
        .unwrap();
    assert!(
        worker.poll_and_execute(101).unwrap().outcomes[0]
            .result
            .is_ok()
    );
}

#[test]
fn detached_batch_features_preserve_final_use_and_reject_mutation() {
    let (_, mut request, key) = fixture_request();
    let frozen_features = request.feature_vector_q24.clone();
    let expected = neuron_batch_final_use_binding_v1("worker-one", &key, &request)
        .expect("original full feature binding");
    // Queued requests store only metadata; the signed Q24 vector lives in an
    // immutable shared buffer until final-use and must not be cloned to hash.
    request.feature_vector_q24.clear();
    let detached = neuron_batch_final_use_binding_with_slice_v1(
        "worker-one",
        &key,
        &request,
        &frozen_features,
    )
    .expect("borrowed feature binding");
    assert_eq!(detached, expected);

    let mut changed = frozen_features;
    changed[0] += 1;
    assert_eq!(
        neuron_batch_final_use_binding_with_slice_v1("worker-one", &key, &request, &changed,),
        Err(BatchWorkerErrorV1::InvalidBinding),
        "changed shared Q24 bytes must never reuse the original signed grant",
    );
}

#[test]
fn signed_worker_emits_admission_batch_and_terminal_metrics() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[23; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let captured = Arc::new(RecordedSink::default());
    let mut worker = runner(&signer, dir.path(), model).with_metric_sink(captured.clone());
    worker
        .enqueue(100, "model".into(), request, key, signed(&signer, binding))
        .unwrap();
    assert!(
        worker.poll_and_execute(101).unwrap().outcomes[0]
            .result
            .is_ok()
    );
    let events = captured.0.lock().unwrap();
    assert_eq!(events.len(), 3);
    assert_eq!(events[0].phase, PhaseMetricKindV1::Admission);
    assert_eq!(events[1].phase, PhaseMetricKindV1::Microbatch);
    assert_eq!(events[2].phase, PhaseMetricKindV1::NeuronFeature);
    assert!(events.iter().all(|event| event.succeeded));
    assert!(events.iter().all(|event| !event.scope_digest.is_zero()));
    assert!(events.iter().all(|event| !event.operation_digest.is_zero()));
}

#[test]
fn rejected_signature_records_failed_terminal_without_invoking_driver() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[25; 32]);
    let (model, request, key) = fixture_request();
    let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
    let mut grant = signed(&signer, binding);
    grant.signature[0] ^= 0x80;
    let captured = Arc::new(RecordedSink::default());
    let mut worker = runner(&signer, dir.path(), model).with_metric_sink(captured.clone());
    worker
        .enqueue(100, "model".into(), request, key, grant)
        .unwrap();
    let poll = worker.poll_and_execute(101).unwrap();
    assert!(matches!(
        &poll.outcomes[0].result,
        Err(BatchWorkerErrorV1::Authority)
    ));
    let events = captured.0.lock().unwrap();
    assert_eq!(events.len(), 3);
    assert!(events[0].succeeded);
    assert!(events[1].succeeded);
    assert!(!events[2].succeeded);
}

#[test]
fn signed_batch_rejects_authorization_quota_and_reservation_mutations() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[27; 32]);
    let (model, original, key) = fixture_request();
    let original_grant = || {
        signed(
            &signer,
            neuron_batch_final_use_binding_v1("worker-one", &key, &original).unwrap(),
        )
    };
    let mut worker = runner(&signer, dir.path(), model);

    let mut changed_quota = original.clone();
    changed_quota.authorization.maximum_tokens += 1;
    let mut changed_reservation_quota = original.clone();
    changed_reservation_quota
        .authorization
        .reservation_maximum_tokens += 1;
    let mut changed_reservation_model = original.clone();
    changed_reservation_model
        .authorization
        .reservation_model_digest = digest(b"other-model").to_string();

    for mutated in [
        changed_quota,
        changed_reservation_quota,
        changed_reservation_model,
    ] {
        assert_eq!(
            worker.enqueue(100, "model".into(), mutated, key.clone(), original_grant()),
            Err(BatchWorkerErrorV1::InvalidBinding)
        );
        assert_eq!(worker.pending(), 0);
    }

    // Failed comparisons cannot claim the signed one-shot nonce or poison
    // the original exact request. It is still admitted and executes once.
    worker
        .enqueue(
            100,
            "model".into(),
            original.clone(),
            key.clone(),
            original_grant(),
        )
        .unwrap();
    let poll = worker.poll_and_execute(101).unwrap();
    assert_eq!(poll.outcomes.len(), 1);
    assert_eq!(
        poll.outcomes[0].result.as_ref().unwrap().status,
        NeuronFeatureTerminalStatusV1::Succeeded
    );
}
