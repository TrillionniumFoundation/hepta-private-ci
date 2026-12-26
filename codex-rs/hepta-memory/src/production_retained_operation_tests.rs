use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn retained_operation_reads_exact_original_bytes_without_a_new_event_or_dispatch_right()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet_path)?;
    #[cfg(windows)]
    crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d38")?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store,
        source(&owner, /*epoch*/ 1)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    assert!(writer.retained_operation("absent").await?.is_none());
    let (payload, target, _) = fixture()?;
    let operation = notes_operation_intent(
        &target,
        &payload,
        StableId::new(owner.as_str())?,
        Generation::new(/*value*/ 1)?,
    )?;
    let queued = writer
        .prepare_operation(
            operation.clone(),
            crate::NOTES_REPLACE_TOPIC_V1,
            payload.clone(),
        )
        .await?;
    let before = writer.recovery_anchor().await?;
    let retained = writer
        .retained_operation(operation.operation_id().as_str())
        .await?
        .ok_or("missing original operation")?;
    assert_eq!(
        (
            retained.operation,
            retained.payload_json,
            retained.topic,
            retained.state
        ),
        (
            operation.clone(),
            payload.clone(),
            crate::NOTES_REPLACE_TOPIC_V1.to_string(),
            LocalOutcomeState::Queued
        )
    );
    assert_eq!(writer.recovery_anchor().await?, before);
    writer
        .mark_indeterminate(queued.occurrence_key, "fixture effect outcome unknown")
        .await?;
    let before = writer.recovery_anchor().await?;
    assert_eq!(
        writer
            .retained_operation(operation.operation_id().as_str())
            .await?
            .ok_or("missing original operation")?
            .state,
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(writer.recovery_anchor().await?, before);
    let transaction = writer.store().pool.begin_with("BEGIN IMMEDIATE").await?;
    drop(writer.store().commit_gate.checkpoint_attempt());
    transaction.rollback().await?;
    assert!(writer.checkpoint_fenced());
    let retained = writer
        .retained_operation(operation.operation_id().as_str())
        .await?
        .ok_or("fenced generation lost its read-only operation")?;
    assert_eq!(
        (retained.operation, retained.payload_json, retained.state),
        (
            operation.clone(),
            payload.clone(),
            LocalOutcomeState::Indeterminate
        )
    );
    assert_eq!(writer.recovery_anchor().await?, before);
    assert!(
        writer
            .prepare_operation(operation, crate::NOTES_REPLACE_TOPIC_V1, payload)
            .await
            .is_err()
    );
    Ok(())
}

struct ObservationAuthority {
    current: AtomicBool,
    checks: AtomicUsize,
}

impl ProductionAuthorityVerifier for ObservationAuthority {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        self.checks.fetch_add(1, Ordering::SeqCst);
        if self.current.load(Ordering::SeqCst) {
            Ok(())
        } else {
            Err("original observation authority was revoked".into())
        }
    }
}

#[tokio::test]
async fn status_rechecks_live_authority_after_real_sqlite_checkout() -> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d39")?;
    let layout = crate::cognitive_test_support::layout(&temp, &owner);
    let store = CognitiveStore::open(&layout).await?;
    let authority = Arc::new(ObservationAuthority {
        current: AtomicBool::new(true),
        checks: AtomicUsize::new(0),
    });
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        source(&owner, /*epoch*/ 1)?,
        authority.clone(),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    writer
        .admit("observation-live-status", "fixture", "{}")
        .await?;
    let before = store.recovery_anchor().await?;
    let pool = store.observation_pool();
    let mut held = Vec::new();
    for _ in 0..pool.options().get_max_connections() {
        held.push(pool.acquire().await?);
    }
    assert_eq!(pool.num_idle(), 0);

    // status first checks the real retained verifier, then its physical
    // durability-profile read must wait on this same exhausted SQLite pool.
    let checks = authority.checks.load(Ordering::SeqCst);
    let mut pending = Box::pin(writer.status("observation-live-status"));
    let waiting = std::future::poll_fn(|context| {
        std::task::Poll::Ready(std::future::Future::poll(pending.as_mut(), context).is_pending())
    })
    .await;
    assert!(waiting);
    assert_eq!(authority.checks.load(Ordering::SeqCst), checks + 1);
    authority.current.store(false, Ordering::SeqCst);
    drop(held);
    assert!(matches!(
        pending.await,
        Err(ProductionWriterError::AuthorityRejected(reason))
            if reason == "original observation authority was revoked"
    ));
    assert_eq!(store.recovery_anchor().await?, before);
    drop(writer);
    store.close().await;
    Ok(())
}
