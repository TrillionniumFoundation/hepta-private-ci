// The real original writer and physical immutable registry/witness files.
// These component tests neither activate a model nor assert ordinary use.

use super::*;
use crate::LearningArtifactReadViewV1;
use pretty_assertions::assert_eq;
use std::os::unix::fs::MetadataExt;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

// Preserve the historical test fixture shape while sharing the unchanged
// current test keys, trust and manifest helpers. No production owner is mocked.
static NEXT_TEST_DIR: AtomicU64 = AtomicU64::new(1);

pub(super) struct TestDir(pub(super) PathBuf);

impl TestDir {
    pub(super) fn new() -> Self {
        let id = NEXT_TEST_DIR.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-learning-artifact-service-{}-{id}",
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&path);
        let builder = &mut fs::DirBuilder::new();
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.create(&path).fixture("create service test dir");
        Self(path)
    }
}

impl Drop for TestDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub(super) fn publish_request(
    key: &SigningKey,
    withdrawals: &DatasetWithdrawalRegistry,
    predecessor: Digest32,
    head: Digest32,
) -> LearningArtifactPublishRequestV1 {
    let admission = admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        manifest(),
        20,
    )
    .fixture("admission");
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: withdrawals.scope_digest().fixture("scope digest"),
        binding: digest("binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("learning-artifacts"),
            generation: Generation::new(1).fixture("generation"),
            head_digest: head,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: 20,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id: id("operation"),
        admission,
        payload: b"payload".to_vec(),
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now: 20,
    }
}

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
        root: directory.0.clone(),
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
        20,
    )
    .fixture("admission");
    let mut staged = ArtifactRegistry::new();
    let preview = ArtifactPublicationTransactionV1::begin(
        id("operation"),
        admission,
        &withdrawals,
        &staged,
        predecessor,
        20,
    )
    .fixture("preview");
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, 20)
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
        directory.0.clone(),
        fs::metadata(&directory.0).unwrap().uid(),
        trust(&key(), floor.scope_digest().unwrap()),
        current.clone(),
        21,
    )
    .unwrap()
    .with_original_withdrawal_floor(digest("binding"), floor)
    .unwrap()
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
    .unwrap();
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
    let before = fs::read(directory.0.join("withdrawal.CURRENT")).unwrap();
    let actual = reader.read_original_registry(21).unwrap();
    let expected = service.current_registry_view(21).unwrap();
    assert_eq!(actual.receipt(), expected.receipt());
    assert_eq!(actual.witness_digest(), expected.witness_digest());
    assert_eq!(actual.trust_digest(), expected.trust_digest());
    assert!(
        LearningArtifactOwnerHost::open(
            &directory.0,
            trust(
                &key(),
                service.withdrawal_registry().scope_digest().unwrap()
            ),
            lease(
                &key(),
                service.withdrawal_registry().scope_digest().unwrap()
            ),
            21,
        )
        .is_err()
    );
    assert_eq!(
        fs::read(directory.0.join("withdrawal.CURRENT")).unwrap(),
        before
    );
    assert_eq!(
        reader.read_original_withdrawals().unwrap().snapshot(),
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
    let head = fs::read_dir(directory.0.join("heads"))
        .unwrap()
        .next()
        .unwrap()
        .unwrap()
        .path();
    let bytes = fs::read(&head).unwrap();
    let mut tampered = bytes.clone();
    tampered[0] ^= 1;
    fs::write(&head, tampered).unwrap();
    assert!(reader.read_original_registry(21).is_err());
    fs::write(&head, bytes).unwrap();
    assert!(reader.read_original_registry(21).is_err());
    assert_eq!(
        acknowledged,
        service
            .read_original_publication(&request.operation_id)
            .unwrap()
    );
}

#[test]
fn actual_withdrawal_append_is_persisted_and_rollback_below_observed_floor_is_refused() {
    let (directory, mut service, request) = published();
    let old = service.withdrawal_registry().clone();
    let reader = reader(&directory, &request.signed_current_head, old.clone());
    let bytes = fs::read(directory.0.join("withdrawal.CURRENT")).unwrap();
    let next = next_withdrawal(&old);
    service.install_withdrawal_frontier(next.clone()).unwrap();
    let retained = fs::read(directory.0.join("withdrawal.CURRENT")).unwrap();
    assert_eq!(
        reader.read_original_withdrawals().unwrap().snapshot(),
        next.snapshot()
    );
    fs::write(directory.0.join("withdrawal.CURRENT"), &bytes).unwrap();
    assert!(reader.read_original_withdrawals().is_err());
    assert!(service.current_registry_view(21).is_err());
    fs::write(directory.0.join("withdrawal.CURRENT"), &retained).unwrap();
    drop(service);
    let reopened = LearningArtifactOwnerService::open_with_original_withdrawal_floor(
        LearningArtifactOwnerServiceConfigV1 {
            root: directory.0.clone(),
            trust: trust(&key(), old.scope_digest().unwrap()),
            writer_lease: lease(&key(), old.scope_digest().unwrap()),
            required_current_head: Some(request.signed_current_head),
            withdrawal_registry: old,
            storage_binding: digest("binding"),
            now: 21,
        },
    )
    .unwrap();
    assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
}

#[test]
fn partial_stage_and_post_rename_lost_ack_require_the_original_writer() {
    for after_rename in [false, true] {
        let (directory, mut service, request) = published();
        let old = service.withdrawal_registry().clone();
        let next = next_withdrawal(&old);
        let before = fs::read(directory.0.join("withdrawal.CURRENT")).unwrap();
        let target =
            crate::durable_snapshots::encode_withdrawal_snapshot(&next, digest("binding")).unwrap();
        let pending = format!(
            "HEPTA-WITHDRAWAL-PUBLISH-V1\n{}\n{}\n{}\n",
            digest("binding"),
            Digest32::of_bytes(&before),
            Digest32::of_bytes(&target)
        );
        crate::test_support::write_private_artifact_fixture(
            directory.0.join("withdrawal.pending"),
            pending,
        )
        .unwrap();
        if after_rename {
            fs::write(directory.0.join("withdrawal.CURRENT"), &target).unwrap();
        } else {
            crate::test_support::write_private_artifact_fixture(
                directory.0.join("withdrawal.next"),
                &target[..target.len() / 2],
            )
            .unwrap();
        }
        let reader = LearningArtifactReadViewV1::open_original(
            directory.0.clone(),
            fs::metadata(&directory.0).unwrap().uid(),
            trust(&key(), old.scope_digest().unwrap()),
            request.signed_current_head.clone(),
            21,
        )
        .unwrap();
        assert!(
            reader
                .with_original_withdrawal_floor(digest("binding"), old)
                .is_err()
        );
        assert!(directory.0.join("withdrawal.pending").is_file());
        service.install_withdrawal_frontier(next.clone()).unwrap();
        assert_eq!(
            fs::read(directory.0.join("withdrawal.CURRENT")).unwrap(),
            target
        );
        assert!(!directory.0.join("withdrawal.pending").exists());
        assert!(!directory.0.join("withdrawal.next").exists());
        assert_eq!(service.withdrawal_registry().snapshot(), next.snapshot());
    }
}

#[test]
fn original_read_view_does_not_create_or_enroll_an_absent_owner() {
    let (directory, service, request) = published();
    let absent = directory.0.join("absent-owner");
    let uid = fs::metadata(&directory.0).fixture("fixture owner").uid();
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
    let uid = fs::metadata(&directory.0).fixture("fixture owner").uid();
    let scope = service
        .withdrawal_registry()
        .scope_digest()
        .fixture("scope");
    let mut revoked = trust(&key(), scope);
    revoked.head_signers[0].revoked_at = Some(25);
    assert!(matches!(
        LearningArtifactReadViewV1::open_original(
            directory.0.clone(),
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
        view.read_original_registry(21),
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
    let before = view.read_original_registry(21).fixture("original view");
    drop(service);

    let host = LearningArtifactOwnerHost::open_with_required_current_head(
        &directory.0,
        trust(&key(), scope),
        lease(&key(), scope),
        request.signed_current_head,
        /*now*/ 21,
    )
    .fixture("reopen writer while original reader is live");
    assert_eq!(
        host.current_registry_view(21)
            .fixture("reopened owner")
            .receipt(),
        before.receipt()
    );
    assert_eq!(
        view.read_original_registry(21)
            .fixture("coexisting read")
            .receipt(),
        before.receipt()
    );
}

#[test]
fn retained_original_floor_reopen_keeps_configured_prefix_refusal_and_writer_fence() {
    let (directory, mut service, request) = published();
    let old = service.withdrawal_registry().clone();
    let next = next_withdrawal(&old);
    service.install_withdrawal_frontier(next.clone()).unwrap();
    let current = fs::read(directory.0.join("withdrawal.CURRENT")).unwrap();
    let floor = fs::read(directory.0.join("writer/withdrawal-floor-v1")).unwrap();
    drop(service);

    let configured = || LearningArtifactOwnerServiceConfigV1 {
        root: directory.0.clone(),
        trust: trust(&key(), old.scope_digest().unwrap()),
        writer_lease: lease(&key(), old.scope_digest().unwrap()),
        required_current_head: Some(request.signed_current_head.clone()),
        withdrawal_registry: old.clone(),
        storage_binding: digest("binding"),
        now: 21,
    };
    assert!(LearningArtifactOwnerService::open(configured()).is_err());
    assert_eq!(
        fs::read(directory.0.join("withdrawal.CURRENT")).unwrap(),
        current
    );
    assert_eq!(
        fs::read(directory.0.join("writer/withdrawal-floor-v1")).unwrap(),
        floor
    );

    let reopened =
        LearningArtifactOwnerService::open_with_original_withdrawal_floor(configured()).unwrap();
    assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
    assert_eq!(
        fs::read(directory.0.join("withdrawal.CURRENT")).unwrap(),
        current
    );
    assert_eq!(
        fs::read(directory.0.join("writer/withdrawal-floor-v1")).unwrap(),
        floor
    );
    assert!(matches!(
        LearningArtifactOwnerHost::open_with_required_current_head(
            &directory.0,
            trust(&key(), old.scope_digest().unwrap()),
            lease(&key(), old.scope_digest().unwrap()),
            request.signed_current_head.clone(),
            /*now*/ 21,
        ),
        Err(ArtifactOwnerHostError::WriterFenceBusy)
    ));
    drop(reopened);

    // A missing physical frontier may not be reconstructed from a stale floor.
    // The independently retained writer floor must fail before any stage write.
    fs::remove_file(directory.0.join("withdrawal.CURRENT")).unwrap();
    assert!(
        LearningArtifactOwnerService::open_with_original_withdrawal_floor(configured()).is_err()
    );
    assert!(!directory.0.join("withdrawal.CURRENT").exists());
    assert!(!directory.0.join("withdrawal.pending").exists());
    assert!(!directory.0.join("withdrawal.next").exists());
    assert_eq!(
        fs::read(directory.0.join("writer/withdrawal-floor-v1")).unwrap(),
        floor
    );
}

#[test]
fn uncertain_original_frontier_reconciles_exact_target_before_a_longer_prefix() {
    let (directory, mut service, request) = published();
    let old = service.withdrawal_registry().clone();
    let next = next_withdrawal(&old);
    let before = fs::read(directory.0.join("withdrawal.CURRENT")).unwrap();
    let target =
        crate::durable_snapshots::encode_withdrawal_snapshot(&next, digest("binding")).unwrap();
    let pending = format!(
        "HEPTA-WITHDRAWAL-PUBLISH-V1\n{}\n{}\n{}\n",
        digest("binding"),
        Digest32::of_bytes(&before),
        Digest32::of_bytes(&target)
    );

    // The real writer persists its intent but cannot create the stage file.
    fs::create_dir(directory.0.join("withdrawal.next")).unwrap();
    assert!(service.install_withdrawal_frontier(next.clone()).is_err());
    assert_eq!(service.withdrawal_registry().snapshot(), next.snapshot());
    assert!(!service.status(/*now*/ 21).ready);
    assert_eq!(
        fs::read(directory.0.join("withdrawal.pending")).unwrap(),
        pending.as_bytes()
    );
    assert_eq!(
        fs::read(directory.0.join("withdrawal.CURRENT")).unwrap(),
        before
    );

    fs::remove_dir(directory.0.join("withdrawal.next")).unwrap();
    crate::test_support::write_private_artifact_fixture(
        directory.0.join("withdrawal.next"),
        &target[..target.len() / 2],
    )
    .unwrap();
    let mut longer = next;
    longer
        .append(crate::DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-second"),
            dataset_digest: digest("second-dataset"),
            source_tombstone_digest: digest("second-source-tombstone"),
            authority_id: id("dataset-authority"),
            credential_chain_digest: digest("credential"),
            signing_key_digest: digest("withdrawal-key"),
            authority_epoch: 1,
            issued_at: 22,
        })
        .unwrap();
    service.install_withdrawal_frontier(longer.clone()).unwrap();
    assert_eq!(service.withdrawal_registry().snapshot(), longer.snapshot());
    assert!(service.status(/*now*/ 22).ready);
    assert_eq!(
        fs::read(directory.0.join("withdrawal.CURRENT")).unwrap(),
        crate::durable_snapshots::encode_withdrawal_snapshot(&longer, digest("binding")).unwrap()
    );
    assert!(!directory.0.join("withdrawal.pending").exists());
    assert!(!directory.0.join("withdrawal.next").exists());
    let view = reader(&directory, &request.signed_current_head, old);
    assert_eq!(
        view.read_original_withdrawals().unwrap().snapshot(),
        longer.snapshot()
    );
}

#[test]
fn original_reader_preserves_revocation_current_and_fences_incomplete_revocation() {
    let (directory, mut service, request) = published();
    let old = service.withdrawal_registry().clone();
    let view = reader(&directory, &request.signed_current_head, old.clone());
    let mut next = old.clone();
    let notice = next
        .append(crate::DatasetWithdrawalNoticeV1 {
            notice_id: id("original-reader-withdraw"),
            dataset_digest: digest("dataset"),
            source_tombstone_digest: digest("source-tombstone"),
            authority_id: id("dataset-authority"),
            credential_chain_digest: digest("credential"),
            signing_key_digest: digest("withdrawal-key"),
            authority_epoch: 1,
            issued_at: 21,
        })
        .unwrap();
    service.install_withdrawal_frontier(next.clone()).unwrap();
    let revocation = crate::DatasetRevocationRequest {
        operation_id: id("original-reader-revocation"),
        dataset_digest: digest("dataset"),
        source_revocation_digest: notice.event_digest,
        evaluator_id: id("owner-authority"),
    };
    let prepared = service
        .prepare_dataset_revocation(&revocation, /*now*/ 21)
        .unwrap();
    let mut after = request.signed_current_head.clone();
    after.witness.generation = after.witness.generation.next().unwrap();
    after.witness.predecessor_head_digest = request.signed_current_head.witness.head_digest;
    after.witness.head_digest = prepared.summary().after_head;
    after.witness.issued_at = 21;
    after.signature = key().sign(&after.signing_bytes()).to_bytes();
    let receipt = service
        .publish_dataset_revocation(revocation, after.clone(), /*now*/ 21)
        .unwrap();

    let actual = view.read_original_registry(/*now*/ 21).unwrap();
    assert_eq!(actual.signed_head(), &after);
    assert_eq!(actual.receipt(), receipt.registry_receipt);
    assert_eq!(
        actual.registry().state(&id("candidate")),
        Some(crate::ArtifactState::Revoked)
    );
    assert_eq!(
        view.read_original_withdrawals().unwrap().snapshot(),
        next.snapshot()
    );

    // Keep the real earlier phases and signed CURRENT, but lose only its ACK.
    // A second head-chain implementation without current revocation recovery
    // would incorrectly return that CURRENT while the writer is unresolved.
    let acknowledgements: Vec<_> = fs::read_dir(directory.0.join("dataset-revocations-v1"))
        .unwrap()
        .map(|entry| entry.unwrap().path())
        .filter(|path| {
            path.file_name()
                .unwrap()
                .to_str()
                .unwrap()
                .ends_with("-3.revocation")
        })
        .collect();
    assert_eq!(acknowledgements.len(), 1);
    let ack = &acknowledgements[0];
    let bytes = fs::read(ack).unwrap();
    let permissions = fs::metadata(ack).unwrap().permissions();
    fs::remove_file(ack).unwrap();
    assert!(matches!(
        view.read_original_registry(/*now*/ 21),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    fs::write(ack, bytes).unwrap();
    fs::set_permissions(ack, permissions).unwrap();
    assert!(matches!(
        view.read_original_registry(/*now*/ 21),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    let fresh = reader(&directory, &request.signed_current_head, old);
    assert_eq!(
        fresh.read_original_registry(/*now*/ 21).unwrap().receipt(),
        receipt.registry_receipt
    );
}

#[test]
fn original_reader_and_writer_require_the_same_complete_checkpoint_chain() {
    for drift in ["gap", "wrong-name", "withdrawal-head"] {
        let (directory, service, request) = published();
        let floor = service.withdrawal_registry().clone();
        let view = reader(&directory, &request.signed_current_head, floor.clone());
        let expected = view.read_original_registry(21).unwrap();
        let mut checkpoints: Vec<_> = fs::read_dir(directory.0.join("transactions"))
            .unwrap()
            .map(|entry| entry.unwrap().path())
            .filter(|path| path.extension().and_then(|s| s.to_str()) == Some("checkpoint"))
            .collect();
        checkpoints.sort();
        assert!(checkpoints.len() > 1);
        let path = if drift == "withdrawal-head" {
            &checkpoints[1]
        } else {
            &checkpoints[0]
        };
        let original = fs::read(path).unwrap();
        let permissions = fs::metadata(path).unwrap().permissions();
        let renamed = path.with_file_name("wrong-name.checkpoint");
        match drift {
            "gap" => fs::remove_file(path).unwrap(),
            "wrong-name" => fs::rename(path, &renamed).unwrap(),
            "withdrawal-head" => {
                let mut lines: Vec<_> = std::str::from_utf8(&original)
                    .unwrap()
                    .lines()
                    .map(str::to_owned)
                    .collect();
                lines[6] = digest("different-withdrawal-frontier").to_string();
                fs::write(path, format!("{}\n", lines.join("\n"))).unwrap();
            }
            _ => unreachable!(),
        }
        assert!(service.host.recovery_required_operations().is_err());
        assert!(matches!(
            view.read_original_registry(21),
            Err(ArtifactOwnerHostError::Indeterminate)
        ));
        if drift == "wrong-name" {
            fs::rename(&renamed, path).unwrap();
        } else {
            fs::write(path, &original).unwrap();
            fs::set_permissions(path, permissions).unwrap();
        }
        assert!(
            service
                .host
                .recovery_required_operations()
                .unwrap()
                .is_empty()
        );
        assert!(matches!(
            view.read_original_registry(21),
            Err(ArtifactOwnerHostError::Indeterminate)
        ));
        let fresh = reader(&directory, &request.signed_current_head, floor);
        assert_eq!(
            fresh.read_original_registry(21).unwrap().receipt(),
            expected.receipt()
        );
    }
}

#[test]
fn original_and_current_registry_readers_reject_nonprivate_or_aliased_snapshot() {
    use std::os::unix::fs::PermissionsExt;

    for drift in ["permissions", "hard-link", "symlink"] {
        let (directory, service, request) = published();
        let floor = service.withdrawal_registry().clone();
        let view = reader(&directory, &request.signed_current_head, floor.clone());
        let expected = view.read_original_registry(21).unwrap();
        let receipt = expected.receipt();
        let path = directory.0.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let alternate = directory.0.join("held-original-snapshot");
        let original = fs::read(&path).unwrap();
        let permissions = fs::metadata(&path).unwrap().permissions();
        match drift {
            "permissions" => {
                fs::set_permissions(&path, fs::Permissions::from_mode(0o640)).unwrap();
            }
            "hard-link" => fs::hard_link(&path, &alternate).unwrap(),
            "symlink" => {
                fs::rename(&path, &alternate).unwrap();
                std::os::unix::fs::symlink(&alternate, &path).unwrap();
            }
            _ => unreachable!(),
        }
        assert!(matches!(
            service.current_registry_view(21),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::PathBoundary
            ))
        ));
        assert!(matches!(
            view.read_original_registry(21),
            Err(ArtifactOwnerHostError::Indeterminate)
        ));
        match drift {
            "permissions" => fs::set_permissions(&path, permissions).unwrap(),
            "hard-link" => fs::remove_file(&alternate).unwrap(),
            "symlink" => {
                fs::remove_file(&path).unwrap();
                fs::rename(&alternate, &path).unwrap();
            }
            _ => unreachable!(),
        }
        assert_eq!(fs::read(&path).unwrap(), original);
        assert_eq!(
            service.current_registry_view(21).unwrap().receipt(),
            receipt
        );
        assert!(matches!(
            view.read_original_registry(21),
            Err(ArtifactOwnerHostError::Indeterminate)
        ));
        let fresh = reader(&directory, &request.signed_current_head, floor);
        assert_eq!(fresh.read_original_registry(21).unwrap().receipt(), receipt);
    }
}
