use super::*;
use crate::model_worker::DriverModelHandle;
use crate::model_worker::DriverNeuronFeatureObservation;
use crate::model_worker::DriverRunObservation;
use crate::model_worker::Error;
use crate::model_worker::ModelManifest;
use crate::model_worker::ResourceGrant;
use crate::model_worker::WorkerRequest;
use crate::model_worker::canonical_neuron_feature_payload_digest;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use crate::model_worker::NeuronFeatureBatchItemObservationV2;
use pretty_assertions::assert_eq;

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
        generation: Generation::new(3).unwrap(),
        route_fence: 2,
        authority_epoch: 9,
    };
    (model, request, key)
}

#[derive(Debug)]
struct FixtureScopeFrontier {
    model_digest: Digest32,
}
impl LiveNeuronScopeFrontierV1 for FixtureScopeFrontier {
    fn latest(&self, scope: &StableId) -> Result<LiveNeuronScopeBindingV1, BatchWorkerErrorV1> {
        if scope.as_str() != "scope" {
            return Err(BatchWorkerErrorV1::ScopeFenced);
        }
        Ok(LiveNeuronScopeBindingV1 {
            model_digest: self.model_digest,
            generation: Generation::new(3).unwrap(),
            route_fence: 2,
            authority_epoch: 9,
        })
    }
}

fn runner_with_driver<D: NeuronFeatureBatchDriver>(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
    driver: D,
    max_batch_size: usize,
) -> NativeProductionNeuronMicrobatchWorkerV1<D> {
    // FinalUseAuthority requires a private owner-controlled state directory.
    // Temp directory permissions vary with the runner and its inherited umask;
    // normalize the fixture rather than weakening the production owner gate.
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(directory, std::fs::Permissions::from_mode(0o700))
            .expect("private final-use fixture directory");
    }
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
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
    let model_digest = Digest32::from_str(&model.model_digest).unwrap();
    let mut worker = InferenceWorker::new(100, "worker-one".into(), 3, grant, driver).unwrap();
    worker.load_model(100, model).unwrap();
    let mut owner = NativeProductionNeuronMicrobatchWorkerV1::new(
        worker,
        authority,
        MicrobatchLimitsV1 {
            max_pending: 10,
            max_batch_size,
            max_lanes_per_poll: 4,
            max_wait_ms: 5,
        },
        Arc::new(FixtureScopeFrontier { model_digest }),
    )
    .unwrap();
    owner
        .fence_scope(
            &StableId::new("scope").unwrap(),
            Generation::new(3).unwrap(),
            2,
            9,
        )
        .unwrap();
    owner
}

fn runner(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
) -> NativeProductionNeuronMicrobatchWorkerV1<Driver> {
    runner_with_driver(signing_key, directory, model, Driver, 1)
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
        not_before_unix_ms: now.saturating_sub(1000),
        expires_at_unix_ms: now + 30_000,
    };
    let signature = signing_key
        .sign(&grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    SignedFinalUseGrant { grant, signature }
}

fn signed_member(
    signer: &SigningKey,
    binding: FinalUseBinding,
    grant_id: &str,
    nonce: u8,
) -> SignedFinalUseGrant {
    let mut signed = signed(signer, binding);
    signed.grant.grant_id = grant_id.to_owned();
    signed.grant.nonce = [nonce; 32];
    signed.signature = signer
        .sign(&signed.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    signed
}

fn second_request(first: &NeuronFeatureRequest) -> NeuronFeatureRequest {
    let mut next = first.clone();
    next.authorization.request_id = "req-two".into();
    next.authorization.reservation_id = "reservation-two".into();
    next
}

impl NeuronFeatureBatchDriver for Driver {
    fn run_neuron_features_batch(
        &mut self,
        _handle: &DriverModelHandle,
        _requests: &[NeuronFeatureRequest],
    ) -> Result<Vec<NeuronFeatureBatchItemObservationV2>, Error> {
        Err(Error::FeatureContract)
    }
}

#[derive(Debug, Default)]
struct CapturedMetrics(std::sync::Mutex<Vec<PhaseMetricEventV1>>);

impl PhaseMetricSinkV1 for CapturedMetrics {
    fn record(
        &self,
        event: PhaseMetricEventV1,
    ) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        self.0.lock().unwrap().push(event);
        Ok(())
    }

    fn healthy(&self) -> bool {
        true
    }

    fn flush(&self) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        Ok(())
    }
}

#[derive(Clone)]
struct NativeTestDriver {
    invocations: Arc<std::sync::atomic::AtomicUsize>,
    truncate_outputs: bool,
    reorder_outputs: bool,
}

impl ModelDriver for NativeTestDriver {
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

impl NeuronFeatureDriver for NativeTestDriver {
    fn run_neuron_features(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error> {
        Driver.run_neuron_features(handle, request)
    }
}

impl NeuronFeatureBatchDriver for NativeTestDriver {
    fn run_neuron_features_batch(
        &mut self,
        _handle: &DriverModelHandle,
        requests: &[NeuronFeatureRequest],
    ) -> Result<Vec<NeuronFeatureBatchItemObservationV2>, Error> {
        self.invocations
            .fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        let mut observed: Vec<_> = requests
            .iter()
            .map(|request| {
                let drive_q24 = vec![1 << 24; request.expected_output_width];
                let prediction_q24 = vec![0; request.expected_output_width];
                // Current V2 accounts each row's independently allocated outputs.
                // Report the two actual Vec capacities, not the original fixture's
                // shared synthetic 2048-byte batch peak.
                let transient_allocation_bytes = u64::try_from(
                    drive_q24
                        .capacity()
                        .checked_add(prediction_q24.capacity())
                        .unwrap()
                        .checked_mul(std::mem::size_of::<i64>())
                        .unwrap(),
                )
                .unwrap();
                NeuronFeatureBatchItemObservationV2 {
                    request_id: request.authorization.request_id.clone(),
                    payload_digest: request.authorization.payload_digest.clone(),
                    feature: DriverNeuronFeatureObservation {
                        terminal_observed: true,
                        succeeded: true,
                        encoder_digest: request.encoder_digest.clone(),
                        head_digest: request.head_digest.clone(),
                        drive_q24,
                        prediction_q24,
                        observed_memory_bytes: 1024,
                        transient_allocation_bytes,
                        queue_age_micros: 8,
                        latency_micros: 13,
                    },
                }
            })
            .collect();
        if self.reorder_outputs {
            observed.reverse();
        }
        if self.truncate_outputs {
            observed.pop();
        }
        Ok(observed)
    }
}

#[cfg(unix)]
#[derive(Clone)]
struct CountingScalarDriver(Arc<std::sync::atomic::AtomicUsize>);

#[cfg(unix)]
impl ModelDriver for CountingScalarDriver {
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

#[cfg(unix)]
impl NeuronFeatureDriver for CountingScalarDriver {
    fn run_neuron_features(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error> {
        self.0.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        Driver.run_neuron_features(handle, request)
    }
}

#[cfg(unix)]
impl NeuronFeatureBatchDriver for CountingScalarDriver {
    fn run_neuron_features_batch(
        &mut self,
        _handle: &DriverModelHandle,
        _requests: &[NeuronFeatureRequest],
    ) -> Result<Vec<NeuronFeatureBatchItemObservationV2>, Error> {
        Err(Error::FeatureContract)
    }
}

#[cfg(unix)]
#[test]
fn signed_native_batch_success_is_fsynced_in_original_evidence_wal_before_publication() {
    let dir = tempfile::tempdir().unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    }
    let final_use_dir = dir.path().join("final-use");
    std::fs::create_dir(&final_use_dir).unwrap();
    let wal = dir.path().join("native-batch-evidence.wal");
    let sink = Arc::new(
        codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1::open(
            &wal, 32, 32, 60_000,
        )
        .unwrap(),
    );
    let signer = SigningKey::from_bytes(&[115; 32]);
    let (model, first, key) = fixture_request();
    let second = second_request(&first);
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let backend = NativeTestDriver {
        invocations: calls.clone(),
        truncate_outputs: false,
        reorder_outputs: false,
    };
    {
        let mut worker = runner_with_driver(&signer, &final_use_dir, model, backend, 2)
            .with_metric_sink(sink.clone());
        assert!(!worker.production_metrics_ready());
        assert!(worker.flush_production_metrics());
        for (i, request) in [first, second].into_iter().enumerate() {
            let binding =
                neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
            worker
                .enqueue(
                    100,
                    "model".into(),
                    request,
                    key.clone(),
                    signed_member(
                        &signer,
                        binding,
                        &format!("physical-evidence-{i}"),
                        u8::try_from(i).unwrap() + 116,
                    ),
                )
                .unwrap();
        }
        let result = worker.poll_and_execute(101).unwrap();
        assert_eq!(result.outcomes.len(), 2);
        assert!(result.outcomes.iter().all(|item| matches!(
            &item.result,
            Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
        )));
        assert_eq!(calls.load(std::sync::atomic::Ordering::SeqCst), 1);
        assert_eq!(worker.pending(), 0);
        // Signed publication waits for the real WAL fsync ACK.
        assert!(worker.production_metrics_ready());
        assert_eq!(sink.status().persisted_rows, 6);
        let frontier = sink.read_local_frontier().unwrap();
        assert_eq!(frontier.committed_rows, 6);
        assert_eq!(frontier.sequence, 1);
        assert_ne!(frontier.head_digest, Digest32::ZERO);
    }
    drop(sink);
    let reopened =
        codex_hepta_evidence::metrics_group_commit::MetricsGroupCommitV1::open(&wal)
            .unwrap();
    assert_eq!(reopened.committed_rows(), 6);
    assert_eq!(reopened.committed_groups(), 1);
}

#[cfg(unix)]
#[test]
fn real_wal_truncation_after_signed_scalar_effect_withholds_followup_success() {
    let dir = tempfile::tempdir().unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    }
    let final_use_dir = dir.path().join("final-use");
    std::fs::create_dir(&final_use_dir).unwrap();
    let wal = dir.path().join("scalar-evidence.wal");
    let sink = Arc::new(
        codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1::open(
            &wal, 32, 32, 60_000,
        )
        .unwrap(),
    );
    let signer = SigningKey::from_bytes(&[118; 32]);
    let (model, first, key) = fixture_request();
    let second = second_request(&first);
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let mut worker = runner_with_driver(
        &signer,
        &final_use_dir,
        model,
        CountingScalarDriver(calls.clone()),
        1,
    )
    .with_metric_sink(sink.clone());
    let first_binding = neuron_batch_final_use_binding_v1("worker-one", &key, &first).unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            first,
            key.clone(),
            signed_member(&signer, first_binding, "original-first", 119),
        )
        .unwrap();
    let first_result = worker.poll_and_execute(106).unwrap();
    assert_eq!(first_result.outcomes.len(), 1);
    assert!(first_result.outcomes[0].result.is_ok());
    assert_eq!(sink.read_local_frontier().unwrap().committed_rows, 3);
    assert_eq!(calls.load(std::sync::atomic::Ordering::SeqCst), 1);

    // Deliberate test-only same-inode truncation after the first fsync.
    // Queue acceptance must never certify the later signed physical effect.
    std::fs::OpenOptions::new()
        .write(true)
        .open(&wal)
        .unwrap()
        .set_len(0)
        .unwrap();
    let second_binding =
        neuron_batch_final_use_binding_v1("worker-one", &key, &second).unwrap();
    worker
        .enqueue(
            107,
            "model".into(),
            second,
            key,
            signed_member(&signer, second_binding, "original-second", 120),
        )
        .unwrap();
    let second_result = worker.poll_and_execute(112).unwrap();
    assert_eq!(second_result.outcomes.len(), 1);
    assert!(matches!(
        &second_result.outcomes[0].result,
        Err(BatchWorkerErrorV1::TerminalTelemetryIndeterminate)
    ));
    assert_eq!(calls.load(std::sync::atomic::Ordering::SeqCst), 2);
    assert_eq!(worker.pending(), 0);
    assert!(!sink.healthy());
    assert!(!worker.production_metrics_ready());
}

#[test]
fn completed_signed_effect_cannot_switch_to_a_fresh_evidence_writer() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[97; 32]);
    let (model, first, key) = fixture_request();
    let second = second_request(&first);
    let first_binding = neuron_batch_final_use_binding_v1("worker-one", &key, &first).unwrap();
    let original = Arc::new(CapturedMetrics::default());
    let replacement = Arc::new(CapturedMetrics::default());
    let mut worker = runner(&signer, dir.path(), model).with_metric_sink(original.clone());
    assert!(!worker.production_metrics_ready());
    assert!(worker.flush_production_metrics());
    assert!(worker.production_metrics_ready());
    worker
        .enqueue(
            100,
            "model".into(),
            first,
            key.clone(),
            signed(&signer, first_binding),
        )
        .unwrap();
    let completed = worker.poll_and_execute(106).unwrap();
    assert_eq!(completed.outcomes.len(), 1);
    assert!(completed.outcomes[0].result.is_ok());
    assert_eq!(original.0.lock().unwrap().len(), 3);
    assert_eq!(worker.pending(), 0);

    // Replacing the Evidence journal cannot erase a completed effect's
    // provenance. No second signed nonce may be claimed after this violation.
    assert_eq!(
        worker.bind_metric_sink(replacement.clone()),
        Err(BatchWorkerErrorV1::MetricsUnavailable)
    );
    assert!(!worker.production_metrics_ready());
    let second_binding = neuron_batch_final_use_binding_v1("worker-one", &key, &second).unwrap();
    assert_eq!(
        worker.enqueue(
            107,
            "model".into(),
            second,
            key,
            signed_member(&signer, second_binding, "denied-after-writer-swap", 98),
        ),
        Err(BatchWorkerErrorV1::MetricsUnavailable)
    );
    assert_eq!(worker.pending(), 0);
    let recorded = original.0.lock().unwrap();
    assert_eq!(recorded.len(), 4);
    assert_eq!(recorded[3].phase, PhaseMetricKindV1::Admission);
    assert!(!recorded[3].succeeded);
    assert_eq!(
        recorded
            .iter()
            .filter(|row| row.phase == PhaseMetricKindV1::NeuronFeature)
            .count(),
        1
    );
    drop(recorded);
    assert!(replacement.0.lock().unwrap().is_empty());
}

#[derive(Debug)]
struct TwoScopeFixtureFrontier {
    model_digest: Digest32,
}

impl LiveNeuronScopeFrontierV1 for TwoScopeFixtureFrontier {
    fn latest(&self, scope: &StableId) -> Result<LiveNeuronScopeBindingV1, BatchWorkerErrorV1> {
        let route_fence = match scope.as_str() {
            "scope" => 2,
            "different-scope" => 18,
            _ => return Err(BatchWorkerErrorV1::ScopeFenced),
        };
        Ok(LiveNeuronScopeBindingV1 {
            model_digest: self.model_digest,
            generation: Generation::new(3).unwrap(),
            route_fence,
            authority_epoch: 9,
        })
    }
}

fn runner_with_two_scopes<D: NeuronFeatureBatchDriver>(
    signing_key: &SigningKey,
    directory: &std::path::Path,
    model: ModelManifest,
    driver: D,
    max_batch_size: usize,
) -> NativeProductionNeuronMicrobatchWorkerV1<D> {
    let model_digest = Digest32::from_str(&model.model_digest).unwrap();
    let mut owner = runner_with_driver(signing_key, directory, model, driver, max_batch_size);
    // Both scope frontiers belong to the fixture before admission. They are
    // independent of the caller's queued key and retain the live-reader gate.
    owner.frontier = Arc::new(TwoScopeFixtureFrontier { model_digest });
    owner
        .fence_scope(
            &StableId::new("different-scope").unwrap(),
            Generation::new(3).unwrap(),
            18,
            9,
        )
        .unwrap();
    owner
}

#[test]
fn native_batch_dispatches_one_backend_call_with_two_signed_receipts_and_six_metrics() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[35; 32]);
    let (model, first, key) = fixture_request();
    let second = second_request(&first);
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let metrics = Arc::new(CapturedMetrics::default());
    let driver = NativeTestDriver {
        invocations: calls.clone(),
        truncate_outputs: false,
        reorder_outputs: false,
    };
    let mut worker =
        runner_with_driver(&signer, dir.path(), model, driver, 2).with_metric_sink(metrics.clone());
    let one = neuron_batch_final_use_binding_v1("worker-one", &key, &first).unwrap();
    let two = neuron_batch_final_use_binding_v1("worker-one", &key, &second).unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            first,
            key.clone(),
            signed_member(&signer, one, "grant-1", 41),
        )
        .unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            second,
            key,
            signed_member(&signer, two, "grant-2", 42),
        )
        .unwrap();
    let observed = worker.poll_and_execute(101).unwrap();
    assert_eq!(observed.outcomes.len(), 2);
    assert_eq!(calls.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert_eq!(worker.pending(), 0);
    assert!(observed.outcomes.iter().all(|item| matches!(&item.result, Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded)));
    let events = metrics.0.lock().unwrap();
    assert_eq!(events.len(), 6);
    for phase in [
        PhaseMetricKindV1::Admission,
        PhaseMetricKindV1::Microbatch,
        PhaseMetricKindV1::NeuronFeature,
    ] {
        assert_eq!(
            events.iter().filter(|sample| sample.phase == phase).count(),
            2
        );
    }
}

#[test]
fn native_three_member_batch_preserves_distinct_signed_nonces_and_metrics() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[35; 32]);
    let (model, first, key) = fixture_request();
    let invocations = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let metrics = Arc::new(CapturedMetrics::default());
    let driver = NativeTestDriver {
        invocations: invocations.clone(),
        truncate_outputs: false,
        reorder_outputs: false,
    };
    let mut worker =
        runner_with_driver(&signer, dir.path(), model, driver, 3).with_metric_sink(metrics.clone());
    for index in 0_u8..3 {
        let mut request = first.clone();
        request.authorization.request_id = format!("batch-three-request-{index}");
        request.authorization.reservation_id = format!("batch-three-reservation-{index}");
        let binding = neuron_batch_final_use_binding_v1("worker-one", &key, &request).unwrap();
        let grant = signed_member(
            &signer,
            binding,
            &format!("batch-three-grant-{index}"),
            index + 71,
        );
        assert_eq!(grant.grant.nonce, [index + 71; 32]);
        worker
            .enqueue(100, "model".into(), request, key.clone(), grant)
            .unwrap();
    }
    let completed = worker.poll_and_execute(101).unwrap();
    assert_eq!(completed.outcomes.len(), 3);
    assert_eq!(completed.pending, 0);
    assert_eq!(invocations.load(std::sync::atomic::Ordering::SeqCst), 1);
    let unique = completed
        .outcomes
        .iter()
        .map(|item| item.request_id.clone())
        .collect::<BTreeSet<_>>();
    assert_eq!(unique.len(), 3);
    assert!(completed.outcomes.iter().all(|item| matches!(
        &item.result,
        Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
    )));
    let events = metrics.0.lock().unwrap();
    assert_eq!(events.len(), 9);
    for phase in [
        PhaseMetricKindV1::Admission,
        PhaseMetricKindV1::Microbatch,
        PhaseMetricKindV1::NeuronFeature,
    ] {
        assert_eq!(
            events
                .iter()
                .filter(|event| event.phase == phase && event.succeeded)
                .count(),
            3
        );
    }
}

#[test]
fn native_batch_coalesces_distinct_scopes_without_crossing_authority() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[61; 32]);
    let (model, first, first_key) = fixture_request();
    let second = second_request(&first);
    let mut other_key = first_key.clone();
    other_key.scope_id = StableId::new("different-scope").unwrap();
    other_key.route_fence = 18;
    let invocations = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let backend = NativeTestDriver {
        invocations: invocations.clone(),
        truncate_outputs: false,
        reorder_outputs: false,
    };
    let mut worker = runner_with_two_scopes(&signer, dir.path(), model, backend, 2)
        .with_metric_sink(Arc::new(CapturedMetrics::default()));
    let binding_a = neuron_batch_final_use_binding_v1("worker-one", &first_key, &first).unwrap();
    let binding_b = neuron_batch_final_use_binding_v1("worker-one", &other_key, &second).unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            first,
            first_key,
            signed_member(&signer, binding_a, "grant-a", 62),
        )
        .unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            second,
            other_key,
            signed_member(&signer, binding_b, "grant-b", 63),
        )
        .unwrap();
    let result = worker.poll_and_execute(106).unwrap();
    assert_eq!(result.outcomes.len(), 2);
    assert_eq!(invocations.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert!(result.outcomes.iter().all(|item| matches!(
        &item.result,
        Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
    )));
}

#[test]
fn native_batch_denies_all_effects_when_one_signature_is_invalid() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[37; 32]);
    let (model, first, key) = fixture_request();
    let second = second_request(&first);
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let driver = NativeTestDriver {
        invocations: calls.clone(),
        truncate_outputs: false,
        reorder_outputs: false,
    };
    let mut worker = runner_with_driver(&signer, dir.path(), model, driver, 2)
        .with_metric_sink(Arc::new(CapturedMetrics::default()));
    let one = neuron_batch_final_use_binding_v1("worker-one", &key, &first).unwrap();
    let two = neuron_batch_final_use_binding_v1("worker-one", &key, &second).unwrap();
    let mut malicious = signed_member(&signer, two, "grant-2", 44);
    malicious.signature[0] ^= 0x80;
    worker
        .enqueue(
            100,
            "model".into(),
            first,
            key.clone(),
            signed_member(&signer, one, "grant-1", 43),
        )
        .unwrap();
    worker
        .enqueue(100, "model".into(), second, key, malicious)
        .unwrap();
    let observed = worker.poll_and_execute(101).unwrap();
    assert_eq!(observed.outcomes.len(), 2);
    assert!(
        observed
            .outcomes
            .iter()
            .all(|item| matches!(item.result, Err(BatchWorkerErrorV1::Authority)))
    );
    assert_eq!(calls.load(std::sync::atomic::Ordering::SeqCst), 0);
    assert_eq!(worker.pending(), 0);
}

#[test]
fn native_batch_malformed_result_count_cannot_be_partially_committed() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[40; 32]);
    let (model, first, key) = fixture_request();
    let second = second_request(&first);
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let driver = NativeTestDriver {
        invocations: calls.clone(),
        truncate_outputs: true,
        reorder_outputs: false,
    };
    let mut worker = runner_with_driver(&signer, dir.path(), model, driver, 2)
        .with_metric_sink(Arc::new(CapturedMetrics::default()));
    let one = neuron_batch_final_use_binding_v1("worker-one", &key, &first).unwrap();
    let two = neuron_batch_final_use_binding_v1("worker-one", &key, &second).unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            first,
            key.clone(),
            signed_member(&signer, one, "grant-1", 47),
        )
        .unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            second,
            key,
            signed_member(&signer, two, "grant-2", 48),
        )
        .unwrap();
    let observed = worker.poll_and_execute(101).unwrap();
    assert_eq!(observed.outcomes.len(), 2);
    assert_eq!(calls.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert!(
        observed
            .outcomes
            .iter()
            .all(|item| matches!(item.result, Err(BatchWorkerErrorV1::Worker)))
    );
}

#[test]
fn native_batch_failed_backend_cannot_replay_consumed_grants_after_owner_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[51; 32]);
    let (model, first, key) = fixture_request();
    let second = second_request(&first);
    let one = neuron_batch_final_use_binding_v1("worker-one", &key, &first).unwrap();
    let two = neuron_batch_final_use_binding_v1("worker-one", &key, &second).unwrap();
    let first_grant = signed_member(&signer, one, "grant-1", 52);
    let second_grant = signed_member(&signer, two, "grant-2", 53);
    {
        let driver = NativeTestDriver {
            invocations: Arc::new(std::sync::atomic::AtomicUsize::new(0)),
            truncate_outputs: true,
            reorder_outputs: false,
        };
        let mut initial = runner_with_driver(&signer, dir.path(), model.clone(), driver, 2)
            .with_metric_sink(Arc::new(CapturedMetrics::default()));
        initial
            .enqueue(
                100,
                "model".into(),
                first.clone(),
                key.clone(),
                first_grant.clone(),
            )
            .unwrap();
        initial
            .enqueue(
                100,
                "model".into(),
                second.clone(),
                key.clone(),
                second_grant.clone(),
            )
            .unwrap();
        let failed = initial.poll_and_execute(101).unwrap();
        assert_eq!(failed.outcomes.len(), 2);
        assert!(
            failed
                .outcomes
                .iter()
                .all(|x| matches!(x.result, Err(BatchWorkerErrorV1::Worker)))
        );
    }
    // The authoritative nonce journal is reopened, not reset. Previously
    // signed grants cannot trigger a duplicate external effect.
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let driver = NativeTestDriver {
        invocations: calls.clone(),
        truncate_outputs: false,
        reorder_outputs: false,
    };
    let mut recovered = runner_with_driver(&signer, dir.path(), model, driver, 2)
        .with_metric_sink(Arc::new(CapturedMetrics::default()));
    recovered
        .enqueue(200, "model".into(), first, key.clone(), first_grant)
        .unwrap();
    recovered
        .enqueue(200, "model".into(), second, key, second_grant)
        .unwrap();
    let denied = recovered.poll_and_execute(201).unwrap();
    assert_eq!(denied.outcomes.len(), 2);
    assert!(
        denied
            .outcomes
            .iter()
            .all(|x| matches!(x.result, Err(BatchWorkerErrorV1::Authority)))
    );
    assert_eq!(calls.load(std::sync::atomic::Ordering::SeqCst), 0);
}

#[test]
fn native_batch_reordered_backend_results_are_denied_without_partial_receipts() {
    let dir = tempfile::tempdir().unwrap();
    let signer = SigningKey::from_bytes(&[57; 32]);
    let (model, first, key) = fixture_request();
    let second = second_request(&first);
    let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let driver = NativeTestDriver {
        invocations: calls.clone(),
        truncate_outputs: false,
        reorder_outputs: true,
    };
    let mut worker = runner_with_driver(&signer, dir.path(), model, driver, 2)
        .with_metric_sink(Arc::new(CapturedMetrics::default()));
    let one = neuron_batch_final_use_binding_v1("worker-one", &key, &first).unwrap();
    let two = neuron_batch_final_use_binding_v1("worker-one", &key, &second).unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            first,
            key.clone(),
            signed_member(&signer, one, "grant-1", 58),
        )
        .unwrap();
    worker
        .enqueue(
            100,
            "model".into(),
            second,
            key,
            signed_member(&signer, two, "grant-2", 59),
        )
        .unwrap();
    let observed = worker.poll_and_execute(101).unwrap();
    assert_eq!(observed.outcomes.len(), 2);
    assert_eq!(calls.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert!(
        observed
            .outcomes
            .iter()
            .all(|x| matches!(x.result, Err(BatchWorkerErrorV1::Worker)))
    );
}
