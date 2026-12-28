// The real original writer and physical immutable registry/witness files.
// These component tests neither activate a model nor assert ordinary use.

use super::super::original_test_support::TestDir;
use super::super::original_test_support::digest;
use super::super::original_test_support::id;
use super::super::original_test_support::key;
use super::super::original_test_support::lease;
use super::super::original_test_support::manifest;
use super::super::original_test_support::publish_request;
use super::super::original_test_support::scope;
use super::super::original_test_support::trust;
use super::*;
use crate::LearningArtifactReadViewV1;
use pretty_assertions::assert_eq;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;

fn published() -> (
    TestDir,
    LearningArtifactOwnerService,
    LearningArtifactPublishRequestV1,
) {
    let directory = TestDir::new();
    let key = key();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope digest");
    let mut service = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: directory.root.clone(),
        trust: trust(&key, scope_digest),
        writer_lease: lease(&key, scope_digest),
        required_current_head: None,
        withdrawal_registry: withdrawals.clone(),
        storage_binding: digest("binding"),
        now: 20,
    })
    .fixture("original service");
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        manifest(),
        /*now*/ 20,
    )
    .fixture("admission");
    let mut staged = ArtifactRegistry::new();
    let preview = ArtifactPublicationTransactionV1::begin(
        id("operation"),
        admission,
        &withdrawals,
        &staged,
        predecessor,
        /*now*/ 20,
    )
    .fixture("preview");
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, /*now*/ 20)
        .fixture("stage");
    let request = publish_request(
        &key,
        &withdrawals,
        predecessor,
        staged.snapshot().head_digest,
    );
    service
        .publish(request.clone())
        .fixture("actual publication");
    (directory, service, request)
}

fn reader(
    directory: &TestDir,
    current: &SignedCurrentArtifactHeadV1,
    floor: DatasetWithdrawalRegistry,
) -> LearningArtifactReadViewV1 {
    LearningArtifactReadViewV1::open_original(
        directory.root.clone(),
        fs::metadata(&directory.root)
            .fixture("original read-view fixture")
            .uid(),
        trust(
            &key(),
            floor.scope_digest().fixture("original read-view fixture"),
        ),
        current.clone(),
        /*now*/ 21,
    )
    .fixture("original read-view fixture")
    .with_original_withdrawal_floor(digest("binding"), floor)
    .fixture("original read-view fixture")
}

fn next_withdrawal(before: &DatasetWithdrawalRegistry) -> DatasetWithdrawalRegistry {
    let mut next = before.clone();
    next.append(crate::DatasetWithdrawalNoticeV1 {
        notice_id: id("withdraw"),
        dataset_digest: digest("dataset"),
        source_tombstone_digest: digest("source-tombstone"),
        authority_id: id("dataset-authority"),
        credential_chain_digest: digest("credential"),
        signing_key_digest: digest("withdrawal-key"),
        authority_epoch: 1,
        issued_at: 21,
    })
    .fixture("original read-view fixture");
    next
}

#[test]
fn original_read_view_keeps_writer_lock_and_returns_the_same_complete_current_view() {
    let (directory, service, request) = published();
    let reader = reader(
        &directory,
        &request.signed_current_head,
        service.withdrawal_registry().clone(),
    );
    let before =
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("original read-view fixture");
    let actual = reader
        .read_original_registry(/*now*/ 21)
        .fixture("original read-view fixture");
    let expected = service
        .current_registry_view(/*now*/ 21)
        .fixture("original read-view fixture");
    assert_eq!(actual.receipt(), expected.receipt());
    assert_eq!(actual.witness_digest(), expected.witness_digest());
    assert_eq!(actual.trust_digest(), expected.trust_digest());
    assert!(
        LearningArtifactOwnerHost::open(
            &directory.root,
            trust(
                &key(),
                service
                    .withdrawal_registry()
                    .scope_digest()
                    .fixture("original read-view fixture")
            ),
            lease(
                &key(),
                service
                    .withdrawal_registry()
                    .scope_digest()
                    .fixture("original read-view fixture")
            ),
            /*now*/ 21,
        )
        .is_err()
    );
    assert_eq!(
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("original read-view fixture"),
        before
    );
    assert_eq!(
        reader
            .read_original_withdrawals()
            .fixture("original read-view fixture")
            .snapshot(),
        service.withdrawal_registry().snapshot()
    );
}

#[test]
fn reader_fences_changed_physical_head_and_original_ack_readback_is_pure() {
    let (directory, service, request) = published();
    let reader = reader(
        &directory,
        &request.signed_current_head,
        service.withdrawal_registry().clone(),
    );
    let acknowledged = service
        .read_original_publication(&request.operation_id)
        .fixture("original read-view fixture");
    assert_eq!(
        acknowledged,
        service
            .read_original_publication(&request.operation_id)
            .fixture("original read-view fixture")
    );
    assert!(
        service
            .read_original_publication(&id("never-published"))
            .is_err()
    );
    let head = fs::read_dir(directory.root.join("heads"))
        .fixture("original read-view fixture")
        .next()
        .fixture("original read-view fixture")
        .fixture("original read-view fixture")
        .path();
    let bytes = fs::read(&head).fixture("original read-view fixture");
    let mut tampered = bytes.clone();
    tampered[0] ^= 1;
    fs::write(&head, tampered).fixture("original read-view fixture");
    assert!(reader.read_original_registry(/*now*/ 21).is_err());
    fs::write(&head, bytes).fixture("original read-view fixture");
    assert!(reader.read_original_registry(/*now*/ 21).is_err());
    assert_eq!(
        acknowledged,
        service
            .read_original_publication(&request.operation_id)
            .fixture("original read-view fixture")
    );
}

#[test]
fn actual_withdrawal_append_is_persisted_and_rollback_below_observed_floor_is_refused() {
    let (directory, mut service, request) = published();
    let old = service.withdrawal_registry().clone();
    let reader = reader(&directory, &request.signed_current_head, old.clone());
    let bytes =
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("original read-view fixture");
    let next = next_withdrawal(&old);
    service
        .install_withdrawal_frontier(next.clone())
        .fixture("original read-view fixture");
    let retained =
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("original read-view fixture");
    assert_eq!(
        reader
            .read_original_withdrawals()
            .fixture("original read-view fixture")
            .snapshot(),
        next.snapshot()
    );
    fs::write(directory.root.join("withdrawal.CURRENT"), &bytes)
        .fixture("original read-view fixture");
    assert!(reader.read_original_withdrawals().is_err());
    assert!(service.current_registry_view(/*now*/ 21).is_err());
    fs::write(directory.root.join("withdrawal.CURRENT"), &retained)
        .fixture("original read-view fixture");
    drop(service);
    let reopened = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: directory.root,
        trust: trust(
            &key(),
            old.scope_digest().fixture("original read-view fixture"),
        ),
        writer_lease: lease(
            &key(),
            old.scope_digest().fixture("original read-view fixture"),
        ),
        required_current_head: Some(request.signed_current_head),
        withdrawal_registry: old,
        storage_binding: digest("binding"),
        now: 21,
    })
    .fixture("original read-view fixture");
    assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
}

#[test]
fn partial_stage_and_post_rename_lost_ack_require_the_original_writer() {
    for after_rename in [false, true] {
        let (directory, mut service, request) = published();
        let old = service.withdrawal_registry().clone();
        let next = next_withdrawal(&old);
        let before = fs::read(directory.root.join("withdrawal.CURRENT"))
            .fixture("original read-view fixture");
        let target = crate::durable_snapshots::encode_withdrawal_snapshot(&next, digest("binding"))
            .fixture("original read-view fixture");
        let pending = format!(
            "HEPTA-WITHDRAWAL-PUBLISH-V1\n{}\n{}\n{}\n",
            digest("binding"),
            Digest32::of_bytes(&before),
            Digest32::of_bytes(&target)
        );
        fs::write(directory.root.join("withdrawal.pending"), pending)
            .fixture("original read-view fixture");
        fs::set_permissions(
            directory.root.join("withdrawal.pending"),
            fs::Permissions::from_mode(/*mode*/ 0o600),
        )
        .fixture("private pending withdrawal fixture");
        if after_rename {
            fs::write(directory.root.join("withdrawal.CURRENT"), &target)
                .fixture("original read-view fixture");
        } else {
            fs::write(
                directory.root.join("withdrawal.next"),
                &target[..target.len() / 2],
            )
            .fixture("original read-view fixture");
            fs::set_permissions(
                directory.root.join("withdrawal.next"),
                fs::Permissions::from_mode(/*mode*/ 0o600),
            )
            .fixture("private staged withdrawal fixture");
        }
        let reader = LearningArtifactReadViewV1::open_original(
            directory.root.clone(),
            fs::metadata(&directory.root)
                .fixture("original read-view fixture")
                .uid(),
            trust(
                &key(),
                old.scope_digest().fixture("original read-view fixture"),
            ),
            request.signed_current_head.clone(),
            /*now*/ 21,
        )
        .fixture("original read-view fixture");
        assert!(
            reader
                .with_original_withdrawal_floor(digest("binding"), old)
                .is_err()
        );
        assert!(directory.root.join("withdrawal.pending").is_file());
        service
            .install_withdrawal_frontier(next.clone())
            .fixture("original read-view fixture");
        assert_eq!(
            fs::read(directory.root.join("withdrawal.CURRENT"))
                .fixture("original read-view fixture"),
            target
        );
        assert!(!directory.root.join("withdrawal.pending").exists());
        assert!(!directory.root.join("withdrawal.next").exists());
        assert_eq!(service.withdrawal_registry().snapshot(), next.snapshot());
    }
}

#[test]
fn original_read_view_does_not_create_or_enroll_an_absent_owner() {
    let (directory, service, request) = published();
    let absent = directory.root.join("absent-owner");
    let uid = fs::metadata(&directory.root).fixture("fixture owner").uid();
    let scope = service
        .withdrawal_registry()
        .scope_digest()
        .fixture("scope");

    assert!(
        LearningArtifactReadViewV1::open_original(
            absent.clone(),
            uid,
            trust(&key(), scope),
            request.signed_current_head,
            /*now*/ 21,
        )
        .is_err()
    );
    assert!(!absent.exists());
}

#[test]
fn original_read_view_refuses_a_revoked_signer_and_expired_current() {
    let (directory, service, request) = published();
    let uid = fs::metadata(&directory.root).fixture("fixture owner").uid();
    let scope = service
        .withdrawal_registry()
        .scope_digest()
        .fixture("scope");
    let mut revoked = trust(&key(), scope);
    revoked.head_signers[0].revoked_at = Some(/*revoked_at*/ 25);
    assert!(matches!(
        LearningArtifactReadViewV1::open_original(
            directory.root.clone(),
            uid,
            revoked,
            request.signed_current_head.clone(),
            /*now*/ 30,
        ),
        Err(ArtifactOwnerHostError::SignerRevoked)
    ));

    let view = reader(
        &directory,
        &request.signed_current_head,
        service.withdrawal_registry().clone(),
    );
    let expired = request.signed_current_head.witness.expires_at + 1;
    assert!(matches!(
        view.read_original_registry(expired),
        Err(ArtifactOwnerHostError::CurrentHeadExpired)
    ));
    assert!(matches!(
        view.read_original_registry(/*now*/ 21),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
}

#[test]
fn original_read_view_never_keeps_the_writer_fence() {
    let (directory, service, request) = published();
    let scope = service
        .withdrawal_registry()
        .scope_digest()
        .fixture("scope");
    let view = reader(
        &directory,
        &request.signed_current_head,
        service.withdrawal_registry().clone(),
    );
    let before = view
        .read_original_registry(/*now*/ 21)
        .fixture("original view");
    drop(service);

    let host = LearningArtifactOwnerHost::open_with_required_current_head(
        &directory.root,
        trust(&key(), scope),
        lease(&key(), scope),
        request.signed_current_head,
        /*now*/ 21,
    )
    .fixture("reopen writer while original reader is live");
    assert_eq!(
        host.current_registry_view(/*now*/ 21)
            .fixture("reopened owner")
            .receipt(),
        before.receipt()
    );
    assert_eq!(
        view.read_original_registry(/*now*/ 21)
            .fixture("coexisting read")
            .receipt(),
        before.receipt()
    );
}

#[path = "owner_original_read_profile_tests.rs"]
mod original_profile;
