use super::pending_retirement::write_retirement_atomically_or_exact;
use super::tests::digest;
use super::tests::id;
use super::tests::lease;
use super::tests::manifest;
use super::tests::signer;
use super::tests::trust;
use super::tests::withdrawal_scope;
use super::*;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;

#[derive(Clone, Copy)]
enum OwnerProfile {
    Original,
    CompleteProvenance,
}

fn owner_at(root: &Path, profile: OwnerProfile) -> LearningArtifactOwnerHost {
    let key = signer();
    let scope = withdrawal_scope().digest();
    match profile {
        OwnerProfile::Original => LearningArtifactOwnerHost::open(
            root,
            trust(&key, scope),
            lease(&key, scope),
            /*now*/ 20,
        ),
        OwnerProfile::CompleteProvenance => {
            LearningArtifactOwnerHost::open_with_complete_provenance(
                root,
                trust(&key, scope),
                lease(&key, scope),
                /*required_current_head*/ None,
                /*now*/ 20,
            )
        }
    }
    .fixture("owner")
}

#[test]
fn live_owner_rejects_nonprivate_fence_metadata() {
    let mut refused = Vec::new();
    for profile in [OwnerProfile::Original, OwnerProfile::CompleteProvenance] {
        let directory = artifact_test_dir();
        let owner = owner_at(directory.path(), profile);
        owner
            .require_current_writer(/*now*/ 20)
            .fixture("private fence");
        let fence = directory.path().join("writer/owner.lock");
        fs::set_permissions(fence, fs::Permissions::from_mode(/*mode*/ 0o640))
            .fixture("model metadata drift");
        refused.push(matches!(
            owner.require_current_writer(/*now*/ 20),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));
    }
    assert_eq!(refused, vec![true, true]);
}

#[test]
fn live_owner_rejects_replaced_or_aliased_fence() {
    let mut refused = Vec::new();
    for profile in [OwnerProfile::Original, OwnerProfile::CompleteProvenance] {
        for replace in [false, true] {
            let directory = artifact_test_dir();
            let owner = owner_at(directory.path(), profile);
            owner
                .require_current_writer(/*now*/ 20)
                .fixture("original fence");
            let fence = directory.path().join("writer/owner.lock");
            let alias = directory.path().join("writer/old-owner.lock");
            if replace {
                fs::rename(&fence, &alias).fixture("retain locked inode under another name");
                write_create_only_or_exact(&fence, b"").fixture("replacement private inode");
            } else {
                fs::hard_link(&fence, &alias).fixture("extra fence link");
            }
            refused.push(matches!(
                owner.require_current_writer(/*now*/ 20),
                Err(ArtifactOwnerHostError::PathBoundary)
            ));
        }
    }
    assert_eq!(refused, vec![true; 4]);
}

#[test]
fn owner_open_refuses_nonprivate_and_symlink_fences() {
    let key = signer();
    let scope = withdrawal_scope().digest();
    let mut refused = Vec::new();
    for dangling in [false, true] {
        let directory = artifact_test_dir();
        let writer = directory.path().join("writer");
        fs::create_dir(&writer).fixture("writer directory");
        let fence = writer.join("owner.lock");
        let target = directory.path().join("outside-fence");
        if dangling {
            symlink(&target, &fence).fixture("dangling fence link");
        } else {
            fs::write(&fence, b"").fixture("existing fence");
            fs::set_permissions(&fence, fs::Permissions::from_mode(/*mode*/ 0o640))
                .fixture("nonprivate fence");
        }
        let rejected = matches!(
            LearningArtifactOwnerHost::open(
                directory.path(),
                trust(&key, scope),
                lease(&key, scope),
                /*now*/ 20,
            ),
            Err(ArtifactOwnerHostError::PathBoundary)
        );
        refused.push((rejected, !target.exists()));
    }
    assert_eq!(refused, vec![(true, true); 2]);
}

#[test]
fn ordinary_records_reject_nonprivate_and_extra_links() {
    let mut refused = Vec::new();
    for extra_link in [false, true] {
        let directory = artifact_test_dir();
        let path = directory.path().join("ordinary.checkpoint");
        write_create_only_or_exact(&path, b"checkpoint").fixture("private record");
        assert_eq!(
            read_small_record(&path, /*limit*/ 128).fixture("original record"),
            b"checkpoint"
        );
        if extra_link {
            fs::hard_link(&path, directory.path().join("alias")).fixture("foreign record link");
        } else {
            fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o640))
                .fixture("record metadata drift");
        }
        refused.push(matches!(
            read_small_record(&path, /*limit*/ 128),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));
    }
    assert_eq!(refused, vec![true, true]);
}

#[test]
fn terminal_replay_retains_exact_staging_link_recovery() {
    let directory = artifact_test_dir();
    let path = directory.path().join("operation.retired");
    let staging = path.with_extension("retiring");
    write_retirement_atomically_or_exact(&path, b"terminal").fixture("original terminal");
    fs::hard_link(&path, &staging).fixture("installed but not unlinked crash state");
    write_retirement_atomically_or_exact(&path, b"terminal").fixture("recover exact staging pair");
    assert!(!staging.exists());
    assert_eq!(
        read_small_record(&path, /*limit*/ 128).fixture("retained terminal"),
        b"terminal"
    );
}

#[test]
fn terminal_replay_rejects_unrelated_links_and_writable_parent() {
    let mut refused = Vec::new();
    for writable_parent in [false, true] {
        let directory = artifact_test_dir();
        let path = directory.path().join("operation.retired");
        write_retirement_atomically_or_exact(&path, b"terminal").fixture("original terminal");
        let alias = if writable_parent {
            path.with_extension("retiring")
        } else {
            directory.path().join("unrelated-link")
        };
        fs::hard_link(&path, &alias).fixture("retained link");
        if writable_parent {
            fs::set_permissions(directory.path(), fs::Permissions::from_mode(/*mode*/ 0o777))
                .fixture("untrusted writable parent");
        }
        let result = write_retirement_atomically_or_exact(&path, b"terminal");
        fs::set_permissions(directory.path(), fs::Permissions::from_mode(/*mode*/ 0o700))
            .fixture("restore fixture parent");
        refused.push((
            matches!(result, Err(ArtifactOwnerHostError::PathBoundary)),
            alias.exists(),
        ));
    }
    assert_eq!(refused, vec![(true, true); 2]);
}

#[test]
fn checkpoint_recovery_rejects_dangling_named_phase() {
    let mut refused = Vec::new();
    for profile in [OwnerProfile::Original, OwnerProfile::CompleteProvenance] {
        let directory = artifact_test_dir();
        let owner = owner_at(directory.path(), profile);
        let operation = id("operation");
        let path = owner.checkpoint_path(&operation, ArtifactPublicationPhaseV1::Prepared);
        symlink(directory.path().join("absent"), &path).fixture("dangling named checkpoint");
        refused.push(matches!(
            owner.recover_publication(&operation),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));
    }
    assert_eq!(refused, vec![true, true]);
}

#[test]
fn checkpoint_recovery_binds_the_original_withdrawal_head() {
    let mut refused = Vec::new();
    for profile in [OwnerProfile::Original, OwnerProfile::CompleteProvenance] {
        let directory = artifact_test_dir();
        let owner = owner_at(directory.path(), profile);
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("admission");
        let mut transaction = owner
            .begin_publication(
                id("operation"),
                admission,
                &withdrawals,
                &ArtifactRegistry::new(),
                Digest32::ZERO,
                /*now*/ 20,
            )
            .fixture("begin");
        transaction
            .record_payload_durable(digest("payload"), /*encoded_bytes*/ 7)
            .fixture("payload");
        owner
            .persist_checkpoint(&transaction)
            .fixture("payload checkpoint");
        owner
            .recover_publication(&id("operation"))
            .fixture("original chain");
        let path =
            owner.checkpoint_path(&id("operation"), ArtifactPublicationPhaseV1::PayloadDurable);
        let mut checkpoint =
            decode_checkpoint(&fs::read(&path).fixture("checkpoint bytes")).fixture("checkpoint");
        checkpoint.withdrawal_head_digest = digest("different-withdrawal-cut");
        fs::write(&path, encode_checkpoint(&checkpoint)).fixture("alter only withdrawal cut");
        refused.push(matches!(
            owner.recover_publication(&id("operation")),
            Err(ArtifactOwnerHostError::CheckpointMismatch)
        ));
    }
    assert_eq!(refused, vec![true, true]);
}

#[test]
fn existing_payload_retry_rejects_metadata_drift_before_advancing() {
    let directory = artifact_test_dir();
    let owner = owner_at(directory.path(), OwnerProfile::Original);
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let admission = admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        manifest(),
        /*now*/ 20,
    )
    .fixture("admission");
    let mut registry = ArtifactRegistry::new();
    let mut transaction = owner
        .begin_publication(
            id("operation"),
            admission,
            &withdrawals,
            &registry,
            Digest32::ZERO,
            /*now*/ 20,
        )
        .fixture("begin");
    owner
        .stage_compatibility_registration(&transaction, &mut registry, /*now*/ 20)
        .fixture("stage");
    let path = owner
        .ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20)
        .fixture("initial payload");
    let before = transaction.snapshot();
    fs::set_permissions(
        directory.path().join(path),
        fs::Permissions::from_mode(/*mode*/ 0o640),
    )
    .fixture("payload metadata drift");
    assert!(matches!(
        owner.ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20),
        Err(ArtifactOwnerHostError::PathBoundary)
    ));
    assert_eq!(transaction.snapshot(), before);
}

#[test]
fn completed_payload_retry_checks_original_bytes_without_recreating_a_missing_file() {
    for profile in [OwnerProfile::Original, OwnerProfile::CompleteProvenance] {
        let directory = artifact_test_dir();
        let owner = owner_at(directory.path(), profile);
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("admission");
        let mut registry = ArtifactRegistry::new();
        let mut transaction = owner
            .begin_publication(
                id("operation"),
                admission,
                &withdrawals,
                &registry,
                Digest32::ZERO,
                /*now*/ 20,
            )
            .fixture("begin");
        owner
            .stage_compatibility_registration(&transaction, &mut registry, /*now*/ 20)
            .fixture("stage");
        let relative = owner
            .ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20)
            .fixture("initial payload");
        let path = directory.path().join(relative);
        let checkpoint =
            owner.checkpoint_path(&id("operation"), ArtifactPublicationPhaseV1::PayloadDurable);
        let original = transaction.snapshot();
        let checkpoint_bytes = fs::read(&checkpoint).fixture("original durable checkpoint");
        assert!(matches!(
            owner.ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20),
            Err(ArtifactOwnerHostError::Publication(
                ArtifactPublicationError::InvalidPhase
            ))
        ));
        assert_eq!(
            fs::read(&path).fixture("original payload remains"),
            b"payload"
        );
        assert_eq!(transaction.snapshot(), original);
        fs::remove_file(&path).fixture("remove the real persisted payload");
        assert!(matches!(
            owner.ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20),
            Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound))
        ));
        assert!(!path.exists());
        assert_eq!(transaction.snapshot(), original);
        assert_eq!(
            fs::read(&checkpoint).fixture("checkpoint after both refused retries"),
            checkpoint_bytes
        );
    }
}
