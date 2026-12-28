//! Actual owner-store contracts at explicit commit boundaries; no rollout claim.

use super::super::current_reader_tests::publish_manifest;
use super::super::current_reader_tests::publish_next;
use super::super::tests::digest;
use super::super::tests::id;
use super::super::tests::lease;
use super::super::tests::manifest;
use super::super::tests::signed_head;
use super::super::tests::signer;
use super::super::tests::trust;
use super::super::tests::withdrawal_scope;
use super::*;
use crate::ArtifactState;
use crate::DatasetWithdrawalNoticeV1;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceConfigV1;
use crate::LearningArtifactOwnerServiceError;
use crate::LearningArtifactRevokeRequestV1;
use crate::StateChange;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;

struct Fixture {
    directory: tempfile::TempDir,
    owner: LearningArtifactOwnerHost,
    withdrawals: DatasetWithdrawalRegistry,
    request: DatasetRevocationRequest,
    before: SignedCurrentArtifactHeadV1,
    after: SignedCurrentArtifactHeadV1,
}

fn fixture() -> Fixture {
    let directory = artifact_test_dir();
    let key = signer();
    let mut withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        now,
    )
    .fixture("original writer");
    let mut registry = ArtifactRegistry::new();
    let before = publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "candidate",
        /*generation*/ 1,
        now,
    );
    // Host-owned fixture input stands for delivery of an authenticated notice;
    // these digest fields are not a signature or external source verification.
    let notice = withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("source-withdrawal"),
            dataset_digest: digest("dataset"),
            source_tombstone_digest: digest("source-tombstone"),
            authority_id: id("source-owner"),
            credential_chain_digest: digest("source-credential"),
            signing_key_digest: digest("source-key"),
            authority_epoch: 1,
            issued_at: 20,
        })
        .fixture("host-installed source frontier");
    let request = DatasetRevocationRequest {
        operation_id: id("revoke-dataset"),
        dataset_digest: digest("dataset"),
        source_revocation_digest: notice.event_digest,
        evaluator_id: id("owner-authority"),
    };
    let prepared = owner
        .prepare_published_dataset_revocation(before.witness.head_digest, &request, now)
        .fixture("prepare actual committed dataset relation");
    let mut after = signed_head(&key, scope, prepared.summary().after_head);
    after.witness.generation = before
        .witness
        .generation
        .next()
        .fixture("next head generation");
    after.witness.predecessor_head_digest = before.witness.head_digest;
    after.signature = key.sign(&after.signing_bytes()).to_bytes();
    Fixture {
        directory,
        owner,
        withdrawals,
        request,
        before,
        after,
    }
}

#[test]
fn durable_revocation_advances_original_reader_and_survives_restart() {
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        before,
        after,
    } = fixture();
    let key = signer();
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&key, scope),
        before,
        now,
    )
    .fixture("original live reader");
    assert_eq!(
        reader
            .current_registry_view(now)
            .fixture("before")
            .registry()
            .state(&id("candidate")),
        Some(ArtifactState::Candidate)
    );
    let (receipt, replayed) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("durable Revoke");
    assert!(!replayed);
    let view = reader
        .current_registry_view(now)
        .fixture("fresh valid successor, not merely a reader failure");
    assert_eq!(view.signed_head(), &after);
    assert_eq!(
        view.registry().state(&id("candidate")),
        Some(ArtifactState::Revoked)
    );
    assert_eq!(view.receipt(), receipt.registry_receipt);
    drop(owner);
    let mut reopened = LearningArtifactOwnerHost::open_with_required_current_head(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        after.clone(),
        now,
    )
    .fixture("restart against independent floor");
    let (replayed_receipt, replayed) = reopened
        .publish_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("exact persisted retry");
    assert!(replayed);
    assert_eq!(replayed_receipt, receipt);
    assert_eq!(
        reopened
            .recover_current_registry(now)
            .fixture("restart registry")
            .snapshot(),
        view.registry().snapshot()
    );
}

#[test]
fn durable_revocation_resumes_each_explicit_commit_boundary() {
    for phase in [
        Phase::Prepared,
        Phase::RegistryDurable,
        Phase::WitnessDurable,
    ] {
        let Fixture {
            directory,
            mut owner,
            withdrawals,
            request,
            before,
            after,
        } = fixture();
        let now = 20;
        let (mut checkpoint, prepared) = owner
            .begin_dataset_revocation(&request, &after, &withdrawals, now)
            .fixture("authenticated prepare");
        if phase >= Phase::RegistryDurable {
            owner
                .persist_revocation_registry(&mut checkpoint, &prepared)
                .fixture("registry boundary");
        }
        if phase >= Phase::WitnessDurable {
            owner
                .persist_revocation_witness(&mut checkpoint, now)
                .fixture("witness boundary");
        }
        #[cfg(any(target_os = "linux", target_os = "macos"))]
        let observed = {
            let reader = ArtifactOwnerCurrentReaderV1::open(
                directory.path().canonicalize().fixture("canonical owner"),
                trust(&signer(), withdrawals.scope_digest().fixture("scope")),
                before.clone(),
            )
            .fixture("independent observed reader at the interrupted cut");
            assert!(matches!(
                reader.current_registry_view(now),
                Err(ArtifactOwnerHostError::CurrentObservationUnsettled)
            ));
            assert_eq!(
                super::super::revocation_records::latest(directory.path())
                    .fixture("observation does not advance a pending transaction"),
                vec![checkpoint.clone()]
            );
            reader
        };
        let mut clean = manifest();
        clean.artifact_id = id("clean-candidate");
        clean.source_dataset_digests = vec![digest("clean-dataset")];
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            clean,
            now,
        )
        .fixture("normal unrelated admission");
        let old_registry = owner
            .recover_registry_by_head(before.witness.head_digest)
            .fixture("original predecessor");
        let change = StateChange {
            event_id: request.operation_id.clone(),
            artifact_id: id("candidate"),
            evaluator_id: request.evaluator_id.clone(),
            reason_digest: digest("named withdrawal decision"),
        };
        let mut named_registry = old_registry.clone();
        named_registry
            .append(ArtifactEvent::Revoke(change.clone()))
            .fixture("valid named Revoke successor");
        let mut named_head = after.clone();
        named_head.witness.head_digest = named_registry.snapshot().head_digest;
        named_head.signature = signer().sign(&named_head.signing_bytes()).to_bytes();
        let named_request = LearningArtifactRevokeRequestV1 {
            operation_id: request.operation_id.clone(),
            change,
            signed_current_head: named_head,
            expected_registry_predecessor_head: before.witness.head_digest,
            now,
        };
        assert!(matches!(
            owner.apply_revocation(&named_request, &old_registry, withdrawals.head_digest()),
            Err(ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(operation))
                if operation == request.operation_id
        ));
        assert!(
            owner
                .recover_publication(&request.operation_id)
                .fixture("separate original journal remains untouched")
                .is_none()
        );
        assert!(matches!(
            owner.begin_original_registry_publication(
                id("unrelated-original-register"),
                admission.clone(),
                &withdrawals,
                &old_registry,
                before.witness.head_digest,
                now,
            ),
            Err(ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(operation))
                if operation == request.operation_id
        ));
        assert!(matches!(
            owner
                .begin_publication(
                    id("unrelated-register"),
                    admission,
                    &withdrawals,
                    &old_registry,
                    before.witness.head_digest,
                    now
                )
                .fixture_error("a pending Revoke fences the original Register writer"),
            ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(_)
        ));
        drop(owner);
        let key = signer();
        let scope = withdrawals.scope_digest().fixture("scope");
        let mut service =
            LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
                root: directory.path().to_owned(),
                trust: trust(&key, scope),
                writer_lease: lease(&key, scope),
                required_current_head: Some(before),
                withdrawal_registry: withdrawals,
                storage_binding: digest("binding"),
                now,
            })
            .fixture("restart original serialized service");
        assert_eq!(service.recovery_required(), Some(&request.operation_id));
        let receipt = service
            .publish_dataset_revocation(request, after, now)
            .fixture("resume exact Revoke");
        assert_eq!(service.recovery_required(), None);
        assert_eq!(
            service
                .current_registry_view(now)
                .fixture("committed view")
                .receipt(),
            receipt.registry_receipt
        );
        assert_eq!(
            service.registry().state(&id("candidate")),
            Some(ArtifactState::Revoked)
        );
        #[cfg(any(target_os = "linux", target_os = "macos"))]
        assert_eq!(
            observed
                .current_registry_view(now)
                .fixture("independent observed reader after real ACK")
                .receipt(),
            receipt.registry_receipt
        );
    }
}

#[test]
fn ordinary_register_after_revocation_keeps_historical_retry_read_only() {
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        before: _,
        after,
    } = fixture();
    let now = 20;
    let (receipt, _) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("Revoke");
    let mut registry = owner
        .recover_current_registry(now)
        .fixture("revoked registry");
    let mut clean = manifest();
    clean.artifact_id = id("clean-candidate");
    clean.source_dataset_digests = vec![digest("clean-dataset")];
    let latest = publish_manifest(
        &owner,
        &withdrawals,
        &mut registry,
        clean,
        /*generation*/ 3,
        now,
    );
    let (again, replayed) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("historical ACK lookup");
    assert!(replayed);
    assert_eq!(again, receipt);
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&signer(), withdrawal_scope().digest()),
        after,
        now,
    )
    .fixture("latest reader");
    let view = reader
        .current_registry_view(now)
        .fixture("latest Register stays CURRENT");
    assert_eq!(view.signed_head(), &latest);
    assert_eq!(view.registry().snapshot(), registry.snapshot());
}

#[test]
fn revocation_requires_installed_matching_notice_before_any_checkpoint() {
    let Fixture {
        directory: _directory,
        mut owner,
        withdrawals: _,
        request,
        before,
        after,
    } = fixture();
    let frontier_without_notice = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let now = 20;
    assert!(matches!(
        owner
            .publish_dataset_revocation(&request, &after, &frontier_without_notice, now)
            .fixture_error("incomplete source configuration"),
        ArtifactOwnerHostError::DatasetRevocationNoticeMismatch
    ));
    assert!(
        super::super::revocation_records::latest(&owner.root)
            .fixture("no checkpoint")
            .is_empty()
    );
    assert_eq!(
        owner
            .current_registry_view(now)
            .fixture("old committed view")
            .signed_head(),
        &before
    );
}

#[test]
fn registry_durable_recovery_requires_the_actual_recorded_snapshot() {
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        before,
        after,
    } = fixture();
    let now = 20;
    let (mut checkpoint, prepared) = owner
        .begin_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("prepare");
    owner
        .persist_revocation_registry(&mut checkpoint, &prepared)
        .fixture("durable registry");
    let receipt = checkpoint.registry_receipt.fixture("registry receipt");
    let original_path = directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    fs::rename(
        &original_path,
        directory.path().join("retained-incomplete-backup-snapshot"),
    )
    .fixture("incomplete-backup fixture");
    drop(owner);
    let key = signer();
    let scope = withdrawals.scope_digest().fixture("scope");
    let mut service = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_owned(),
        trust: trust(&key, scope),
        writer_lease: lease(&key, scope),
        required_current_head: Some(before),
        withdrawal_registry: withdrawals,
        storage_binding: digest("binding"),
        now,
    })
    .fixture("restart with the actual pending transaction");
    assert!(matches!(
        service
            .publish_dataset_revocation(request.clone(), after, now)
            .fixture_error("recorded durability is not synthesized"),
        LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::Io(
            std::io::ErrorKind::NotFound
        ))
    ));
    assert!(!original_path.exists());
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
}

#[test]
fn dataset_ack_durability_recheck_never_recreates_a_missing_ack() {
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        before: _,
        after,
    } = fixture();
    let (receipt, _) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, /*now*/ 20)
        .fixture("actual acknowledged dataset Revoke");
    let checkpoint = super::super::revocation_records::latest(directory.path())
        .fixture("durable journal")
        .pop()
        .fixture("acknowledged transaction");
    assert_eq!(checkpoint.phase, Phase::Acknowledged);
    let path = checkpoint.path(directory.path());
    fs::rename(&path, directory.path().join("retained-ack-fault"))
        .fixture("remove the named actual ACK");
    assert!(matches!(
        checkpoint.sync_existing_ack(directory.path()),
        Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound))
    ));
    assert!(!path.exists());
    assert_eq!(
        super::super::revocation_records::latest(directory.path())
            .fixture("read remaining actual phase")
            .pop()
            .fixture("witness phase")
            .phase,
        Phase::WitnessDurable
    );
    assert_eq!(
        owner
            .publish_dataset_revocation(&request, &after, &withdrawals, /*now*/ 20)
            .fixture("only the original writer can finish the remaining real phase")
            .0,
        receipt
    );
}

#[cfg(windows)]
#[test]
fn dataset_ack_retry_requires_an_actual_existing_file_flush() {
    use std::os::windows::fs::OpenOptionsExt;

    const FILE_SHARE_READ: u32 = 0x0000_0001;
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        before: _,
        after,
    } = fixture();
    let (receipt, _) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, /*now*/ 20)
        .fixture("actual acknowledged dataset Revoke");
    let checkpoint = super::super::revocation_records::latest(directory.path())
        .fixture("durable dataset journal")
        .pop()
        .fixture("acknowledged dataset transaction");
    assert_eq!(checkpoint.phase, Phase::Acknowledged);
    let path = checkpoint.path(directory.path());
    let before = fs::read(&path).fixture("retain exact dataset ACK bytes");
    let blocker = OpenOptions::new()
        .read(/*read*/ true)
        .share_mode(FILE_SHARE_READ)
        .open(&path)
        .fixture("dataset ACK denies a writable reopen");
    assert!(matches!(
        checkpoint.sync_existing_ack(directory.path()),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert!(matches!(
        owner.publish_dataset_revocation(&request, &after, &withdrawals, /*now*/ 20),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert_eq!(
        fs::read(&path).fixture("failed retry preserves ACK"),
        before
    );
    drop(blocker);
    let (replayed_receipt, replayed) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, /*now*/ 20)
        .fixture("exact retry performs the real dataset ACK flush");
    assert!(replayed);
    assert_eq!(replayed_receipt, receipt);
    assert_eq!(
        fs::read(path).fixture("successful retry preserves ACK"),
        before
    );
}
