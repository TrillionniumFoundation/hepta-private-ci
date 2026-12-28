use super::*;

use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;
use std::io::Seek;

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

struct RegistryReady {
    owner: LearningArtifactOwnerHost,
    transaction: ArtifactPublicationTransactionV1,
    withdrawals: DatasetWithdrawalRegistry,
    signed: SignedCurrentArtifactHeadV1,
    directory: tempfile::TempDir,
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
                let relative = entry
                    .path()
                    .strip_prefix(root)
                    .fixture("store path")
                    .to_owned();
                let bytes = if relative == Path::new("writer").join("owner.lock") {
                    assert_eq!(
                        root.canonicalize().fixture("canonical store root"),
                        owner.root
                    );
                    stored_writer_fence(&entry.path(), owner)
                } else {
                    fs::read(entry.path()).fixture("store bytes")
                };
                files.insert(relative, bytes);
            }
        }
    }
    files
}

fn stored_writer_fence(path: &Path, owner: &LearningArtifactOwnerHost) -> Vec<u8> {
    // Windows locks forbid reads through a second handle. Keep the real writer
    // fence held and include its bytes through the same identity-bound handle.
    let named = File::open(path).fixture("open named writer fence for identity");
    #[cfg(windows)]
    assert!(
        codex_utils_path::same_file_handles(&owner.writer_fence.file, &named)
            .fixture("compare writer fence identity")
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt as _;

        let named = named.metadata().fixture("named writer fence metadata");
        let held = owner
            .writer_fence
            .file
            .metadata()
            .fixture("held writer fence metadata");
        assert_eq!((named.dev(), named.ino()), (held.dev(), held.ino()));
    }
    let mut held = &owner.writer_fence.file;
    let position = held.stream_position().fixture("writer fence cursor");
    held.rewind().fixture("rewind writer fence");
    let mut bytes = Vec::new();
    let read = held.read_to_end(&mut bytes);
    let restore = held.seek(std::io::SeekFrom::Start(position));
    read.fixture("writer fence bytes");
    restore.fixture("restore writer fence cursor");
    bytes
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
    fixture
        .owner
        .witness_checkpoint_obstruction
        .store(/*val*/ true, std::sync::atomic::Ordering::Relaxed);
    fixture
        .owner
        .ensure_witness_durable(
            &mut fixture.transaction,
            &fixture.signed,
            &fixture.withdrawals,
            /*now*/ 20,
        )
        .fixture_error("CURRENT can commit before the checkpoint fails");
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
    // Remove only the deliberate test obstruction. Production recovery never
    // deletes a corrupt checkpoint or rolls CURRENT back to the predecessor.
    fs::remove_dir(blocked).fixture("release test-only filesystem obstruction");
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
fn owner_witness_preexisting_checkpoint_obstruction_rejects_before_current() {
    let mut fixture = registry_ready();
    let before = fixture.transaction.snapshot();
    let blocked = fixture
        .owner
        .checkpoint_path(&id("operation"), ArtifactPublicationPhaseV1::WitnessDurable);
    fs::create_dir(&blocked).fixture("place the obstruction before journal preflight");
    let files = stored_files(fixture.directory.path(), &fixture.owner);
    let error = fixture
        .owner
        .ensure_witness_durable(
            &mut fixture.transaction,
            &fixture.signed,
            &fixture.withdrawals,
            /*now*/ 20,
        )
        .fixture_error("an existing invalid checkpoint must reject before publication");
    assert!(matches!(error, ArtifactOwnerHostError::CheckpointMismatch));
    assert_eq!(fixture.transaction.snapshot(), before);
    assert_eq!(
        stored_files(fixture.directory.path(), &fixture.owner),
        files
    );
    assert!(blocked.is_dir());
    assert!(
        fixture
            .owner
            .discover_current_head(/*now*/ 20)
            .fixture("current")
            .is_none()
    );
}
