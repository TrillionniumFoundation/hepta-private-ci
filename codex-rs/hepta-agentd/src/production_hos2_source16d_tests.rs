use super::*;
use codex_hepta_memory::Hos2InstallAdmission;
use pretty_assertions::assert_eq;

struct HostTestAdmission {
    checks: AtomicUsize,
    reject_first: AtomicBool,
}

impl Hos2InstallAdmission for HostTestAdmission {
    fn check(&self, _request: &Hos2InstallBudgetV1) -> Result<(), String> {
        self.checks.fetch_add(1, Ordering::SeqCst);
        if self.reject_first.swap(false, Ordering::SeqCst) {
            Err("explicit fixture refuses before native install".into())
        } else {
            Ok(())
        }
    }
}

#[tokio::test]
async fn actual_reconciler_asks_original_issuer_for_same_k_d_and_does_not_resend_unknown()
-> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let fleet_path = root.join("fleet");
    let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
    let registry = FleetRegistry::initialize(fleet.clone())?;
    let workspace = root.join("workspace");
    fs::create_dir(&workspace)?;
    let owner = AgentId::parse("00000000-0000-4000-8000-00000000c060")?;
    let record = registry.register(AgentManifest::new(
        owner.clone(),
        WorkspaceBinding::new(workspace.clone(), &fleet)?,
        ResourceBudget::local_default(),
    )?)?;
    registry.compare_and_transition(
        &owner,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    let config = AgentdConfig::load(
        fleet_path,
        owner.clone(),
        /*spawn_generation*/ 1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace,
    )?;
    let store = CognitiveStore::open(&config.identity().layout).await?;
    let cut = store.recovery_anchor().await?;
    store.close().await;
    let authority = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"hos2-host-source-fixture"),
        /*authority_epoch*/ 13,
        /*owner_epoch*/ 17,
        /*lease_expires_at_unix_seconds*/ 4_000_000_000,
        ProductionAuthorityToken::from_verified_bytes(b"hos2-host-fixture-token".to_vec())?,
    )?;
    let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
        |lease: &ProductionAuthorityLease, expected: &AgentId| -> Result<(), String> {
            if &lease.agent_id != expected
                || lease.grant_digest != Sha256Digest::for_bytes(b"hos2-host-source-fixture")
            {
                return Err("source authority fixture mismatch".to_string());
            }
            Ok(())
        },
    );
    let host = AgentdProductionWriterHost::open_with_recovery(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
        authority.clone(),
        verifier.clone(),
        "hos2-host-source",
        /*lease_generation*/ 1,
    )
    .await?;
    let issuer = Arc::new(ExternalTestIssuer {
        key: SigningKey::from_bytes(&[57; 32]),
        enabled: AtomicBool::new(true),
        invalid_first_signature: AtomicBool::new(true),
        requests: AtomicUsize::new(0),
        binding: Mutex::new(None),
    });
    let final_use_path = root.join("final-use");
    fs::create_dir(&final_use_path)?;
    fs::set_permissions(&final_use_path, fs::Permissions::from_mode(0o700))?;
    let final_use = FinalUseAuthority::open_state_dir(
        &final_use_path,
        "hos2-host-external-fixture".to_string(),
        issuer.key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 19,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    let device = Arc::new(HostTestDevice::default());
    let admission = Arc::new(HostTestAdmission {
        checks: AtomicUsize::new(0),
        reject_first: AtomicBool::new(true),
    });
    let composition = AgentdProductionOperationRuntimeConfig::new(
        authority,
        verifier,
        "hos2-host-source".to_string(),
        /*lease_generation*/ 1,
        final_use,
        Arc::new(ProductionHos2Target::with_admission(
            device.clone(),
            admission.clone(),
        )),
        issuer.clone(),
        Duration::from_millis(20),
    );
    let (host, interval) = composition.attach(Arc::new(host)).await?;
    let request = Hos2InstallBudgetV1 {
        schema_version: 1,
        delivery: Hos2DeliveryId::new([1; 16], [2; 16], /*sequence*/ 1)?,
        manage_slot: 2,
        manage_generation: 1,
        expected_revision: 1,
        period_ns: HOS2_CPU_PERIOD_NS,
        cap_ns: 1_001,
    };
    let operation = OperationIntentV1::new(
        StableId::new("hos2:host:reauthorize")?,
        StableId::new(owner.as_str())?,
        StableId::new(HOS2_DESTINATION_V1)?,
        Digest32::of_bytes(request.to_json()?.as_bytes()),
        request.scope_digest(),
        Generation::new(1)?,
        /*expected_predecessor*/ None,
    )?;
    let queued = host
        .writer()
        .prepare_operation(operation, HOS2_INSTALL_TOPIC_V1, request.to_json()?)
        .await?;
    host.writer()
        .claim_dispatch_lease(&queued, /*lease_duration_ms*/ 5_000)
        .await?;
    let expected = host
        .writer()
        .final_use_binding(&queued, HOS2_DESTINATION_V1)
        .await?;
    assert!(
        host.dispatch_with_grant_provider(queued.clone())
            .await
            .is_err()
    );
    assert_eq!(
        host.writer().status(&queued.occurrence_key).await?,
        LocalOutcomeState::Indeterminate
    );
    issuer.enabled.store(false, Ordering::SeqCst);
    let cancelled = CancellationToken::new();
    cancelled.cancel();
    run_production_operation_reconciler(host.clone(), interval, cancelled).await?;
    assert_eq!(
        issuer.requests.load(Ordering::SeqCst),
        1,
        "shutdown must not ask for another grant"
    );
    let cancellation = CancellationToken::new();
    let _cancel_on_exit = cancellation.clone().drop_guard();
    let worker = tokio::spawn(run_production_operation_reconciler(
        host.clone(),
        interval,
        cancellation.clone(),
    ));
    let result: Result<(), Box<dyn Error>> = async {
        // The additional consumer refusal retains the original production
        // claim/backoff (30 seconds), then the same K/D can be reauthorized.
        let deadline = Instant::now() + Duration::from_secs(45);
        while issuer.requests.load(Ordering::SeqCst) < 2 {
            if Instant::now() >= deadline {
                return Err("runtime never requested renewal from the external issuer".into());
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        assert_eq!(device.installs.load(Ordering::SeqCst), 0);
        assert_eq!(
            device.queries.load(Ordering::SeqCst),
            0,
            "a proven pre-boundary rejection is not an unknown destination query"
        );
        issuer.enabled.store(true, Ordering::SeqCst);
        while admission.checks.load(Ordering::SeqCst) == 0 {
            if Instant::now() >= deadline {
                return Err("runtime never entered consumer admission".into());
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        assert_eq!(device.installs.load(Ordering::SeqCst), 0);
        assert!(
            !worker.is_finished(),
            "consumer refusal stopped the original reconciler"
        );
        while host.writer().status(&queued.occurrence_key).await? != LocalOutcomeState::Committed {
            if Instant::now() >= deadline {
                return Err("runtime did not dispatch the freshly authorized original D".into());
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        assert_eq!(device.installs.load(Ordering::SeqCst), 1);
        assert_eq!(
            *device.applied.lock().map_err(|error| error.to_string())?,
            Some(request.clone())
        );
        assert_eq!(
            *issuer.binding.lock().map_err(|error| error.to_string())?,
            Some(expected)
        );
        let mut next = request.clone();
        next.delivery = Hos2DeliveryId::new([1; 16], [2; 16], /*sequence*/ 2)?;
        let operation = OperationIntentV1::new(
            StableId::new("hos2:host:unknown")?,
            StableId::new(owner.as_str())?,
            StableId::new(HOS2_DESTINATION_V1)?,
            Digest32::of_bytes(next.to_json()?.as_bytes()),
            next.scope_digest(),
            Generation::new(1)?,
            /*expected_predecessor*/ None,
        )?;
        let unknown = host
            .writer()
            .prepare_operation(operation, HOS2_INSTALL_TOPIC_V1, next.to_json()?)
            .await?;
        host.writer()
            .mark_indeterminate(
                &unknown.occurrence_key,
                "fixture lost its pre-entry process",
            )
            .await?;
        let grants_before = issuer.requests.load(Ordering::SeqCst);
        while device.queries.load(Ordering::SeqCst) == 0 {
            if Instant::now() >= deadline {
                return Err("runtime never queried the original unknown D".into());
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        assert_eq!(issuer.requests.load(Ordering::SeqCst), grants_before);
        assert_eq!(device.installs.load(Ordering::SeqCst), 1);
        assert_eq!(
            host.writer().status(&unknown.occurrence_key).await?,
            LocalOutcomeState::Indeterminate
        );
        Ok(())
    }
    .await;
    cancellation.cancel();
    tokio::time::timeout(Duration::from_secs(5), worker).await???;
    result
}
