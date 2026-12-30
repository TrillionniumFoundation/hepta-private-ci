//! These tests execute the real artifact owner and files. Keys and model
//! metadata are explicit fixtures, never a positive-learning/adoption claim.

use std::fs;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::original_test_support::TestDir;
use super::original_test_support::digest;
use super::original_test_support::id;
use super::original_test_support::key;
use super::original_test_support::lease;
use super::original_test_support::manifest;
use super::original_test_support::scope;
use super::original_test_support::trust;
use super::*;
use crate::OriginalArtifactPublicationReadbackErrorV1;
use crate::RegistryHeadWitnessV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;

#[path = "owner_service_readback_support_tests.rs"]
mod support;
use support::OriginalPublicationReadbackFixture;

#[test]
fn original_publication_readback_observes_lost_reply_without_republishing() {
    let fixture = OriginalPublicationReadbackFixture::fresh();
    let before = fixture.bytes();
    let original = fixture
        .service
        .host
        .recover_publication(&fixture.baseline.operation_id)
        .fixture("actual checkpoint")
        .fixture("started original operation")
        .checkpoint;
    let read = fixture
        .service
        .read_original_publication_current(&fixture.baseline.operation_id, fixture.baseline_intent)
        .fixture("actual original readback");
    assert_eq!(read.checkpoint(), &original);
    assert_eq!(
        read.checkpoint().phase,
        ArtifactPublicationPhaseV1::Acknowledged
    );
    assert_eq!(
        read.current().receipt(),
        original.registry_receipt.fixture("original registry")
    );
    assert!(!read.authority().grants_any());
    assert!(read.observed_unix_millis() >= fixture.baseline.now);
    assert_eq!(fixture.bytes(), before);
    assert!(fixture.service.recovery_required().is_none());
}

#[test]
fn original_publication_readback_leaves_pending_and_recovery_block_unchanged() {
    let mut fixture = OriginalPublicationReadbackFixture::fresh();
    let (request, intent) = fixture.begin_pending();
    let before = fixture.bytes();
    let original_registry = fixture.service.registry().clone();
    let read = fixture
        .service
        .read_original_publication_current(&request.operation_id, intent)
        .fixture("pending original readback");
    assert_eq!(
        read.checkpoint().phase,
        ArtifactPublicationPhaseV1::Prepared
    );
    assert_eq!(read.checkpoint().registry_receipt, None);
    assert_eq!(
        read.current().receipt().head_digest,
        original_registry.snapshot().head_digest
    );
    assert_eq!(
        fixture.service.recovery_required(),
        Some(&request.operation_id)
    );
    assert_eq!(
        fixture.service.registry().records(),
        original_registry.records()
    );
    assert_eq!(
        fixture.service.registry().snapshot().head_digest,
        original_registry.snapshot().head_digest
    );
    assert_eq!(fixture.bytes(), before);
}

#[test]
fn original_publication_readback_cold_reopens_exact_pending_without_completion() {
    let mut fixture = OriginalPublicationReadbackFixture::fresh();
    let (request, intent) = fixture.begin_pending();
    let before = fixture.bytes();
    let fixture = fixture.reopen();
    let read = fixture
        .service
        .read_original_publication_current(&request.operation_id, intent)
        .fixture("original pending after reopen");
    assert_eq!(
        read.checkpoint().phase,
        ArtifactPublicationPhaseV1::Prepared
    );
    assert_eq!(
        fixture.service.recovery_required(),
        Some(&request.operation_id)
    );
    assert_eq!(fixture.bytes(), before);
}

#[test]
fn original_publication_readback_refuses_missing_or_changed_expected_operation() {
    let fixture = OriginalPublicationReadbackFixture::fresh();
    let before = fixture.bytes();
    for (operation, intent) in [
        (fixture.baseline.operation_id.clone(), Digest32::ZERO),
        (
            fixture.baseline.operation_id.clone(),
            digest("another-original-intent"),
        ),
        (
            id("never-started-original-operation"),
            fixture.baseline_intent,
        ),
    ] {
        assert!(
            fixture
                .service
                .read_original_publication_current(&operation, intent)
                .is_err()
        );
        assert_eq!(fixture.bytes(), before);
        assert!(fixture.service.recovery_required().is_none());
    }
}

#[test]
fn original_publication_readback_refuses_actual_checkpoint_or_current_damage() {
    let fixture = OriginalPublicationReadbackFixture::fresh();
    let checkpoint = fixture.checkpoint_file(&fixture.baseline.operation_id, "0");
    let original = fs::read(&checkpoint).fixture("checkpoint before mutation");
    fs::write(&checkpoint, b"actual malformed original checkpoint").fixture("damage checkpoint");
    let damaged = fixture.bytes();
    assert!(
        fixture
            .service
            .read_original_publication_current(
                &fixture.baseline.operation_id,
                fixture.baseline_intent,
            )
            .is_err()
    );
    assert_eq!(fixture.bytes(), damaged);
    fs::write(&checkpoint, original).fixture("restore only the test's own checkpoint");
    let head = fs::read_dir(fixture.directory.root.join("heads"))
        .fixture("heads")
        .next()
        .fixture("head entry")
        .fixture("actual head")
        .path();
    let mut bytes = fs::read(&head).fixture("head bytes");
    let last = bytes.last_mut().fixture("nonempty original head");
    *last ^= 1;
    fs::write(&head, bytes).fixture("damage actual head");
    let damaged = fixture.bytes();
    assert!(
        fixture
            .service
            .read_original_publication_current(
                &fixture.baseline.operation_id,
                fixture.baseline_intent,
            )
            .is_err()
    );
    assert_eq!(fixture.bytes(), damaged);
}

#[test]
fn original_publication_readback_uses_live_clock_not_an_old_request_timestamp() {
    let fixture = OriginalPublicationReadbackFixture::expired_current();
    fixture
        .service
        .current_registry_view(fixture.baseline.now)
        .fixture("legacy explicit historical clock is not this new readback");
    let before = fixture.bytes();
    assert!(matches!(
        fixture.service.read_original_publication_current(
            &fixture.baseline.operation_id,
            fixture.baseline_intent,
        ),
        Err(OriginalArtifactPublicationReadbackErrorV1::Owner(
            ArtifactOwnerHostError::CurrentHeadExpired | ArtifactOwnerHostError::CurrentHeadContext
        ))
    ));
    assert_eq!(fixture.bytes(), before);
}

#[test]
fn original_publication_readback_bounds_the_actual_transaction_scan() {
    let fixture = OriginalPublicationReadbackFixture::fresh();
    let directory = fixture.directory.root.join("transactions");
    // These are real regular files ignored by the legacy receipt decoder. The
    // actual bounded scanner must count them, not only matching checkpoints.
    for index in 0..4_097 {
        fs::write(
            directory.join(format!("readback-bound-{index}.ignored")),
            b"",
        )
        .fixture("actual original transaction-directory entry");
    }
    let before = fixture.bytes();
    assert!(matches!(
        fixture.service.read_original_publication_current(
            &fixture.baseline.operation_id,
            fixture.baseline_intent,
        ),
        Err(OriginalArtifactPublicationReadbackErrorV1::Owner(
            ArtifactOwnerHostError::Capacity
        ))
    ));
    assert_eq!(fixture.bytes(), before);
    assert!(fixture.service.recovery_required().is_none());
}

#[test]
fn original_publication_readback_refuses_pending_physical_withdrawal() {
    let fixture = OriginalPublicationReadbackFixture::fresh();
    let pending = fixture.directory.root.join("withdrawal.pending");
    fs::write(&pending, b"unresolved original withdrawal").fixture("pending original frontier");
    #[cfg(unix)]
    fs::set_permissions(&pending, fs::Permissions::from_mode(/*mode*/ 0o600))
        .fixture("private pending original frontier");
    let before = fixture.bytes();
    assert!(matches!(
        fixture.service.read_original_publication_current(
            &fixture.baseline.operation_id,
            fixture.baseline_intent,
        ),
        Err(OriginalArtifactPublicationReadbackErrorV1::Owner(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert_eq!(fixture.bytes(), before);
    assert_eq!(
        fs::read(pending).fixture("pending marker is not repaired by readback"),
        b"unresolved original withdrawal"
    );
    assert!(fixture.service.recovery_required().is_none());
}

#[test]
fn original_publication_readback_bounds_all_head_directory_entries() {
    let fixture = OriginalPublicationReadbackFixture::fresh();
    let directory = fixture.directory.root.join("heads");
    for index in 0..4_097 {
        fs::write(
            directory.join(format!("readback-bound-{index}.ignored")),
            b"",
        )
        .fixture("actual original head-directory entry");
    }
    let before = fixture.bytes();
    assert!(matches!(
        fixture.service.read_original_publication_current(
            &fixture.baseline.operation_id,
            fixture.baseline_intent,
        ),
        Err(OriginalArtifactPublicationReadbackErrorV1::Owner(
            ArtifactOwnerHostError::Capacity
        ))
    ));
    assert_eq!(fixture.bytes(), before);
    assert!(fixture.service.recovery_required().is_none());
}

#[test]
fn legacy_writer_fences_after_uncertain_checkpoint_read() {
    let mut fixture = OriginalPublicationReadbackFixture::fresh();
    // Build the unrelated valid request before damaging the original journal.
    // Its real registration preview must also validate the physical checkpoints.
    let (another, _) = fixture.pending_request();
    let replay_now = another.now;
    let checkpoint = fixture.checkpoint_file(&fixture.baseline.operation_id, "0");
    let original = fs::read(&checkpoint).fixture("retained original checkpoint");
    fs::write(&checkpoint, b"malformed checkpoint fixture").fixture("damage owned fixture");
    assert!(fixture.service.publish(fixture.baseline.clone()).is_err());
    assert_eq!(
        fixture.service.recovery_required(),
        Some(&fixture.baseline.operation_id)
    );
    assert!(matches!(
        fixture.service.publish(another),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
    fs::write(checkpoint, original).fixture("restore exact fixture");
    // The rejected request advanced the service's observed-time floor.
    // Retry the same operation at that time without changing its signed head.
    fixture.baseline.now = replay_now;
    assert!(fixture.service.publish(fixture.baseline.clone()).is_ok());
    assert!(fixture.service.recovery_required().is_none());
}

#[path = "owner_service_readback_compatibility_tests.rs"]
mod compatibility;
