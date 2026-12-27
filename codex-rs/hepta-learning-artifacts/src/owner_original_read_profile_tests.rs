// The real original writer and physical immutable registry/witness files.
// These component tests neither activate a model nor assert ordinary use.

use super::*;
use crate::LearningArtifactReadViewV1;
use crate::test_support::artifact_test_dir;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn write_new_staging(path: &Path, bytes: &[u8]) -> TestResult {
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(/*mode*/ 0o600)
        .open(path)?;
    file.write_all(bytes)?;
    Ok(())
}

fn published() -> TestResult<(
    TempDir,
    LearningArtifactOwnerService,
    LearningArtifactPublishRequestV1,
)> {
    let directory = artifact_test_dir();
    let key = key();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope digest");
    let mut service = LearningArtifactOwnerService::open_with_original_read_view(
        LearningArtifactOwnerServiceConfigV1 {
            root: directory.path().to_path_buf(),
            trust: trust(&key, scope_digest),
            writer_lease: lease(&key, scope_digest),
            required_current_head: None,
            withdrawal_registry: withdrawals.clone(),
            storage_binding: digest("binding"),
            now: 20,
        },
    )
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
    Ok((directory, service, request))
}

fn reader(
    directory: &TempDir,
    current: &SignedCurrentArtifactHeadV1,
    floor: DatasetWithdrawalRegistry,
) -> TestResult<LearningArtifactReadViewV1> {
    Ok(LearningArtifactReadViewV1::open_original(
        directory.path().to_path_buf(),
        fs::metadata(directory.path())?.uid(),
        trust(
            &key(),
            floor
                .scope_digest()
                .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?,
        ),
        current.clone(),
        /*now*/ 21,
    )?
    .with_original_withdrawal_floor(digest("binding"), floor)?)
}

fn next_withdrawal(before: &DatasetWithdrawalRegistry) -> TestResult<DatasetWithdrawalRegistry> {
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
    })?;
    Ok(next)
}

#[test]
fn original_read_view_keeps_writer_lock_and_returns_the_same_complete_current_view() -> TestResult {
    let (directory, service, request) = published()?;
    let reader = reader(
        &directory,
        &request.signed_current_head,
        service.withdrawal_registry().clone(),
    )?;
    let before = fs::read(directory.path().join("withdrawal.CURRENT")).unwrap();
    let actual = reader.read_original_registry(/*now*/ 21).unwrap();
    let expected = service.current_registry_view(/*now*/ 21).unwrap();
    assert_eq!(actual.receipt(), expected.receipt());
    assert_eq!(actual.witness_digest(), expected.witness_digest());
    assert_eq!(actual.trust_digest(), expected.trust_digest());
    assert!(
        LearningArtifactOwnerHost::open(
            directory.path(),
            trust(
                &key(),
                service.withdrawal_registry().scope_digest().unwrap()
            ),
            lease(
                &key(),
                service.withdrawal_registry().scope_digest().unwrap()
            ),
            /*now*/ 21,
        )
        .is_err()
    );
    assert_eq!(
        fs::read(directory.path().join("withdrawal.CURRENT")).unwrap(),
        before
    );
    assert_eq!(
        reader.read_original_withdrawals().unwrap().snapshot(),
        service.withdrawal_registry().snapshot()
    );
    Ok(())
}

#[test]
fn reader_fences_changed_physical_head_and_original_ack_readback_is_pure() -> TestResult {
    let (directory, service, request) = published()?;
    let reader = reader(
        &directory,
        &request.signed_current_head,
        service.withdrawal_registry().clone(),
    )?;
    let acknowledged = service
        .read_original_publication(&request.operation_id)
        .unwrap();
    assert_eq!(
        acknowledged,
        service
            .read_original_publication(&request.operation_id)
            .unwrap()
    );
    assert!(
        service
            .read_original_publication(&id("never-published"))
            .is_err()
    );
    let head = fs::read_dir(directory.path().join("heads"))
        .unwrap()
        .next()
        .unwrap()
        .unwrap()
        .path();
    let bytes = fs::read(&head).unwrap();
    let mut tampered = bytes.clone();
    tampered[0] ^= 1;
    fs::write(&head, tampered).unwrap();
    assert!(reader.read_original_registry(/*now*/ 21).is_err());
    fs::write(&head, bytes).unwrap();
    assert!(reader.read_original_registry(/*now*/ 21).is_err());
    assert_eq!(
        acknowledged,
        service
            .read_original_publication(&request.operation_id)
            .unwrap()
    );
    Ok(())
}

#[test]
fn actual_withdrawal_append_is_persisted_and_rollback_below_observed_floor_is_refused() -> TestResult
{
    let (directory, mut service, request) = published()?;
    let old = service.withdrawal_registry().clone();
    let reader = reader(&directory, &request.signed_current_head, old.clone())?;
    let bytes = fs::read(directory.path().join("withdrawal.CURRENT")).unwrap();
    let next = next_withdrawal(&old)?;
    service.install_withdrawal_frontier(next.clone()).unwrap();
    let retained = fs::read(directory.path().join("withdrawal.CURRENT")).unwrap();
    assert_eq!(
        reader.read_original_withdrawals().unwrap().snapshot(),
        next.snapshot()
    );
    fs::write(directory.path().join("withdrawal.CURRENT"), &bytes).unwrap();
    assert!(reader.read_original_withdrawals().is_err());
    assert!(service.current_registry_view(/*now*/ 21).is_err());
    fs::write(directory.path().join("withdrawal.CURRENT"), &retained).unwrap();
    drop(service);
    let mut config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_path_buf(),
        trust: trust(&key(), old.scope_digest().unwrap()),
        writer_lease: lease(&key(), old.scope_digest().unwrap()),
        required_current_head: Some(request.signed_current_head),
        withdrawal_registry: old,
        storage_binding: digest("binding"),
        now: 21,
    };
    // Current owner opening requires the fresh authenticated frontier; disk
    // contents do not authenticate a newer startup input on its behalf.
    assert!(LearningArtifactOwnerService::open_with_original_read_view(config.clone()).is_err());
    config.withdrawal_registry = next.clone();
    let reopened = LearningArtifactOwnerService::open_with_original_read_view(config).unwrap();
    assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
    Ok(())
}

#[test]
fn partial_stage_and_post_rename_lost_ack_require_the_original_writer() -> TestResult {
    for after_rename in [false, true] {
        let (directory, mut service, request) = published()?;
        let old = service.withdrawal_registry().clone();
        let next = next_withdrawal(&old)?;
        let before = fs::read(directory.path().join("withdrawal.CURRENT")).unwrap();
        let target =
            crate::durable_snapshots::encode_withdrawal_snapshot(&next, digest("binding")).unwrap();
        let pending = format!(
            "HEPTA-WITHDRAWAL-PUBLISH-V1\n{}\n{}\n{}\n",
            digest("binding"),
            Digest32::of_bytes(&before),
            Digest32::of_bytes(&target)
        );
        write_new_staging(
            &directory.path().join("withdrawal.pending"),
            pending.as_bytes(),
        )
        .unwrap();
        if after_rename {
            fs::write(directory.path().join("withdrawal.CURRENT"), &target).unwrap();
        } else {
            write_new_staging(
                &directory.path().join("withdrawal.next"),
                &target[..target.len() / 2],
            )
            .unwrap();
        }
        let reader = LearningArtifactReadViewV1::open_original(
            directory.path().to_path_buf(),
            fs::metadata(directory.path()).unwrap().uid(),
            trust(&key(), old.scope_digest().unwrap()),
            request.signed_current_head.clone(),
            /*now*/ 21,
        )
        .unwrap();
        assert!(
            reader
                .with_original_withdrawal_floor(digest("binding"), old)
                .is_err()
        );
        assert!(directory.path().join("withdrawal.pending").is_file());
        service.install_withdrawal_frontier(next.clone()).unwrap();
        assert_eq!(
            fs::read(directory.path().join("withdrawal.CURRENT")).unwrap(),
            target
        );
        assert!(!directory.path().join("withdrawal.pending").exists());
        assert!(!directory.path().join("withdrawal.next").exists());
        assert_eq!(service.withdrawal_registry().snapshot(), next.snapshot());
    }
    Ok(())
}
