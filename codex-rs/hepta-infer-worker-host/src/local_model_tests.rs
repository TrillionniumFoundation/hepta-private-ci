use super::*;

use std::path::Path;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

#[derive(Debug)]
struct FixedClock(u64);

impl TrustedClock for FixedClock {
    fn now_ms(&self) -> Result<u64, LocalModelError> {
        Ok(self.0)
    }
}

#[derive(Debug)]
struct FakeDriver {
    resident_bytes: Arc<AtomicU64>,
    run_calls: AtomicUsize,
    load_calls: AtomicUsize,
    unload_calls: AtomicUsize,
    load_pending: AtomicBool,
    run_pending: AtomicBool,
    unload_pending: AtomicBool,
    terminal_unknown: AtomicBool,
    inspect_calls: AtomicUsize,
    unload_fails: AtomicBool,
    missing_usage: AtomicBool,
    fail_run_after_effect_once: AtomicBool,
    terminal: Mutex<BTreeMap<String, DriverExecutionObservation>>,
}

impl FakeDriver {
    fn new(resident_bytes: Arc<AtomicU64>) -> Self {
        Self {
            resident_bytes,
            run_calls: AtomicUsize::new(0),
            load_calls: AtomicUsize::new(0),
            unload_calls: AtomicUsize::new(0),
            load_pending: AtomicBool::new(false),
            run_pending: AtomicBool::new(false),
            unload_pending: AtomicBool::new(false),
            terminal_unknown: AtomicBool::new(false),
            inspect_calls: AtomicUsize::new(0),
            unload_fails: AtomicBool::new(false),
            missing_usage: AtomicBool::new(false),
            fail_run_after_effect_once: AtomicBool::new(false),
            terminal: Mutex::new(BTreeMap::new()),
        }
    }

    fn observation(
        &self,
        operation_id: &str,
        handle: &AttestedModelHandle,
        input: &VerifiedInput,
        cancellation: &CancellationToken,
    ) -> DriverExecutionObservation {
        let cancelled = cancellation.is_cancelled();
        let mut observed = DriverExecutionObservation {
            operation_id: operation_id.to_string(),
            handle_id: handle.handle_id().to_string(),
            model_digest: handle.manifest().manifest().model_digest.clone(),
            input_digest: input.digest().to_string(),
            terminal_observed: true,
            terminal_status: Some(if cancelled {
                DriverTerminalStatus::Cancelled
            } else {
                DriverTerminalStatus::Succeeded
            }),
            output_digest: if cancelled {
                None
            } else {
                Some("c".repeat(64))
            },
            consumed_tokens: Some(if cancelled { 0 } else { 4 }),
            usage_units: if self.missing_usage.load(Ordering::SeqCst) {
                None
            } else {
                Some(if cancelled { 0 } else { 7 })
            },
            observed_transient_bytes: 128,
        };
        if self.terminal_unknown.load(Ordering::SeqCst) {
            observed.terminal_observed = false;
            observed.terminal_status = None;
            observed.output_digest = None;
        }
        observed
    }
}

impl LocalModelDriver for FakeDriver {
    fn load<'a>(
        &'a self,
        manifest: &'a VerifiedModelManifest,
        _grant: &'a VerifiedResourceGrant,
    ) -> DriverFuture<'a, DriverLoadedModel> {
        self.load_calls.fetch_add(1, Ordering::SeqCst);
        self.resident_bytes.store(1_024, Ordering::SeqCst);
        let result = DriverLoadedModel {
            handle_id: "handle.1".to_string(),
            model_digest: manifest.manifest().model_digest.clone(),
            device_id: manifest.manifest().device_id.clone(),
            device_lease_id: manifest.manifest().device_lease_id.clone(),
            observed_loaded_bytes: 1_024,
        };
        let pending = self.load_pending.load(Ordering::SeqCst);
        Box::pin(async move {
            if pending {
                std::future::pending::<()>().await;
            }
            Ok(result)
        })
    }

    fn run<'a>(
        &'a self,
        operation_id: &'a str,
        handle: &'a AttestedModelHandle,
        input: &'a VerifiedInput,
        _maximum_tokens: u32,
        cancellation: &'a CancellationToken,
        _deadline: Instant,
    ) -> DriverFuture<'a, DriverExecutionObservation> {
        self.run_calls.fetch_add(1, Ordering::SeqCst);
        let observation = self.observation(operation_id, handle, input, cancellation);
        self.terminal
            .lock()
            .expect("terminal map lock")
            .insert(operation_id.to_string(), observation.clone());
        let fail = self
            .fail_run_after_effect_once
            .swap(false, Ordering::SeqCst);
        let pending = self.run_pending.load(Ordering::SeqCst);
        Box::pin(async move {
            if pending {
                std::future::pending::<()>().await;
            }
            if fail {
                Err(LocalModelError::Driver(
                    "lost acknowledgement after effect entry".to_string(),
                ))
            } else {
                Ok(observation)
            }
        })
    }

    fn inspect<'a>(&'a self, operation_id: &'a str) -> DriverFuture<'a, DriverReconciliation> {
        self.inspect_calls.fetch_add(1, Ordering::SeqCst);
        let result = self
            .terminal
            .lock()
            .expect("terminal map lock")
            .get(operation_id)
            .cloned()
            .map_or(
                DriverReconciliation::NotFound,
                DriverReconciliation::Terminal,
            );
        Box::pin(async move { Ok(result) })
    }

    fn unload<'a>(
        &'a self,
        _handle: &'a AttestedModelHandle,
    ) -> DriverFuture<'a, DriverUnloadObservation> {
        self.unload_calls.fetch_add(1, Ordering::SeqCst);
        let fails = self.unload_fails.load(Ordering::SeqCst);
        if !fails {
            self.resident_bytes.store(0, Ordering::SeqCst);
        }
        let pending = self.unload_pending.load(Ordering::SeqCst);
        Box::pin(async move {
            if pending {
                std::future::pending::<()>().await;
            }
            if fails {
                Err(LocalModelError::Driver("unload failed".to_string()))
            } else {
                Ok(DriverUnloadObservation {
                    terminal_observed: true,
                    released: true,
                })
            }
        })
    }
}

#[derive(Debug)]
struct FakeObserver {
    resident_bytes: Arc<AtomicU64>,
    fenced: AtomicBool,
}

impl FakeObserver {
    fn new(resident_bytes: Arc<AtomicU64>) -> Self {
        Self {
            resident_bytes,
            fenced: AtomicBool::new(false),
        }
    }

    fn observation(&self, handle_id: &str, generation: u64) -> TrustedResourceObservation {
        TrustedResourceObservation {
            handle_id: handle_id.to_string(),
            worker_generation: generation,
            device_id: "gpu.0".to_string(),
            device_lease_id: "device-lease.1".to_string(),
            resident_bytes: self.resident_bytes.load(Ordering::SeqCst),
            generation_fenced: self.fenced.load(Ordering::SeqCst),
            evidence_digest: "d".repeat(64),
        }
    }
}

impl TrustedResourceObserver for FakeObserver {
    fn attest_loaded(
        &self,
        _manifest: &VerifiedModelManifest,
        loaded: &DriverLoadedModel,
        worker_generation: u64,
    ) -> Result<TrustedResourceObservation, LocalModelError> {
        Ok(self.observation(&loaded.handle_id, worker_generation))
    }

    fn observe_handle(
        &self,
        handle: &AttestedModelHandle,
    ) -> Result<TrustedResourceObservation, LocalModelError> {
        Ok(self.observation(handle.handle_id(), handle.worker_generation()))
    }
}

fn signed_grant(
    maximum_aggregate_memory_bytes: u64,
) -> (ResourceGrantVerifier, VerifiedResourceGrant) {
    let signer = SigningKey::from_bytes(&[7; 32]);
    let verifier = ResourceGrantVerifier::new(
        "issuer.1".to_string(),
        signer.verifying_key().to_bytes(),
        9,
        1,
        "e".repeat(64),
        BTreeSet::new(),
    )
    .expect("verifier");
    let claims = ResourceGrantClaimsV1 {
        issuer_id: "issuer.1".to_string(),
        grant_id: "grant.1".to_string(),
        nonce: "nonce.1".to_string(),
        authority_epoch: 9,
        revocation_revision: 1,
        revocation_head_digest: "e".repeat(64),
        issued_at_ms: 900,
        not_before_ms: 900,
        expires_at_ms: 10_000,
        worker_id: "worker.1".to_string(),
        worker_generation: 3,
        model_id: "model.1".to_string(),
        model_digest: "1".repeat(64),
        weights_digest: "2".repeat(64),
        tokenizer_digest: "3".repeat(64),
        preprocessor_digest: "4".repeat(64),
        quantization_digest: "5".repeat(64),
        runtime_digest: "6".repeat(64),
        device_id: "gpu.0".to_string(),
        device_lease_id: "device-lease.1".to_string(),
        maximum_aggregate_memory_bytes,
        maximum_transient_memory_bytes: maximum_aggregate_memory_bytes.min(1_024),
        maximum_concurrent_requests: 2,
        maximum_tokens_per_request: 128,
        maximum_usage_units: 1_000,
        semantic_digest: String::new(),
    }
    .with_computed_semantic_digest();
    let signed = SignedResourceGrantV1 {
        signature: signer.sign(&claims.signing_bytes()).to_bytes(),
        claims,
    };
    let verified = verifier
        .verify(1_000, "worker.1", 3, &signed)
        .expect("verified grant");
    (verifier, verified)
}

fn manifest() -> ModelManifestV1 {
    ModelManifestV1 {
        model_id: "model.1".to_string(),
        model_digest: "1".repeat(64),
        weights_digest: "2".repeat(64),
        tokenizer_digest: "3".repeat(64),
        preprocessor_digest: "4".repeat(64),
        quantization_digest: "5".repeat(64),
        runtime_digest: "6".repeat(64),
        device_id: "gpu.0".to_string(),
        device_lease_id: "device-lease.1".to_string(),
        declared_weight_bytes: 1_024,
        maximum_tokens: 128,
        semantic_digest: String::new(),
    }
    .with_computed_semantic_digest()
}

fn verified_input() -> VerifiedInput {
    let bytes = b"verified local input".to_vec();
    let expected = digest(&bytes);
    VerifiedInput::verify(bytes, &expected, 4_096).expect("verified input")
}

fn request(id: &str, input: &VerifiedInput) -> LocalRunRequest {
    LocalRunRequest {
        request_id: id.to_string(),
        input_digest: input.digest().to_string(),
        maximum_tokens: 64,
        maximum_usage_units: 100,
        maximum_transient_memory_bytes: 256,
        deadline_ms: 9_000,
    }
}

fn worker(
    path: &Path,
    grant: VerifiedResourceGrant,
    driver: Arc<FakeDriver>,
    observer: Arc<FakeObserver>,
) -> LocalModelWorker {
    LocalModelWorker::new(
        "worker.1".to_string(),
        3,
        grant,
        driver,
        observer,
        Arc::new(FixedClock(1_000)),
        DurableInferenceControl::open(path, 64).expect("control journal"),
    )
    .expect("local worker")
}

#[test]
fn forged_signature_and_later_revocation_fail_closed() {
    let signer = SigningKey::from_bytes(&[8; 32]);
    let verifier = ResourceGrantVerifier::new(
        "issuer.2".to_string(),
        signer.verifying_key().to_bytes(),
        4,
        1,
        "a".repeat(64),
        BTreeSet::new(),
    )
    .expect("verifier");
    let mut claims = ResourceGrantClaimsV1 {
        issuer_id: "issuer.2".to_string(),
        grant_id: "grant.2".to_string(),
        nonce: "nonce.2".to_string(),
        authority_epoch: 4,
        revocation_revision: 1,
        revocation_head_digest: "a".repeat(64),
        issued_at_ms: 1,
        not_before_ms: 1,
        expires_at_ms: 10_000,
        worker_id: "worker.2".to_string(),
        worker_generation: 2,
        model_id: "model.2".to_string(),
        model_digest: "1".repeat(64),
        weights_digest: "2".repeat(64),
        tokenizer_digest: "3".repeat(64),
        preprocessor_digest: "4".repeat(64),
        quantization_digest: "5".repeat(64),
        runtime_digest: "6".repeat(64),
        device_id: "gpu.2".to_string(),
        device_lease_id: "device-lease.2".to_string(),
        maximum_aggregate_memory_bytes: 2_048,
        maximum_transient_memory_bytes: 512,
        maximum_concurrent_requests: 1,
        maximum_tokens_per_request: 64,
        maximum_usage_units: 100,
        semantic_digest: String::new(),
    }
    .with_computed_semantic_digest();
    let signature = signer.sign(&claims.signing_bytes()).to_bytes();
    let verified = verifier
        .verify(
            100,
            "worker.2",
            2,
            &SignedResourceGrantV1 {
                claims: claims.clone(),
                signature,
            },
        )
        .expect("valid signed grant");
    let mut forged = signature;
    forged[0] ^= 1;
    assert!(matches!(
        verifier.verify(
            100,
            "worker.2",
            2,
            &SignedResourceGrantV1 {
                claims: claims.clone(),
                signature: forged,
            }
        ),
        Err(LocalModelError::InvalidSignature)
    ));
    verifier
        .update_revocations(
            4,
            2,
            "b".repeat(64),
            BTreeSet::from([claims.grant_id.clone()]),
        )
        .expect("advance revocations");
    assert_eq!(
        verified.validate_current(101),
        Err(LocalModelError::GrantRevoked)
    );
    claims.revocation_revision = 0;
    assert!(matches!(
        verifier.verify(
            100,
            "worker.2",
            2,
            &SignedResourceGrantV1 { claims, signature }
        ),
        Err(LocalModelError::RevocationRollback)
    ));
}

#[test]
fn aggregate_load_reservation_is_atomic_and_bounded() {
    let (_verifier, grant) = signed_grant(100);
    let resources = ResourceManager::new(&grant);
    let first = resources
        .reserve_load("model.a", 60)
        .expect("first reservation");
    assert!(matches!(
        resources.reserve_load("model.b", 50),
        Err(LocalModelError::ResourceCapacity)
    ));
    drop(first);
    assert_eq!(
        resources.snapshot().expect("snapshot").reserved_load_bytes,
        0
    );
}

#[tokio::test]
async fn exact_duplicate_returns_durable_receipt_without_second_run() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("local.journal");
    let (_verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    let observer = Arc::new(FakeObserver::new(resident));
    let worker = worker(&path, grant, Arc::clone(&driver), observer);
    worker.load_model(manifest()).await.expect("load");
    let input = verified_input();
    let run_request = request("request.duplicate", &input);
    let first = worker
        .run(
            "model.1",
            run_request.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await
        .expect("first run");
    assert_eq!(first.state, LocalExecutionState::Completed);
    let duplicate = worker
        .run("model.1", run_request, input, &CancellationToken::new())
        .await
        .expect("duplicate");
    assert_eq!(duplicate.state, LocalExecutionState::Completed);
    assert!(duplicate.replayed_from_journal);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn missing_usage_stays_pending_and_is_never_inferred_as_zero() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("usage.journal");
    let (_verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    driver.missing_usage.store(true, Ordering::SeqCst);
    let observer = Arc::new(FakeObserver::new(resident));
    let worker = worker(&path, grant, Arc::clone(&driver), observer);
    worker.load_model(manifest()).await.expect("load");
    let input = verified_input();
    let run_request = request("request.usage", &input);
    let first = worker
        .run(
            "model.1",
            run_request.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await
        .expect("first run");
    assert_eq!(first.state, LocalExecutionState::UsagePending);
    assert_eq!(first.usage_units, None);
    let second = worker
        .run(
            "model.1",
            run_request.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await
        .expect("reconcile");
    assert_eq!(second.state, LocalExecutionState::UsagePending);
    assert_eq!(second.usage_units, None);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 1);
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert_eq!(snapshot.active_requests, 0);
    assert_eq!(snapshot.reserved_transient_bytes, 0);
    assert!(!snapshot.fenced);
    assert!(matches!(
        worker.unload_model("model.1").await,
        Err(LocalModelError::ResourceState)
    ));
    assert_eq!(driver.unload_calls.load(Ordering::SeqCst), 0);
    driver
        .terminal
        .lock()
        .expect("observations")
        .get_mut(&run_request.request_id)
        .expect("original operation")
        .usage_units = Some(7);
    let settled = worker
        .run("model.1", run_request, input, &CancellationToken::new())
        .await
        .expect("settle exact delayed usage");
    assert_eq!(settled.state, LocalExecutionState::Completed);
    assert_eq!(settled.usage_units, Some(7));
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 2);
    worker
        .unload_model("model.1")
        .await
        .expect("unload after settlement");
    assert_eq!(
        worker
            .resources()
            .snapshot()
            .expect("snapshot")
            .loaded_bytes,
        0
    );
}

#[tokio::test]
async fn lost_ack_reopens_through_inspect_without_driver_replay() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("reopen.journal");
    let (_verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    driver
        .fail_run_after_effect_once
        .store(true, Ordering::SeqCst);
    let observer = Arc::new(FakeObserver::new(Arc::clone(&resident)));
    let input = verified_input();
    let run_request = request("request.reopen", &input);
    {
        let first_worker = worker(
            &path,
            grant.clone(),
            Arc::clone(&driver),
            Arc::clone(&observer),
        );
        first_worker.load_model(manifest()).await.expect("load");
        let unknown = first_worker
            .run(
                "model.1",
                run_request.clone(),
                input.clone(),
                &CancellationToken::new(),
            )
            .await
            .expect("unknown result");
        assert_eq!(unknown.state, LocalExecutionState::Quarantined);
    }
    let reopened = worker(&path, grant, Arc::clone(&driver), observer);
    reopened.load_model(manifest()).await.expect("reload");
    let settled = reopened
        .run("model.1", run_request, input, &CancellationToken::new())
        .await
        .expect("inspect and settle");
    assert_eq!(settled.state, LocalExecutionState::Completed);
    assert!(settled.replayed_from_journal);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn unload_failure_retains_handle_as_zombie() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("unload.journal");
    let (_verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    driver.unload_fails.store(true, Ordering::SeqCst);
    let observer = Arc::new(FakeObserver::new(resident));
    let worker = worker(&path, grant, Arc::clone(&driver), observer);
    worker.load_model(manifest()).await.expect("load");
    assert!(worker.unload_model("model.1").await.is_err());
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert_eq!(
        snapshot.models.get("model.1"),
        Some(&ModelResourceState::Zombie)
    );
    assert_eq!(snapshot.loaded_bytes, 1_024);
    let input = verified_input();
    assert!(matches!(
        worker
            .run(
                "model.1",
                request("request.zombie", &input),
                input,
                &CancellationToken::new(),
            )
            .await,
        Err(LocalModelError::ResourceState)
    ));
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 0);
}

fn lifecycle_worker(path: &Path, capacity: u64) -> (LocalModelWorker, Arc<FakeDriver>) {
    let (_verifier, grant) = signed_grant(capacity);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    let observer = Arc::new(FakeObserver::new(resident));
    (worker(path, grant, Arc::clone(&driver), observer), driver)
}

fn poll_once_pending<F: Future>(future: Pin<&mut F>) {
    let mut context = std::task::Context::from_waker(std::task::Waker::noop());
    assert!(future.poll(&mut context).is_pending());
}

#[tokio::test]
async fn cancelled_load_future_keeps_unknown_reservation_and_fences_generation() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (worker, driver) = lifecycle_worker(&directory.path().join("load-cancel.journal"), 8_192);
    driver.load_pending.store(true, Ordering::SeqCst);
    let mut loading = Box::pin(worker.load_model(manifest()));
    poll_once_pending(loading.as_mut());
    assert_eq!(driver.load_calls.load(Ordering::SeqCst), 1);
    drop(loading);
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert!(snapshot.fenced);
    assert_eq!(snapshot.reserved_load_bytes, 1_024);
    assert_eq!(
        snapshot.models.get("model.1"),
        Some(&ModelResourceState::RepairRequired)
    );
    assert!(matches!(
        worker.load_model(manifest()).await,
        Err(LocalModelError::ResourceFenced)
    ));
    assert_eq!(driver.load_calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn cancelled_run_future_keeps_charge_until_exact_terminal_reconciliation() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (worker, driver) = lifecycle_worker(&directory.path().join("run-cancel.journal"), 8_192);
    worker.load_model(manifest()).await.expect("load");
    driver.run_pending.store(true, Ordering::SeqCst);
    let input = verified_input();
    let run_request = request("request.cancelled-future", &input);
    let cancellation = CancellationToken::new();
    let mut running =
        Box::pin(worker.run("model.1", run_request.clone(), input.clone(), &cancellation));
    poll_once_pending(running.as_mut());
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    drop(running);
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert!(snapshot.fenced);
    assert_eq!(snapshot.active_requests, 1);
    assert_eq!(snapshot.reserved_transient_bytes, 256);
    let terminal = worker
        .run("model.1", run_request, input, &cancellation)
        .await
        .expect("inspect exact terminal observation");
    assert_eq!(terminal.state, LocalExecutionState::Completed);
    assert!(terminal.replayed_from_journal);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 1);
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert_eq!(snapshot.active_requests, 0);
    assert_eq!(snapshot.reserved_transient_bytes, 0);
    assert!(
        snapshot.fenced,
        "terminal accounting does not authorize a repaired generation"
    );
}

#[tokio::test]
async fn unknown_run_observation_does_not_release_resources() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (worker, driver) = lifecycle_worker(&directory.path().join("unknown.journal"), 8_192);
    worker.load_model(manifest()).await.expect("load");
    driver.terminal_unknown.store(true, Ordering::SeqCst);
    let input = verified_input();
    let run_request = request("request.unknown", &input);
    let result = worker
        .run(
            "model.1",
            run_request.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await
        .expect("unknown terminality");
    assert_eq!(result.state, LocalExecutionState::Quarantined);
    assert!(!result.terminal_observed);
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert!(snapshot.fenced);
    assert_eq!(snapshot.active_requests, 1);
    assert_eq!(snapshot.reserved_transient_bytes, 256);
    {
        let mut observations = driver.terminal.lock().expect("observations");
        let observation = observations
            .get_mut(&run_request.request_id)
            .expect("operation");
        observation.terminal_observed = true;
        observation.terminal_status = Some(DriverTerminalStatus::Succeeded);
        observation.output_digest = Some("c".repeat(64));
    }
    let terminal = worker
        .run("model.1", run_request, input, &CancellationToken::new())
        .await
        .expect("terminal reconciliation");
    assert_eq!(terminal.state, LocalExecutionState::Completed);
    assert_eq!(
        worker
            .resources()
            .snapshot()
            .expect("snapshot")
            .active_requests,
        0
    );
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn active_model_execution_blocks_unload_before_driver_entry() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (worker, driver) = lifecycle_worker(&directory.path().join("busy-unload.journal"), 8_192);
    worker.load_model(manifest()).await.expect("load");
    driver.run_pending.store(true, Ordering::SeqCst);
    let input = verified_input();
    let cancellation = CancellationToken::new();
    let mut running = Box::pin(worker.run(
        "model.1",
        request("request.busy", &input),
        input,
        &cancellation,
    ));
    poll_once_pending(running.as_mut());
    assert!(matches!(
        worker.unload_model("model.1").await,
        Err(LocalModelError::ResourceState)
    ));
    assert_eq!(driver.unload_calls.load(Ordering::SeqCst), 0);
    drop(running);
}

#[tokio::test]
async fn draining_model_rejects_new_execution_before_driver_entry() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (worker, driver) = lifecycle_worker(&directory.path().join("draining.journal"), 8_192);
    worker.load_model(manifest()).await.expect("load");
    driver.unload_pending.store(true, Ordering::SeqCst);
    let mut unloading = Box::pin(worker.unload_model("model.1"));
    poll_once_pending(unloading.as_mut());
    assert_eq!(driver.unload_calls.load(Ordering::SeqCst), 1);
    let input = verified_input();
    assert!(matches!(
        worker
            .run(
                "model.1",
                request("request.draining", &input),
                input,
                &CancellationToken::new(),
            )
            .await,
        Err(LocalModelError::ResourceState)
    ));
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        worker
            .resources()
            .snapshot()
            .expect("snapshot")
            .models
            .get("model.1"),
        Some(&ModelResourceState::Draining),
    );
    drop(unloading);
}

#[tokio::test]
async fn resource_rejection_does_not_persist_an_unstarted_assignment() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (worker, driver) = lifecycle_worker(&directory.path().join("capacity.journal"), 1_200);
    worker.load_model(manifest()).await.expect("load");
    let input = verified_input();
    let run_request = request("request.capacity", &input);
    assert!(matches!(
        worker
            .run(
                "model.1",
                run_request.clone(),
                input,
                &CancellationToken::new(),
            )
            .await,
        Err(LocalModelError::ResourceCapacity)
    ));
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 0);
    let control = worker.control.lock().await;
    assert_eq!(
        control
            .get(&run_request.request_id)
            .expect("reserved request")
            .state,
        RequestState::Reserved
    );
    assert_eq!(
        worker
            .resources()
            .snapshot()
            .expect("snapshot")
            .active_requests,
        0
    );
}

#[tokio::test]
async fn old_completed_callback_keeps_reloaded_instance_accounting() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (worker, driver) = lifecycle_worker(&directory.path().join("late-callback.journal"), 8_192);
    let original = worker.load_model(manifest()).await.expect("original load");
    let input = verified_input();
    let run_request = request("request.late-callback", &input);
    let first = worker
        .run(
            "model.1",
            run_request.clone(),
            input,
            &CancellationToken::new(),
        )
        .await
        .expect("complete original operation");
    assert_eq!(first.state, LocalExecutionState::Completed);
    let observed = driver
        .terminal
        .lock()
        .expect("observations")
        .get(&run_request.request_id)
        .expect("original terminal observation")
        .clone();
    worker
        .unload_model("model.1")
        .await
        .expect("original unload");
    let replacement = worker
        .load_model(manifest())
        .await
        .expect("replacement load");
    assert_eq!(original.handle_id(), replacement.handle_id());
    assert_ne!(original.load_instance, replacement.load_instance);
    driver.resident_bytes.store(0, Ordering::SeqCst);
    let late = worker
        .finish_observation(&run_request, &original, observed, true)
        .await
        .expect("return previously settled operation");
    assert_eq!(late.state, LocalExecutionState::Completed);
    assert!(late.replayed_from_journal);
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert_eq!(snapshot.loaded_bytes, 1_024);
    assert_eq!(snapshot.active_requests, 0);
    assert!(!snapshot.fenced);
}

#[tokio::test]
async fn model_reloads_have_distinct_resource_instances_with_reused_driver_names() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (worker, driver) = lifecycle_worker(&directory.path().join("instance.journal"), 8_192);
    let old = worker.load_model(manifest()).await.expect("load");
    worker.unload_model("model.1").await.expect("unload");
    let new = worker.load_model(manifest()).await.expect("reload");
    assert_eq!(old.handle_id(), new.handle_id());
    assert_ne!(old.load_instance, new.load_instance);
    assert!(matches!(
        worker
            .resources()
            .begin_run("model.1", old.load_instance, "request.old-instance", 256),
        Err(LocalModelError::ResourceState)
    ));
    assert!(matches!(
        worker
            .resources()
            .begin_unload("model.1", old.load_instance),
        Err(LocalModelError::ResourceState)
    ));
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert_eq!(snapshot.loaded_bytes, 1_024);
    assert_eq!(snapshot.active_requests, 0);
    assert_eq!(
        snapshot.models.get("model.1"),
        Some(&ModelResourceState::Ready)
    );
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 0);
    assert_eq!(driver.unload_calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn load_revalidates_grant_after_waiting_for_model_lock() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    let observer = Arc::new(FakeObserver::new(resident));
    let worker = worker(
        &directory.path().join("load-revoke.journal"),
        grant,
        Arc::clone(&driver),
        observer,
    );
    let guard = worker.models.lock().await;
    let mut loading = Box::pin(worker.load_model(manifest()));
    poll_once_pending(loading.as_mut());
    verifier
        .update_revocations(
            9,
            2,
            "f".repeat(64),
            BTreeSet::from(["grant.1".to_string()]),
        )
        .expect("revoke");
    drop(guard);
    assert!(matches!(loading.await, Err(LocalModelError::GrantRevoked)));
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert_eq!(snapshot.reserved_load_bytes, 0);
    assert!(snapshot.models.is_empty());
    assert_eq!(driver.load_calls.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn unload_revalidates_grant_after_waiting_for_model_lock() {
    let directory = tempfile::tempdir().expect("tempdir");
    let (verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    let observer = Arc::new(FakeObserver::new(resident));
    let worker = worker(
        &directory.path().join("unload-revoke.journal"),
        grant,
        Arc::clone(&driver),
        observer,
    );
    worker.load_model(manifest()).await.expect("load");
    let guard = worker.models.lock().await;
    let mut unloading = Box::pin(worker.unload_model("model.1"));
    poll_once_pending(unloading.as_mut());
    verifier
        .update_revocations(
            9,
            2,
            "f".repeat(64),
            BTreeSet::from(["grant.1".to_string()]),
        )
        .expect("revoke");
    drop(guard);
    assert!(matches!(
        unloading.await,
        Err(LocalModelError::GrantRevoked)
    ));
    let snapshot = worker.resources().snapshot().expect("snapshot");
    assert_eq!(snapshot.loaded_bytes, 1_024);
    assert_eq!(
        snapshot.models.get("model.1"),
        Some(&ModelResourceState::Ready)
    );
    assert_eq!(driver.unload_calls.load(Ordering::SeqCst), 0);
}

fn nonce_contract_claims() -> ResourceGrantClaimsV1 {
    let (_verifier, grant) = signed_grant(2_048);
    grant.claims().clone()
}

fn nonce_contract_verifier(
    claims: &ResourceGrantClaimsV1,
    revoked: BTreeSet<String>,
) -> Result<ResourceGrantVerifier, LocalModelError> {
    let signer = SigningKey::from_bytes(&[7; 32]);
    ResourceGrantVerifier::new(
        claims.issuer_id.clone(),
        signer.verifying_key().to_bytes(),
        claims.authority_epoch,
        claims.revocation_revision,
        claims.revocation_head_digest.clone(),
        revoked,
    )
}

fn nonce_contract_signed(claims: ResourceGrantClaimsV1) -> SignedResourceGrantV1 {
    let claims = claims.with_computed_semantic_digest();
    let signer = SigningKey::from_bytes(&[7; 32]);
    SignedResourceGrantV1 {
        signature: signer.sign(&claims.signing_bytes()).to_bytes(),
        claims,
    }
}

#[test]
fn signed_grants_reject_forgery_revocation_expiry_and_replay() -> Result<(), Box<dyn StdError>> {
    let original = nonce_contract_claims();
    let valid = nonce_contract_signed(original.clone());
    let trusted = nonce_contract_verifier(&original, BTreeSet::new())?;
    let mut forged = valid.clone();
    forged.signature[0] ^= 1;
    assert!(matches!(
        trusted.verify(1_000, "worker.1", 3, &forged),
        Err(LocalModelError::InvalidSignature)
    ));
    trusted.verify(1_000, "worker.1", 3, &valid)?;
    assert!(matches!(
        trusted.verify(1_000, "worker.1", 3, &valid),
        Err(LocalModelError::GrantReplay)
    ));

    let revoked = nonce_contract_verifier(&original, BTreeSet::from([original.grant_id.clone()]))?;
    assert!(matches!(
        revoked.verify(1_000, "worker.1", 3, &valid),
        Err(LocalModelError::GrantRevoked)
    ));

    let mut expired = original;
    expired.issued_at_ms = 0;
    expired.not_before_ms = 0;
    expired.expires_at_ms = 1;
    let expired = nonce_contract_signed(expired);
    assert!(matches!(
        nonce_contract_verifier(&expired.claims, BTreeSet::new())?
            .verify(1_000, "worker.1", 3, &expired),
        Err(LocalModelError::GrantExpired)
    ));
    Ok(())
}

#[test]
fn grant_issuer_epoch_and_frontier_mismatches_do_not_consume_the_nonce()
-> Result<(), Box<dyn StdError>> {
    let original = nonce_contract_claims();
    for variant in 0..4 {
        let mut changed = original.clone();
        let expected = match variant {
            0 => {
                changed.issuer_id = "different-issuer".to_string();
                LocalModelError::InvalidSignature
            }
            1 => {
                changed.authority_epoch += 1;
                LocalModelError::AuthorityEpochMismatch
            }
            2 => {
                changed.revocation_revision += 1;
                LocalModelError::RevocationRollback
            }
            _ => {
                changed.revocation_head_digest = "8".repeat(64);
                LocalModelError::RevocationRollback
            }
        };
        let trusted = nonce_contract_verifier(&original, BTreeSet::new())?;
        assert!(matches!(
            trusted.verify(1_000, "worker.1", 3, &nonce_contract_signed(changed)),
            Err(error) if error == expected
        ));
        trusted.verify(
            1_000,
            "worker.1",
            3,
            &nonce_contract_signed(original.clone()),
        )?;
    }
    Ok(())
}

#[test]
fn cloned_verifiers_share_nonce_admission_and_keep_live_revocation() -> Result<(), Box<dyn StdError>>
{
    let original = nonce_contract_claims();
    let signed = nonce_contract_signed(original.clone());
    let verifier = nonce_contract_verifier(&original, BTreeSet::new())?;
    let other = verifier.clone();
    let other_signed = signed.clone();
    let barrier = Arc::new(std::sync::Barrier::new(2));
    let other_barrier = Arc::clone(&barrier);
    let task = std::thread::Builder::new()
        .name("local-grant-admission".to_string())
        .spawn(move || {
            other_barrier.wait();
            other.verify(1_000, "worker.1", 3, &other_signed)
        })?;
    barrier.wait();
    let first = verifier.verify(1_000, "worker.1", 3, &signed);
    let second = task
        .join()
        .map_err(|_| "grant verification thread panicked")?;
    let outcomes = [first, second];
    assert_eq!(outcomes.iter().filter(|result| result.is_ok()).count(), 1);
    assert_eq!(
        outcomes
            .iter()
            .filter(|result| matches!(result, Err(LocalModelError::GrantReplay)))
            .count(),
        1
    );
    let granted = outcomes
        .into_iter()
        .find_map(Result::ok)
        .ok_or("missing original verified grant")?;
    assert_eq!(granted.validate_current(1_001), Ok(()));

    verifier.update_revocations(9, 2, "f".repeat(64), BTreeSet::new())?;
    let mut same_nonce_at_current_head = original.clone();
    same_nonce_at_current_head.revocation_revision = 2;
    same_nonce_at_current_head.revocation_head_digest = "f".repeat(64);
    assert!(matches!(
        verifier.verify(
            1_001,
            "worker.1",
            3,
            &nonce_contract_signed(same_nonce_at_current_head)
        ),
        Err(LocalModelError::GrantReplay)
    ));
    assert_eq!(granted.validate_current(1_001), Ok(()));

    verifier.update_revocations(9, 3, "d".repeat(64), BTreeSet::from([original.grant_id]))?;
    assert_eq!(
        granted.validate_current(1_002),
        Err(LocalModelError::GrantRevoked)
    );
    Ok(())
}

#[tokio::test]
async fn actual_input_must_fit_transient_reservation_before_journal_or_driver_entry()
-> Result<(), Box<dyn StdError>> {
    let directory = tempfile::tempdir()?;
    let (worker, driver) =
        lifecycle_worker(&directory.path().join("input-capacity.journal"), 8_192);
    worker.load_model(manifest()).await?;
    let bytes = vec![b'i'; 128];
    let expected = digest(&bytes);
    let input = VerifiedInput::verify(bytes, &expected, 128)?;
    let mut short = request("request.input-memory-short", &input);
    short.maximum_transient_memory_bytes = 127;
    assert!(matches!(
        worker
            .run(
                "model.1",
                short.clone(),
                input.clone(),
                &CancellationToken::new(),
            )
            .await,
        Err(LocalModelError::InvalidInput)
    ));
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 0);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 0);
    {
        let control = worker.control.lock().await;
        assert!(control.get(&short.request_id).is_none());
    }
    let rejected = worker.resources().snapshot()?;
    assert_eq!(rejected.loaded_bytes, 1_024);
    assert_eq!(rejected.reserved_transient_bytes, 0);
    assert_eq!(rejected.active_requests, 0);
    assert!(!rejected.fenced);

    let mut exact = request("request.input-memory-exact", &input);
    exact.maximum_transient_memory_bytes = 128;
    let completed = worker
        .run("model.1", exact, input, &CancellationToken::new())
        .await?;
    assert_eq!(completed.state, LocalExecutionState::Completed);
    assert!(completed.terminal_observed);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    let settled = worker.resources().snapshot()?;
    assert_eq!(settled.loaded_bytes, 1_024);
    assert_eq!(settled.reserved_transient_bytes, 0);
    assert_eq!(settled.active_requests, 0);
    assert!(!settled.fenced);
    Ok(())
}

#[path = "local_model_remediation_tests.rs"]
mod remediation;

#[path = "local_model_measurement_tests.rs"]
mod measurement_contract;
