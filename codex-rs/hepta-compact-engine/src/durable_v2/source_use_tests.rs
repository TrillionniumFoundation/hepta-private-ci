//! Ordinary temporary-database regressions for current-source recovery.
//! The clock and source-owner responses are explicit test fixtures.

use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use ed25519_dalek::Signer;
use tempfile::TempDir;

use super::CurrentSourceValidatedRecoveryErrorV1;
use super::RecoveryClockV1;
use crate::durable_v2::DurableCompactionError;
use crate::durable_v2::MemoryCheckpointCoordinatorV2;
use crate::durable_v2::VerifiedCompactionPublicationV1;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;
use crate::operational_contract::CurrentSourceUseBindingV1;
use crate::operational_contract::CurrentSourceUseErrorV1;
use crate::operational_contract::CurrentSourceUseFuture;
use crate::operational_contract::CurrentSourceUseReceiptV1;
use crate::operational_contract::CurrentSourceUseValidatorV1;

const NOW: u64 = 1_800_000_000;
const LEASE_EXPIRES: u64 = NOW + 60;

struct FixtureClock(AtomicU64);

impl AuthorityClock for FixtureClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

struct OwnerFixture {
    directory: TempDir,
    trust: ProductTrustFixture,
    coordinator: MemoryCheckpointCoordinatorV2,
    first: VerifiedCompactionPublicationV1,
    clock: FixtureClock,
}

impl OwnerFixture {
    async fn new() -> Self {
        let directory = TempDir::new().expect("private test directory");
        let owner = StableId::new("agent:source-use:owner").expect("owner id");
        let trust = ProductTrustFixture::new(&owner);
        let url = format!(
            "sqlite://{}",
            directory.path().join("source-use.db").display()
        );
        let coordinator = MemoryCheckpointCoordinatorV2::open(
            &url,
            owner.as_str(),
            trust.root.verifying_key().to_bytes(),
            &trust.manifest_bytes,
            "lease:source-use",
            /*lease_epoch*/ 1,
            LEASE_EXPIRES,
            NOW,
        )
        .await
        .expect("open real durable owner");
        let first = sealed_publication(
            &trust,
            &["memory:source-use:a"],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 1,
            None,
            "source-use-first",
        );
        coordinator
            .publish_verified_checkpoint("operation:source-use:first", &first, NOW + 500, NOW)
            .await
            .expect("publish real signed checkpoint");
        Self {
            directory,
            trust,
            coordinator,
            first,
            clock: FixtureClock(AtomicU64::new(NOW * 1_000 + 500)),
        }
    }

    async fn admission_commit_time(&self) -> Option<i64> {
        // Read the real published admission through a separate read-only
        // connection; recovery must not replace this historical timestamp.
        let config = SqliteConfig::new_for_testing(
            self.directory
                .path()
                .try_into()
                .expect("absolute private test directory"),
        );
        let pool = config
            .open_read_only_pool(&self.directory.path().join("source-use.db"))
            .await
            .expect("read-only admission observation");
        let value = sqlx::query_scalar::<_, Option<i64>>(
            "SELECT committed_at_unix_seconds
             FROM compaction_publication_admissions_v2
             WHERE owner_id = ? AND idempotency_key = ?",
        )
        .bind(self.coordinator.owner_id())
        .bind("operation:source-use:first")
        .fetch_one(&pool)
        .await
        .expect("published admission");
        pool.close().await;
        value
    }

    fn next_publication(&self) -> VerifiedCompactionPublicationV1 {
        sealed_publication(
            &self.trust,
            &["memory:source-use:a", "memory:source-use:b"],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 2,
            Some(self.first.candidate().checkpoint().checkpoint_digest),
            "source-use-second",
        )
    }
}

#[derive(Clone, Copy)]
enum SourceAction<'a> {
    Accept,
    SetMilliseconds(u64),
    Revoke(&'a MemoryCheckpointCoordinatorV2, Digest32),
    Publish(
        &'a MemoryCheckpointCoordinatorV2,
        &'a VerifiedCompactionPublicationV1,
    ),
    PublishThenRevoke(
        &'a MemoryCheckpointCoordinatorV2,
        &'a VerifiedCompactionPublicationV1,
    ),
}

struct FixtureValidator<'a> {
    clock: &'a FixtureClock,
    action: SourceAction<'a>,
    calls: AtomicUsize,
}

impl<'a> FixtureValidator<'a> {
    fn accepting(clock: &'a FixtureClock) -> Self {
        Self {
            clock,
            action: SourceAction::Accept,
            calls: AtomicUsize::new(0),
        }
    }
}

impl CurrentSourceUseValidatorV1 for FixtureValidator<'_> {
    fn validate_current_use<'a>(
        &'a self,
        binding: &'a CurrentSourceUseBindingV1,
        now_unix_seconds: u64,
    ) -> CurrentSourceUseFuture<'a> {
        Box::pin(async move {
            self.calls.fetch_add(1, Ordering::SeqCst);
            // The explicit yield exercises a suspended owner call, not merely
            // an immediately Ready synthetic response.
            tokio::task::yield_now().await;
            match self.action {
                SourceAction::Accept => {}
                SourceAction::SetMilliseconds(milliseconds) => {
                    self.clock.0.store(milliseconds, Ordering::SeqCst);
                }
                SourceAction::Revoke(owner, checkpoint) => {
                    self.clock.0.store((NOW + 1) * 1_000, Ordering::SeqCst);
                    owner
                        .revoke_checkpoint(
                            checkpoint,
                            Digest32::of_bytes(b"source-owner-revocation"),
                            NOW + 1,
                        )
                        .await
                        .expect("real checkpoint revocation");
                }
                SourceAction::Publish(owner, publication)
                | SourceAction::PublishThenRevoke(owner, publication) => {
                    self.clock.0.store((NOW + 1) * 1_000, Ordering::SeqCst);
                    owner
                        .publish_verified_checkpoint(
                            "operation:source-use:second",
                            publication,
                            NOW + 500,
                            NOW + 1,
                        )
                        .await
                        .expect("real successor publication");
                    if matches!(self.action, SourceAction::PublishThenRevoke(_, _)) {
                        self.clock.0.store((NOW + 2) * 1_000, Ordering::SeqCst);
                        owner
                            .revoke_checkpoint(
                                publication.candidate().checkpoint().checkpoint_digest,
                                Digest32::of_bytes(b"new-head-revocation"),
                                NOW + 2,
                            )
                            .await
                            .expect("real successor revocation");
                    }
                }
            }
            Ok(CurrentSourceUseReceiptV1 {
                owner_cut_digest: binding.owner_cut_digest()?,
                deletion_correction_frontier_digest: Digest32::of_bytes(b"source-frontier"),
                retention_revocation_state_digest: Digest32::of_bytes(b"source-retention"),
                validation_revision: 1,
                validated_at_unix_seconds: now_unix_seconds,
                expires_at_unix_seconds: NOW + 20,
            })
        })
    }
}

#[tokio::test]
async fn validated_recovery_returns_exact_signed_payload_and_source_receipt() {
    let fixture = OwnerFixture::new().await;
    let original_commit_time = fixture.admission_commit_time().await;
    assert_eq!(
        original_commit_time,
        Some(i64::try_from(NOW).expect("fixture time"))
    );
    fixture.clock.0.store((NOW + 5) * 1_000, Ordering::SeqCst);
    let validator = FixtureValidator::accepting(&fixture.clock);
    let selected = fixture
        .coordinator
        .recover_current_checkpoint_validated(
            "scope:e2e",
            "purpose:e2e",
            &fixture.clock,
            &validator,
        )
        .await
        .expect("validated source use")
        .expect("checkpoint exists");
    assert_eq!(
        selected.selection().checkpoint_digest(),
        fixture.first.candidate().checkpoint().checkpoint_digest
    );
    assert_eq!(
        selected
            .selection()
            .publication()
            .candidate()
            .semantic_payload()
            .payload,
        fixture.first.candidate().semantic_payload().payload
    );
    assert_eq!(selected.binding().owner_generation, 1);
    assert_eq!(
        selected.receipt().owner_cut_digest,
        selected
            .binding()
            .owner_cut_digest()
            .expect("exact owner cut")
    );
    assert_eq!(validator.calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.admission_commit_time().await, original_commit_time);
}

#[tokio::test]
async fn source_receipt_expiry_is_rechecked_after_the_validator_wait() {
    let fixture = OwnerFixture::new().await;
    let mut validator = FixtureValidator::accepting(&fixture.clock);
    validator.action = SourceAction::SetMilliseconds((NOW + 20) * 1_000);
    let result = fixture
        .coordinator
        .recover_current_checkpoint_validated(
            "scope:e2e",
            "purpose:e2e",
            &fixture.clock,
            &validator,
        )
        .await;
    assert!(matches!(
        result,
        Err(CurrentSourceValidatedRecoveryErrorV1::CurrentSource(
            CurrentSourceUseErrorV1::Stale
        ))
    ));
    assert_eq!(validator.calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn subsecond_clock_rollback_during_source_validation_is_rejected() {
    let fixture = OwnerFixture::new().await;
    let mut validator = FixtureValidator::accepting(&fixture.clock);
    validator.action = SourceAction::SetMilliseconds(NOW * 1_000 + 499);
    let result = fixture
        .coordinator
        .recover_current_checkpoint_validated(
            "scope:e2e",
            "purpose:e2e",
            &fixture.clock,
            &validator,
        )
        .await;
    assert!(matches!(
        result,
        Err(CurrentSourceValidatedRecoveryErrorV1::CurrentSource(
            CurrentSourceUseErrorV1::Stale
        ))
    ));
    assert_eq!(validator.calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn final_transaction_rechecks_the_lease_after_the_preparation_wait() {
    let fixture = OwnerFixture::new().await;
    let mut prepared = fixture
        .coordinator
        .prepare_current_source_use("scope:e2e", "purpose:e2e", &fixture.clock)
        .await
        .expect("prepare source use")
        .expect("checkpoint exists");
    let receipt = CurrentSourceUseReceiptV1 {
        owner_cut_digest: prepared.binding().owner_cut_digest().expect("owner cut"),
        deletion_correction_frontier_digest: Digest32::of_bytes(b"frontier"),
        retention_revocation_state_digest: Digest32::of_bytes(b"retention"),
        validation_revision: 1,
        validated_at_unix_seconds: NOW,
        // Keep the source receipt live to isolate the owner-lease boundary.
        expires_at_unix_seconds: LEASE_EXPIRES + 60,
    };
    prepared
        .validate_receipt(&receipt)
        .expect("live source receipt");
    tokio::task::yield_now().await;
    fixture
        .clock
        .0
        .store(LEASE_EXPIRES * 1_000, Ordering::SeqCst);
    let result = fixture
        .coordinator
        .finish_current_source_use(prepared, receipt)
        .await;
    assert!(matches!(
        result,
        Err(CurrentSourceValidatedRecoveryErrorV1::Coordinator(
            crate::durable_v2::CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Conflict(_)
            )
        ))
    ));
}

#[tokio::test]
async fn legitimate_revocation_during_source_validation_rejects_the_old_selection() {
    let fixture = OwnerFixture::new().await;
    let checkpoint = fixture.first.candidate().checkpoint().checkpoint_digest;
    let mut validator = FixtureValidator::accepting(&fixture.clock);
    validator.action = SourceAction::Revoke(&fixture.coordinator, checkpoint);
    let result = fixture
        .coordinator
        .recover_current_checkpoint_validated(
            "scope:e2e",
            "purpose:e2e",
            &fixture.clock,
            &validator,
        )
        .await;
    assert!(matches!(
        result,
        Err(CurrentSourceValidatedRecoveryErrorV1::CurrentSource(
            CurrentSourceUseErrorV1::Stale
        ))
    ));
    assert_eq!(validator.calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn legitimate_successor_during_source_validation_rejects_the_old_binding() {
    let fixture = OwnerFixture::new().await;
    let second = fixture.next_publication();
    let mut validator = FixtureValidator::accepting(&fixture.clock);
    validator.action = SourceAction::Publish(&fixture.coordinator, &second);
    let result = fixture
        .coordinator
        .recover_current_checkpoint_validated(
            "scope:e2e",
            "purpose:e2e",
            &fixture.clock,
            &validator,
        )
        .await;
    assert!(matches!(
        result,
        Err(CurrentSourceValidatedRecoveryErrorV1::CurrentSource(
            CurrentSourceUseErrorV1::Stale
        ))
    ));
    let current = fixture
        .coordinator
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 1)
        .await
        .expect("current durable checkpoint")
        .expect("successor exists");
    assert_eq!(
        current.checkpoint_digest(),
        second.candidate().checkpoint().checkpoint_digest
    );
}

#[tokio::test]
async fn an_unchanged_revoked_head_still_allows_its_valid_predecessor_fallback() {
    let fixture = OwnerFixture::new().await;
    let second = fixture.next_publication();
    fixture.clock.0.store((NOW + 1) * 1_000, Ordering::SeqCst);
    fixture
        .coordinator
        .publish_verified_checkpoint("operation:source-use:second", &second, NOW + 500, NOW + 1)
        .await
        .expect("publish successor");
    fixture.clock.0.store((NOW + 2) * 1_000, Ordering::SeqCst);
    fixture
        .coordinator
        .revoke_checkpoint(
            second.candidate().checkpoint().checkpoint_digest,
            Digest32::of_bytes(b"preexisting-head-revocation"),
            NOW + 2,
        )
        .await
        .expect("revoke successor before selection");
    fixture.clock.0.store((NOW + 3) * 1_000, Ordering::SeqCst);
    let validator = FixtureValidator::accepting(&fixture.clock);
    let selected = fixture
        .coordinator
        .recover_current_checkpoint_validated(
            "scope:e2e",
            "purpose:e2e",
            &fixture.clock,
            &validator,
        )
        .await
        .expect("valid predecessor recovery")
        .expect("predecessor exists");
    assert!(selected.selection().fell_back_from_revoked_head());
    assert_eq!(
        selected.selection().checkpoint_digest(),
        fixture.first.candidate().checkpoint().checkpoint_digest
    );
}

#[tokio::test]
async fn a_changed_revoked_head_is_rejected_even_when_the_selected_predecessor_matches() {
    let fixture = OwnerFixture::new().await;
    let second = fixture.next_publication();
    let mut validator = FixtureValidator::accepting(&fixture.clock);
    validator.action = SourceAction::PublishThenRevoke(&fixture.coordinator, &second);
    let result = fixture
        .coordinator
        .recover_current_checkpoint_validated(
            "scope:e2e",
            "purpose:e2e",
            &fixture.clock,
            &validator,
        )
        .await;
    assert!(matches!(
        result,
        Err(CurrentSourceValidatedRecoveryErrorV1::CurrentSource(
            CurrentSourceUseErrorV1::Stale
        ))
    ));
    let current = fixture
        .coordinator
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 2)
        .await
        .expect("current durable fallback")
        .expect("predecessor remains");
    assert!(current.fell_back_from_revoked_head());
    assert_eq!(
        current.checkpoint_digest(),
        fixture.first.candidate().checkpoint().checkpoint_digest
    );
}

#[tokio::test]
async fn a_legitimate_manifest_successor_rejects_an_older_source_preparation() {
    let fixture = OwnerFixture::new().await;
    let prepared = fixture
        .coordinator
        .prepare_current_source_use("scope:e2e", "purpose:e2e", &fixture.clock)
        .await
        .expect("prepare current source")
        .expect("checkpoint exists");
    let receipt = CurrentSourceUseReceiptV1 {
        owner_cut_digest: prepared.binding().owner_cut_digest().expect("owner cut"),
        deletion_correction_frontier_digest: Digest32::of_bytes(b"frontier"),
        retention_revocation_state_digest: Digest32::of_bytes(b"retention"),
        validation_revision: 1,
        validated_at_unix_seconds: NOW,
        expires_at_unix_seconds: NOW + 20,
    };
    let mut manifest = fixture.trust.registry.manifest().clone();
    manifest.sequence += 1;
    manifest.predecessor_manifest_digest = Some(fixture.trust.registry.manifest_digest());
    manifest.signature = fixture
        .trust
        .root
        .sign(&manifest.signing_bytes().expect("successor signing bytes"))
        .to_bytes();
    let bytes = manifest.encode().expect("signed successor manifest");
    tokio::task::yield_now().await;
    fixture.clock.0.store((NOW + 1) * 1_000, Ordering::SeqCst);
    let mut current_owner = fixture.coordinator.clone();
    let digest = current_owner
        .install_successor_manifest(&bytes, NOW + 1)
        .await
        .expect("legitimate durable manifest successor");
    assert_ne!(digest, fixture.trust.registry.manifest_digest());
    let result = fixture
        .coordinator
        .finish_current_source_use(prepared, receipt)
        .await;
    assert!(matches!(
        result,
        Err(CurrentSourceValidatedRecoveryErrorV1::Coordinator(
            crate::durable_v2::CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Conflict(_)
            )
        ))
    ));
}

#[test]
fn whole_second_projection_preserves_the_millisecond_boundary() {
    let clock = FixtureClock(AtomicU64::new(10_999));
    let mut observed = RecoveryClockV1::new(&clock);
    assert_eq!(observed.sample_seconds(), Ok(10));
    clock.0.store(11_000, Ordering::SeqCst);
    assert_eq!(observed.sample_seconds(), Ok(11));
}

#[test]
fn rollback_inside_one_second_is_rejected() {
    let clock = FixtureClock(AtomicU64::new(10_999));
    let mut observed = RecoveryClockV1::new(&clock);
    assert_eq!(observed.sample_seconds(), Ok(10));
    clock.0.store(10_998, Ordering::SeqCst);
    assert_eq!(
        observed.sample_seconds(),
        Err(CurrentSourceUseErrorV1::Stale)
    );
}

#[test]
fn unavailable_clock_does_not_supply_a_timestamp() {
    struct Unavailable;
    impl AuthorityClock for Unavailable {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            Err(AuthorityTrustError::Unavailable)
        }
    }
    let mut observed = RecoveryClockV1::new(&Unavailable);
    assert_eq!(
        observed.sample_seconds(),
        Err(CurrentSourceUseErrorV1::Unavailable)
    );
}

#[tokio::test]
async fn lease_expiry_while_final_begin_immediate_waits_is_rejected() {
    struct ObservedClock<'a> {
        clock: &'a FixtureClock,
        samples: AtomicUsize,
    }

    impl AuthorityClock for ObservedClock<'_> {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            self.samples.fetch_add(1, Ordering::SeqCst);
            self.clock.now_unix_ms()
        }
    }

    let fixture = OwnerFixture::new().await;
    let original_commit_time = fixture.admission_commit_time().await;
    let clock = ObservedClock {
        clock: &fixture.clock,
        samples: AtomicUsize::new(0),
    };
    let prepared = fixture
        .coordinator
        .prepare_current_source_use("scope:e2e", "purpose:e2e", &clock)
        .await
        .expect("prepare before the real writer takes the lock")
        .expect("checkpoint exists");
    let receipt = CurrentSourceUseReceiptV1 {
        owner_cut_digest: prepared.binding().owner_cut_digest().expect("owner cut"),
        deletion_correction_frontier_digest: Digest32::of_bytes(b"frontier"),
        retention_revocation_state_digest: Digest32::of_bytes(b"retention"),
        validation_revision: 1,
        validated_at_unix_seconds: NOW,
        // The source receipt remains live at the original owner-lease endpoint.
        expires_at_unix_seconds: LEASE_EXPIRES + 60,
    };

    let config = SqliteConfig::new_for_testing(
        fixture
            .directory
            .path()
            .try_into()
            .expect("absolute private test directory"),
    );
    let writer_pool = config
        .open_durable_evidence_pool(&fixture.directory.path().join("source-use.db"))
        .await
        .expect("independent real SQLite writer pool");
    let mut writer = writer_pool
        .acquire()
        .await
        .expect("independent real SQLite writer");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *writer)
        .await
        .expect("hold the SQLite writer reservation");
    let samples_before_finish = clock.samples.load(Ordering::SeqCst);
    let mut finish = Box::pin(
        fixture
            .coordinator
            .finish_current_source_use(prepared, receipt),
    );

    // The public finish wrapper first checks the active manifest through an
    // awaited read. Drive that same future until its inner pre-transaction
    // clock sample is observed; an earlier Pending is not this phase boundary.
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(finish.as_mut(), context),
            std::task::Poll::Pending
        ));
        let observed = clock.samples.load(Ordering::SeqCst);
        if observed == samples_before_finish + 1 {
            std::task::Poll::Ready(())
        } else {
            assert_eq!(observed, samples_before_finish);
            std::task::Poll::Pending
        }
    })
    .await;

    // The first sample precedes BEGIN IMMEDIATE. With the independent writer
    // still holding that lock, polling must suspend at the transaction await.
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(finish.as_mut(), context),
            std::task::Poll::Pending
        ));
        assert_eq!(
            clock.samples.load(Ordering::SeqCst),
            samples_before_finish + 1
        );
        std::task::Poll::Ready(())
    })
    .await;
    tokio::task::yield_now().await;
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(finish.as_mut(), context),
            std::task::Poll::Pending
        ));
        assert_eq!(
            clock.samples.load(Ordering::SeqCst),
            samples_before_finish + 1
        );
        std::task::Poll::Ready(())
    })
    .await;

    fixture
        .clock
        .0
        .store(LEASE_EXPIRES * 1_000, Ordering::SeqCst);
    sqlx::query("ROLLBACK")
        .execute(&mut *writer)
        .await
        .expect("release the real writer only after lease equality");
    let result = finish.await;
    assert!(matches!(
        result,
        Err(CurrentSourceValidatedRecoveryErrorV1::Coordinator(
            crate::durable_v2::CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Conflict(_)
            )
        ))
    ));
    assert!(clock.samples.load(Ordering::SeqCst) > samples_before_finish + 1);
    drop(writer);
    writer_pool.close().await;
    assert_eq!(fixture.admission_commit_time().await, original_commit_time);
}
