//! The original complete frontier and the modern authenticated local floor
//! share the same writer. Neither may make an uncertain installation readable.

use std::fs;
use std::os::unix::fs::MetadataExt;

use pretty_assertions::assert_eq;

use super::original_test_support::digest;
use super::original_test_support::id;
use super::original_test_support::key;
use super::original_test_support::manifest;
use super::original_test_support::publish_request;
use super::tests::configuration;
use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::LearningArtifactReadViewV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

struct Fixture {
    service: LearningArtifactOwnerService,
    config: LearningArtifactOwnerServiceConfigV1,
    published: LearningArtifactPublishRequestV1,
    directory: tempfile::TempDir,
}

impl Fixture {
    fn new() -> Self {
        Self::with_floor(/*required*/ true)
    }

    fn with_floor(required: bool) -> Self {
        let directory = artifact_test_dir();
        let config = configuration(&directory);
        let mut service = if required {
            LearningArtifactOwnerService::open_with_durable_withdrawals(config.clone())
        } else {
            LearningArtifactOwnerService::open(config.clone())
        }
        .fixture("open actual owner with selected original floor policy");
        let predecessor = service.registry().snapshot().head_digest;
        let admission = admit_manifest_at_withdrawal_head_v3(
            service.withdrawal_registry(),
            service.withdrawal_registry().head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("original manifest admission");
        let mut staged = service.registry().clone();
        let transaction = ArtifactPublicationTransactionV1::begin(
            id("operation"),
            admission,
            service.withdrawal_registry(),
            &staged,
            predecessor,
            /*now*/ 20,
        )
        .fixture("original publication intent");
        service
            .host
            .stage_compatibility_registration(&transaction, &mut staged, /*now*/ 20)
            .fixture("preview original signed head");
        let published = publish_request(
            &key(),
            service.withdrawal_registry(),
            predecessor,
            staged.snapshot().head_digest,
        );
        service
            .publish(published.clone())
            .fixture("actual publication");
        Self {
            directory,
            service,
            config,
            published,
        }
    }

    fn reader(&self) -> LearningArtifactReadViewV1 {
        LearningArtifactReadViewV1::open_original(
            self.directory.path().to_owned(),
            fs::metadata(self.directory.path())
                .fixture("owner directory")
                .uid(),
            self.config.trust.clone(),
            self.published.signed_current_head.clone(),
            /*now*/ 21,
        )
        .fixture("independent actual CURRENT reader")
        .with_original_withdrawal_floor(
            self.config.storage_binding,
            self.service.withdrawal_registry().clone(),
        )
        .fixture("independently retained complete frontier")
    }
}

#[test]
fn enabling_the_modern_floor_requires_the_authenticated_complete_frontier() {
    let mut fixture = Fixture::with_floor(/*required*/ false);
    let next = extension(fixture.service.withdrawal_registry());
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("actual compatibility owner publishes complete extension");
    let complete = fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
        .fixture("complete compatibility records");
    let Fixture {
        directory,
        service,
        config,
        published,
    } = fixture;
    drop(service);

    assert!(matches!(
        LearningArtifactOwnerService::open_with_durable_withdrawals(config.clone()),
        Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict)
    ));
    assert!(!directory.path().join("writer/withdrawal-floor-v1").exists());
    assert_eq!(
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("retained records unchanged"),
        complete
    );
    let mut exact = config;
    exact.withdrawal_registry = next.clone();
    exact.required_current_head = Some(published.signed_current_head);
    exact.now = 21;
    let reopened = LearningArtifactOwnerService::open_with_durable_withdrawals(exact)
        .fixture("authenticated full input enables modern floor");
    assert!(reopened.withdrawal_frontier_is_durable());
    assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
    assert!(!directory.path().join("withdrawal.pending").exists());
}

fn extension(before: &DatasetWithdrawalRegistry) -> DatasetWithdrawalRegistry {
    let mut next = before.clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id("coherence-withdrawal"),
        dataset_digest: digest("dataset"),
        source_tombstone_digest: digest("tombstone"),
        authority_id: id("dataset-authority"),
        credential_chain_digest: digest("withdrawal-credential"),
        signing_key_digest: digest("withdrawal-key"),
        authority_epoch: 1,
        issued_at: 21,
    })
    .fixture("authenticated fixture extension");
    next
}

#[test]
fn complete_frontier_cannot_bypass_the_existing_durable_floor_on_reopen() {
    let mut fixture = Fixture::new();
    let before = fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
        .fixture("original complete frontier");
    let next = extension(fixture.service.withdrawal_registry());
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("commit both original and modern frontiers");
    assert!(fixture.service.withdrawal_frontier_is_durable());
    assert_eq!(
        fixture
            .reader()
            .read_original_withdrawals()
            .fixture("actual complete frontier")
            .snapshot(),
        next.snapshot()
    );
    let complete = fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
        .fixture("committed complete frontier");
    let floor_path = fixture
        .directory
        .path()
        .join("writer/withdrawal-floor-v1/0001.v1");
    let floor = fs::read(&floor_path).fixture("committed independent floor");
    let Fixture {
        directory,
        service,
        config,
        published,
    } = fixture;
    drop(service);

    // Even rolling back the complete-record file cannot authorize a lower
    // configured frontier: the existing modern prefix is checked first.
    fs::write(directory.path().join("withdrawal.CURRENT"), &before)
        .fixture("controlled complete-record rollback");
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(_))
    ));
    assert_eq!(
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("no repair from stale input"),
        before
    );
    assert_eq!(
        fs::read(&floor_path).fixture("modern floor unchanged"),
        floor
    );
    assert!(!directory.path().join("withdrawal.pending").exists());

    let mut exact = config;
    exact.withdrawal_registry = next.clone();
    exact.required_current_head = Some(published.signed_current_head);
    exact.now = 21;
    let reopened = LearningArtifactOwnerService::open(exact)
        .fixture("authenticated exact frontier recovers complete records");
    assert!(reopened.withdrawal_frontier_is_durable());
    assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
    assert_eq!(
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("same complete encoding"),
        complete
    );
    assert_eq!(
        fs::read(floor_path).fixture("same modern floor bytes"),
        floor
    );
}

#[test]
fn failed_floor_write_fences_original_readers_until_the_same_frontier_is_retried() {
    let mut fixture = Fixture::new();
    let reader = fixture.reader();
    let view = fixture
        .service
        .current_registry_view(/*now*/ 21)
        .fixture("current view before the controlled floor failure");
    let before = fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
        .fixture("original complete frontier");
    let next = extension(fixture.service.withdrawal_registry());
    let orphan = fixture
        .directory
        .path()
        .join("writer/withdrawal-floor-v1/0001.v1");
    fs::write(&orphan, b"").fixture("actual incomplete modern floor record");

    assert!(matches!(
        fixture.service.install_withdrawal_frontier(next.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(_))
    ));
    assert_eq!(
        fixture.service.withdrawal_registry().snapshot(),
        next.snapshot()
    );
    assert!(!fixture.service.withdrawal_frontier_is_durable());
    assert!(!fixture.service.status(/*now*/ 21).ready);
    assert!(
        fixture
            .directory
            .path()
            .join("withdrawal.pending")
            .is_file()
    );
    assert_eq!(
        fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
            .fixture("complete frontier has not advanced"),
        before
    );
    assert_eq!(
        fs::read(&orphan).fixture("incomplete floor is not overwritten"),
        b""
    );
    assert!(matches!(
        reader.read_original_withdrawals(),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert!(matches!(
        fixture.service.current_registry_view(/*now*/ 21),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        fixture
            .service
            .revalidate_current_registry_view(&view, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        fixture.service.publish(fixture.published.clone()),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));

    // Only remove this deliberately injected obstruction. Production never
    // repairs a truncated floor; the same authenticated input is retried.
    fs::remove_file(&orphan).fixture("remove controlled obstruction");
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("retry exactly the retained original target");
    assert!(fixture.service.withdrawal_frontier_is_durable());
    assert!(fixture.service.status(/*now*/ 21).ready);
    fixture
        .service
        .revalidate_current_registry_view(&view, /*now*/ 21)
        .fixture("same current view after the exact durable retry");
    assert!(!fixture.directory.path().join("withdrawal.pending").exists());
    assert!(!fixture.directory.path().join("withdrawal.next").exists());
    assert_eq!(
        fixture
            .reader()
            .read_original_withdrawals()
            .fixture("new reader sees synchronized target")
            .snapshot(),
        next.snapshot()
    );
    assert!(matches!(
        reader.read_original_withdrawals(),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert!(
        !fs::read(orphan)
            .fixture("actual modern floor now complete")
            .is_empty()
    );
}
