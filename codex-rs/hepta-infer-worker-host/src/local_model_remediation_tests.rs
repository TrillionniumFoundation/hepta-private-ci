use super::*;
use pretty_assertions::assert_eq;

struct RecoveryClock(AtomicU64);

impl TrustedClock for RecoveryClock {
    fn now_ms(&self) -> Result<u64, LocalModelError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

fn recovery_worker(
    path: &Path,
    grant: VerifiedResourceGrant,
    driver: Arc<dyn LocalModelDriver>,
    observer: Arc<FakeObserver>,
    clock: Arc<RecoveryClock>,
) -> Result<LocalModelWorker, LocalModelError> {
    LocalModelWorker::new(
        "worker.1".to_string(),
        /*generation*/ 3,
        grant,
        driver,
        observer,
        clock,
        DurableInferenceControl::open(path, /*capacity*/ 64)?,
    )
}

#[test]
fn remediation_deadlines_preserve_bounded_checked_horizon() -> Result<(), Box<dyn StdError>> {
    let mut claims = nonce_contract_claims();
    claims.expires_at_ms = u64::MAX;
    let verifier = nonce_contract_verifier(&claims, BTreeSet::new())?;
    let signed = nonce_contract_signed(claims);
    let grant = verifier.verify(
        /*now_ms*/ 1_000, "worker.1", /*worker_generation*/ 3, &signed,
    )?;
    let clock = FixedClock(1_000);
    let exact = 1_000 + MAX_REQUEST_DEADLINE_HORIZON_MS;
    assert_eq!(
        TrustedDeadline::verify(&clock, exact, &grant)?.deadline_ms(),
        exact
    );
    for invalid in [0, 1_000, exact + 1, u64::MAX] {
        assert!(matches!(
            TrustedDeadline::verify(&clock, invalid, &grant),
            Err(LocalModelError::InvalidDeadline)
        ));
    }
    let (_verifier, short_grant) = signed_grant(8_192);
    assert!(matches!(
        TrustedDeadline::verify(&clock, /*deadline_ms*/ 10_001, &short_grant),
        Err(LocalModelError::InvalidDeadline)
    ));
    Ok(())
}

#[tokio::test]
async fn expired_assignment_recovery_keeps_identity_and_never_runs_again()
-> Result<(), Box<dyn StdError>> {
    let directory = tempfile::tempdir()?;
    let (_verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    driver
        .fail_run_after_effect_once
        .store(true, Ordering::SeqCst);
    let observer = Arc::new(FakeObserver::new(resident));
    let clock = Arc::new(RecoveryClock(AtomicU64::new(1_000)));
    let worker = recovery_worker(
        &directory.path().join("expired-recovery.journal"),
        grant,
        driver.clone(),
        observer,
        Arc::clone(&clock),
    )?;
    worker.load_model(manifest()).await?;
    let input = verified_input();
    let original = request("request.expired-recovery", &input);
    let first = worker
        .run(
            "model.1",
            original.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(first.state, LocalExecutionState::Quarantined);
    let before = worker
        .control
        .lock()
        .await
        .get(&original.request_id)
        .cloned()
        .ok_or("missing original assignment")?;
    clock.0.store(original.deadline_ms, Ordering::SeqCst);
    assert!(matches!(
        worker
            .run(
                "model.1",
                original.clone(),
                input.clone(),
                &CancellationToken::new()
            )
            .await,
        Err(LocalModelError::InvalidDeadline)
    ));
    let recovered = worker
        .resolve_indeterminate("model.1", original.clone(), input.clone())
        .await?;
    assert_eq!(recovered.state, LocalExecutionState::Completed);
    assert!(recovered.terminal_observed);
    assert!(recovered.replayed_from_journal);
    assert_eq!(recovered.consumed_tokens, Some(4));
    assert_eq!(recovered.usage_units, Some(7));
    let after = worker
        .control
        .lock()
        .await
        .get(&original.request_id)
        .cloned()
        .ok_or("missing completed assignment")?;
    assert_eq!(after.request, before.request);
    assert_eq!(after.reservation, before.reservation);
    assert_eq!(after.assignment, before.assignment);
    let repeated = worker
        .resolve_indeterminate("model.1", original, input)
        .await?;
    assert_eq!(repeated.observation_digest, recovered.observation_digest);
    assert_eq!(repeated.consumed_tokens, recovered.consumed_tokens);
    assert_eq!(repeated.usage_units, recovered.usage_units);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 1);
    let resources = worker.resources().snapshot()?;
    assert_eq!(resources.active_requests, 0);
    assert_eq!(resources.reserved_transient_bytes, 0);
    assert!(resources.fenced);
    Ok(())
}

#[tokio::test]
async fn recovery_rejects_missing_and_changed_identity_before_inspection()
-> Result<(), Box<dyn StdError>> {
    let directory = tempfile::tempdir()?;
    let (worker, driver) = lifecycle_worker(&directory.path().join("identity.journal"), 8_192);
    worker.load_model(manifest()).await?;
    driver
        .fail_run_after_effect_once
        .store(true, Ordering::SeqCst);
    let input = verified_input();
    let original = request("request.recovery-identity", &input);
    worker
        .run(
            "model.1",
            original.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await?;
    let before = worker
        .control
        .lock()
        .await
        .get(&original.request_id)
        .cloned();
    let before_resources = worker.resources().snapshot()?;
    for variant in 0..6 {
        let mut changed = original.clone();
        let mut changed_input = input.clone();
        match variant {
            0 => changed.maximum_tokens += 1,
            1 => changed.maximum_usage_units += 1,
            2 => changed.maximum_transient_memory_bytes += 1,
            3 => changed.deadline_ms += 1,
            4 => {
                let bytes = b"another verified input".to_vec();
                let expected = digest(&bytes);
                changed_input =
                    VerifiedInput::verify(bytes, &expected, /*maximum_bytes*/ 4_096)?;
                changed.input_digest = expected;
            }
            _ => changed.request_id = "request.not-assigned".to_string(),
        }
        assert!(matches!(
            worker
                .resolve_indeterminate("model.1", changed, changed_input)
                .await,
            Err(LocalModelError::Control(_))
        ));
    }
    assert_eq!(
        worker
            .control
            .lock()
            .await
            .get(&original.request_id)
            .cloned(),
        before
    );
    assert_eq!(worker.resources().snapshot()?, before_resources);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 0);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    Ok(())
}

#[tokio::test]
async fn reopened_unknown_recovery_retains_resource_charge_until_terminal()
-> Result<(), Box<dyn StdError>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("reopened-inspection.journal");
    let (_verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    driver
        .fail_run_after_effect_once
        .store(true, Ordering::SeqCst);
    let observer = Arc::new(FakeObserver::new(resident));
    let clock = Arc::new(RecoveryClock(AtomicU64::new(1_000)));
    let input = verified_input();
    let original = request("request.reopened-recovery", &input);
    {
        let first = recovery_worker(
            &path,
            grant.clone(),
            driver.clone(),
            Arc::clone(&observer),
            Arc::clone(&clock),
        )?;
        first.load_model(manifest()).await?;
        first
            .run(
                "model.1",
                original.clone(),
                input.clone(),
                &CancellationToken::new(),
            )
            .await?;
    }
    let terminal = driver
        .terminal
        .lock()
        .map_err(|_| "terminal lock")?
        .remove(&original.request_id)
        .ok_or("terminal fixture")?;
    clock.0.store(/*val*/ 9_500, Ordering::SeqCst);
    let reopened = recovery_worker(&path, grant, driver.clone(), observer, clock)?;
    reopened.load_model(manifest()).await?;
    let unknown = reopened
        .resolve_indeterminate("model.1", original.clone(), input.clone())
        .await?;
    assert_eq!(unknown.state, LocalExecutionState::Quarantined);
    assert!(!unknown.terminal_observed);
    let retained = reopened.resources().snapshot()?;
    assert_eq!(
        retained.reserved_transient_bytes,
        original.maximum_transient_memory_bytes
    );
    assert_eq!(retained.active_requests, 1);
    assert!(retained.fenced);
    assert!(matches!(
        reopened.unload_model("model.1").await,
        Err(LocalModelError::ResourceFenced)
    ));
    assert_eq!(driver.unload_calls.load(Ordering::SeqCst), 0);
    driver
        .terminal
        .lock()
        .map_err(|_| "terminal lock")?
        .insert(original.request_id.clone(), terminal);
    let recovered = reopened
        .resolve_indeterminate("model.1", original, input)
        .await?;
    assert_eq!(recovered.state, LocalExecutionState::Completed);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 2);
    let settled = reopened.resources().snapshot()?;
    assert_eq!(settled.reserved_transient_bytes, 0);
    assert_eq!(settled.active_requests, 0);
    assert!(settled.fenced);
    Ok(())
}

struct ZeroUsageDriver(Arc<FakeDriver>);

impl LocalModelDriver for ZeroUsageDriver {
    fn load<'a>(
        &'a self,
        manifest: &'a VerifiedModelManifest,
        grant: &'a VerifiedResourceGrant,
    ) -> DriverFuture<'a, DriverLoadedModel> {
        self.0.load(manifest, grant)
    }

    fn run<'a>(
        &'a self,
        operation_id: &'a str,
        handle: &'a AttestedModelHandle,
        input: &'a VerifiedInput,
        maximum_tokens: u32,
        cancellation: &'a CancellationToken,
        deadline: Instant,
    ) -> DriverFuture<'a, DriverExecutionObservation> {
        Box::pin(async move {
            let mut observed = self
                .0
                .run(
                    operation_id,
                    handle,
                    input,
                    maximum_tokens,
                    cancellation,
                    deadline,
                )
                .await?;
            observed.consumed_tokens = Some(0);
            observed.usage_units = Some(0);
            self.0
                .terminal
                .lock()
                .map_err(|_| LocalModelError::LockPoisoned)?
                .insert(operation_id.to_string(), observed.clone());
            Ok(observed)
        })
    }

    fn inspect<'a>(&'a self, operation_id: &'a str) -> DriverFuture<'a, DriverReconciliation> {
        self.0.inspect(operation_id)
    }

    fn unload<'a>(
        &'a self,
        handle: &'a AttestedModelHandle,
    ) -> DriverFuture<'a, DriverUnloadObservation> {
        self.0.unload(handle)
    }
}

#[tokio::test]
async fn observed_zero_usage_is_replayed_without_a_second_driver_run()
-> Result<(), Box<dyn StdError>> {
    let directory = tempfile::tempdir()?;
    let (_verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    let observer = Arc::new(FakeObserver::new(resident));
    let clock = Arc::new(RecoveryClock(AtomicU64::new(1_000)));
    let worker = recovery_worker(
        &directory.path().join("zero-usage.journal"),
        grant,
        Arc::new(ZeroUsageDriver(Arc::clone(&driver))),
        observer,
        Arc::clone(&clock),
    )?;
    worker.load_model(manifest()).await?;
    let input = verified_input();
    let original = request("request.zero-usage", &input);
    let first = worker
        .run(
            "model.1",
            original.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await?;
    let duplicate = worker
        .run(
            "model.1",
            original.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(first.state, LocalExecutionState::Completed);
    assert_eq!(first.consumed_tokens, Some(0));
    assert_eq!(first.usage_units, Some(0));
    assert_eq!(duplicate.observation_digest, first.observation_digest);
    assert_eq!(duplicate.consumed_tokens, first.consumed_tokens);
    assert_eq!(duplicate.usage_units, first.usage_units);
    assert!(duplicate.replayed_from_journal);
    clock.0.store(original.deadline_ms, Ordering::SeqCst);
    let recovered = worker
        .resolve_indeterminate("model.1", original, input)
        .await?;
    assert_eq!(recovered, duplicate);
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn recovery_keeps_missing_usage_and_rechecks_live_grant() -> Result<(), Box<dyn StdError>> {
    let directory = tempfile::tempdir()?;
    let (verifier, grant) = signed_grant(8_192);
    let resident = Arc::new(AtomicU64::new(0));
    let driver = Arc::new(FakeDriver::new(Arc::clone(&resident)));
    driver.missing_usage.store(true, Ordering::SeqCst);
    let observer = Arc::new(FakeObserver::new(resident));
    let clock = Arc::new(RecoveryClock(AtomicU64::new(1_000)));
    let worker = recovery_worker(
        &directory.path().join("missing-usage.journal"),
        grant,
        driver.clone(),
        observer,
        Arc::clone(&clock),
    )?;
    worker.load_model(manifest()).await?;
    let input = verified_input();
    let original = request("request.missing-usage-recovery", &input);
    let first = worker
        .run(
            "model.1",
            original.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(first.state, LocalExecutionState::UsagePending);
    assert_eq!(first.usage_units, None);
    clock.0.store(original.deadline_ms, Ordering::SeqCst);
    let recovered = worker
        .resolve_indeterminate("model.1", original.clone(), input.clone())
        .await?;
    assert_eq!(recovered.state, LocalExecutionState::UsagePending);
    assert_eq!(recovered.usage_units, None);
    assert!(matches!(
        worker.unload_model("model.1").await,
        Err(LocalModelError::ResourceState)
    ));
    verifier.update_revocations(
        /*authority_epoch*/ 9,
        /*revision*/ 2,
        "f".repeat(64),
        BTreeSet::from(["grant.1".to_string()]),
    )?;
    assert!(matches!(
        worker
            .resolve_indeterminate("model.1", original, input)
            .await,
        Err(LocalModelError::GrantRevoked)
    ));
    assert_eq!(driver.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(driver.inspect_calls.load(Ordering::SeqCst), 1);
    Ok(())
}

#[test]
fn original_semantic_drift_and_fenced_capacity_oracles_remain_explicit()
-> Result<(), Box<dyn StdError>> {
    let claims = nonce_contract_claims();
    let verifier = nonce_contract_verifier(&claims, BTreeSet::new())?;
    let mut signed = nonce_contract_signed(claims);
    signed.claims.maximum_tokens_per_request += 1;
    assert!(matches!(
        verifier.verify(
            /*now_ms*/ 1_000, "worker.1", /*worker_generation*/ 3, &signed
        ),
        Err(LocalModelError::InvalidGrant)
    ));
    let (_verifier, grant) = signed_grant(2_048);
    let resources = ResourceManager::new(&grant);
    resources
        .reserve_load("model.1", /*declared_bytes*/ 1_024)?
        .commit(/*resident_bytes*/ 1_024)?;
    assert!(matches!(
        resources.reserve_load("model.2", /*declared_bytes*/ 1_025),
        Err(LocalModelError::ResourceCapacity)
    ));
    resources.fence_generation()?;
    assert!(matches!(
        resources.reserve_load("model.3", /*declared_bytes*/ 1),
        Err(LocalModelError::ResourceFenced)
    ));
    Ok(())
}
