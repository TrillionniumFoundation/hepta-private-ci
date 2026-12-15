use super::*;

use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;

use super::tests::digest;
use super::tests::id;
use super::tests::lease;
use super::tests::manifest;
use super::tests::signed_head;
use super::tests::signer;
use super::tests::trust;
use super::tests::withdrawal_scope;
use crate::ArtifactAdmissionError;
use crate::DatasetWithdrawalNoticeV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use tempfile::TempDir;

struct RegistryReady {
    owner: LearningArtifactOwnerHost,
    transaction: ArtifactPublicationTransactionV1,
    withdrawals: DatasetWithdrawalRegistry,
    signed: SignedCurrentArtifactHeadV1,
    directory: TempDir,
}

fn registry_ready() -> RegistryReady {
    let directory = artifact_test_dir();
    let key = signer();
    let scope = withdrawal_scope();
    let scope_digest = scope.digest();
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope_digest),
        lease(&key, scope_digest),
        /*now*/ 20,
    )
    .fixture("owner");
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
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
        .fixture("prepared");
    owner
        .stage_compatibility_registration(&transaction, &mut registry, /*now*/ 20)
        .fixture("staged registry");
    owner
        .ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20)
        .fixture("durable payload");
    owner
        .ensure_registry_durable(
            &mut transaction,
            &registry,
            &withdrawals,
            digest("binding"),
            /*now*/ 20,
        )
        .fixture("durable registry");
    let signed = signed_head(&key, scope_digest, registry.snapshot().head_digest);
    RegistryReady {
        owner,
        transaction,
        withdrawals,
        signed,
        directory,
    }
}

fn stored_files(root: &Path, owner: &LearningArtifactOwnerHost) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut files = BTreeMap::new();
    let mut pending = vec![root.to_owned()];
    while let Some(directory) = pending.pop() {
        for entry in fs::read_dir(directory).fixture("read store directory") {
            let entry = entry.fixture("store entry");
            let metadata = entry.file_type().fixture("store entry type");
            assert!(!metadata.is_symlink());
            if metadata.is_dir() {
                pending.push(entry.path());
            } else {
                assert!(metadata.is_file());
                files.insert(
                    entry
                        .path()
                        .strip_prefix(root)
                        .fixture("store path")
                        .to_owned(),
                    owner
                        .read_owned_store_file_for_test(&entry.path())
                        .fixture("store bytes"),
                );
            }
        }
    }
    files
}

#[test]
fn owner_witness_rejects_advanced_withdrawal_before_any_store_write() {
    for dataset in ["dataset", "unrelated-dataset"] {
        let mut fixture = registry_ready();
        fixture
            .withdrawals
            .append(DatasetWithdrawalNoticeV1 {
                notice_id: id("withdrawal"),
                dataset_digest: digest(dataset),
                source_tombstone_digest: digest("tombstone"),
                authority_id: id("dataset-authority"),
                credential_chain_digest: digest("credential"),
                signing_key_digest: digest("withdrawal-key"),
                authority_epoch: 1,
                issued_at: 20,
            })
            .fixture("advance actual withdrawal registry");
        let before = fixture.transaction.snapshot();
        let files = stored_files(fixture.directory.path(), &fixture.owner);
        let error = fixture
            .owner
            .ensure_witness_durable(
                &mut fixture.transaction,
                &fixture.signed,
                &fixture.withdrawals,
                /*now*/ 20,
            )
            .fixture_error("stale admission is refused");
        assert!(matches!(
            error,
            ArtifactOwnerHostError::Publication(ArtifactPublicationError::Admission(
                ArtifactAdmissionError::WithdrawalHeadChanged
            ))
        ));
        assert_eq!(fixture.transaction.snapshot(), before);
        assert_eq!(
            stored_files(fixture.directory.path(), &fixture.owner),
            files
        );
        assert!(
            fixture
                .owner
                .discover_current_head(/*now*/ 20)
                .fixture("current")
                .is_none()
        );
    }
}

#[test]
fn owner_witness_rejects_validly_signed_receipt_mismatches_before_writes() {
    enum Mismatch {
        Binding,
        RegistryHead,
    }
    for mismatch in [Mismatch::Binding, Mismatch::RegistryHead] {
        let mut fixture = registry_ready();
        match mismatch {
            Mismatch::Binding => fixture.signed.binding = digest("wrong-binding"),
            Mismatch::RegistryHead => fixture.signed.witness.head_digest = digest("wrong-head"),
        }
        fixture.signed.signature = signer().sign(&fixture.signed.signing_bytes()).to_bytes();
        let before = fixture.transaction.snapshot();
        let files = stored_files(fixture.directory.path(), &fixture.owner);
        let error = fixture
            .owner
            .ensure_witness_durable(
                &mut fixture.transaction,
                &fixture.signed,
                &fixture.withdrawals,
                /*now*/ 20,
            )
            .fixture_error("signed head still must match the registry receipt");
        assert!(matches!(
            error,
            ArtifactOwnerHostError::Publication(ArtifactPublicationError::WitnessReceiptMismatch)
        ));
        assert_eq!(fixture.transaction.snapshot(), before);
        assert_eq!(
            stored_files(fixture.directory.path(), &fixture.owner),
            files
        );
        assert!(
            fixture
                .owner
                .discover_current_head(/*now*/ 20)
                .fixture("current")
                .is_none()
        );
    }
}

#[test]
fn owner_witness_io_failure_keeps_the_original_transaction_phase() {
    let mut fixture = registry_ready();
    let root = fixture.directory.path();
    // This is a real conflicting filesystem object, not an injected success.
    fs::remove_dir(root.join("witnesses")).fixture("remove empty witness directory");
    fs::write(root.join("witnesses"), b"blocked").fixture("block witness directory");
    let before = fixture.transaction.snapshot();
    let files = stored_files(root, &fixture.owner);
    fixture
        .owner
        .ensure_witness_durable(
            &mut fixture.transaction,
            &fixture.signed,
            &fixture.withdrawals,
            /*now*/ 20,
        )
        .fixture_error("witness storage is unavailable");
    assert_eq!(fixture.transaction.snapshot(), before);
    assert_eq!(stored_files(root, &fixture.owner), files);
    assert!(
        fixture
            .owner
            .discover_current_head(/*now*/ 20)
            .fixture("current")
            .is_none()
    );
}

#[test]
fn owner_witness_current_before_checkpoint_failure_reconciles_exactly() {
    let mut fixture = registry_ready();
    let before = fixture.transaction.snapshot();
    let blocked = fixture
        .owner
        .checkpoint_path(&id("operation"), ArtifactPublicationPhaseV1::WitnessDurable);
    fs::create_dir(&blocked).fixture("block the next checkpoint file");
    let files = stored_files(fixture.directory.path(), &fixture.owner);
    let error = fixture
        .owner
        .ensure_witness_durable(
            &mut fixture.transaction,
            &fixture.signed,
            &fixture.withdrawals,
            /*now*/ 20,
        )
        .fixture_error("a known invalid future checkpoint is rejected before publication");
    assert!(matches!(error, ArtifactOwnerHostError::PathBoundary));
    assert_eq!(fixture.transaction.snapshot(), before);
    assert_eq!(
        stored_files(fixture.directory.path(), &fixture.owner),
        files
    );
    assert!(
        fixture
            .owner
            .discover_current_head(/*now*/ 20)
            .fixture("current remains absent")
            .is_none()
    );
    fs::remove_dir(&blocked).fixture("remove only the deliberate preflight obstruction");
    fixture
        .owner
        .ensure_witness_durable(
            &mut fixture.transaction,
            &fixture.signed,
            &fixture.withdrawals,
            /*now*/ 20,
        )
        .fixture("actual durable witness and CURRENT");
    // Build the crash cut after real CURRENT publication but before the next
    // checkpoint became durable. The signed head and all prior checkpoints
    // remain the original writer's bytes; no checkpoint is fabricated.
    fs::remove_file(&blocked).fixture("simulate loss of only the final checkpoint");
    assert_eq!(
        fixture.transaction.phase(),
        ArtifactPublicationPhaseV1::WitnessDurable
    );
    assert_eq!(
        fixture
            .owner
            .discover_current_head(/*now*/ 20)
            .fixture("current")
            .fixture("committed head")
            .signed,
        fixture.signed,
    );
    let heads = stored_files(&fixture.directory.path().join("heads"), &fixture.owner);
    drop(fixture.owner);
    let key = signer();
    let scope_digest = withdrawal_scope().digest();
    let reopened = LearningArtifactOwnerHost::open_with_required_current_head(
        fixture.directory.path(),
        trust(&key, scope_digest),
        lease(&key, scope_digest),
        fixture.signed.clone(),
        /*now*/ 21,
    )
    .fixture("reopen with independent committed head floor");
    assert_eq!(
        reopened
            .recover_publication(&id("operation"))
            .fixture("recover")
            .fixture("checkpoint")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::RegistryDurable,
    );
    let mut resumed = reopened
        .resume_publication(before, /*now*/ 21)
        .fixture("exact registry snapshot");
    reopened
        .ensure_witness_durable(
            &mut resumed,
            &fixture.signed,
            &fixture.withdrawals,
            /*now*/ 21,
        )
        .fixture("reconcile the already committed head");
    reopened
        .acknowledge(&mut resumed, &fixture.withdrawals, /*now*/ 21)
        .fixture("acknowledge");
    assert_eq!(resumed.phase(), ArtifactPublicationPhaseV1::Acknowledged);
    assert_eq!(
        stored_files(&fixture.directory.path().join("heads"), &reopened),
        heads
    );
    drop(reopened);
}

#[test]
fn owned_store_snapshot_preserves_fence_bytes_cursor_and_exclusion() {
    use std::io::Seek;
    use std::io::SeekFrom;

    let fixture = registry_ready();
    let mut file = &fixture.owner.writer_fence;
    file.write_all(b"held writer fence")
        .fixture("write owned fence bytes");
    file.seek(SeekFrom::Start(3))
        .fixture("set owned fence cursor");
    let files = stored_files(fixture.directory.path(), &fixture.owner);
    assert_eq!(
        files.get(Path::new("writer/owner.lock")),
        Some(&b"held writer fence".to_vec()),
    );
    assert_eq!(file.stream_position().fixture("retained fence cursor"), 3);
    let key = signer();
    let scope_digest = withdrawal_scope().digest();
    assert!(matches!(
        LearningArtifactOwnerHost::open(
            fixture.directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            /*now*/ 20,
        ),
        Err(ArtifactOwnerHostError::WriterFenceBusy)
    ));
}
