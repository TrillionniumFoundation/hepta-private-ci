//! Real SQLite owner/reopen tests. The destination is an explicit durable test
//! device; actual HOS2 guest qualification is a separate, required native gate.

use super::*;
use crate::HOS2_CPU_PERIOD_NS;
use crate::HOS2_DESTINATION_V1;
use crate::HOS2_INSTALL_TOPIC_V1;
use crate::Hos2DeliveryId;
use crate::Hos2DeliveryObservation;
use crate::Hos2Device;
use crate::Hos2InstallBudgetV1;
use crate::ProductionHos2Target;
use pretty_assertions::assert_eq;
use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

#[path = "production_hos2_fixture_tests.rs"]
mod fixture;
use fixture::*;

#[tokio::test]
async fn hos2_binding_is_atomic_unique_and_reopens_with_unsigned_d() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let unsigned_sequence = i64::MAX as u64 + 19;
    let unsigned = fixture.request(unsigned_sequence)?;
    let unsigned_json = unsigned.to_json()?;
    let sqlite_sequence: String =
        sqlx::query_scalar("SELECT json_extract(?, '$.delivery.sequence')")
            .bind(&unsigned_json)
            .fetch_one(&fixture.writer.store.pool)
            .await?;
    assert_eq!(sqlite_sequence, format!("{unsigned_sequence:016x}"));
    assert_eq!(
        Hos2InstallBudgetV1::from_json(&unsigned_json)?
            .delivery
            .sequence()?,
        unsigned_sequence
    );
    assert!(
        fixture.prepare(OPERATION, unsigned_sequence).await.is_err(),
        "a new namespace cannot skip to a large sequence"
    );
    let sequence = 1;
    let request = fixture.request(sequence)?;
    let failed = fixture
        .writer
        .lease
        .admit_operation_with_fault(
            fixture.operation("hos2:aborted", &request)?,
            HOS2_INSTALL_TOPIC_V1,
            request.to_json()?,
            crate::LocalAdmissionFault::AfterOperationBeforeCommit,
        )
        .await;
    assert!(matches!(
        failed,
        Err(LocalLeaseOutboxError::TransactionAborted(_))
    ));
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_operation_ledger")
        .fetch_one(&fixture.writer.store.pool)
        .await?;
    assert_eq!(rows, 0);
    let queued = fixture.prepare(OPERATION, sequence).await?;
    assert!(fixture.prepare("hos2:other-k", sequence).await.is_err());
    assert!(fixture.prepare(OPERATION, sequence + 1).await.is_err());
    let mut changed_request = request.clone();
    changed_request.cap_ns = 2_002;
    assert!(
        fixture
            .writer
            .prepare_operation(
                fixture.operation(OPERATION, &changed_request)?,
                HOS2_INSTALL_TOPIC_V1,
                changed_request.to_json()?
            )
            .await
            .is_err()
    );
    let cut = fixture.writer.recovery_anchor().await?;
    drop(fixture);
    let reopened = Fixture::open(temp.path()).await?;
    let replay = reopened.prepare(OPERATION, sequence).await?;
    assert_eq!(
        (&replay.event_id, &replay.outbox_id, &replay.payload_json),
        (&queued.event_id, &queued.outbox_id, &queued.payload_json)
    );
    assert_eq!(reopened.writer.recovery_anchor().await?, cut);
    assert!(reopened.prepare("hos2:other-k", sequence).await.is_err());
    assert_eq!(
        Hos2InstallBudgetV1::from_json(&replay.payload_json)?
            .delivery
            .sequence()?,
        sequence
    );
    Ok(())
}

#[tokio::test]
async fn hos2_lost_ack_reconciles_original_d_without_resending() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let (binding, signed) = fixture.signed(&queued, /*nonce*/ 1).await?;
    fixture
        .device
        .lose_ack
        .store(/*val*/ true, Ordering::SeqCst);
    let outcome = fixture
        .dispatcher
        .dispatch(&fixture.writer, &signed, &binding, queued.clone())
        .await?;
    assert_eq!(outcome.state, LocalOutcomeState::Indeterminate);
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 1);
    assert!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
            .await?
            .is_empty()
    );
    drop(fixture);
    let reopened = Fixture::open(temp.path()).await?;
    assert_eq!(
        reopened
            .dispatcher
            .reconcile(&reopened.writer, /*limit*/ 8)
            .await?,
        1
    );
    assert_eq!(
        reopened.writer.status(OPERATION).await?,
        LocalOutcomeState::Committed
    );
    assert_eq!(reopened.device.calls.load(Ordering::SeqCst), 0);
    let (binding, fresh) = reopened.signed(&queued, /*nonce*/ 2).await?;
    assert!(
        reopened
            .dispatcher
            .dispatch(&reopened.writer, &fresh, &binding, queued)
            .await
            .is_err()
    );
    assert_eq!(reopened.device.calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn claim_rejection_preserves_same_k_d_until_fresh_external_authorization() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let claim = fixture.reject_claim(&queued).await?;
    assert_eq!(
        fixture
            .dispatcher
            .reconcile(&fixture.writer, /*limit*/ 8)
            .await?,
        0
    );
    assert_eq!(fixture.device.queries.load(Ordering::SeqCst), 0);
    let (binding, old_nonce) = fixture.signed(&queued, /*nonce*/ 1).await?;
    assert!(
        fixture
            .dispatcher
            .dispatch(&fixture.writer, &old_nonce, &binding, queued.clone())
            .await
            .is_err()
    );
    fixture.wait_eligible(&claim).await?;
    let pending = fixture
        .writer
        .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
        .await?;
    assert_eq!(pending.len(), 1);
    let mut expected_receipt = queued.clone();
    expected_receipt.replayed = true;
    assert_eq!(pending, vec![expected_receipt]);
    assert_eq!(
        fixture.writer.status(OPERATION).await?,
        LocalOutcomeState::Indeterminate
    );
    // The generic queue gate remains closed. Fresh authorization must reach
    // the original dispatcher's private current-proof branch instead.
    assert!(matches!(
        fixture
            .writer
            .lease
            .verify_queued_receipt_binding(
                &pending[0].occurrence_key,
                &pending[0].event_id,
                &pending[0].outbox_id,
                &pending[0].topic,
                &pending[0].payload_json,
                &pending[0].payload_sha256,
            )
            .await,
        Err(LocalLeaseOutboxError::StaleFence(_))
    ));
    let (binding, fresh) = fixture.signed(&pending[0], /*nonce*/ 2).await?;
    let mut wrong_event = pending[0].clone();
    wrong_event.event_id.push_str(":other");
    let mut wrong_outbox = pending[0].clone();
    wrong_outbox.outbox_id.push_str(":other");
    for forged in [wrong_event, wrong_outbox] {
        assert!(
            fixture
                .dispatcher
                .dispatch(&fixture.writer, &fresh, &binding, forged)
                .await
                .is_err()
        );
        assert_eq!(
            fixture
                .writer
                .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
                .await?,
            pending
        );
        assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    }
    let result = fixture
        .dispatcher
        .dispatch(&fixture.writer, &fresh, &binding, pending[0].clone())
        .await?;
    assert_eq!(result.state, LocalOutcomeState::Committed);
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 1);
    assert!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
            .await?
            .is_empty()
    );
    Ok(())
}

#[tokio::test]
async fn entry_rejection_keeps_nonce_consumed_and_requires_a_new_grant() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let claim = fixture
        .writer
        .claim_dispatch_lease(&queued, /*lease_duration_ms*/ 5_000)
        .await?;
    let (binding, signed) = fixture.signed(&queued, /*nonce*/ 1).await?;
    fixture.clock.calls.store(/*val*/ 0, Ordering::SeqCst);
    fixture
        .clock
        .expire_at_entry
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        fixture
            .dispatcher
            .dispatch(&fixture.writer, &signed, &binding, queued.clone())
            .await,
        Err(ProductionWriterError::FinalUse(_))
    ));
    fixture
        .clock
        .expire_at_entry
        .store(/*val*/ false, Ordering::SeqCst);
    assert!(matches!(
        fixture.authority.claim(&signed, &binding),
        Err(FinalUseError::AlreadyClaimed)
    ));
    let stage: String = sqlx::query_scalar("SELECT json_extract(proof_json, '$.stage') FROM cognitive_operation_pre_boundary_rejections")
        .fetch_one(&fixture.writer.store.pool).await?;
    assert_eq!(stage, "entry");
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    fixture.wait_eligible(&claim).await?;
    let (binding, fresh) = fixture.signed(&queued, /*nonce*/ 2).await?;
    assert_eq!(
        fixture
            .dispatcher
            .dispatch(&fixture.writer, &fresh, &binding, queued)
            .await?
            .state,
        LocalOutcomeState::Committed
    );
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 1);
    Ok(())
}

#[tokio::test]
async fn reconciliation_wins_before_reauthorization_entry_and_foreign_fences_fail() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let claim = fixture.reject_claim(&queued).await?;
    let request = fixture
        .writer
        .reconciliation_request(OPERATION, HOS2_DESTINATION_V1)
        .await?;
    let binding = fixture.writer.reauthorization_binding(&request);
    let mut foreign = binding.clone();
    foreign.owner_generation += 1;
    assert!(!operation_claims::has_rejection_proof(&fixture.writer.store, &foreign).await?);
    assert!(
        !operation_claims::awaiting_reauthorization(
            &fixture.writer.store,
            &foreign,
            claim.next_eligible_at_unix_ms
        )
        .await?
    );
    assert!(
        operation_claims::claim_reauthorization(
            &fixture.writer.store,
            &foreign,
            &queued,
            [2; 32],
            claim.next_eligible_at_unix_ms,
            PRODUCTION_DISPATCH_CLAIM_LEASE_MS
        )
        .await
        .is_err()
    );
    let mut foreign = binding.clone();
    foreign.fencing_token.push_str(":other");
    assert!(
        operation_claims::claim_reauthorization(
            &fixture.writer.store,
            &foreign,
            &queued,
            [2; 32],
            claim.next_eligible_at_unix_ms,
            PRODUCTION_DISPATCH_CLAIM_LEASE_MS
        )
        .await
        .is_err()
    );
    let mut foreign = binding.clone();
    foreign.authority_epoch += 1;
    assert!(
        operation_claims::claim_reauthorization(
            &fixture.writer.store,
            &foreign,
            &queued,
            [2; 32],
            claim.next_eligible_at_unix_ms,
            PRODUCTION_DISPATCH_CLAIM_LEASE_MS
        )
        .await
        .is_err()
    );
    let mut foreign = binding.clone();
    foreign.owner_epoch += 1;
    assert!(
        operation_claims::claim_reauthorization(
            &fixture.writer.store,
            &foreign,
            &queued,
            [2; 32],
            claim.next_eligible_at_unix_ms,
            PRODUCTION_DISPATCH_CLAIM_LEASE_MS
        )
        .await
        .is_err()
    );
    let mut foreign = binding.clone();
    foreign.authority_grant_sha256 = Sha256Digest::for_bytes(b"different source issuer grant");
    assert!(
        operation_claims::claim_reauthorization(
            &fixture.writer.store,
            &foreign,
            &queued,
            [2; 32],
            claim.next_eligible_at_unix_ms,
            PRODUCTION_DISPATCH_CLAIM_LEASE_MS
        )
        .await
        .is_err()
    );
    let retry = operation_claims::claim_reauthorization(
        &fixture.writer.store,
        &binding,
        &queued,
        [2; 32],
        claim.next_eligible_at_unix_ms,
        PRODUCTION_DISPATCH_CLAIM_LEASE_MS,
    )
    .await?
    .ok_or("expected the internal proof to produce one retry claim")?;
    fixture
        .writer
        .reconcile(OPERATION, LocalReconcileOutcome::StillIndeterminate)
        .await?;
    assert!(
        operation_claims::enter_reauthorization(
            &fixture.writer.store,
            &binding,
            &retry.claim,
            &retry.dispatch_event_id,
            claim.next_eligible_at_unix_ms
        )
        .await
        .is_err()
    );
    assert_eq!(
        fixture.writer.status(OPERATION).await?,
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    assert!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
            .await?
            .is_empty()
    );
    Ok(())
}

#[tokio::test]
async fn a_reconciliation_event_before_retry_claim_invalidates_the_original_proof() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let claim = fixture.reject_claim(&queued).await?;
    let request = fixture
        .writer
        .reconciliation_request(OPERATION, HOS2_DESTINATION_V1)
        .await?;
    let binding = fixture.writer.reauthorization_binding(&request);
    fixture
        .writer
        .reconcile(OPERATION, LocalReconcileOutcome::StillIndeterminate)
        .await?;
    assert!(
        operation_claims::claim_reauthorization(
            &fixture.writer.store,
            &binding,
            &queued,
            [2; 32],
            claim.next_eligible_at_unix_ms,
            PRODUCTION_DISPATCH_CLAIM_LEASE_MS
        )
        .await?
        .is_none()
    );
    assert!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
            .await?
            .is_empty()
    );
    assert_eq!(
        fixture.writer.status(OPERATION).await?,
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn not_seen_and_reason_strings_cannot_create_a_reauthorization_proof() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    fixture
        .writer
        .mark_indeterminate(OPERATION, "final-use claim rejected: NotSeen before entry")
        .await?;
    assert_eq!(
        fixture
            .dispatcher
            .reconcile(&fixture.writer, /*limit*/ 8)
            .await?,
        1
    );
    assert_eq!(
        fixture.writer.status(OPERATION).await?,
        LocalOutcomeState::Indeterminate
    );
    assert!(
        fixture
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
            .await?
            .is_empty()
    );
    let (binding, fresh) = fixture.signed(&queued, /*nonce*/ 2).await?;
    assert!(
        fixture
            .dispatcher
            .dispatch(&fixture.writer, &fresh, &binding, queued)
            .await
            .is_err()
    );
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_operation_pre_boundary_rejections")
            .fetch_one(&fixture.writer.store.pool)
            .await?;
    assert_eq!(count, 0);
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    Ok(())
}

pub(super) fn checkpoint(phase: &str) -> std::io::Result<()> {
    if std::env::var("HEPTA_HOS2_REAUTH_TEST_PHASE")
        .ok()
        .as_deref()
        != Some(phase)
    {
        return Ok(());
    }
    let path = std::env::var_os("HEPTA_HOS2_REAUTH_TEST_READY")
        .ok_or_else(|| std::io::Error::other("child checkpoint requires a ready path"))?;
    let mut ready = OpenOptions::new().write(true).create_new(true).open(path)?;
    ready.write_all(phase.as_bytes())?;
    ready.sync_all()?;
    loop {
        std::thread::park();
    }
}

#[path = "production_hos2_process_tests.rs"]
mod process_tests;

#[path = "production_hos2_ordering_tests.rs"]
mod ordering_tests;

#[path = "production_hos2_conflict_tests.rs"]
mod conflict_tests;

#[path = "production_hos2_reauthorization_cursor_tests.rs"]
mod reauthorization_cursor_tests;
